"""Service layer for Vedic Yoga calculations and interpretations."""

import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.chart.models import BirthChart
from apps.chart.service import calculate_chart_data
from apps.yoga.models import YogaReading
from apps.yoga.schemas import YogaQuery, YogaReadingResponse, YogaResponse

from fastapi import HTTPException, status


# ---------------------------------------------------------------------------
# Yoga definitions – 12 types
# ---------------------------------------------------------------------------

# Each yoga rule returns (yoga_name, yoga_type, description, planets, houses, strength)

# Kendra: 1,4,7,10 | Kendra-3: 2,5,8,11 | Trina: 1,4,7,10
KENDRA = {1, 4, 7, 10}
KENDRA_3 = {2, 5, 8, 11}
TRINA = {1, 5, 9}
DUSTANA = {6, 8, 12}

# Benefic and malefic planets
BENEFICS = {"Jupiter", "Venus", "Mercury", "Moon"}  # Mercury natural benefic
MALEFICS = {"Saturn", "Mars", "Rahu", "Ketu"}

# Exaltation signs for key planets
EXALTATION: dict[str, str] = {
    "Sun": "Leo",
    "Moon": "Taurus",
    "Mars": "Capricorn",
    "Mercury": "Virgo",
    "Jupiter": "Cancer",
    "Venus": "Pisces",
    "Saturn": "Libra",
}

DEBILITATION: dict[str, str] = {
    "Sun": "Libra",
    "Moon": "Scorpio",
    "Mars": "Cancer",
    "Mercury": "Pisces",
    "Jupiter": "Capricorn",
    "Venus": "Leo",
    "Saturn": "Aries",
}

# Sign lord mapping
SIGN_LORD: dict[str, str] = {
    "Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury",
    "Cancer": "Moon", "Leo": "Sun", "Virgo": "Mercury",
    "Libra": "Venus", "Scorpio": "Mars", "Sagittarius": "Jupiter",
    "Capricorn": "Saturn", "Aquarius": "Saturn", "Pisces": "Jupiter",
}


def _get_house_from_sign(sign: str, ascendant_sign: str) -> int:
    signs = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
             "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
    try:
        asc_idx = signs.index(ascendant_sign)
        planet_idx = signs.index(sign)
    except ValueError:
        return 0
    return ((planet_idx - asc_idx) % 12) + 1


def _is_in_exaltation(planet: str, sign: str) -> bool:
    return EXALTATION.get(planet) == sign


def _is_debilitated(planet: str, sign: str) -> bool:
    return DEBILITATION.get(planet) == sign


def _check_raj_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Raj Yoga: natural benefic (Jupiter, Venus) in kendra from lagna, moon or sun."""
    for name, p in planets.items():
        if name not in BENEFICS:
            continue
        house = _get_house_from_sign(p["sign"], ascendant_sign)
        if house in KENDRA:
            return {
                "yoga_name": "Raj Yoga",
                "yoga_type": "raj_yoga",
                "description": f"{name} in kendra (house {house}) from lagna creates Raj Yoga — indicating power, authority, and prosperity.",
                "involved_planets": [name],
                "involved_houses": [house],
                "strength": 7 if not _is_debilitated(name, p["sign"]) else 3,
            }
    return None


def _check_gajakesari_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Gajakesari Yoga: Jupiter in kendra-3 (2,5,8,11) from the Moon."""
    moon = planets.get("Moon")
    jupiter = planets.get("Jupiter")
    if not moon or not jupiter:
        return None

    moon_sign_idx = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
                     "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"].index(moon["sign"])
    jupiter_sign_idx = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
                        "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"].index(jupiter["sign"])

    distance = abs(jupiter_sign_idx - moon_sign_idx)
    if distance in (2, 4):  # Kendra-3 from Moon (houses 2,5,8,11 from Moon's position)
        house = _get_house_from_sign(jupiter["sign"], ascendant_sign)
        return {
            "yoga_name": "Gajakesari Yoga",
            "yoga_type": "gajakesari_yoga",
            "description": "Jupiter well-placed from Moon creates Gajakesari Yoga — indicating wisdom, fame, and prosperity like an elephant in a forest.",
            "involved_planets": ["Jupiter", "Moon"],
            "involved_houses": [house],
            "strength": 8 if not _is_debilitated("Jupiter", jupiter["sign"]) else 4,
        }
    return None


