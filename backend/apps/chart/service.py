"""Service layer for Birth Chart: CRUD + chart calculation."""

import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.models import User
from apps.chart.models import BirthChart
from apps.chart.schemas import (
    BirthChartCreate,
    BirthChartResponse,
    BirthChartUpdate,
    BirthChartData,
    PlanetPosition,
    HouseCusp,
    Aspect,
)
from apps.ephemeris.planets import get_all_planet_positions
from apps.ephemeris.houses import calculate_houses, get_planet_houses
from apps.ephemeris.aspects import calculate_aspects
from apps.ephemeris.ayanamsa import get_ayanamsa

from fastapi import HTTPException, status


# ---------------------------------------------------------------------------
# Calculation helpers
# ---------------------------------------------------------------------------

def _sign_from_degree(lon: float) -> str:
    """Map a sidereal longitude to the zodiac sign name."""
    signs = [
        "Aries", "Taurus", "Gemini", "Cancer",
        "Leo", "Virgo", "Libra", "Scorpio",
        "Sagittarius", "Capricorn", "Aquarius", "Pisces",
    ]
    idx = int(lon // 30) % 12
    return signs[idx]


def calculate_chart_data(chart: BirthChart) -> BirthChartData:
    """Compute planets, houses and aspects for a birth chart."""
    # Build a datetime in the user's local timezone
    dt = datetime(
        chart.birth_year,
        chart.birth_month,
        chart.birth_day,
        int(chart.birth_hour),
        int(chart.birth_minute),
        int(chart.birth_second),
    )

    # 1. Planet positions
    raw_planets = get_all_planet_positions(
        dt,
        lat=chart.birth_latitude,
        lon=chart.birth_longitude,
        ayanamsa=chart.ayanamsa,
        house_system=chart.house_system,
    )

    # 2. House cusps
    house_data = calculate_houses(
        dt,
        lat=chart.birth_latitude,
        lon=chart.birth_longitude,
        system=chart.house_system,
        ayanamsa=chart.ayanamsa,
    )

    # 3. Map planets to houses
    planet_lon_map: dict[str, float] = {}
    planet_list: list[dict] = []
    planets_out: list[PlanetPosition] = []
    for p in raw_planets:
        lon = p.get("sidereal_longitude", p.get("tropical_longitude", 0))
        name = p.get("planet", "unknown")
        planet_lon_map[name] = lon
        planet_list.append({"name": name, "sidereal_longitude": lon})
        sign = _sign_from_degree(lon)
        planets_out.append(PlanetPosition(
            name=name,
            longitude=round(lon, 4),
            latitude=round(p.get("latitude", 0.0), 4),
            sign=sign,
            house=0,  # placeholder – filled below
            retrograde=p.get("retrograde", False),
        ))

    # Assign houses to planets
    cusps_tropical: list[float] = house_data.get("cusps_tropical", []) if house_data else []
    cusps_sidereal: list[float] = house_data.get("cusps_sidereal", []) if house_data else []
    if cusps_sidereal:
        house_map = get_planet_houses(planet_list, house_data)
        for p_obj in planets_out:
            p_obj.house = house_map.get(p_obj.name, 1)

        houses_out: list[HouseCusp] = []
        # Use sidereal cusps for display
        display_cusps = cusps_sidereal if cusps_sidereal else cusps_tropical
        for i, cusp in enumerate(display_cusps, 1):
            houses_out.append(HouseCusp(
                house=i,
                cusp_degree=round(cusp, 4),
                sign=_sign_from_degree(cusp),
            ))
    else:
        houses_out = []

    # 4. Aspects
    # Build list of dicts in the format calculate_aspects expects
    aspect_planets: list[dict] = [
        {"planet": p_name, "sidereal_longitude": p_lon}
        for p_name, p_lon in planet_lon_map.items()
    ]
    aspects_in: list[Aspect] = []
    for a in calculate_aspects(aspect_planets, orb=8):
        aspects_in.append(Aspect(
            planet1=a["planet1"],
            planet2=a["planet2"],
            angle=a["angle"],
            type=a["aspect"],
        ))

    return BirthChartData(
        planets=planets_out,
        houses=houses_out,
        aspects=aspects_in,
        calculated_at=datetime.now(timezone.utc),
    )


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

async def create_chart(
    db: AsyncSession,
    user: User,
    data: BirthChartCreate,
) -> BirthChartResponse:
    """Create a new birth chart and compute its data."""
    chart = BirthChart(
        user_id=user.id,
        tenant_id=user.tenant_id,
        **data.model_dump(),
    )
    db.add(chart)
    await db.flush()

    # Compute and persist
    calc = calculate_chart_data(chart)
    chart.calculated_data = calc.model_dump_json()
    await db.commit()
    await db.refresh(chart)
    return BirthChartResponse.model_validate(chart)


async def get_chart(
    db: AsyncSession,
    chart_id: str,
    user_id: int,
) -> BirthChartResponse:
    """Fetch a chart, checking ownership."""
    stmt = select(BirthChart).where(
        BirthChart.id == chart_id,
        BirthChart.user_id == user_id,
    )
    result = await db.execute(stmt)
    chart = result.scalar_one_or_none()
    if not chart:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chart not found",
        )
    return BirthChartResponse.model_validate(chart)


