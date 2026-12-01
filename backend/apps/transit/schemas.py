"""Pydantic schemas for the Transit module."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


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
