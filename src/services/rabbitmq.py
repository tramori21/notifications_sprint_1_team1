import asyncio

import aio_pika

from src.core.config import settings
from src.schemas.events import QueueNotification


class RabbitMQPublisher:
    def __init__(self) -> None:
        self.connection: aio_pika.RobustConnection | None = None
        self.channel: aio_pika.abc.AbstractChannel | None = None
        self.exchange: aio_pika.abc.AbstractExchange | None = None

    async def connect(self) -> None:
        self.connection = await aio_pika.connect_robust(settings.rabbitmq_url)
        self.channel = await self.connection.channel(publisher_confirms=True)

        await self.channel.declare_exchange(
            settings.rabbitmq_dlx,
            aio_pika.ExchangeType.DIRECT,
            durable=True,
        )
        self.exchange = await self.channel.declare_exchange(
            settings.rabbitmq_exchange,
            aio_pika.ExchangeType.DIRECT,
            durable=True,
        )

        queue = await self.channel.declare_queue(
            settings.rabbitmq_queue,
            durable=True,
            arguments={
                "x-dead-letter-exchange": settings.rabbitmq_dlx,
                "x-dead-letter-routing-key": "email.failed",
            },
        )
        await queue.bind(self.exchange, routing_key=settings.rabbitmq_routing_key)

        dlx = await self.channel.get_exchange(settings.rabbitmq_dlx)
        dlq = await self.channel.declare_queue(
            f"{settings.rabbitmq_queue}.dlq",
            durable=True,
        )
        await dlq.bind(dlx, routing_key="email.failed")

    async def connect_with_retry(self, attempts: int = 30) -> None:
        for attempt in range(1, attempts + 1):
            try:
                await self.connect()
                return
            except Exception:
                if attempt == attempts:
                    raise
                await asyncio.sleep(2)

    async def publish(self, message: QueueNotification) -> None:
        if self.exchange is None:
            raise RuntimeError("RabbitMQ publisher is not connected")

        await self.exchange.publish(
            aio_pika.Message(
                body=message.model_dump_json().encode("utf-8"),
                content_type="application/json",
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            ),
            routing_key=settings.rabbitmq_routing_key,
        )

    async def close(self) -> None:
        if self.connection is not None:
            await self.connection.close()
