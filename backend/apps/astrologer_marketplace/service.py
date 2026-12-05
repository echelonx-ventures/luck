"""Service layer for Astrologer Marketplace."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta, time
from typing import TYPE_CHECKING, Any

from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.errors import NotFoundError, ValidationError, ForbiddenError
from apps.astrologer_marketplace.models import (
    Astrologer,
    AstrologerSchedule,
    AstrologerReview,
    AstrologerStatus,
    Specialization,
)
from apps.astrologer_marketplace.schemas import (
    AstrologerCreate,
    AstrologerUpdate,
    AstrologerRead,
    AstrologerList,
    AstrologerPublicRead,
    AstrologerScheduleCreate,
    AstrologerScheduleUpdate,
    AstrologerScheduleRead,
    AstrologerReviewCreate,
    AstrologerReviewUpdate,
    AstrologerReviewRead,
    AstrologerReviewList,
    AvailableSlot,
    AstrologerSearchFilters,
    AstrologerSearchResult,
)

if TYPE_CHECKING:
    from apps.auth.models import User
    from apps.tenant.models import Tenant


# ---------------------------------------------------------------------------
# Astrologer Service
# ---------------------------------------------------------------------------

async def create_astrologer(
    db: AsyncSession,
    user_id: int,
    tenant_id: int,
    data: AstrologerCreate,
) -> AstrologerRead:
    """Create a new astrologer profile."""
    # Check if user already has a profile
    existing = await db.execute(
        select(Astrologer).where(Astrologer.user_id == user_id)
    )
    if existing.scalar_one_or_none():
        raise ValidationError("User already has an astrologer profile")

    astrologer = Astrologer(
        user_id=user_id,
        tenant_id=tenant_id,
        display_name=data.display_name,
        bio=data.bio,
        photo_url=data.photo_url,
        video_intro_url=data.video_intro_url,
        years_experience=data.years_experience,
        certifications=data.certifications,
        education=data.education,
        languages=data.languages,
        primary_specialization=Specialization(data.primary_specialization),
        specializations=data.specializations,
        price_per_minute_cents=data.price_per_minute_cents,
        currency=data.currency,
        min_session_minutes=data.min_session_minutes,
        max_session_minutes=data.max_session_minutes,
        timezone=data.timezone,
        auto_accept_bookings=data.auto_accept_bookings,
        requires_chart_for_booking=data.requires_chart_for_booking,
        buffer_minutes_between_sessions=data.buffer_minutes_between_sessions,
        status=AstrologerStatus.PENDING,
    )
    db.add(astrologer)
    await db.flush()
    await db.refresh(astrologer)
    return AstrologerRead.model_validate(astrologer)


async def get_astrologer(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
) -> AstrologerRead:
    """Get an astrologer by ID."""
    result = await db.execute(
        select(Astrologer)
        .where(Astrologer.id == astrologer_id)
        .options(selectinload(Astrologer.schedules), selectinload(Astrologer.reviews))
    )
    astrologer = result.scalar_one_or_none()
    if not astrologer:
        raise NotFoundError("Astrologer not found")
    return AstrologerRead.model_validate(astrologer)


async def get_astrologer_by_user(
    db: AsyncSession,
    user_id: int,
) -> AstrologerRead:
    """Get astrologer profile for a user."""
    result = await db.execute(
        select(Astrologer).where(Astrologer.user_id == user_id)
    )
    astrologer = result.scalar_one_or_none()
    if not astrologer:
        raise NotFoundError("Astrologer profile not found")
    return AstrologerRead.model_validate(astrologer)


async def list_astrologers(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 20,
    filters: AstrologerSearchFilters | None = None,
) -> AstrologerList:
    """List astrologers with optional filters."""
    query = select(Astrologer).where(Astrologer.status == AstrologerStatus.ACTIVE)

    if filters:
        if filters.specialization:
            query = query.where(
                or_(
                    Astrologer.primary_specialization == Specialization(filters.specialization),
                    Astrologer.specializations.contains([filters.specialization]),
                )
            )
        if filters.language:
            query = query.where(Astrologer.languages.contains([filters.language]))
        if filters.min_price_cents is not None:
            query = query.where(Astrologer.price_per_minute_cents >= filters.min_price_cents)
        if filters.max_price_cents is not None:
            query = query.where(Astrologer.price_per_minute_cents <= filters.max_price_cents)
        if filters.min_rating is not None:
            query = query.where(Astrologer.average_rating >= filters.min_rating)
        if filters.min_experience_years is not None:
            query = query.where(Astrologer.years_experience >= filters.min_experience_years)
        if filters.is_available is not None:
            query = query.where(Astrologer.is_available == filters.is_available)
        if filters.query:
            search_term = f"%{filters.query}%"
            query = query.where(
                or_(
                    Astrologer.display_name.ilike(search_term),
                    Astrologer.bio.ilike(search_term),
                )
            )

    # Count total
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    # Paginate
    query = query.order_by(Astrologer.average_rating.desc(), Astrologer.total_reviews.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    astrologers = result.scalars().all()

    return AstrologerList(
        items=[AstrologerPublicRead.model_validate(a) for a in astrologers],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


async def search_astrologers(
    db: AsyncSession,
    filters: AstrologerSearchFilters,
    page: int = 1,
    page_size: int = 20,
) -> AstrologerSearchResult:
    """Search astrologers with filters."""
    lst = await list_astrologers(db, page, page_size, filters)
    return AstrologerSearchResult(
        astrologers=lst.items,
        total=lst.total,
        filters=filters,
    )


async def update_astrologer(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
    user_id: int,
    data: AstrologerUpdate,
) -> AstrologerRead:
    """Update an astrologer profile."""
    result = await db.execute(
        select(Astrologer).where(
            Astrologer.id == astrologer_id,
            Astrologer.user_id == user_id,
        )
    )
    astrologer = result.scalar_one_or_none()
    if not astrologer:
        raise NotFoundError("Astrologer profile not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field == "primary_specialization" and value:
            value = Specialization(value)
        setattr(astrologer, field, value)

    astrologer.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(astrologer)
    return AstrologerRead.model_validate(astrologer)


async def delete_astrologer(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
    user_id: int,
) -> None:
    """Delete an astrologer profile (soft delete - set inactive)."""
    result = await db.execute(
        select(Astrologer).where(
            Astrologer.id == astrologer_id,
            Astrologer.user_id == user_id,
        )
    )
    astrologer = result.scalar_one_or_none()
    if not astrologer:
        raise NotFoundError("Astrologer profile not found")

    astrologer.status = AstrologerStatus.INACTIVE
    astrologer.is_available = False
    astrologer.updated_at = datetime.now(timezone.utc)
    await db.flush()


async def verify_astrologer(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
) -> AstrologerRead:
    """Verify an astrologer (admin only)."""
    result = await db.execute(select(Astrologer).where(Astrologer.id == astrologer_id))
    astrologer = result.scalar_one_or_none()
    if not astrologer:
        raise NotFoundError("Astrologer not found")

    astrologer.status = AstrologerStatus.ACTIVE
    astrologer.verified_at = datetime.now(timezone.utc)
    astrologer.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(astrologer)
    return AstrologerRead.model_validate(astrologer)


async def suspend_astrologer(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
    reason: str | None = None,
) -> AstrologerRead:
    """Suspend an astrologer (admin only)."""
    result = await db.execute(select(Astrologer).where(Astrologer.id == astrologer_id))
    astrologer = result.scalar_one_or_none()
    if not astrologer:
        raise NotFoundError("Astrologer not found")

    astrologer.status = AstrologerStatus.SUSPENDED
    astrologer.suspended_at = datetime.now(timezone.utc)
    astrologer.is_available = False
    astrologer.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(astrologer)
    return AstrologerRead.model_validate(astrologer)


# ---------------------------------------------------------------------------
# Schedule Service
# ---------------------------------------------------------------------------

async def create_schedule(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
    user_id: int,
    data: AstrologerScheduleCreate,
) -> AstrologerScheduleRead:
    """Create a schedule entry for an astrologer."""
    # Verify ownership
    result = await db.execute(
        select(Astrologer).where(
            Astrologer.id == astrologer_id,
            Astrologer.user_id == user_id,
        )
    )
    astrologer = result.scalar_one_or_none()
    if not astrologer:
        raise NotFoundError("Astrologer profile not found")

    # Check for overlapping schedule on same day
    existing = await db.execute(
        select(AstrologerSchedule).where(
            AstrologerSchedule.astrologer_id == astrologer_id,
            AstrologerSchedule.day_of_week == data.day_of_week,
            AstrologerSchedule.is_active == True,
        )
    )
    for sched in existing.scalars().all():
        if not (data.end_time <= sched.start_time or data.start_time >= sched.end_time):
            raise ValidationError("Schedule overlaps with existing entry")

    schedule = AstrologerSchedule(
        astrologer_id=astrologer_id,
        day_of_week=data.day_of_week,
        start_time=data.start_time,
        end_time=data.end_time,
        is_active=data.is_active,
        valid_from=data.valid_from,
        valid_until=data.valid_until,
    )
    db.add(schedule)
    await db.flush()
    await db.refresh(schedule)
    return AstrologerScheduleRead.model_validate(schedule)


async def get_schedules(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
) -> list[AstrologerScheduleRead]:
    """Get all schedules for an astrologer."""
    result = await db.execute(
        select(AstrologerSchedule)
        .where(AstrologerSchedule.astrologer_id == astrologer_id)
        .order_by(AstrologerSchedule.day_of_week, AstrologerSchedule.start_time)
    )
    schedules = result.scalars().all()
    return [AstrologerScheduleRead.model_validate(s) for s in schedules]


async def update_schedule(
    db: AsyncSession,
    schedule_id: uuid.UUID,
    user_id: int,
    data: AstrologerScheduleUpdate,
) -> AstrologerScheduleRead:
    """Update a schedule entry."""
    result = await db.execute(
        select(AstrologerSchedule)
        .join(Astrologer)
        .where(
            AstrologerSchedule.id == schedule_id,
            Astrologer.user_id == user_id,
        )
    )
    schedule = result.scalar_one_or_none()
    if not schedule:
        raise NotFoundError("Schedule not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(schedule, field, value)

    schedule.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(schedule)
    return AstrologerScheduleRead.model_validate(schedule)


async def delete_schedule(
    db: AsyncSession,
    schedule_id: uuid.UUID,
    user_id: int,
) -> None:
    """Delete a schedule entry."""
    result = await db.execute(
        select(AstrologerSchedule)
        .join(Astrologer)
        .where(
            AstrologerSchedule.id == schedule_id,
            Astrologer.user_id == user_id,
        )
    )
    schedule = result.scalar_one_or_none()
    if not schedule:
        raise NotFoundError("Schedule not found")

    await db.delete(schedule)
    await db.flush()


async def get_available_slots(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
    date: datetime,
    duration_minutes: int = 30,
) -> list[AvailableSlot]:
    """Get available time slots for an astrologer on a specific date."""
    astrologer = await get_astrologer(db, astrologer_id)

    # Get day of week (0=Monday)
    day_of_week = date.weekday()

    # Get schedules for that day
    result = await db.execute(
        select(AstrologerSchedule).where(
            AstrologerSchedule.astrologer_id == astrologer_id,
            AstrologerSchedule.day_of_week == day_of_week,
            AstrologerSchedule.is_active == True,
        )
    )
    schedules = result.scalars().all()

    # Get existing bookings for that date
    from apps.ai_chat.models import AstrologerBooking
    start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_day = date.replace(hour=23, minute=59, second=59, microsecond=999999)

    result = await db.execute(
        select(AstrologerBooking).where(
            AstrologerBooking.astrologer_id == str(astrologer_id),
            AstrologerBooking.scheduled_at >= start_of_day,
            AstrologerBooking.scheduled_at <= end_of_day,
            AstrologerBooking.status.in_(["pending", "confirmed"]),
        )
    )
    bookings = result.scalars().all()
    booked_slots = {(b.scheduled_at, b.duration_minutes) for b in bookings}

    # Generate available slots
    slots = []
    buffer = timedelta(minutes=astrologer.buffer_minutes_between_sessions)

    for sched in schedules:
        # Check valid_from/valid_until
        if sched.valid_from and date < sched.valid_from:
            continue
        if sched.valid_until and date > sched.valid_until:
            continue

        current = datetime.combine(date.date(), sched.start_time)
        end = datetime.combine(date.date(), sched.end_time)

        while current + timedelta(minutes=duration_minutes) <= end:
            # Check if slot is booked
            slot_end = current + timedelta(minutes=duration_minutes)
            is_booked = False
            for booked_start, booked_duration in booked_slots:
                booked_end = booked_start + timedelta(minutes=booked_duration)
                if not (slot_end <= booked_start or current >= booked_end):
                    is_booked = True
                    break

            if not is_booked:
                slots.append(AvailableSlot(
                    astrologer_id=astrologer_id,
                    astrologer_name=astrologer.display_name,
                    start_time=current,
                    end_time=slot_end,
                    price_cents=astrologer.price_per_minute_cents * duration_minutes,
                    currency=astrologer.currency,
                ))

            current += timedelta(minutes=duration_minutes) + buffer

    return slots


# ---------------------------------------------------------------------------
# Review Service
# ---------------------------------------------------------------------------

async def create_review(
    db: AsyncSession,
    user_id: int,
    data: AstrologerReviewCreate,
) -> AstrologerReviewRead:
    """Create a review for an astrologer."""
    # Check if booking exists and is completed
    from apps.ai_chat.models import AstrologerBooking
    result = await db.execute(
        select(AstrologerBooking).where(
            AstrologerBooking.id == data.booking_id,
            AstrologerBooking.user_id == user_id,
        )
    )
    booking = result.scalar_one_or_none()
    if not booking:
        raise NotFoundError("Booking not found")

    if booking.status != "completed":
        raise ValidationError("Can only review completed sessions")

    # Check if already reviewed
    existing = await db.execute(
        select(AstrologerReview).where(
            AstrologerReview.booking_id == data.booking_id,
        )
    )
    if existing.scalar_one_or_none():
        raise ValidationError("Already reviewed this booking")

    review = AstrologerReview(
        astrologer_id=booking.astrologer_id,
        user_id=user_id,
        booking_id=data.booking_id,
        rating=data.rating,
        title=data.title,
        content=data.content,
        accuracy_rating=data.accuracy_rating,
        communication_rating=data.communication_rating,
        value_rating=data.value_rating,
    )
    db.add(review)

    # Update astrologer rating
    await _update_astrologer_rating(db, booking.astrologer_id)

    await db.flush()
    await db.refresh(review)
    return AstrologerReviewRead.model_validate(review)


async def _update_astrologer_rating(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
) -> None:
    """Update astrologer's average rating."""
    result = await db.execute(
        select(func.avg(AstrologerReview.rating), func.count(AstrologerReview.id))
        .where(
            AstrologerReview.astrologer_id == astrologer_id,
            AstrologerReview.is_public == True,
        )
    )
    avg_rating, total = result.one()

    astrologer_result = await db.execute(
        select(Astrologer).where(Astrologer.id == astrologer_id)
    )
    astrologer = astrologer_result.scalar_one_or_none()
    if astrologer:
        astrologer.average_rating = float(avg_rating) if avg_rating else 0.0
        astrologer.total_reviews = total or 0
        await db.flush()


