"""Pydantic schemas for the Birth Chart module."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

from core.xss import sanitize_plain_text


class BirthChartCreate(BaseModel):
    """Schema for creating a new birth chart."""

    name: str = Field(..., max_length=255)
    birth_year: int
    birth_month: int = Field(..., ge=1, le=12)
    birth_day: int = Field(..., ge=1, le=31)
    birth_hour: float = Field(0.0, ge=0, le=23)
    birth_minute: float = Field(0.0, ge=0, le=59)
    birth_second: float = Field(0.0, ge=0, le=59)
    birth_latitude: float
    birth_longitude: float
    timezone: str = "Asia/Kolkata"
    ayanamsa: str = "lahiri"
    house_system: str = "placidus"

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        """Sanitize name to prevent XSS."""
        return sanitize_plain_text(v)


class BirthChartUpdate(BaseModel):
    """Schema for updating a birth chart. All fields optional."""

    name: Optional[str] = Field(None, max_length=255)
    birth_year: Optional[int] = None
    birth_month: Optional[int] = None
    birth_day: Optional[int] = None
    birth_hour: Optional[float] = None
    birth_minute: Optional[float] = None
    birth_second: Optional[float] = None
    birth_latitude: Optional[float] = None
    birth_longitude: Optional[float] = None
    timezone: Optional[str] = None
    ayanamsa: Optional[str] = None
    house_system: Optional[str] = None

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize name to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class PlanetPosition(BaseModel):
    """Computed position of a planet in the chart."""

    name: str
    longitude: float
    latitude: float = 0.0
    sign: str
    house: int
    retrograde: bool = False


class HouseCusp(BaseModel):
    """Cusp of a house."""

    house: int
    cusp_degree: float
    sign: str


class Aspect(BaseModel):
    """Aspect between two planets."""

    planet1: str
    planet2: str
    angle: float
    type: str  # conjunction, sextile, square, trine, opposition


class BirthChartData(BaseModel):
    """Structured JSON payload for calculated_data."""

    planets: list[PlanetPosition] = []
    houses: list[HouseCusp] = []
    aspects: list[Aspect] = []
    calculated_at: Optional[datetime] = None


class BirthChartResponse(BaseModel):
    """Response schema for a birth chart."""

    id: str
    user_id: int
    tenant_id: Optional[int] = None
    name: str
    birth_year: int
    birth_month: int
    birth_day: int
    birth_hour: float
    birth_minute: float
    birth_second: float
    birth_latitude: float
    birth_longitude: float
    timezone: str
    ayanamsa: str
    house_system: str
    calculated_data: Optional[dict[str, Any]] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @field_validator("calculated_data", mode="before")
    @classmethod
    def parse_json(cls, v: Any) -> Any:
        if isinstance(v, str):
            import json
            return json.loads(v)
        return v

    class Config:
        from_attributes = True


class BirthChartListResponse(BaseModel):
    """Response for listing charts."""

    charts: list[BirthChartResponse]
    total: int
