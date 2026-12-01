"""Service layer for Transit calculations and interpretations."""

import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.chart.models import BirthChart
from apps.chart.service import calculate_chart_data
from apps.transit.models import TransitReading
from apps.transit.schemas import TransitQuery, TransitReadingResponse, TransitResponse

from fastapi import HTTPException, status


# ---------------------------------------------------------------------------
# Transit aspect interpretations
# ---------------------------------------------------------------------------

ASPECT_INTERPRETATIONS: dict[str, str] = {
    "conjunction": "Intensifies the energies of both planets, blending their effects.",
    "sextile": "Creates harmonious opportunities and easy flow of energy.",
    "square": "Creates tension and challenges that demand action and growth.",
    "trine": "Provides smooth, supportive energy for growth and positive outcomes.",
    "opposition": "Creates a dynamic polarity requiring balance and integration.",
}

PLANET_MEANINGS: dict[str, str] = {
    "Sun": "Identity, vitality, and core self-expression.",
    "Moon": "Emotions, instincts, and inner needs.",
    "Mercury": "Communication, thinking, and intellectual exchange.",
    "Venus": "Love, harmony, values, and creative expression.",
    "Mars": "Action, drive, assertiveness, and courage.",
    "Jupiter": "Expansion, wisdom, opportunity, and growth.",
    "Saturn": "Discipline, structure, limitations, and maturity.",
    "Rahu": "Ambition, desires, material aspirations, and sudden changes.",
    "Ketu": "Spirituality, detachment, karma, and inner wisdom.",
}

SLOW_PLANET_TRANSIT_YEARS: dict[str, float] = {
    "Saturn": 2.5,
    "Jupiter": 1.0,
    "Rahu": 1.0,
    "Ketu": 1.0,
}


