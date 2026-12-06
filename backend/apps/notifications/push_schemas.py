"""Pydantic schemas for push notifications."""

from datetime import datetime

from pydantic import BaseModel, field_validator

from core.xss import sanitize_plain_text

from .push_models import DevicePlatform


class DeviceTokenCreate(BaseModel):
    """Register a device token for push notifications."""
    platform: DevicePlatform
    token: str
    app_version: str | None = None
    device_model: str | None = None
    os_version: str | None = None

    @field_validator("token")
    @classmethod
    def validate_token(cls, v: str) -> str:
        """Basic token validation."""
        if not v or len(v) < 10:
            raise ValueError("Invalid device token")
        return sanitize_plain_text(v)

    @field_validator("app_version", "device_model", "os_version")
    @classmethod
    def sanitize_optional(cls, v: str | None) -> str | None:
        """Sanitize optional string fields."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class DeviceTokenUpdate(BaseModel):
    """Update device token status."""
    is_active: bool | None = None


class DeviceTokenOut(BaseModel):
    """Device token response."""
    id: int
    user_id: int
    platform: DevicePlatform
    token: str  # Masked in production
    app_version: str | None = None
    device_model: str | None = None
    os_version: str | None = None
    is_active: bool
    last_used_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class PushMessageCreate(BaseModel):
    """Create push notification message (admin/internal use)."""
    title: str
    body: str
    data: dict[str, str] | None = None
    image_url: str | None = None
    sound: str | None = None
    badge: int | None = None
    click_action: str | None = None

    @field_validator("title", "body")
    @classmethod
    def sanitize_text(cls, v: str) -> str:
        """Sanitize text fields."""
        return sanitize_plain_text(v)

    @field_validator("data")
    @classmethod
    def sanitize_data(cls, v: dict[str, str] | None) -> dict[str, str] | None:
        """Sanitize data dict values."""
        if v is None:
            return v
        return {k: sanitize_plain_text(val) for k, val in v.items()}


class PushSendRequest(BaseModel):
    """Request to send push notification to user(s)."""
    user_ids: list[int]
    message: PushMessageCreate
    platforms: list[DevicePlatform] | None = None  # None = all platforms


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