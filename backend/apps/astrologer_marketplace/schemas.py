"""Pydantic schemas for Astrologer Marketplace."""

from __future__ import annotations

import uuid
from datetime import datetime, time
from typing import Annotated, Any
from pydantic import BaseModel, ConfigDict, Field, StringConstraints


# ---------------------------------------------------------------------------
# Astrologer Schemas
# ---------------------------------------------------------------------------

class AstrologerCreate(BaseModel):
    """Request to create an astrologer profile."""
    display_name: Annotated[str, StringConstraints(min_length=1, max_length=255)]
    bio: str | None = None
    photo_url: Annotated[str | None, StringConstraints(max_length=512)] = None
    video_intro_url: Annotated[str | None, StringConstraints(max_length=512)] = None
    years_experience: Annotated[int, Field(ge=0, le=100)] = 0
    certifications: list[str] = Field(default_factory=list)
    education: str | None = None
    languages: list[str] = Field(default_factory=lambda: ["en"])
    primary_specialization: str = "general"
    specializations: list[str] = Field(default_factory=list)
    price_per_minute_cents: Annotated[int, Field(ge=0)] = 0
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] = "USD"
    min_session_minutes: Annotated[int, Field(ge=5, le=60)] = 15
    max_session_minutes: Annotated[int, Field(ge=15, le=240)] = 120
    timezone: Annotated[str, StringConstraints(max_length=50)] = "UTC"
    auto_accept_bookings: bool = False
    requires_chart_for_booking: bool = True
    buffer_minutes_between_sessions: Annotated[int, Field(ge=0, le=60)] = 10


class AstrologerUpdate(BaseModel):
    """Request to update an astrologer profile."""
    display_name: Annotated[str | None, StringConstraints(min_length=1, max_length=255)] = None
    bio: str | None = None
    photo_url: Annotated[str | None, StringConstraints(max_length=512)] = None
    video_intro_url: Annotated[str | None, StringConstraints(max_length=512)] = None
    years_experience: Annotated[int | None, Field(ge=0, le=100)] = None
    certifications: list[str] | None = None
    education: str | None = None
    languages: list[str] | None = None
    primary_specialization: str | None = None
    specializations: list[str] | None = None
    price_per_minute_cents: Annotated[int | None, Field(ge=0)] = None
    currency: Annotated[str | None, StringConstraints(pattern=r"^[A-Z]{3}$")] = None
    min_session_minutes: Annotated[int | None, Field(ge=5, le=60)] = None
    max_session_minutes: Annotated[int | None, Field(ge=15, le=240)] = None
    timezone: Annotated[str | None, StringConstraints(max_length=50)] = None
    is_available: bool | None = None
    auto_accept_bookings: bool | None = None
    requires_chart_for_booking: bool | None = None
    buffer_minutes_between_sessions: Annotated[int | None, Field(ge=0, le=60)] = None


class AstrologerRead(BaseModel):
    """Astrologer profile response."""
    id: uuid.UUID
    user_id: int
    tenant_id: int
    display_name: str
    bio: str | None
    photo_url: str | None
    video_intro_url: str | None
    years_experience: int
    certifications: list[str]
    education: str | None
    languages: list[str]
    primary_specialization: str
    specializations: list[str]
    price_per_minute_cents: int
    currency: str
    min_session_minutes: int
    max_session_minutes: int
    timezone: str
    is_available: bool
    status: str
    average_rating: float
    total_reviews: int
    total_sessions: int
    auto_accept_bookings: bool
    requires_chart_for_booking: bool
    buffer_minutes_between_sessions: int
    created_at: datetime
    updated_at: datetime
    verified_at: datetime | None
    suspended_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class AstrologerPublicRead(AstrologerRead):
    """Public astrologer profile (limited fields)."""
    pass


class AstrologerList(BaseModel):
    """Paginated list of astrologers."""
    items: list[AstrologerPublicRead]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Astrologer Schedule Schemas
# ---------------------------------------------------------------------------

class AstrologerScheduleCreate(BaseModel):
    """Request to create a schedule entry."""
    day_of_week: Annotated[int, Field(ge=0, le=6)]  # 0=Monday
    start_time: time
    end_time: time
    is_active: bool = True
    valid_from: datetime | None = None
    valid_until: datetime | None = None


class AstrologerScheduleUpdate(BaseModel):
    """Request to update a schedule entry."""
    day_of_week: Annotated[int | None, Field(ge=0, le=6)] = None
    start_time: time | None = None
    end_time: time | None = None
    is_active: bool | None = None
    valid_from: datetime | None = None
    valid_until: datetime | None = None


class AstrologerScheduleRead(BaseModel):
    """Schedule entry response."""
    id: uuid.UUID
    astrologer_id: uuid.UUID
    day_of_week: int
    start_time: time
    end_time: time
    is_active: bool
    valid_from: datetime | None
    valid_until: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AvailableSlot(BaseModel):
    """Available booking slot."""
    astrologer_id: uuid.UUID
    astrologer_name: str
    start_time: datetime
    end_time: datetime
    price_cents: int
    currency: str


# ---------------------------------------------------------------------------
# Astrologer Review Schemas
# ---------------------------------------------------------------------------

class AstrologerReviewCreate(BaseModel):
    """Request to create a review."""
    booking_id: uuid.UUID
    rating: Annotated[int, Field(ge=1, le=5)]
    title: Annotated[str | None, StringConstraints(max_length=255)] = None
    content: str | None = None
    accuracy_rating: Annotated[int | None, Field(ge=1, le=5)] = None
    communication_rating: Annotated[int | None, Field(ge=1, le=5)] = None
    value_rating: Annotated[int | None, Field(ge=1, le=5)] = None


class AstrologerReviewUpdate(BaseModel):
    """Request to update a review (admin/astrologer response)."""
    astrologer_response: str | None = None
    is_public: bool | None = None


class AstrologerReviewRead(BaseModel):
    """Review response."""
    id: uuid.UUID
    astrologer_id: uuid.UUID
    user_id: int
    booking_id: uuid.UUID | None
    rating: int
    title: str | None
    content: str | None
    accuracy_rating: int | None
    communication_rating: int | None
    value_rating: int | None
    is_verified: bool
    is_public: bool
    astrologer_response: str | None
    astrologer_responded_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AstrologerReviewList(BaseModel):
    """Paginated list of reviews."""
    items: list[AstrologerReviewRead]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Search/Filters
# ---------------------------------------------------------------------------

class AstrologerSearchFilters(BaseModel):
    """Filters for searching astrologers."""
    specialization: str | None = None
    language: str | None = None
    min_price_cents: int | None = None
    max_price_cents: int | None = None
    min_rating: Annotated[float | None, Field(ge=0, le=5)] = None
    min_experience_years: int | None = None
    is_available: bool | None = True
    timezone: str | None = None
    query: str | None = None  # text search on name, bio


class AstrologerSearchResult(BaseModel):
    """Search result for astrologers."""
    astrologers: list[AstrologerPublicRead]
    total: int
    filters: AstrologerSearchFilters