def _sign_from_longitude(lon: float) -> str:
    signs = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
             "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
    return signs[int(lon // 30) % 12]


def _calculate_aspect(lon1: float, lon2: float) -> Optional[str]:
    diff = abs(lon1 - lon2)
    if diff > 180:
        diff = 360 - diff

    if diff < 8:
        return "conjunction"
    elif 52 <= diff <= 68:
        return "sextile"
    elif 75 <= diff <= 105:
        return "square"
    elif 115 <= diff <= 145:
        return "trine"
    elif 160 <= diff <= 200:
        return "opposition"
    return None


def _interpret_transit(transiting_planet: str, aspect: Optional[str],
                       affected_planet: Optional[str]) -> str:
    parts = [f"{PLANET_MEANINGS.get(transiting_planet, transiting_planet)}"]
    if aspect and aspect in ASPECT_INTERPRETATIONS:
        parts.append(ASPECT_INTERPRETATIONS[aspect])
    if affected_planet:
        parts.append(f"Affecting natal {affected_planet}.")
    return " ".join(parts)


def _calculate_transit_positions(transit_date: datetime) -> dict:
    """Simplified transit planet positions for a given date."""
    import math

    year = transit_date.year
    month = transit_date.month
    day = transit_date.day
    # Days since J2000.0
    days = (datetime(year, month, day) - datetime(2000, 1, 1, 12)).days

    positions = {}
    # Sun: ~360 degrees in 365.25 days
    sun_lon = (days % 365.25) * (360 / 365.25)
    positions["Sun"] = {"longitude": sun_lon, "sign": _sign_from_longitude(sun_lon)}

    # Moon: ~360 degrees in 27.32 days
    moon_lon = (days % 27.32) * (360 / 27.32)
    positions["Moon"] = {"longitude": moon_lon, "sign": _sign_from_longitude(moon_lon)}

    # Mercury
    mercury_lon = (days * 0.064) % 360
    positions["Mercury"] = {"longitude": mercury_lon, "sign": _sign_from_longitude(mercury_lon)}

    # Venus
    venus_lon = (days * 0.036) % 360
    positions["Venus"] = {"longitude": venus_lon, "sign": _sign_from_longitude(venus_lon)}

    # Mars
    mars_lon = (days * 0.007) % 360
    positions["Mars"] = {"longitude": mars_lon, "sign": _sign_from_longitude(mars_lon)}

    # Jupiter: ~360 in 12 years
    jupiter_lon = (days % 4383) * (360 / 4383)
    positions["Jupiter"] = {"longitude": jupiter_lon, "sign": _sign_from_longitude(jupiter_lon)}

    # Saturn: ~360 in 29.5 years
    saturn_lon = (days % 10769) * (360 / 10769)
    positions["Saturn"] = {"longitude": saturn_lon, "sign": _sign_from_longitude(saturn_lon)}

    # Rahu: retrograde, ~360 in 18.6 years
    rahu_lon = (360 - ((days % 6795) * (360 / 6795))) % 360
    positions["Rahu"] = {"longitude": rahu_lon, "sign": _sign_from_longitude(rahu_lon)}

    # Ketu opposite to Rahu
    ketu_lon = (rahu_lon + 180) % 360
    positions["Ketu"] = {"longitude": ketu_lon, "sign": _sign_from_longitude(ketu_lon)}

    return positions


async def calculate_transits(chart_id: str, transit_date_str: str, db: AsyncSession) -> list[dict]:
    """Calculate transit aspects between transiting planets and natal chart."""
    # Get the birth chart
    result = await db.execute(select(BirthChart).where(BirthChart.id == chart_id))
    birth_chart = result.scalar_one_or_none()
    if not birth_chart:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Birth chart {chart_id} not found",
        )

    chart_data = json.loads(birth_chart.calculated_data)
    transit_date = datetime.strptime(transit_date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)

    transit_positions = _calculate_transit_positions(transit_date)
    natal_planets = {p["name"]: p for p in chart_data.get("planets", [])}

    transits = []
    for t_planet, t_data in transit_positions.items():
        natal = natal_planets.get(t_planet)
        if not natal:
            continue

        aspect = _calculate_aspect(t_data["longitude"], natal["longitude"])
        if aspect:
            # Determine house affected (by natal planet's house)
            affected_house = natal.get("house")

            transits.append({
                "transiting_planet": t_planet,
                "transiting_sign": t_data["sign"],
                "transiting_longitude": int(t_data["longitude"]),
                "affected_planet": t_planet,
                "affected_house": affected_house,
                "aspect_type": aspect,
                "interpretation": _interpret_transit(t_planet, aspect, t_planet),
            })

    # Also check major slow planets transiting natal houses
    for slow_planet in ["Saturn", "Jupiter", "Rahu", "Ketu"]:
        t_data = transit_positions.get(slow_planet)
        if not t_data:
            continue
        for n_name, n_data in natal_planets.items():
            if n_name == slow_planet:
                continue
            aspect = _calculate_aspect(t_data["longitude"], n_data["longitude"])
            if aspect:
                transits.append({
                    "transiting_planet": slow_planet,
                    "transiting_sign": t_data["sign"],
                    "transiting_longitude": int(t_data["longitude"]),
                    "affected_planet": n_name,
                    "affected_house": n_data.get("house"),
                    "aspect_type": aspect,
                    "interpretation": _interpret_transit(slow_planet, aspect, n_name),
                })

    return transits


async def store_transit_readings(chart_id: str, transit_date_str: str,
                                 transits: list[dict], db: AsyncSession) -> list[TransitReading]:
    """Store transit readings in the database."""
    transit_date = datetime.strptime(transit_date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)

    readings = []
    for t in transits:
        reading = TransitReading(
            chart_id=chart_id,
            transit_date=transit_date,
            transit_type="general",
            transiting_planet=t["transiting_planet"],
            transiting_sign=t["transiting_sign"],
            transiting_longitude=t["transiting_longitude"],
            affected_house=t.get("affected_house"),
            affected_planet=t.get("affected_planet"),
            aspect_type=t.get("aspect_type"),
            interpretation=t.get("interpretation"),
        )
        readings.append(reading)

    db.add_all(readings)
    await db.commit()
    for reading in readings:
        await db.refresh(reading)
    return readings


async def get_transit_readings(chart_id: str, transit_date_str: str,
                               db: AsyncSession) -> list[TransitReading]:
    """Get transit readings for a chart and date, computing if needed."""
    transit_date = datetime.strptime(transit_date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)

    result = await db.execute(
        select(TransitReading).where(
            TransitReading.chart_id == chart_id,
            TransitReading.transit_date >= transit_date,
            TransitReading.transit_date < transit_date + __import__("datetime").timedelta(days=1),
        )
    )
    readings = result.scalars().all()

    if not readings:
        # Calculate and store
        transits = await calculate_transits(chart_id, transit_date_str, db)
        if transits:
            readings = await store_transit_readings(chart_id, transit_date_str, transits, db)

    return readings


async def delete_transit_readings(chart_id: str, db: AsyncSession) -> int:
    """Delete all transit readings for a chart."""
    result = await db.execute(
        select(TransitReading).where(TransitReading.chart_id == chart_id)
    )
    readings = result.scalars().all()
    count = len(readings)
    for r in readings:
        await db.delete(r)
    await db.commit()
    return count
