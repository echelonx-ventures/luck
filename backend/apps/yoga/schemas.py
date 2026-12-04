"""Pydantic schemas for the Yoga module."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from core.xss import sanitize_plain_text


class YogaQuery(BaseModel):
    """Query parameters for yoga calculations."""

    chart_id: str
    yoga_type: Optional[str] = None


class YogaReadingResponse(BaseModel):
    """Single yoga reading entry."""

    id: str
    chart_id: str
    yoga_name: str
    yoga_type: str
    description: Optional[str] = None
    involved_planets: Optional[list[str]] = None
    involved_houses: Optional[list[int]] = None
    strength: Optional[int] = None
    is_active: Optional[int] = None

    class Config:
        from_attributes = True


class YogaResponse(BaseModel):
    """Full yoga response with all detected yogas."""

    chart_id: str
    yogas: list[YogaReadingResponse] = []
    summary: Optional[str] = None

    @field_validator("summary")
    @classmethod
    def sanitize_summary(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize summary to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)
