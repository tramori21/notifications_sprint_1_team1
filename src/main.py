from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import verify_service_token
from src.db.session import engine, get_session
from src.models.notification import Notification
from src.schemas.events import (
    BroadcastNotificationRequest,
    EventNotificationRequest,
    PersonalNotificationRequest,
    QueueNotification,
)
from src.services.rabbitmq import RabbitMQPublisher
from src.services.repository import (
    create_notification,
    create_notifications,
    get_notification,
    update_notification_status,
)

publisher = RabbitMQPublisher()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await publisher.connect_with_retry()
    app.state.publisher = publisher
    try:
        yield
    finally:
        await publisher.close()
        await engine.dispose()


app = FastAPI(
    title="Notification Service",
    description="API receives notification requests and publishes them to RabbitMQ.",
    version="0.2.0",
    lifespan=lifespan,
)


async def publish_notification(
    request: Request,
    session: AsyncSession,
    notification: Notification,
) -> bool:
    try:
        await request.app.state.publisher.publish(
            QueueNotification(
                notification_id=notification.id,
                user_id=notification.user_id,
                template_id=notification.template_id,
                subject=notification.subject,
                context=notification.context,
                channel=notification.channel,
            ),
        )
    except Exception as exc:
        await update_notification_status(
            session,
            notification.id,
            "pending_publish",
            str(exc),
        )
        return False

    return True


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/api/v1/notifications/events",
    status_code=201,
    dependencies=[Depends(verify_service_token)],
)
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

    published = await publish_notification(request, session, notification)
    if not published:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Notification was saved but was not published to queue",
        )

    return {"notification_id": notification.id, "status": notification.status}


@app.post(
    "/api/v1/notifications/broadcast",
    status_code=201,
    dependencies=[Depends(verify_service_token)],
)
async def create_broadcast_notifications(
    data: BroadcastNotificationRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    notifications = await create_notifications(
        session,
        [
            {
                "user_id": user_id,
                "template_id": data.template_id,
                "subject": data.subject,
                "channel": data.channel.value,
                "context": data.context,
            }
            for user_id in data.user_ids
        ],
    )

    published_count = 0
    for notification in notifications:
        published = await publish_notification(request, session, notification)
        if published:
            published_count += 1

    return {
        "notification_ids": [notification.id for notification in notifications],
        "status": "queued",
        "published_count": published_count,
        "pending_publish_count": len(notifications) - published_count,
    }


@app.post(
    "/api/v1/notifications/personal",
    status_code=201,
    dependencies=[Depends(verify_service_token)],
)
async def create_personal_notifications(
    data: PersonalNotificationRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    notifications = await create_notifications(
        session,
        [
            {
                "user_id": item.user_id,
                "template_id": data.template_id,
                "subject": data.subject,
                "channel": data.channel.value,
                "context": {**data.base_context, **item.context},
            }
            for item in data.items
        ],
    )

    published_count = 0
    for notification in notifications:
        published = await publish_notification(request, session, notification)
        if published:
            published_count += 1

    return {
        "notification_ids": [notification.id for notification in notifications],
        "status": "queued",
        "published_count": published_count,
        "pending_publish_count": len(notifications) - published_count,
    }


@app.get(
    "/api/v1/notifications/{notification_id}",
    dependencies=[Depends(verify_service_token)],
)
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