def _check_dharma_karma_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Dharma-Karma Adhipati Yoga: lords of 9th and 5th (or 9th and 1st) in same house."""
    signs_list = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
                  "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]

    try:
        asc_idx = signs_list.index(ascendant_sign)
    except ValueError:
        return None

    # 9th house sign and 5th house sign
    house5_sign = signs_list[(asc_idx + 4) % 12]
    house9_sign = signs_list[(asc_idx + 8) % 12]

    lord5 = SIGN_LORD[house5_sign]
    lord9 = SIGN_LORD[house9_sign]

    if lord5 == lord9:
        return {
            "yoga_name": "Dharma-Karma Adhipati Yoga",
            "yoga_type": "dharma_karma_yoga",
            "description": f"Same lord ({lord5}) rules 5th and 9th houses — creating Dharma-Karma Yoga, bringing fortune through righteousness.",
            "involved_planets": [lord5],
            "involved_houses": [5, 9],
            "strength": 7,
        }

    # Check if lord5 and lord9 are in same house
    for name, p in planets.items():
        house = _get_house_from_sign(p["sign"], ascendant_sign)
        if name == lord5:
            for name2, p2 in planets.items():
                house2 = _get_house_from_sign(p2["sign"], ascendant_sign)
                if name2 == lord9 and house == house2:
                    return {
                        "yoga_name": "Dharma-Karma Adhipati Yoga",
                        "yoga_type": "dharma_karma_yoga",
                        "description": f"Lords of 5th ({lord5}) and 9th ({lord9}) in same house {house} — Dharma-Karma Yoga.",
                        "involved_planets": [lord5, lord9],
                        "involved_houses": [house],
                        "strength": 8,
                    }
    return None


def _check_chandra_mangal_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Chandra-Mangal Yoga: Moon and Mars in the same sign."""
    moon = planets.get("Moon")
    mars = planets.get("Mars")
    if not moon or not mars:
        return None
    if moon["sign"] == mars["sign"]:
        house = _get_house_from_sign(moon["sign"], ascendant_sign)
        return {
            "yoga_name": "Chandra-Mangal Yoga",
            "yoga_type": "chandra_mangal_yoga",
            "description": "Moon and Mars in the same sign — creating a powerful combination for mental strength, courage, and artistic talent.",
            "involved_planets": ["Moon", "Mars"],
            "involved_houses": [house],
            "strength": 6,
        }
    return None


def _check_nala_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Nala Yoga: Moon and Mars conjunct (in same sign), with Jupiter as dispositor."""
    moon = planets.get("Moon")
    mars = planets.get("Mars")
    if not moon or not mars or moon["sign"] != mars["sign"]:
        return None
    lord = SIGN_LORD[moon["sign"]]
    if lord == "Jupiter":
        house = _get_house_from_sign(moon["sign"], ascendant_sign)
        return {
            "yoga_name": "Nala Yoga",
            "yoga_type": "nala_yoga",
            "description": "Moon and Mars conjunct under Jupiter's lordship — Nala Yoga bestows great charisma, leadership, and material success.",
            "involved_planets": ["Moon", "Mars", "Jupiter"],
            "involved_houses": [house],
            "strength": 8,
        }
    return None


def _check_sasa_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Sasa Yoga: Moon and Mars conjunct, lord of the sign is in kendra or trikon."""
    moon = planets.get("Moon")
    mars = planets.get("Mars")
    if not moon or not mars or moon["sign"] != mars["sign"]:
        return None
    lord = SIGN_LORD[moon["sign"]]
    lord_data = planets.get(lord)
    if lord_data:
        lord_house = _get_house_from_sign(lord_data["sign"], ascendant_sign)
        if lord_house in KENDRA or lord_house in TRINA:
            house = _get_house_from_sign(moon["sign"], ascendant_sign)
            return {
                "yoga_name": "Sasa Yoga",
                "yoga_type": "sasa_yoga",
                "description": "Moon and Mars conjunct with their lord well-placed — Sasa Yoga brings intelligence, beauty, and wealth.",
                "involved_planets": ["Moon", "Mars", lord],
                "involved_houses": [house, lord_house],
                "strength": 7,
            }
    return None


