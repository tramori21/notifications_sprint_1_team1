from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class NotificationChannel(StrEnum):
    email = "email"


class EventNotificationRequest(BaseModel):
    event_type: str = Field(..., min_length=1, examples=["user_registered"])
    user_id: UUID
    template_id: str = Field(default="welcome", min_length=1)
    subject: str = Field(..., min_length=1)
    context: dict[str, Any] = Field(default_factory=dict)
    channel: NotificationChannel = NotificationChannel.email


class BroadcastNotificationRequest(BaseModel):
    user_ids: list[UUID] = Field(..., min_length=1)
    template_id: str = Field(default="common", min_length=1)
    subject: str = Field(..., min_length=1)
    context: dict[str, Any] = Field(default_factory=dict)
    channel: NotificationChannel = NotificationChannel.email


class PersonalNotificationItem(BaseModel):
    user_id: UUID
    context: dict[str, Any] = Field(default_factory=dict)


class PersonalNotificationRequest(BaseModel):
    items: list[PersonalNotificationItem] = Field(..., min_length=1)
    template_id: str = Field(default="personal", min_length=1)
    subject: str = Field(..., min_length=1)
    base_context: dict[str, Any] = Field(default_factory=dict)
    channel: NotificationChannel = NotificationChannel.email


class QueueNotification(BaseModel):
    notification_id: UUID
    user_id: UUID
    template_id: str
    subject: str
    context: dict[str, Any] = Field(default_factory=dict)
    channel: NotificationChannel = NotificationChannel.email
