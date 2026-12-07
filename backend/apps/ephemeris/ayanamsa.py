"""Ayanamsa systems for converting tropical longitude to sidereal.

Each function returns the ayanamsa value in degrees for a given datetime.
All systems use the tropical ecliptic longitude of the mean Sun at the
March equinox as the reference point, then apply different rates or
epochs.

Based on standard values used by major Jyotish software.
"""

from __future__ import annotations

import math
from datetime import datetime

# ---------------------------------------------------------------------------
# Julian date helper
# ---------------------------------------------------------------------------


def _to_jd(dt: datetime) -> float:
    """Convert datetime to Julian Day Number (UT)."""
    y = dt.year
    m = dt.month
    d = dt.day + (dt.hour + dt.minute / 60.0 + dt.second / 3600.0) / 24.0

    if m <= 2:
        y -= 1
        m += 12

    a = int(y / 100)
    b = 2 - a + int(a / 4)

    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def _tropical_sun_longitude(dt: datetime) -> float:
    """Approximate tropical ecliptic longitude of the Sun (degrees).

    Simple Keplerian calculation sufficient for ayanamsa purposes.
    """
    jd = _to_jd(dt)
    T = (jd - 2451545.0) / 36525.0  # Julian centuries from J2000.0

    # Mean anomaly of the Sun
    M = (357.5291092 + 19140.0 * T) % 360.0
    M_rad = math.radians(M)

    # Equation of center
    C = 1.914602 * math.sin(M_rad) + 0.019993 * math.sin(2 * M_rad)

    # Mean longitude
    L0 = (280.46645 + 36000.76983 * T) % 360.0

    return (L0 + C) % 360.0


# ---------------------------------------------------------------------------
# Ayanamsa systems
# ---------------------------------------------------------------------------

# Each ayanamsa is defined as a function of Julian centuries from a reference epoch
# Returns degrees

def _ayanamsa_lahiri(dt: datetime) -> float:
    """Lahiri / Usha-Shashi ayanamsa (default, most widely used in India).

    Uses the Swiss Ephemeris published value when pyswisseph is available
    (the authoritative table: ~23.85° at J2000.0, 24.74° for 2000-01-01 12:00 UT).
    Otherwise falls back to a linear approximation (23.85° + 50.29"/yr).
    """
    try:
        import swisseph as swe

        jd = swe.julday(dt.year, dt.month, dt.day,
                        dt.hour + dt.minute / 60.0 + dt.second / 3600.0
                        + dt.microsecond / 3.6e9)
        return swe.get_ayanamsa_ut(jd)
    except (ImportError, AttributeError):
        pass

    # Linear precession approximation: 23.85° at J2000.0, ~50.29"/yr.
    T = (_to_jd(dt) - 2451545.0) / 36525.0
    return (23.85 + 50.29 / 3600.0 * T * 100.0) % 360.0


def _ayanamsa_ram_anushasana(dt: datetime) -> float:
    """Raman (Ramānujana) ayanamsa.

    Uses a slightly faster precession rate than Lahiri.
    """
    jd = _to_jd(dt)
    _T = (jd - 2451545.0) / 36525.0
    # Raman: ayanamsa = 20.0277 + 0.013042 * T_centuries * 36525 * ...
    # Simplified: at J2000 it's ~19.98°, advancing ~0.013°/year
    base = 19.978
    return (base + 0.013042 * (jd - 2451545.0)) % 360.0


def _ayanamsa_krishnamurti(dt: datetime) -> float:
    """Krishnamurti (KP) ayanamsa.

    KP ayanamsa is approximately 0.5°-0.7° ahead of Lahiri.
    """
    jd = _to_jd(dt)
    _T = (jd - 2451545.0) / 36525.0
    # At J2000: ~20.72°
    base = 20.72
    return (base + 0.013048 * (jd - 2451545.0)) % 360.0


def _ayanamsa_fagan_bradley(dt: datetime) -> float:
    """Fagan/Bradley ayanamsa (Western astrology tropical→sidereal).

    Based on the actual tropical year and precession.
    At J2000: ~20.38°.
    """
    jd = _to_jd(dt)
    _T = (jd - 2451545.0) / 36525.0
    base = 20.38
    return (base + 0.01397 * (jd - 2451545.0)) % 360.0


def _ayanamsa_yeshoda(dt: datetime) -> float:
    """Yeshoda (De Luce) ayanamsa.

    Based on the tropical year, Yeshoda's system is based on the actual
    sidereal year. At J2000: ~19.6°.
    """
    jd = _to_jd(dt)
    _T = (jd - 2451545.0) / 36525.0
    base = 19.61
    return (base + 0.01324 * (jd - 2451545.0)) % 360.0


def _ayanamsa_deluce(dt: datetime) -> float:
    """De Luce ayanamsa.

    Based on the sidereal year of 365.25636 days.
    At J2000: ~19.58°.
    """
    jd = _to_jd(dt)
    _T = (jd - 2451545.0) / 36525.0
    base = 19.58
    return (base + 0.01323 * (jd - 2451545.0)) % 360.0


def _ayanamsa_usha_shashi(dt: datetime) -> float:
    """Usha Shashi / J.N. Bhasin ayanamsa.

    Also known as the "Bhasin" system. At J2000: ~18.58°.
    """
    jd = _to_jd(dt)
    _T = (jd - 2451545.0) / 36525.0
    base = 18.58
    return (base + 0.01313 * (jd - 2451545.0)) % 360.0


# Mapping from name to function
_AYANAMSA_FUNCTIONS: dict[str, callable] = {
    "lahiri": _ayanamsa_lahiri,
    "rama": _ayanamsa_lahiri,  # alias
    "raman": _ayanamsa_ram_anushasana,
    "krishnamurti": _ayanamsa_krishnamurti,
    "kp": _ayanamsa_krishnamurti,  # alias
    "fagan": _ayanamsa_fagan_bradley,
    "fagan-bradley": _ayanamsa_fagan_bradley,
    "yeshoda": _ayanamsa_yeshoda,
    "deluce": _ayanamsa_deluce,
    "de-luce": _ayanamsa_deluce,
    "usha-shashi": _ayanamsa_usha_shashi,
    "jn_bhasin": _ayanamsa_usha_shashi,
    "bhasin": _ayanamsa_usha_shashi,
}

_VALID_AYANAMSA_NAMES = set(_AYANAMSA_FUNCTIONS.keys())


def _tropical(dt: datetime) -> float:
    return 0.0


def get_ayanamsa(name: str, dt: datetime) -> float:
    """Return the ayanamsa value in degrees for the named system.

    Args:
        name: One of the supported ayanamsa system names.
        dt: The datetime for which to calculate the ayanamsa.

    Returns:
        Ayanamsa value in degrees (0-360).

    Raises:
        ValueError: If the ayanamsa name is not recognised.
    """
    key = name.lower().strip().replace("-", "-").replace(" ", "_")
    if key == "tropical":
        return 0.0
    # Normalize common variants
    if key not in _AYANAMSA_FUNCTIONS:
        raise ValueError(
            f"Unknown ayanamsa system: {name!r}. "
            f"Valid options: {sorted(_VALID_AYANAMSA_NAMES)}"
        )
    return _AYANAMSA_FUNCTIONS[key](dt)


def list_ayanamsa_systems() -> list[str]:
    """Return the list of supported ayanamsa system names."""
    return sorted(_VALID_AYANAMSA_NAMES)
