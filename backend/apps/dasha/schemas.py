"""Pydantic schemas for the Dasha module."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from core.xss import sanitize_plain_text


class DashaQuery(BaseModel):
    """Query parameters for dasha lookups."""

    chart_id: str
    dasha_type: str = "vimsopaka"
    date: Optional[str] = None  # YYYY-MM-DD string

    @field_validator("dasha_type")
    @classmethod
    def sanitize_dasha_type(cls, v: str) -> str:
        """Sanitize dasha_type to prevent XSS."""
        return sanitize_plain_text(v)


class DashaPeriodResponse(BaseModel):
    """Single dasha period."""

    id: str
    chart_id: str
    dasha_type: str
    mahadasha_planet: str
    antardasha_planet: Optional[str] = None
    pratyantardasha: Optional[str] = None
    start_date: datetime
    end_date: datetime

    class Config:
        from_attributes = True


class DashaResponse(BaseModel):
    """Full dasha response with current period and period list."""

    chart_id: str
    dasha_type: str
    current_mahadasha: Optional[str] = None
    current_antardasha: Optional[str] = None
    periods: list[DashaPeriodResponse] = []

    @field_validator("current_mahadasha")
    @classmethod
    def sanitize_current_mahadasha(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize current_mahadasha to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)

    @field_validator("current_antardasha")
    @classmethod
    def sanitize_current_antardasha(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize current_antardasha to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)
