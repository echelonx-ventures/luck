"""Pydantic schemas for the Dasha module."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DashaQuery(BaseModel):
    """Query parameters for dasha lookups."""

    chart_id: str
    dasha_type: str = "vimsopaka"
    date: Optional[str] = None  # YYYY-MM-DD string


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
