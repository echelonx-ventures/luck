"""Pydantic schemas for the Yoga module."""


from pydantic import BaseModel, field_validator

from core.xss import sanitize_plain_text


class YogaQuery(BaseModel):
    """Query parameters for yoga calculations."""

    chart_id: str
    yoga_type: str | None = None


class YogaReadingResponse(BaseModel):
    """Single yoga reading entry."""

    id: str
    chart_id: str
    yoga_name: str
    yoga_type: str
    description: str | None = None
    involved_planets: list[str] | None = None
    involved_houses: list[int] | None = None
    strength: int | None = None
    is_active: int | None = None

    class Config:
        from_attributes = True


class YogaResponse(BaseModel):
    """Full yoga response with all detected yogas."""

    chart_id: str
    yogas: list[YogaReadingResponse] = []
    summary: str | None = None

    @field_validator("summary")
    @classmethod
    def sanitize_summary(cls, v: str | None) -> str | None:
        """Sanitize summary to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)
