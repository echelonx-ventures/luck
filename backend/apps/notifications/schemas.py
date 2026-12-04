"""Pydantic schemas for notifications."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_validator

from core.xss import sanitize_plain_text


class NotificationOut(BaseModel):
    id: int
    user_id: int
    type: str
    title: str
    message: Optional[str] = None
    link: Optional[str] = None
    is_read: bool = False
    created_at: datetime
    read_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class NotificationList(BaseModel):
    items: list[NotificationOut]
    total: int
    unread_count: int


class NotificationCreate(BaseModel):
    user_id: int
    type: str
    title: str
    message: Optional[str] = None
    link: Optional[str] = None

    @field_validator("title")
    @classmethod
    def sanitize_title(cls, v: str) -> str:
        """Sanitize title to prevent XSS."""
        return sanitize_plain_text(v)

    @field_validator("message")
    @classmethod
    def sanitize_message(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize message to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)

    @field_validator("link")
    @classmethod
    def sanitize_link(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize link to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)