from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.models.notification import Notification


async def create_notification(
    session: AsyncSession,
    *,
    user_id: UUID,
    template_id: str,
    subject: str,
    channel: str,
    context: dict[str, Any],
) -> Notification:
    notification = Notification(
        user_id=user_id,
        template_id=template_id,
        subject=subject,
        channel=channel,
        context=context,
        status="queued",
    )
    session.add(notification)
    await session.commit()
    await session.refresh(notification)
    return notification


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
