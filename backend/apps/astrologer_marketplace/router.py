"""FastAPI router for Astrologer Marketplace endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from apps.astrologer_marketplace.schemas import (
    AstrologerCreate,
    AstrologerList,
    AstrologerPublicRead,
    AstrologerRead,
    AstrologerReviewCreate,
    AstrologerReviewList,
    AstrologerReviewRead,
    AstrologerReviewUpdate,
    AstrologerScheduleCreate,
    AstrologerScheduleRead,
    AstrologerScheduleUpdate,
    AstrologerSearchFilters,
    AstrologerSearchResult,
    AstrologerUpdate,
    AvailableSlot,
)
from apps.astrologer_marketplace.service import (
    create_astrologer,
    create_review,
    create_schedule,
    delete_astrologer,
    delete_schedule,
    get_astrologer,
    get_astrologer_by_user,
    get_available_slots,
    get_schedules,
    list_astrologers,
    list_reviews,
    respond_to_review,
    search_astrologers,
    suspend_astrologer,
    update_astrologer,
    update_schedule,
    verify_astrologer,
)
from apps.auth.dependencies import get_current_user, require_admin
from apps.auth.models import User
from core.database import get_db
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/marketplace", tags=["Astrologer Marketplace"])


# ---------------------------------------------------------------------------
# Astrologer Profile Endpoints
# ---------------------------------------------------------------------------

@router.post("/astrologers", response_model=AstrologerRead, status_code=status.HTTP_201_CREATED)
async def create_astrologer_profile(
    data: AstrologerCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create an astrologer profile for the current user."""
    return await create_astrologer(db, current_user.id, current_user.tenant_id, data)


@router.get("/astrologers/me", response_model=AstrologerRead)
async def get_my_astrologer_profile(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the current user's astrologer profile."""
    return await get_astrologer_by_user(db, current_user.id)


@router.get("/astrologers", response_model=AstrologerList)
async def list_marketplace_astrologers(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    specialization: str | None = Query(None),
    language: str | None = Query(None),
    min_price_cents: int | None = Query(None, ge=0),
    max_price_cents: int | None = Query(None, ge=0),
    min_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    min_experience_years: int | None = Query(None, ge=0),
    is_available: bool | None = Query(True),
    query: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List astrologers in the marketplace with filters."""
    filters = AstrologerSearchFilters(
        specialization=specialization,
        language=language,
        min_price_cents=min_price_cents,
        max_price_cents=max_price_cents,
        min_rating=min_rating,
        min_experience_years=min_experience_years,
        is_available=is_available,
        query=query,
    )
    return await list_astrologers(db, page, page_size, filters)


@router.post("/astrologers/search", response_model=AstrologerSearchResult)
async def search_marketplace_astrologers(
    filters: AstrologerSearchFilters,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    db: AsyncSession = Depends(get_db),
):
    """Search astrologers with advanced filters."""
    return await search_astrologers(db, filters, page, page_size)


@router.get("/astrologers/{astrologer_id}", response_model=AstrologerPublicRead)
async def get_marketplace_astrologer(
    astrologer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a public astrologer profile by ID."""
    return await get_astrologer(db, astrologer_id)


@router.patch("/astrologers/me", response_model=AstrologerRead)
async def update_my_astrologer_profile(
    data: AstrologerUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update the current user's astrologer profile."""
    astrologer = await get_astrologer_by_user(db, current_user.id)
    return await update_astrologer(db, astrologer.id, current_user.id, data)


@router.delete("/astrologers/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_astrologer_profile(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete the current user's astrologer profile."""
    astrologer = await get_astrologer_by_user(db, current_user.id)
    await delete_astrologer(db, astrologer.id, current_user.id)


# ---------------------------------------------------------------------------
# Admin Astrologer Management
# ---------------------------------------------------------------------------

@router.patch("/admin/astrologers/{astrologer_id}/verify", response_model=AstrologerRead)
async def admin_verify_astrologer(
    astrologer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Verify an astrologer (admin only)."""
    return await verify_astrologer(db, astrologer_id)


@router.patch("/admin/astrologers/{astrologer_id}/suspend", response_model=AstrologerRead)
async def admin_suspend_astrologer(
    astrologer_id: uuid.UUID,
    reason: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Suspend an astrologer (admin only)."""
    return await suspend_astrologer(db, astrologer_id, reason)


# ---------------------------------------------------------------------------
# Schedule Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/astrologers/me/schedules",
    response_model=AstrologerScheduleRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_my_schedule(
    data: AstrologerScheduleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a schedule entry for the current astrologer."""
    astrologer = await get_astrologer_by_user(db, current_user.id)
    return await create_schedule(db, astrologer.id, current_user.id, data)


@router.get("/astrologers/me/schedules", response_model=list[AstrologerScheduleRead])
async def get_my_schedules(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all schedules for the current astrologer."""
    astrologer = await get_astrologer_by_user(db, current_user.id)
    return await get_schedules(db, astrologer.id)


@router.get("/astrologers/{astrologer_id}/schedules", response_model=list[AstrologerScheduleRead])
async def get_astrologer_schedules(
    astrologer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get schedules for a specific astrologer."""
    return await get_schedules(db, astrologer_id)


@router.patch("/astrologers/me/schedules/{schedule_id}", response_model=AstrologerScheduleRead)
async def update_my_schedule(
    schedule_id: uuid.UUID,
    data: AstrologerScheduleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a schedule entry."""
    return await update_schedule(db, schedule_id, current_user.id, data)


@router.delete("/astrologers/me/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_schedule(
    schedule_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a schedule entry."""
    await delete_schedule(db, schedule_id, current_user.id)


# ---------------------------------------------------------------------------
# Available Slots
# ---------------------------------------------------------------------------

@router.get("/astrologers/{astrologer_id}/slots", response_model=list[AvailableSlot])
async def get_astrologer_available_slots(
    astrologer_id: uuid.UUID,
    date: str,  # ISO date string
    duration_minutes: Annotated[int, Query(ge=15, le=180)] = 30,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get available time slots for an astrologer on a specific date."""
    try:
        target_date = datetime.fromisoformat(date.replace("Z", "+00:00"))
    except ValueError as err:
        raise HTTPException(
            status_code=400,
            detail="Invalid date format. Use ISO format (YYYY-MM-DD).",
        ) from err

    return await get_available_slots(db, astrologer_id, target_date, duration_minutes)


# ---------------------------------------------------------------------------
# Review Endpoints
# ---------------------------------------------------------------------------

@router.post("/reviews", response_model=AstrologerReviewRead, status_code=status.HTTP_201_CREATED)
async def create_astrologer_review(
    data: AstrologerReviewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a review for an astrologer (after completed booking)."""
    return await create_review(db, current_user.id, data)


@router.get("/astrologers/{astrologer_id}/reviews", response_model=AstrologerReviewList)
async def list_astrologer_reviews(
    astrologer_id: uuid.UUID,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    public_only: bool = Query(True),
    db: AsyncSession = Depends(get_db),
):
    """List reviews for an astrologer."""
    return await list_reviews(db, astrologer_id, page, page_size, public_only)


@router.patch("/reviews/{review_id}", response_model=AstrologerReviewRead)
async def respond_to_review_endpoint(
    review_id: uuid.UUID,
    data: AstrologerReviewUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Respond to a review (astrologer only)."""
    # Need to get astrologer_id from the review
    from apps.astrologer_marketplace.models import AstrologerReview
    result = await db.execute(
        select(AstrologerReview).where(AstrologerReview.id == review_id)
    )
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    return await respond_to_review(db, review.astrologer_id, review_id, current_user.id, data)
