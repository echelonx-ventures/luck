"""Swiss Ephemeris backend — high-accuracy positions via pyswisseph.

Used by ``apps.ephemeris.planets`` when pyswisseph is installed; the Kepler
approximation remains the fallback so the platform always functions.
"""

from __future__ import annotations

from datetime import datetime

try:
    import swisseph as swe

    SWISS_AVAILABLE = True
except ImportError:  # pragma: no cover — depends on environment
    swe = None  # type: ignore[assignment]
    SWISS_AVAILABLE = False


def is_available() -> bool:
    """True when pyswisseph is importable."""
    return SWISS_AVAILABLE


# Canonical lowercase planet name → Swiss Ephemeris body flag
_SWISS_BODIES: dict[str, int] = {}
if SWISS_AVAILABLE:
    _SWISS_BODIES = {
        "sun": swe.SUN,
        "moon": swe.MOON,
        "mercury": swe.MERCURY,
        "venus": swe.VENUS,
        "mars": swe.MARS,
        "jupiter": swe.JUPITER,
        "saturn": swe.SATURN,
        "rahu": swe.MEAN_APOG,   # mean north node
        "ketu": swe.MEAN_APOG,   # Ketu = mean node + 180 (handled in code)
    }


def planet_position_tropical(planet: str, dt: datetime) -> tuple[float, bool] | None:
    """Tropical longitude (degrees, 0=Aries) and retrograde flag.

    Returns None when pyswisseph is unavailable or the planet has no Swiss
    Ephemeris body (the caller falls back to the Kepler solver).
    Rahu/Ketu use the mean north node (true node needs additional flags the
    platform does not currently request).
    """
    if not SWISS_AVAILABLE:
        return None

    flag = _SWISS_BODIES.get(planet.lower())
    if flag is None:
        return None

    jd = swe.julday(
        dt.year, dt.month, dt.day,
        dt.hour + dt.minute / 60.0 + dt.second / 3600.0 + dt.microsecond / 3.6e9,
    )
    pos, _ = swe.calc_ut(jd, flag)
    lon = pos[0]
    retro = pos[1] < 0

    if planet.lower() == "ketu":
        lon = (lon + 180.0) % 360.0
        # Node motion is retrograde; Ketu (opposite point) moves prograde in
        # tropical longitude.
        retro = pos[1] > 0

    return lon, retro