async def list_reviews(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
    public_only: bool = True,
) -> AstrologerReviewList:
    """List reviews for an astrologer."""
    query = select(AstrologerReview).where(
        AstrologerReview.astrologer_id == astrologer_id,
    )
    if public_only:
        query = query.where(AstrologerReview.is_public == True)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    query = query.order_by(AstrologerReview.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    reviews = result.scalars().all()

    return AstrologerReviewList(
        items=[AstrologerReviewRead.model_validate(r) for r in reviews],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


async def respond_to_review(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
    review_id: uuid.UUID,
    user_id: int,
    data: AstrologerReviewUpdate,
) -> AstrologerReviewRead:
    """Respond to a review (astrologer only)."""
    result = await db.execute(
        select(AstrologerReview)
        .join(Astrologer)
        .where(
            AstrologerReview.id == review_id,
            Astrologer.user_id == user_id,
        )
    )
    review = result.scalar_one_or_none()
    if not review:
        raise NotFoundError("Review not found")

    if data.astrologer_response is not None:
        review.astrologer_response = data.astrologer_response
        review.astrologer_responded_at = datetime.now(timezone.utc)
    if data.is_public is not None:
        review.is_public = data.is_public

    review.updated_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(review)
    return AstrologerReviewRead.model_validate(review)