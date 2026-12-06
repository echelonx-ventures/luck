"""Pydantic schemas for the Transit module."""

from datetime import datetime

from pydantic import BaseModel, field_validator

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
    affected_house: int | None = None
    affected_planet: str | None = None
    aspect_type: str | None = None
    interpretation: str | None = None

    class Config:
        from_attributes = True


class TransitResponse(BaseModel):
    """Full transit response with active transits."""

    chart_id: str
    transit_date: str
    transits: list[TransitReadingResponse] = []
    summary: str | None = None

    @field_validator("summary")
    @classmethod
    def sanitize_summary(cls, v: str | None) -> str | None:
        """Sanitize summary to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)
