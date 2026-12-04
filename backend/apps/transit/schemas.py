"""Pydantic schemas for the Transit module."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from core.xss import sanitize_plain_text


class TransitQuery(BaseModel):
    """Query parameters for transit calculations."""

    chart_id: str
    transit_date: str  # YYYY-MM-DD
    transit_type: str = "general"


class TransitReadingResponse(BaseModel):
    """Single transit reading entry."""

    id: str
    chart_id: str
    transit_date: datetime
    transit_type: str
    transiting_planet: str
    transiting_sign: str
    transiting_longitude: int
    affected_house: Optional[int] = None
    affected_planet: Optional[str] = None
    aspect_type: Optional[str] = None
    interpretation: Optional[str] = None

    class Config:
        from_attributes = True


class TransitResponse(BaseModel):
    """Full transit response with active transits."""

    chart_id: str
    transit_date: str
    transits: list[TransitReadingResponse] = []
    summary: Optional[str] = None

    @field_validator("summary")
    @classmethod
    def sanitize_summary(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize summary to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)
