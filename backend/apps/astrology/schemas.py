"""Pydantic schemas for astrology API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class BirthChartRequest(BaseModel):
    dt: datetime
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    ayanamsa: str = "lahiri"
    house_system: str = "placidus"


class BirthChartResponse(BaseModel):
    planets: list[dict]
    houses: list[dict]
    aspects: list[dict]
    ayanamsa_value: float


class DashaRequest(BaseModel):
    dt: datetime
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    ayanamsa: str = "lahiri"


class DashaPeriod(BaseModel):
    lord: str
    start: datetime
    end: datetime
    total_years: float


class DashaResponse(BaseModel):
    current_dasha: DashaPeriod | None = None
    dashas: list[DashaPeriod]


class TransitRequest(BaseModel):
    natal_dt: datetime
    natal_lat: float = Field(..., ge=-90, le=90)
    natal_lon: float = Field(..., ge=-180, le=180)
    transit_dt: datetime
    ayanamsa: str = "lahiri"
    orb: float = 8.0


class TransitAspect(BaseModel):
    transit_planet: str
    natal_planet: str
    aspect: str
    orb: float
    applying: bool


class TransitResponse(BaseModel):
    transits: list[TransitAspect]


class YogaRequest(BaseModel):
    dt: datetime
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    ayanamsa: str = "lahiri"


class YogaEntry(BaseModel):
    name: str
    description: str
    planets_involved: list[str]
    category: str


class YogaResponse(BaseModel):
    yogas: list[YogaEntry]