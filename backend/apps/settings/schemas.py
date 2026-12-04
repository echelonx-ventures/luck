"""Pydantic schemas for platform settings."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from apps.settings.models import SettingCategory
from core.xss import sanitize_plain_text


class SettingCreate(BaseModel):
    key: str = Field(min_length=1, max_length=255)
    value: Optional[str] = None
    category: SettingCategory
    is_secret: bool = False
    description: Optional[str] = Field(None, max_length=500)

    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize description to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class SettingUpdate(BaseModel):
    value: Optional[str] = None
    is_secret: Optional[bool] = None
    description: Optional[str] = Field(None, max_length=500)

    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize description to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class SettingResponse(BaseModel):
    id: int
    key: str
    value: Optional[str] = None
    category: SettingCategory
    is_secret: bool
    description: Optional[str] = None
    updated_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class SettingListResponse(BaseModel):
    """Response for list endpoint — secrets are masked."""

    items: list[SettingResponse]
    total: int


class EffectiveSettingsResponse(BaseModel):
    """Flattened key→value dict of all effective settings."""

    settings: dict[str, str] = {}
    categories: dict[str, list[str]] = {}