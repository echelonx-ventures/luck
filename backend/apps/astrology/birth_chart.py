"""Birth chart calculator — combines planet positions, houses and aspects."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from apps.ephemeris.aspects import calculate_aspects
from apps.ephemeris.houses import calculate_houses
from apps.ephemeris.planets import get_all_planet_positions

PLANET_SIGNS = (
    "aries", "taurus", "gemini", "cancer",
    "leo", "virgo", "libra", "scorpio",
    "sagittarius", "capricorn", "aquarius", "pisces",
)

SIGN_DEGREES = 30.0


def _zodiac_sign(longitude: float) -> str:
    """Return the zodiac sign for a given ecliptic longitude (0-360)."""
    idx = int(longitude // SIGN_DEGREES) % 12
    return PLANET_SIGNS[idx]


def _zodiac_degree(longitude: float) -> float:
    """Return the degree within the zodiac sign (0-30)."""
    return longitude % SIGN_DEGREES


def _nakshatra(longitude: float) -> str:
    """Return the nakshatra (lunar mansion) for a given ecliptic longitude.

    Each nakshatra spans 13°20' of the ecliptic.
    """
    nakshatras = (
        "ashwini", "bharani", "krittika", "rohini",
        "mrigashira", "ardra", "punarvasu", "pushya",
        "ashlesha", "magha", "purva_phalguni", "uttara_phalguni",
        "hasta", "chitra", "swati", "vishakha",
        "anuradha", "jyestha", "mula", "purva_ashadha",
        "uttara_ashadha", "shravana", "dhanishta", "shatabhisha",
        "purva_bhadrapada", "uttara_bhadrapada", "revati",
    )
    idx = int(longitude // (360.0 / 27.0)) % 27
    return nakshatras[idx]


def _house_meaning(house_num: int) -> str:
    """Return the meaning/domain for a given house number."""
    meanings = {
        1: "self, identity, appearance",
        2: "wealth, family, speech",
        3: "courage, siblings, communication",
        4: "home, mother, emotions",
        5: "creativity, children, intelligence",
        6: "health, enemies, service",
        7: "partnership, marriage, relationships",
        8: "transformation, inheritance, secrets",
        9: "luck, dharma, higher knowledge",
        10: "career, status, authority",
        11: "gains, aspirations, network",
        12: "loss, spirituality, isolation",
    }
    return meanings.get(house_num, "")


@dataclass
class BirthChart:
    """A complete astrological birth chart."""

    dt: datetime
    lat: float
    lon: float
    ayanamsa: str = "lahiri"

    planets: list[dict] = field(default_factory=list)
    houses: list[dict] = field(default_factory=list)
    aspects: list[dict] = field(default_factory=list)
    ayanamsa_value: float = 0.0
    ascendant_degree: float = 0.0
    ascendant_sign: str = ""

    def enrich_planets(self) -> None:
        """Add sign, degree, nakshatra to each planet entry."""
        for p in self.planets:
            lon = p.get("sidereal_longitude", 0.0)
            p["sign"] = _zodiac_sign(lon)
            p["sign_degree"] = round(_zodiac_degree(lon), 4)
            p["nakshatra"] = _nakshatra(lon)

    def enrich_houses(self) -> None:
        """Convert raw house dict into a list of 12 house dicts with sign/meaning."""
        self.houses = _make_house_list(self.houses)

    def to_dict(self) -> dict[str, Any]:
        """Return the chart as a plain dict for JSON serialization."""
        return {
            "datetime": self.dt.isoformat(),
            "lat": self.lat,
            "lon": self.lon,
            "ayanamsa": self.ayanamsa,
            "ayanamsa_value": self.ayanamsa_value,
            "ascendant_degree": self.ascendant_degree,
            "ascendant_sign": self.ascendant_sign,
            "planets": self.planets,
            "houses": self.houses,
            "aspects": self.aspects,
        }


def _make_house_list(houses_dict: dict) -> list[dict]:
    """Convert the raw house dict from calculate_houses() into a list of 12 house dicts."""
    cusps = houses_dict.get("cusps_sidereal", [])
    result = []
    for i in range(12):
        lon = cusps[i] if i < len(cusps) else 0.0
        result.append({
            "house": i + 1,
            "longitude": lon,
            "sign": _zodiac_sign(lon),
            "meaning": _house_meaning(i + 1),
        })
    return result


def calculate_birth_chart(
    dt: datetime,
    lat: float,
    lon: float,
    ayanamsa: str = "lahiri",
    house_system: str = "placidus",
) -> BirthChart:
    """Compute a full birth chart for the given time and place."""
    planets = get_all_planet_positions(dt, ayanamsa=ayanamsa)
    houses = calculate_houses(dt, lat, lon, system=house_system, ayanamsa=ayanamsa)
    aspects = calculate_aspects(planets, orb=8.0)

    chart = BirthChart(
        dt=dt,
        lat=lat,
        lon=lon,
        ayanamsa=ayanamsa,
        planets=planets,
        houses=houses,
        aspects=aspects,
        ascendant_degree=houses.get("ascendant_sidereal", 0.0),
        ascendant_sign=_zodiac_sign(houses.get("ascendant_sidereal", 0.0)),
    )

    # Read ayanamsa value from the first planet's data
    if planets:
        planet_ayanamsa = planets[0].get("ayanamsa", "lahiri")
        from apps.ephemeris.ayanamsa import get_ayanamsa as _get_av

        chart.ayanamsa_value = (
            _get_av(planet_ayanamsa, dt)
            if isinstance(planet_ayanamsa, str)
            else float(planet_ayanamsa)
        )

    chart.enrich_planets()
    chart.enrich_houses()

    return chart
