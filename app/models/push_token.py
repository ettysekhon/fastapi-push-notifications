import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON
from sqlmodel import Column, Field, SQLModel


class PushTokenBase(SQLModel):
    token: str = Field(index=True)
    platform: str = Field(description="ios | android | web")
    user_id: str = Field(index=True)
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON, default=[]))
    enabled: bool = Field(default=True)


class PushToken(PushTokenBase, table=True):
    __tablename__ = "push_tokens"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PushTokenCreate(SQLModel):
    token: str
    platform: str
    user_id: str
    tags: list[str] = []


class PushTokenUpdate(SQLModel):
    token: str | None = None
    tags: list[str] | None = None
    enabled: bool | None = None


class PushTokenRead(PushTokenBase):
    id: str
    created_at: datetime
    updated_at: datetime
