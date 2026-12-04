"""Pydantic schemas for webhooks."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, field_validator

from core.xss import sanitize_plain_text


class WebhookEndpointCreate(BaseModel):
    """Create a new webhook endpoint."""
    name: str
    url: str
    secret: str
    events: list[str]
    is_active: bool = True
    description: Optional[str] = None
    max_retries: int = 5
    retry_delay_base: int = 60
    timeout: int = 30
    custom_headers: dict[str, str] = {}

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        return sanitize_plain_text(v)

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return sanitize_plain_text(v)

    @field_validator("secret")
    @classmethod
    def validate_secret(cls, v: str) -> str:
        if len(v) < 16:
            raise ValueError("Secret must be at least 16 characters")
        return sanitize_plain_text(v)

    @field_validator("events")
    @classmethod
    def validate_events(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("At least one event type must be specified")
        return v

    @field_validator("max_retries")
    @classmethod
    def validate_max_retries(cls, v: int) -> int:
        if v < 0 or v > 20:
            raise ValueError("Max retries must be between 0 and 20")
        return v

    @field_validator("retry_delay_base")
    @classmethod
    def validate_retry_delay(cls, v: int) -> int:
        if v < 1 or v > 3600:
            raise ValueError("Retry delay base must be between 1 and 3600 seconds")
        return v

    @field_validator("timeout")
    @classmethod
    def validate_timeout(cls, v: int) -> int:
        if v < 1 or v > 300:
            raise ValueError("Timeout must be between 1 and 300 seconds")
        return v


class WebhookEndpointUpdate(BaseModel):
    """Update webhook endpoint."""
    name: Optional[str] = None
    url: Optional[str] = None
    secret: Optional[str] = None
    events: Optional[list[str]] = None
    is_active: Optional[bool] = None
    description: Optional[str] = None
    max_retries: Optional[int] = None
    retry_delay_base: Optional[int] = None
    timeout: Optional[int] = None
    custom_headers: Optional[dict[str, str]] = None

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return sanitize_plain_text(v)

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return sanitize_plain_text(v)

    @field_validator("secret")
    @classmethod
    def validate_secret(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if len(v) < 16:
            raise ValueError("Secret must be at least 16 characters")
        return sanitize_plain_text(v)


class WebhookEndpointOut(BaseModel):
    """Webhook endpoint response."""
    id: int
    tenant_id: int
    name: str
    url: str
    events: list[str]
    is_active: bool
    description: Optional[str] = None
    max_retries: int
    retry_delay_base: int
    timeout: int
    custom_headers: dict[str, str]
    total_deliveries: int
    successful_deliveries: int
    failed_deliveries: int
    last_triggered_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WebhookDeliveryOut(BaseModel):
    """Webhook delivery response."""
    id: int
    endpoint_id: int
    event_type: str
    payload: dict[str, Any]
    response_status: Optional[int] = None
    success: bool
    error_message: Optional[str] = None
    attempt: int
    next_retry_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class WebhookPayload(BaseModel):
    """Standard webhook payload structure."""
    event: str
    timestamp: datetime
    tenant_id: int
    data: dict[str, Any]
    signature: Optional[str] = None  # Added by sender


class WebhookTestRequest(BaseModel):
    """Test webhook delivery request."""
    endpoint_id: int
    event_type: str
    test_data: dict[str, Any] = {}

    @field_validator("event_type")
    @classmethod
    def validate_event_type(cls, v: str) -> str:
        # Basic validation
        if not v or "." not in v:
            raise ValueError("Invalid event type format (expected 'category.event')")
        return sanitize_plain_text(v)


class WebhookEventTypeOut(BaseModel):
    """Available webhook event type."""
    value: str
    label: str
    category: str
    description: str