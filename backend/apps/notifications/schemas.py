"""Pydantic schemas for notifications."""

from datetime import datetime

from core.xss import sanitize_plain_text
from pydantic import BaseModel, field_validator


class NotificationOut(BaseModel):
    id: int
    user_id: int
    type: str
    title: str
    message: str | None = None
    link: str | None = None
    is_read: bool = False
    created_at: datetime
    read_at: datetime | None = None

    model_config = {"from_attributes": True}


class NotificationList(BaseModel):
    items: list[NotificationOut]
    total: int
    unread_count: int


class NotificationCreate(BaseModel):
    user_id: int
    type: str
    title: str
    message: str | None = None
    link: str | None = None

    @field_validator("title")
    @classmethod
    def sanitize_title(cls, v: str) -> str:
        """Sanitize title to prevent XSS."""
        return sanitize_plain_text(v)

    @field_validator("message")
    @classmethod
    def sanitize_message(cls, v: str | None) -> str | None:
        """Sanitize message to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)

    @field_validator("link")
    @classmethod
    def sanitize_link(cls, v: str | None) -> str | None:
        """Sanitize link to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)