async def list_charts(
    db: AsyncSession,
    user_id: int,
) -> list[BirthChartResponse]:
    """List all active charts for a user."""
    stmt = (
        select(BirthChart)
        .where(BirthChart.user_id == user_id, BirthChart.is_active.is_(True))
        .order_by(BirthChart.created_at.desc())
    )
    result = await db.execute(stmt)
    return [BirthChartResponse.model_validate(c) for c in result.scalars().all()]


async def update_chart(
    db: AsyncSession,
    chart_id: str,
    user_id: int,
    data: BirthChartUpdate,
) -> BirthChartResponse:
    """Update a chart; re-calculate if birth data changed."""
    stmt = select(BirthChart).where(
        BirthChart.id == chart_id,
        BirthChart.user_id == user_id,
    )
    result = await db.execute(stmt)
    chart = result.scalar_one_or_none()
    if not chart:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chart not found",
        )

    birth_fields = {
        "birth_year", "birth_month", "birth_day",
        "birth_hour", "birth_minute", "birth_second",
        "birth_latitude", "birth_longitude",
        "timezone", "ayanamsa", "house_system",
    }
    update_data = data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(chart, field, value)

    # Re-calculate if any birth-related field changed
    if any(f in update_data for f in birth_fields):
        calc = calculate_chart_data(chart)
        chart.calculated_data = calc.model_dump_json()

    chart.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    await db.refresh(chart)
    return BirthChartResponse.model_validate(chart)


async def delete_chart(
    db: AsyncSession,
    chart_id: str,
    user_id: int,
) -> dict[str, str]:
    """Soft-delete a chart."""
    stmt = select(BirthChart).where(
        BirthChart.id == chart_id,
        BirthChart.user_id == user_id,
    )
    result = await db.execute(stmt)
    chart = result.scalar_one_or_none()
    if not chart:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chart not found",
        )
    chart.is_active = False
    chart.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    return {"message": "Chart deleted"}


async def recalculate_chart(
    db: AsyncSession,
    chart_id: str,
    user_id: int,
) -> BirthChartResponse:
    """Force re-calculation of chart data."""
    stmt = select(BirthChart).where(
        BirthChart.id == chart_id,
        BirthChart.user_id == user_id,
    )
    result = await db.execute(stmt)
    chart = result.scalar_one_or_none()
    if not chart:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chart not found",
        )
    calc = calculate_chart_data(chart)
    chart.calculated_data = calc.model_dump_json()
    chart.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(chart)
    return BirthChartResponse.model_validate(chart)
