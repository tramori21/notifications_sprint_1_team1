import asyncio
import json
import logging

import aio_pika

from src.core.config import settings
from src.db.session import async_session
from src.schemas.events import QueueNotification
from src.services.auth_client import (
    AuthServiceTemporaryError,
    UserNotFoundError,
    get_user,
)
from src.services.email_sender import send_email
from src.services.repository import get_notification, update_notification_status
from src.services.template_renderer import render_template

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def connect_rabbitmq_with_retry(
    attempts: int = 30,
) -> aio_pika.RobustConnection:
    for attempt in range(1, attempts + 1):
        try:
            return await aio_pika.connect_robust(settings.rabbitmq_url)
        except Exception:
            if attempt == attempts:
                raise
            logger.info("RabbitMQ is not ready. Retry %s/%s", attempt, attempts)
            await asyncio.sleep(2)

    raise RuntimeError("RabbitMQ connection failed")


async def declare_topology(
    channel: aio_pika.abc.AbstractChannel,
) -> aio_pika.abc.AbstractQueue:
    await channel.declare_exchange(
        settings.rabbitmq_dlx,
        aio_pika.ExchangeType.DIRECT,
        durable=True,
    )
    exchange = await channel.declare_exchange(
        settings.rabbitmq_exchange,
        aio_pika.ExchangeType.DIRECT,
        durable=True,
    )
    queue = await channel.declare_queue(
        settings.rabbitmq_queue,
        durable=True,
        arguments={
            "x-dead-letter-exchange": settings.rabbitmq_dlx,
            "x-dead-letter-routing-key": "email.failed",
        },
    )
    await queue.bind(exchange, routing_key=settings.rabbitmq_routing_key)

    dlx = await channel.get_exchange(settings.rabbitmq_dlx)
    dlq = await channel.declare_queue(
        f"{settings.rabbitmq_queue}.dlq",
        durable=True,
    )
    await dlq.bind(dlx, routing_key="email.failed")

    return queue


async def handle_message(payload: QueueNotification) -> None:
    async with async_session() as session:
        notification = await get_notification(session, payload.notification_id)
        if notification is None:
            logger.warning("Notification %s not found", payload.notification_id)
            return

        if notification.status in {"sent", "skipped", "sending"}:
            logger.info(
                "Notification %s already processed with status %s",
                payload.notification_id,
                notification.status,
            )
            return

        try:
            user = await get_user(payload.user_id)
        except UserNotFoundError:
            await update_notification_status(
                session,
                payload.notification_id,
                "skipped",
                "User not found",
            )
            return

        if not user.get("is_notifications_enabled", True):
            await update_notification_status(
                session,
                payload.notification_id,
                "skipped",
            )
            logger.info("Notification %s skipped by user settings", payload.notification_id)
            return

        await update_notification_status(session, payload.notification_id, "sending")

        html = render_template(
            payload.template_id,
            {
                "user": user,
                **payload.context,
            },
        )

        await send_email(
            to=str(user["email"]),
            subject=payload.subject,
            html=html,
        )
        await update_notification_status(session, payload.notification_id, "sent")
        logger.info("Notification %s sent", payload.notification_id)


async def consume() -> None:
    connection = await connect_rabbitmq_with_retry()

    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=10)
        queue = await declare_topology(channel)

        logger.info("Worker started. Queue: %s", settings.rabbitmq_queue)

        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                try:
                    raw_payload = json.loads(message.body.decode("utf-8"))
                    payload = QueueNotification.model_validate(raw_payload)
                    await handle_message(payload)
                    await message.ack()
                except AuthServiceTemporaryError:
                    logger.exception("Temporary auth service error")
                    await message.reject(requeue=True)
                except Exception as exc:
                    logger.exception("Notification processing failed")
                    try:
                        raw_payload = json.loads(message.body.decode("utf-8"))
                        notification_id = raw_payload.get("notification_id")
                        if notification_id:
                            async with async_session() as session:
                                await update_notification_status(
                                    session,
                                    notification_id,
                                    "failed",
                                    str(exc),
                                )
                    finally:
                        await message.reject(requeue=False)


def main() -> None:
    asyncio.run(consume())


if __name__ == "__main__":
    main()