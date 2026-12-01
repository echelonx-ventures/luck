"""Service layer for Dasha period calculations (Vimshopaka, Yogini, etc.)."""

import json
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.chart.models import BirthChart
from apps.chart.service import calculate_chart_data
from apps.dasha.models import DashaPeriod
from apps.dasha.schemas import DashaPeriodResponse, DashaResponse, DashaQuery

from fastapi import HTTPException, status


# ---------------------------------------------------------------------------
# Vimshopaka constants
# ---------------------------------------------------------------------------

# Total lifespan = 120 years
# Vimshopaka mahadasha durations (years):
VIMSHOPA_DURATION: dict[str, int] = {
    "Ketu": 7,
    "Venus": 20,
    "Sun": 6,
    "Moon": 10,
    "Mars": 7,
    "Rahu": 18,
    "Jupiter": 16,
    "Saturn": 19,
}
# Sequence in Vimshopaka: Su Mo Ma Ra Ju Sa Ve Me Ke (but starting from Moon's sign lord)
# The order is: Su=6, Mo=10, Ma=7, Ru=16, Ju=16, Sa=19, Me=10, Ve=20, Ke=7  (total = 120)
VIMSHOPA_SEQUENCE: list[tuple[str, int]] = [
    ("Sun", 6),
    ("Moon", 10),
    ("Mars", 7),
    ("Rahu", 18),
    ("Jupiter", 16),
    ("Saturn", 19),
    ("Mercury", 20),
    ("Venus", 20),
    ("Ketu", 7),
]
VIMSHOPA_TOTAL = sum(d for _, d in VIMSHOPA_SEQUENCE)  # 120

# Sign -> natural lord mapping
SIGN_LORD: dict[str, str] = {
    "Aries": "Mars",
    "Taurus": "Venus",
    "Gemini": "Mercury",
    "Cancer": "Moon",
    "Leo": "Sun",
    "Virgo": "Mercury",
    "Libra": "Venus",
    "Scorpio": "Mars",
    "Sagittarius": "Jupiter",
    "Capricorn": "Saturn",
    "Aquarius": "Saturn",
    "Pisces": "Jupiter",
}

# Planet index in the VIMSHOPA_SEQUENCE for rotation
PLANET_ORDER: list[str] = [p for p, _ in VIMSHOPA_SEQUENCE]


