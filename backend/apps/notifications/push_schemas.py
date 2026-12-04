"""Pydantic schemas for push notifications."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_validator

from core.xss import sanitize_plain_text
from .push_models import DevicePlatform


class DeviceTokenCreate(BaseModel):
    """Register a device token for push notifications."""
    platform: DevicePlatform
    token: str
    app_version: Optional[str] = None
    device_model: Optional[str] = None
    os_version: Optional[str] = None

    @field_validator("token")
    @classmethod
    def validate_token(cls, v: str) -> str:
        """Basic token validation."""
        if not v or len(v) < 10:
            raise ValueError("Invalid device token")
        return sanitize_plain_text(v)

    @field_validator("app_version", "device_model", "os_version")
    @classmethod
    def sanitize_optional(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize optional string fields."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class DeviceTokenUpdate(BaseModel):
    """Update device token status."""
    is_active: Optional[bool] = None


class DeviceTokenOut(BaseModel):
    """Device token response."""
    id: int
    user_id: int
    platform: DevicePlatform
    token: str  # Masked in production
    app_version: Optional[str] = None
    device_model: Optional[str] = None
    os_version: Optional[str] = None
    is_active: bool
    last_used_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class PushMessageCreate(BaseModel):
    """Create push notification message (admin/internal use)."""
    title: str
    body: str
    data: Optional[dict[str, str]] = None
    image_url: Optional[str] = None
    sound: Optional[str] = None
    badge: Optional[int] = None
    click_action: Optional[str] = None

    @field_validator("title", "body")
    @classmethod
    def sanitize_text(cls, v: str) -> str:
        """Sanitize text fields."""
        return sanitize_plain_text(v)

    @field_validator("data")
    @classmethod
    def sanitize_data(cls, v: Optional[dict[str, str]]) -> Optional[dict[str, str]]:
        """Sanitize data dict values."""
        if v is None:
            return v
        return {k: sanitize_plain_text(val) for k, val in v.items()}


class PushSendRequest(BaseModel):
    """Request to send push notification to user(s)."""
    user_ids: list[int]
    message: PushMessageCreate
    platforms: Optional[list[DevicePlatform]] = None  # None = all platforms


class PushSendResult(BaseModel):
    """Result of sending push notification."""
    user_id: int
    success_count: int
    failure_count: int
    results: list[dict]  # Individual token results


class PushTestRequest(BaseModel):
    """Test push notification request."""
    token: str
    platform: DevicePlatform
    title: str = "Test Notification"
    body: str = "This is a test push notification from Luck"

    @field_validator("token")
    @classmethod
    def validate_token(cls, v: str) -> str:
        if not v or len(v) < 10:
            raise ValueError("Invalid device token")
        return sanitize_plain_text(v)

    @field_validator("title", "body")
    @classmethod
    def sanitize_text(cls, v: str) -> str:
        return sanitize_plain_text(v)