def _check_bhadra_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Bhadra Yoga: Moon and Mars conjunct with benefic aspect."""
    moon = planets.get("Moon")
    mars = planets.get("Mars")
    if not moon or not mars or moon["sign"] != mars["sign"]:
        return None
    jupiter = planets.get("Jupiter")
    if jupiter:
        moon_sign_idx = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
                         "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"].index(moon["sign"])
        jupiter_sign_idx = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
                            "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"].index(jupiter["sign"])
        diff = abs(jupiter_sign_idx - moon_sign_idx)
        if diff in (2, 4):  # Trine or sextile (benefic aspect)
            house = _get_house_from_sign(moon["sign"], ascendant_sign)
            return {
                "yoga_name": "Bhadra Yoga",
                "yoga_type": "bhadra_yoga",
                "description": "Moon and Mars conjunct with Jupiter's benefic aspect — Bhadra Yoga brings wealth, eloquence, and prosperity.",
                "involved_planets": ["Moon", "Mars", "Jupiter"],
                "involved_houses": [house],
                "strength": 7,
            }
    return None


def _check_surya_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Surya Yoga: Sun in own sign (Leo) or exaltation, in kendra from lagna."""
    sun = planets.get("Sun")
    if not sun:
        return None
    if sun["sign"] in ("Leo",) and _get_house_from_sign(sun["sign"], ascendant_sign) in KENDRA:
        house = _get_house_from_sign(sun["sign"], ascendant_sign)
        return {
            "yoga_name": "Surya Yoga",
            "yoga_type": "surya_yoga",
            "description": "Sun in its own sign in kendra — Surya Yoga bestows authority, recognition, and leadership qualities.",
            "involved_planets": ["Sun"],
            "involved_houses": [house],
            "strength": 7,
        }
    return None