def _get_moon_sign(moon_longitude: float) -> str:
    signs = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
             "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
    return signs[int(moon_longitude // 30) % 12]


def _planet_share(mahadasha_planet: str, chart_data: dict) -> float:
    """Get remaining lifespan of the current mahadasha planet (out of 120)."""
    # Find the moon's sign lord to determine starting position
    planets = chart_data.get("planets", [])
    moon_lon = 0.0
    for p in planets:
        if p.get("name") == "Moon":
            moon_lon = p.get("longitude", 0.0)
            break

    moon_sign = _get_moon_sign(moon_lon)
    starting_planet = SIGN_LORD.get(moon_sign, "Sun")

    # Find index of starting planet
    start_idx = PLANET_ORDER.index(starting_planet) if starting_planet in PLANET_ORDER else 0

    # Compute total years consumed before the mahadasha_planet starts
    years_consumed = 0.0
    found = False
    for i in range(len(VIMSHOPA_SEQUENCE)):
        planet_name = VIMSHOPA_SEQUENCE[i][0]
        duration = VIMSHOPA_SEQUENCE[i][1]
        # Rotate the sequence starting from start_idx
        actual_idx = (start_idx + i) % len(VIMSHOPA_SEQUENCE)
        actual_name = PLANET_ORDER[actual_idx]

        if actual_name == mahadasha_planet:
            found = True
            break
        years_consumed += duration

    return VIMSHOPA_TOTAL - years_consumed


# ---------------------------------------------------------------------------
# Core calculation functions
# ---------------------------------------------------------------------------

def calculate_vimsopaka(chart: BirthChart) -> list[dict]:
    """Compute Vimshopaka mahadasha periods from birth chart data.

    Returns a list of dicts:
        [{"planet": "Sun", "start_date": datetime, "end_date": datetime, "duration_years": 6}, ...]
    """
    calc = calculate_chart_data(chart)

    # Find Moon's longitude
    moon_lon = 0.0
    for p in calc.planets:
        if p.name == "Moon":
            moon_lon = p.longitude
            break

    moon_sign = _get_moon_sign(moon_lon)
    starting_planet = SIGN_LORD.get(moon_sign, "Sun")

    # Determine how far through the first mahadasha the native was born
    start_idx = PLANET_ORDER.index(starting_planet) if starting_planet in PLANET_ORDER else 0
    first_md_duration = VIMSHOPA_DURATION.get(starting_planet, 6)

    # Moon position within its sign (0-30 degrees)
    moon_in_sign = moon_lon % 30

    # The fraction of the first mahadasha already elapsed at birth
    fraction_used = moon_in_sign / 30.0
    remaining_first = first_md_duration * (1.0 - fraction_used)

    # Build the rotated sequence
    rotated_sequence: list[tuple[str, float]] = []
    # First planet gets remaining duration
    rotated_sequence.append((starting_planet, remaining_first))

    # Append the rest in order, skipping the first planet
    for i in range(len(PLANET_ORDER)):
        idx = (start_idx + 1 + i) % len(PLANET_ORDER)
        planet_name = PLANET_ORDER[idx]
        rotated_sequence.append((planet_name, VIMSHOPA_DURATION.get(planet_name, 6)))

    # Now build periods starting from birth date
    birth_dt = datetime(
        chart.birth_year,
        chart.birth_month,
        chart.birth_day,
        int(chart.birth_hour),
        int(chart.birth_minute),
    )

    periods: list[dict] = []
    current_start = birth_dt

    # First cycle
    for planet_name, duration_years in rotated_sequence:
        duration_days = duration_years * 365.25
        current_end = current_start + timedelta(days=duration_days)
        periods.append({
            "planet": planet_name,
            "start_date": current_start,
            "end_date": current_end,
            "duration_years": duration_years,
        })
        current_start = current_end

    # Second cycle (repeat to cover 120 years total)
    for planet_name, _ in rotated_sequence:
        duration_years = VIMSHOPA_DURATION.get(planet_name, 6)
        duration_days = duration_years * 365.25
        current_end = current_start + timedelta(days=duration_days)
        periods.append({
            "planet": planet_name,
            "start_date": current_start,
            "end_date": current_end,
            "duration_years": duration_years,
        })
        current_start = current_end

    return periods


def calculate_antardasha(
    mahadasha_start: datetime,
    mahadasha_duration: float,
    mahadasha_planet: str,
) -> list[dict]:
    """Compute antardasha (sub-periods) within a mahadasha.

    Each sub-period's length is proportional:
        sub_duration = (mahadasha_duration * sub_planet_total_share) / 120
    """
    start_idx = PLANET_ORDER.index(mahadasha_planet) if mahadasha_planet in PLANET_ORDER else 0
    antardasha_periods: list[dict] = []
    current_start = mahadasha_start
    remaining = mahadasha_duration

    for i in range(len(PLANET_ORDER)):
        if remaining <= 0:
            break
        planet_name = PLANET_ORDER[(start_idx + i) % len(PLANET_ORDER)]
        planet_share = VIMSHOPA_DURATION.get(planet_name, 6)
        sub_duration = mahadasha_duration * planet_share / VIMSHOPA_TOTAL

        actual_duration = min(sub_duration, remaining)
        current_end = current_start + timedelta(days=actual_duration * 365.25)

        antardasha_periods.append({
            "planet": planet_name,
            "start_date": current_start,
            "end_date": current_end,
            "duration_years": actual_duration,
        })

        current_start = current_end
        remaining -= actual_duration

    return antardasha_periods


def get_current_dasha(periods: list[dict], query_date: Optional[datetime] = None) -> Optional[dict]:
    """Find the current mahadasha from a list of periods."""
    if query_date is None:
        query_date = datetime.now(timezone.utc)

    for period in periods:
        if period["start_date"] <= query_date <= period["end_date"]:
            return period
    return None


# ---------------------------------------------------------------------------
# DB-backed service functions
# ---------------------------------------------------------------------------

async def store_dasha_periods(
    db: AsyncSession,
    chart_id: str,
    dasha_type: str,
    periods: list[dict],
) -> list[DashaPeriodResponse]:
    """Persist computed dasha periods to the database."""
    # Delete existing periods for this chart + type
    from sqlalchemy import delete as sa_delete
    await db.execute(
        sa_delete(DashaPeriod).where(
            DashaPeriod.chart_id == chart_id,
            DashaPeriod.dasha_type == dasha_type,
        )
    )

    responses: list[DashaPeriodResponse] = []
    for p in periods:
        dp = DashaPeriod(
            chart_id=chart_id,
            dasha_type=dasha_type,
            mahadasha_planet=p["planet"],
            start_date=p["start_date"],
            end_date=p["end_date"],
        )
        db.add(dp)
        responses.append(DashaPeriodResponse.model_validate(dp))

    await db.commit()
    return responses


async def get_dasha_periods(
    db: AsyncSession,
    chart_id: str,
    dasha_type: str = "vimsopaka",
    query_date: Optional[datetime] = None,
) -> DashaResponse:
    """Get or compute dasha periods for a chart."""
    # Fetch existing
    stmt = select(DashaPeriod).where(
        DashaPeriod.chart_id == chart_id,
        DashaPeriod.dasha_type == dasha_type,
    ).order_by(DashaPeriod.start_date)
    result = await db.execute(stmt)
    existing = result.scalars().all()

    if not existing:
        # Need to compute from the birth chart
        chart_stmt = select(BirthChart).where(BirthChart.id == chart_id)
        chart_result = await db.execute(chart_stmt)
        chart = chart_result.scalar_one_or_none()
        if not chart:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Birth chart not found",
            )

        periods_data = calculate_vimsopaka(chart)
        existing = await store_dasha_periods(db, chart_id, dasha_type, periods_data)

    period_responses = [DashaPeriodResponse.model_validate(e) for e in existing]

    # Find current
    current = get_current_dasha(
        [{"planet": e.mahadasha_planet, "start_date": e.start_date, "end_date": e.end_date}
         for e in existing],
        query_date=query_date,
    )

    return DashaResponse(
        chart_id=chart_id,
        dasha_type=dasha_type,
        current_mahadasha=current["planet"] if current else None,
        current_antardasha=None,
        periods=period_responses,
    )
