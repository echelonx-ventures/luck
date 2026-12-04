"""Pydantic schemas for astrology API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from core.xss import sanitize_plain_text


class BirthChartRequest(BaseModel):
    dt: datetime
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    ayanamsa: str = "lahiri"
    house_system: str = "placidus"

    @field_validator("ayanamsa")
    @classmethod
    def sanitize_ayanamsa(cls, v: str) -> str:
        """Sanitize ayanamsa to prevent XSS."""
        return sanitize_plain_text(v)

    @field_validator("house_system")
    @classmethod
    def sanitize_house_system(cls, v: str) -> str:
        """Sanitize house_system to prevent XSS."""
        return sanitize_plain_text(v)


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

    @field_validator("ayanamsa")
    @classmethod
    def sanitize_ayanamsa(cls, v: str) -> str:
        """Sanitize ayanamsa to prevent XSS."""
        return sanitize_plain_text(v)


class DashaPeriod(BaseModel):
    lord: str
    start: datetime
    end: datetime
    total_years: float

    @field_validator("lord")
    @classmethod
    def sanitize_lord(cls, v: str) -> str:
        """Sanitize lord to prevent XSS."""
        return sanitize_plain_text(v)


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

    @field_validator("ayanamsa")
    @classmethod
    def sanitize_ayanamsa(cls, v: str) -> str:
        """Sanitize ayanamsa to prevent XSS."""
        return sanitize_plain_text(v)


class TransitAspect(BaseModel):
    transit_planet: str
    natal_planet: str
    aspect: str
    orb: float
    applying: bool

    @field_validator("transit_planet", "natal_planet", "aspect")
    @classmethod
    def sanitize_fields(cls, v: str) -> str:
        """Sanitize fields to prevent XSS."""
        return sanitize_plain_text(v)


class TransitResponse(BaseModel):
    transits: list[TransitAspect]


class YogaRequest(BaseModel):
    dt: datetime
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    ayanamsa: str = "lahiri"

    @field_validator("ayanamsa")
    @classmethod
    def sanitize_ayanamsa(cls, v: str) -> str:
        """Sanitize ayanamsa to prevent XSS."""
        return sanitize_plain_text(v)


class YogaEntry(BaseModel):
    name: str
    description: str
    planets_involved: list[str]
    category: str

    @field_validator("name", "description", "category")
    @classmethod
    def sanitize_text_fields(cls, v: str) -> str:
        """Sanitize text fields to prevent XSS."""
        return sanitize_plain_text(v)

    @field_validator("planets_involved")
    @classmethod
    def sanitize_planets(cls, v: list[str]) -> list[str]:
        """Sanitize planets list to prevent XSS."""
        return [sanitize_plain_text(p) for p in v]


class YogaResponse(BaseModel):
    yogas: list[YogaEntry]