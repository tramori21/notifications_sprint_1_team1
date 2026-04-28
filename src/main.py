from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.session import get_session, init_db
from src.schemas.events import (
    BroadcastNotificationRequest,
    EventNotificationRequest,
    PersonalNotificationRequest,
    QueueNotification,
)
from src.services.rabbitmq import RabbitMQPublisher
from src.services.repository import (
    create_notification,
    get_notification,
)

publisher = RabbitMQPublisher()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await publisher.connect_with_retry()
    app.state.publisher = publisher
    yield
    await publisher.close()


app = FastAPI(
    title="Notification Service",
    description="API принимает заявки на уведомления и публикует их в RabbitMQ.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/notifications/events", status_code=201)
async def create_event_notification(
    data: EventNotificationRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    notification = await create_notification(
        session,
        user_id=data.user_id,
        template_id=data.template_id,
        subject=data.subject,
        channel=data.channel.value,
        context={"event_type": data.event_type, **data.context},
    )

    await request.app.state.publisher.publish(
        QueueNotification(
            notification_id=notification.id,
            user_id=notification.user_id,
            template_id=notification.template_id,
            subject=notification.subject,
            context=notification.context,
            channel=data.channel,
        ),
    )

    return {"notification_id": notification.id, "status": notification.status}


@app.post("/api/v1/notifications/broadcast", status_code=201)
async def create_broadcast_notifications(
    data: BroadcastNotificationRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    notification_ids: list[UUID] = []

    for user_id in data.user_ids:
        notification = await create_notification(
            session,
            user_id=user_id,
            template_id=data.template_id,
            subject=data.subject,
            channel=data.channel.value,
            context=data.context,
        )
        await request.app.state.publisher.publish(
            QueueNotification(
                notification_id=notification.id,
                user_id=notification.user_id,
                template_id=notification.template_id,
                subject=notification.subject,
                context=notification.context,
                channel=data.channel,
            ),
        )
        notification_ids.append(notification.id)

    return {"notification_ids": notification_ids, "status": "queued"}


@app.post("/api/v1/notifications/personal", status_code=201)
async def create_personal_notifications(
    data: PersonalNotificationRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    notification_ids: list[UUID] = []

    for item in data.items:
        context = {**data.base_context, **item.context}
        notification = await create_notification(
            session,
            user_id=item.user_id,
            template_id=data.template_id,
            subject=data.subject,
            channel=data.channel.value,
            context=context,
        )
        await request.app.state.publisher.publish(
            QueueNotification(
                notification_id=notification.id,
                user_id=notification.user_id,
                template_id=notification.template_id,
                subject=notification.subject,
                context=notification.context,
                channel=data.channel,
            ),
        )
        notification_ids.append(notification.id)

    return {"notification_ids": notification_ids, "status": "queued"}


@app.get("/api/v1/notifications/{notification_id}")
async def read_notification(
    notification_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    notification = await get_notification(session, notification_id)
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")

    return {
        "id": notification.id,
        "user_id": notification.user_id,
        "template_id": notification.template_id,
        "channel": notification.channel,
        "subject": notification.subject,
        "status": notification.status,
        "error": notification.error,
        "created_at": notification.created_at,
        "sent_at": notification.sent_at,
    }
