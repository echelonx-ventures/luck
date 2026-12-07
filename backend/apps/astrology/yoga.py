"""Yoga detection — identify planetary combinations that form yogas.

In Vedic astrology, yogas are specific planetary combinations
that produce special results. This module detects the major ones.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from apps.ephemeris.planets import get_all_planet_positions


@dataclass
class YogaResult:
    """A detected yoga with its details."""

    name: str
    description: str
    planets_involved: list[str]
    category: str  # "wealth", "power", "knowledge", "fortune", "marriage", "general"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "planets_involved": self.planets_involved,
            "category": self.category,
        }


# House-based yoga rules
# House numbers are 1-based (1-12)

def _planet_houses(planets: list[dict]) -> dict[str, int]:
    """Map each planet to its house number based on its longitude vs house cusps."""
    # We need house cusps passed separately; this returns sign-based house for simplicity
    # Actual house mapping requires house cusps
    planet_house: dict[str, int] = {}
    for p in planets:
        name = p.get("name", "")
        lon = p.get("sidereal_longitude", 0.0)
        # Default: sign-based (whole sign houses)
        house = int(lon // 30.0) + 1
        house = min(house, 12)
        planet_house[name] = house
    return planet_house


def _planet_houses_with_cusps(
    planets: list[dict],
    houses_dict: dict,
) -> dict[str, int]:
    """Map each planet to its house number using actual house cusps."""
    cusps = houses_dict.get("cusps_sidereal", [])
    planet_house: dict[str, int] = {}
    for p in planets:
        name = p.get("planet", "").lower()
        lon = p.get("sidereal_longitude", 0.0)
        house = 1
        for i in range(12):
            cusp = cusps[i] if i < len(cusps) else 0.0
            next_cusp = cusps[(i + 1) % 12] if (i + 1) < len(cusps) else 360.0

            if next_cusp > cusp:
                if lon >= cusp and lon < next_cusp:
                    house = i + 1
                    break
            else:
                # Wrapping case (last house)
                if lon >= cusp or lon < next_cusp:
                    house = i + 1
                    break
        planet_house[name] = house
    return planet_house


def _angle_between(p1: float, p2: float) -> float:
    """Return the shortest angular distance between two longitudes."""
    diff = abs(p1 - p2) % 360
    if diff > 180:
        diff = 360 - diff
    return diff


def _in_same_sign(lon1: float, lon2: float) -> bool:
    """Check if two longitudes are in the same zodiac sign (within 30 deg)."""
    sign1 = int(lon1 // 30.0) % 12
    sign2 = int(lon2 // 30.0) % 12
    return sign1 == sign2


def _opposite_sign(lon1: float, lon2: float) -> bool:
    """Check if two longitudes are in opposite signs (6 signs apart)."""
    sign1 = int(lon1 // 30.0) % 12
    sign2 = int(lon2 // 30.0) % 12
    return abs(sign1 - sign2) == 6


def _aspect_check(lon1: float, lon2: float, aspect_deg: float, orb: float = 5.0) -> bool:
    """Check if two planets form a given aspect angle."""
    return abs(_angle_between(lon1, lon2) - aspect_deg) <= orb


def _planetary_positions_dict(planets: list[dict]) -> dict[str, float]:
    """Convert planet list to {planet_name: sidereal_longitude}."""
    pos: dict[str, float] = {}
    for p in planets:
        name = p.get("planet", "").lower()
        pos[name] = p.get("sidereal_longitude", 0.0)
    return pos


def _trine_check(lon1: float, lon2: float, orb: float = 5.0) -> bool:
    """Check 120 degree trine."""
    return _aspect_check(lon1, lon2, 120.0, orb)


def _square_check(lon1: float, lon2: float, orb: float = 5.0) -> bool:
    """Check 90 degree square."""
    return _aspect_check(lon1, lon2, 90.0, orb)


# --- Yoga definitions ---

def _check_gaja_kesari(positions: dict[str, float]) -> list[YogaResult]:
    """Gaja Kesari Yoga: Jupiter in kendra (1,4,7,10) from Moon.

    This means Jupiter is ~90 or ~180 degrees from the Moon,
    i.e. in the 4th, 7th, or 10th sign from Moon.
    """
    results = []
    moon = positions.get("moon")
    jupiter = positions.get("jupiter")
    if moon is None or jupiter is None:
        return results
    # Check if Jupiter is within 30 degrees of a kendra from Moon
    for angle in [90, 180, 270]:
        if abs(_angle_between(moon, jupiter) - angle) <= 30:
            results.append(YogaResult(
                name="Gaja Kesari Yoga",
                description="Jupiter in kendra from Moon grants wisdom, prosperity and leadership",
                planets_involved=["moon", "jupiter"],
                category="power",
            ))
            break
    return results


def _check_chandra_mangal(positions: dict[str, float]) -> list[YogaResult]:
    """Chandra Mangal Yoga: Moon and Mars in the same sign or adjacent signs."""
    results = []
    moon = positions.get("moon")
    mars = positions.get("mars")
    if moon is None or mars is None:
        return results
    if _in_same_sign(moon, mars) or _angle_between(moon, mars) <= 60:
        results.append(YogaResult(
            name="Chandra Mangal Yoga",
            description="Moon and Mars conjunction grants courage, mental strength and success",
            planets_involved=["moon", "mars"],
            category="power",
        ))
    return results


def _check_surya_mangal(positions: dict[str, float]) -> list[YogaResult]:
    """Surya Mangal Yoga: Sun and Mars in the same sign."""
    results = []
    sun = positions.get("sun")
    mars = positions.get("mars")
    if sun is None or mars is None:
        return results
    if _in_same_sign(sun, mars):
        results.append(YogaResult(
            name="Surya Mangal Yoga",
            description="Sun and Mars in same sign grants vitality, authority and military success",
            planets_involved=["sun", "mars"],
            category="power",
        ))
    return results


def _check_surya_veda(positions: dict[str, float]) -> list[YogaResult]:
    """Surya Yoga: Sun in kendra from Moon (90/180/270 deg within sign tolerance)."""
    results = []
    moon = positions.get("moon")
    sun = positions.get("sun")
    if moon is None or sun is None:
        return results
    for angle in [90, 180, 270]:
        if abs(_angle_between(moon, sun) - angle) <= 35:
            results.append(YogaResult(
                name="Surya Yoga",
                description="Sun in kendra from Moon bestows fame, authority and good fortune",
                planets_involved=["sun", "moon"],
                category="fortune",
            ))
            break
    return results


def _check_chandra_kala(positions: dict[str, float]) -> list[YogaResult]:
    """Chandra Kalpadrumi Yoga: Moon aspected by multiple benefics."""
    results = []
    moon = positions.get("moon")
    if moon is None:
        return results

    benefics = ["jupiter", "venus", "mercury"]
    aspects_count = 0
    involved = []
    for b in benefics:
        b_lon = positions.get(b)
        if b_lon is not None and (
            _trine_check(moon, b_lon, 10) or _in_same_sign(moon, b_lon)
        ):
            aspects_count += 1
            involved.append(b)

    if aspects_count >= 2:
        involved.insert(0, "moon")
        results.append(YogaResult(
            name="Chandra Kalpadrumi Yoga",
            description="Moon aspected by multiple benefics grants material wealth and happiness",
            planets_involved=involved,
            category="wealth",
        ))
    return results


def _check_raj_yoga(positions: dict[str, float], houses_map: dict[str, int]) -> list[YogaResult]:
    """Raja Yoga: benefic in kendra (1,4,7,10) conjoined with benefic in trika (6,7,8,12)
    or lord of kendra in trikona (1,5,9) and vice versa.
    """
    results = []
    kendra = [1, 4, 7, 10]
    trikona = [1, 5, 9]
    benefics = ["jupiter", "venus", "mercury"]

    # Check if any benefic is in kendra
    kendra_benefics = []
    for b in benefics:
        h = houses_map.get(b, 0)
        if h in kendra:
            kendra_benefics.append(b)

    # Check if any benefic is in trikona
    trikona_benefics = []
    for b in benefics:
        h = houses_map.get(b, 0)
        if h in trikona:
            trikona_benefics.append(b)

    if kendra_benefics and trikona_benefics:
        involved = list(set(kendra_benefics + trikona_benefics))
        results.append(YogaResult(
            name="Raja Yoga",
            description=(
                "Benefics in kendra and trikona create a yoga of power, "
                "status and authority"
            ),
            planets_involved=involved,
            category="power",
        ))

    return results


def _check_dhana_yoga(positions: dict[str, float], houses_map: dict[str, int]) -> list[YogaResult]:
    """Dhana Yoga: lords of 2nd and 11th in kendra/trikona, or Venus/Jupiter in kendra."""
    results = []
    kendra = [1, 4, 7, 10]
    trikona = [1, 5, 9]

    wealth_planets = ["venus", "jupiter", "mercury"]
    wealth_in_kendra = []

    for p in wealth_planets:
        h = houses_map.get(p, 0)
        if h in kendra or h in trikona:
            wealth_in_kendra.append(p)

    if len(wealth_in_kendra) >= 2:
        results.append(YogaResult(
            name="Dhana Yoga",
            description=(
                "Multiple wealth-giving planets in kendra/trikona grant "
                "material prosperity"
            ),
            planets_involved=wealth_in_kendra,
            category="wealth",
        ))
    return results


def _check_sarala_raj_yoga(
    positions: dict[str, float], houses_map: dict[str, int]
) -> list[YogaResult]:
    """Sarala Raja Yoga: two or more planets in one sign/house, or planets in kendra from lagna."""
    results = []
    kendra = [1, 4, 7, 10]

    planets_in_kendra = []
    for p, h in houses_map.items():
        if h in kendra:
            planets_in_kendra.append(p)

    if len(planets_in_kendra) >= 3:
        results.append(YogaResult(
            name="Sarala Raja Yoga",
            description="Multiple planets in kendra houses create natural royal status",
            planets_involved=planets_in_kendra,
            category="power",
        ))

    return results


def _check_shukra_chandra(positions: dict[str, float]) -> list[YogaResult]:
    """Shukra Chandra Yoga: Venus and Moon in the same sign."""
    results = []
    venus = positions.get("venus")
    moon = positions.get("moon")
    if venus is None or moon is None:
        return results
    if _in_same_sign(venus, moon):
        results.append(YogaResult(
            name="Shukra Chandra Yoga",
            description="Venus and Moon conjunction grants beauty, charm and material comforts",
            planets_involved=["venus", "moon"],
            category="wealth",
        ))
    return results


def _check_brihaspati_bharadi_jaya(positions: dict[str, float]) -> list[YogaResult]:
    """Brihaspati Bharadi Jaya Yoga: Jupiter and Mercury in the same sign."""
    results = []
    jupiter = positions.get("jupiter")
    mercury = positions.get("mercury")
    if jupiter is None or mercury is None:
        return results
    if _in_same_sign(jupiter, mercury):
        results.append(YogaResult(
            name="Brihaspati Bharadi Jaya Yoga",
            description="Jupiter and Mercury conjunction grants wisdom, eloquence and intelligence",
            planets_involved=["jupiter", "mercury"],
            category="knowledge",
        ))
    return results


def _check_manglik_check(
    positions: dict[str, float], houses_map: dict[str, int]
) -> list[YogaResult]:
    """Manglik Dosha: Mars in 1, 2, 4, 7, 8, 12 from lagna."""
    results = []
    manglik_houses = [1, 2, 4, 7, 8, 12]
    mars_house = houses_map.get("mars", 0)
    if mars_house in manglik_houses:
        results.append(YogaResult(
            name="Manglik Dosha",
            description="Mars in a sensitive house can cause delays in marriage and aggression",
            planets_involved=["mars"],
            category="marriage",
        ))
    return results


def _check_kaal_tarpa(positions: dict[str, float], houses_map: dict[str, int]) -> list[YogaResult]:
    """Kaal Tarpa Yoga: Saturn and Mars in the same sign."""
    results = []
    saturn = positions.get("saturn")
    mars = positions.get("mars")
    if saturn is None or mars is None:
        return results
    if _in_same_sign(saturn, mars):
        results.append(YogaResult(
            name="Kaal Tarpa Yoga",
            description=(
                "Saturn and Mars conjunction grants discipline, hard work "
                "and eventual success"
            ),
            planets_involved=["saturn", "mars"],
            category="general",
        ))
    return results


def detect_yogas(
    dt: datetime,
    lat: float = 20.0,
    lon: float = 77.0,
    ayanamsa: str = "lahiri",
    houses: dict | None = None,
) -> list[YogaResult]:
    """Detect all yogas for a given birth time and place.

    Args:
        dt: Birth datetime
        lat: Birth latitude
        lon: Birth longitude
        ayanamsa: Ayanamsa system to use
        houses: Optional pre-computed house cusps
    """
    from apps.ephemeris.houses import calculate_houses as calc_houses

    planets = get_all_planet_positions(dt, ayanamsa=ayanamsa)
    # Filter to navagraha (9 Vedic planets only)
    navagraha = {"sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu"}
    planets = [p for p in planets if p.get("planet", "").lower() in navagraha]
    positions = _planetary_positions_dict(planets)

    if houses is None:
        houses = calc_houses(dt, lat, lon, system="placidus", ayanamsa=ayanamsa)

    houses_map = _planet_houses_with_cusps(planets, houses)

    results: list[YogaResult] = []

    # Sign-based yogas (no house needed)
    results.extend(_check_gaja_kesari(positions))
    results.extend(_check_chandra_mangal(positions))
    results.extend(_check_surya_mangal(positions))
    results.extend(_check_surya_veda(positions))
    results.extend(_check_chandra_kala(positions))
    results.extend(_check_shukra_chandra(positions))
    results.extend(_check_brihaspati_bharadi_jaya(positions))
    results.extend(_check_kaal_tarpa(positions, houses_map))

    # House-based yogas
    results.extend(_check_raj_yoga(positions, houses_map))
    results.extend(_check_dhana_yoga(positions, houses_map))
    results.extend(_check_sarala_raj_yoga(positions, houses_map))
    results.extend(_check_manglik_check(positions, houses_map))

    return results
