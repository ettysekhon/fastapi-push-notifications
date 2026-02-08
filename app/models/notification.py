import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import JSON
from sqlmodel import Column, Field, SQLModel


class NotificationStatus(StrEnum):
    pending = "pending"
    sent = "sent"
    failed = "failed"
    partial = "partial"


class RecipientFilter(SQLModel):
    user_ids: list[str] = []
    tags: list[str] = []


class PresentationOptions(SQLModel):
    """Optional fields that control how the notification is displayed."""

    subtitle: str | None = None
    sound: str | None = Field(default="default")
    badge: int | None = None
    priority: str | None = None
    ttl: int | None = None
    channel_id: str | None = None
    category_id: str | None = None
    thread_id: str | None = None
    mutable_content: bool = False
    content_available: bool = False


class NotificationSend(SQLModel):
    """Inbound request to send a notification."""

    type: str = Field(description="Opaque notification type for the consuming app")
    title: str | None = None
    body: str | None = None
    data: dict = Field(default_factory=dict, description="Opaque payload for the consuming app")
    deeplink: str | None = None
    presentation: PresentationOptions = Field(default_factory=PresentationOptions)
    recipient_filter: RecipientFilter


class NotificationLog(SQLModel, table=True):
    """Persisted record of a sent notification."""

    __tablename__ = "notification_logs"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    type: str
    title: str | None = None
    body: str | None = None
    data: dict = Field(default_factory=dict, sa_column=Column(JSON, default={}))
    deeplink: str | None = None
    recipient_filter: dict = Field(default_factory=dict, sa_column=Column(JSON, default={}))
    status: NotificationStatus = Field(default=NotificationStatus.pending)
    total_tokens: int = Field(default=0)
    success_count: int = Field(default=0)
    failure_count: int = Field(default=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class NotificationLogRead(SQLModel):
    id: str
    type: str
    title: str | None
    body: str | None
    status: NotificationStatus
    total_tokens: int
    success_count: int
    failure_count: int
    created_at: datetime


class ReceiptRecord(SQLModel, table=True):
    """Tracks Expo push receipts for token cleanup."""

    __tablename__ = "receipt_records"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    ticket_id: str = Field(index=True)
    push_token_id: str = Field(index=True)
    status: str | None = None
    message: str | None = None
    checked: bool = Field(default=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