def _check_chandra_mangal_yoga2(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Varigneshwar Yoga: Moon and Mars in kendra from each other."""
    moon = planets.get("Moon")
    mars = planets.get("Mars")
    if not moon or not mars:
        return None
    signs_list = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
                  "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
    try:
        moon_idx = signs_list.index(moon["sign"])
        mars_idx = signs_list.index(mars["sign"])
    except ValueError:
        return None

    diff = abs(mars_idx - moon_idx)
    if diff == 3:  # Kendra from each other
        m_house = _get_house_from_sign(moon["sign"], ascendant_sign)
        ma_house = _get_house_from_sign(mars["sign"], ascendant_sign)
        return {
            "yoga_name": "Varigneshwar Yoga",
            "yoga_type": "varigneshwar_yoga",
            "description": "Moon and Mars in kendra from each other — Varigneshwar Yoga gives royal grace, valor, and power.",
            "involved_planets": ["Moon", "Mars"],
            "involved_houses": [m_house, ma_house],
            "strength": 7,
        }
    return None


def _check_hamsa_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Hamsa Yoga: Jupiter in own sign (Sagittarius/Pisces) or exaltation (Cancer) in a house."""
    jupiter = planets.get("Jupiter")
    if not jupiter:
        return None
    if jupiter["sign"] in ("Sagittarius", "Pisces", "Cancer"):
        house = _get_house_from_sign(jupiter["sign"], ascendant_sign)
        return {
            "yoga_name": "Hamsa Yoga",
            "yoga_type": "hamsa_yoga",
            "description": "Jupiter in own sign or exaltation — Hamsa Yoga bestows wisdom, learning, prosperity, and spiritual attainment.",
            "involved_planets": ["Jupiter"],
            "involved_houses": [house],
            "strength": 9 if jupiter["sign"] == "Cancer" else 7,
        }
    return None


def _check_sarala_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Sarala Yoga: Venus in own sign (Taurus/Libra) or exaltation (Pisces) in a kendra."""
    venus = planets.get("Venus")
    if not venus:
        return None
    if venus["sign"] in ("Taurus", "Libra", "Pisces"):
        house = _get_house_from_sign(venus["sign"], ascendant_sign)
        if house in KENDRA:
            return {
                "yoga_name": "Sarala Yoga",
                "yoga_type": "sarala_yoga",
                "description": "Venus in own sign or exaltation in kendra — Sarala Yoga brings beauty, charm, artistic talent, and wealth.",
                "involved_planets": ["Venus"],
                "involved_houses": [house],
                "strength": 8 if venus["sign"] == "Pisces" else 7,
            }
    return None


def _check_kala_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Kala Yoga: Saturn in own sign (Capricorn/Aquarius) or exaltation (Libra) in kendra or trikon."""
    saturn = planets.get("Saturn")
    if not saturn:
        return None
    if saturn["sign"] in ("Capricorn", "Aquarius", "Libra"):
        house = _get_house_from_sign(saturn["sign"], ascendant_sign)
        if house in KENDRA or house in TRINA:
            return {
                "yoga_name": "Kala Yoga",
                "yoga_type": "kala_yoga",
                "description": "Saturn in own/exalted sign in kendra or trikon — Kala Yoga brings discipline, longevity, and steady success.",
                "involved_planets": ["Saturn"],
                "involved_houses": [house],
                "strength": 8 if saturn["sign"] == "Libra" else 6,
            }
    return None


def _check_mala_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Mala Yoga: Mercury in own sign (Gemini/Virgo) or exaltation, in kendra or trikon."""
    mercury = planets.get("Mercury")
    if not mercury:
        return None
    if mercury["sign"] in ("Gemini", "Virgo"):
        house = _get_house_from_sign(mercury["sign"], ascendant_sign)
        if house in KENDRA or house in TRINA:
            return {
                "yoga_name": "Mala Yoga",
                "yoga_type": "mala_yoga",
                "description": "Mercury in own sign in kendra/trikon — Mala Yoga bestows sharp intellect, eloquence, and business acumen.",
                "involved_planets": ["Mercury"],
                "involved_houses": [house],
                "strength": 7,
            }
    return None


def _check_mangal_yoga(planets: dict, ascendant_sign: str) -> Optional[dict]:
    """Mangal Yoga (Cheshta Yoga): Mars in own sign (Aries/Scorpio) or exaltation (Capricorn) in kendra."""
    mars = planets.get("Mars")
    if not mars:
        return None
    if mars["sign"] in ("Aries", "Scorpio", "Capricorn"):
        house = _get_house_from_sign(mars["sign"], ascendant_sign)
        if house in KENDRA:
            return {
                "yoga_name": "Mangal Yoga",
                "yoga_type": "mangal_yoga",
                "description": "Mars in own/exalted sign in kendra — Mangal Yoga brings courage, military prowess, and dynamic energy.",
                "involved_planets": ["Mars"],
                "involved_houses": [house],
                "strength": 8 if mars["sign"] == "Capricorn" else 7,
            }
    return None


# All yoga checkers in order
YOGA_CHECKERS = [
    _check_raj_yoga,
    _check_gajakesari_yoga,
    _check_dharma_karma_yoga,
    _check_chandra_mangal_yoga,
    _check_nala_yoga,
    _check_sasa_yoga,
    _check_bhadra_yoga,
    _check_surya_yoga,
    _check_chandra_mangal_yoga2,
    _check_hamsa_yoga,
    _check_sarala_yoga,
    _check_kala_yoga,
    _check_mala_yoga,
    _check_mangal_yoga,
]


async def detect_yogas(chart_data: dict) -> list[dict]:
    """Detect all active yogas from chart data."""
    planets = {p["name"]: p for p in chart_data.get("planets", [])}
    ascendant_sign = chart_data.get("ascendant", {}).get("sign", "Aries")

    yogas = []
    for checker in YOGA_CHECKERS:
        result = checker(planets, ascendant_sign)
        if result:
            yogas.append(result)

    return yogas


async def calculate_yogas(chart_id: str, db: AsyncSession) -> list[dict]:
    """Calculate yogas for a birth chart."""
    result = await db.execute(select(BirthChart).where(BirthChart.id == chart_id))
    birth_chart = result.scalar_one_or_none()
    if not birth_chart:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Birth chart {chart_id} not found",
        )

    chart_data = json.loads(birth_chart.calculated_data)
    return await detect_yogas(chart_data)


async def store_yoga_readings(chart_id: str, yogas: list[dict], db: AsyncSession) -> list[YogaReading]:
    """Store yoga readings in the database."""
    # First delete existing readings for this chart
    result = await db.execute(select(YogaReading).where(YogaReading.chart_id == chart_id))
    existing = result.scalars().all()
    for r in existing:
        await db.delete(r)
    await db.flush()

    readings = []
    for y in yogas:
        reading = YogaReading(
            chart_id=chart_id,
            yoga_name=y["yoga_name"],
            yoga_type=y["yoga_type"],
            description=y["description"],
            involved_planets=json.dumps(y["involved_planets"]),
            involved_houses=json.dumps(y["involved_houses"]),
            strength=y.get("strength", 5),
            is_active=1,
        )
        readings.append(reading)

    db.add_all(readings)
    await db.commit()
    for reading in readings:
        await db.refresh(reading)
    return readings


async def get_yoga_readings(chart_id: str, yoga_type_filter: Optional[str] = None,
                           db: AsyncSession = None) -> list[YogaReading]:
    """Get yoga readings for a chart."""
    if db is None:
        return []

    query = select(YogaReading).where(YogaReading.chart_id == chart_id)
    if yoga_type_filter:
        query = query.where(YogaReading.yoga_type == yoga_type_filter)

    result = await db.execute(query)
    return result.scalars().all()


async def delete_yoga_readings(chart_id: str, db: AsyncSession) -> int:
    """Delete all yoga readings for a chart."""
    result = await db.execute(
        select(YogaReading).where(YogaReading.chart_id == chart_id)
    )
    readings = result.scalars().all()
    count = len(readings)
    for r in readings:
        await db.delete(r)
    await db.commit()
    return count
