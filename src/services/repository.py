from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.models.notification import Notification


async def create_notifications(
    session: AsyncSession,
    items: list[dict[str, Any]],
) -> list[Notification]:
    notifications = [
        Notification(
            user_id=item["user_id"],
            template_id=item["template_id"],
            subject=item["subject"],
            channel=item["channel"],
            context=item["context"],
            status="queued",
        )
        for item in items
    ]

    session.add_all(notifications)
    await session.flush()
    await session.commit()
    return notifications


async def create_notification(
    session: AsyncSession,
    *,
    user_id: UUID,
    template_id: str,
    subject: str,
    channel: str,
    context: dict[str, Any],
) -> Notification:
    notifications = await create_notifications(
        session,
        [
            {
                "user_id": user_id,
                "template_id": template_id,
                "subject": subject,
                "channel": channel,
                "context": context,
            },
        ],
    )
    return notifications[0]


async def get_notification(
    session: AsyncSession,
    notification_id: UUID,
) -> Notification | None:
    return await session.get(Notification, notification_id)


async def update_notification_status(
    session: AsyncSession,
    notification_id: UUID,
    status: str,
    error: str | None = None,
) -> Notification | None:
    notification = await session.get(Notification, notification_id)
    if notification is None:
        return None

    notification.status = status
    notification.error = error
    if status == "sent":
        notification.sent_at = datetime.now(UTC)

    await session.commit()
    await session.refresh(notification)
    return notification