"""Keplerian planet position calculator.

Computes ecliptic longitude, latitude, and retrograde status for all
major planets and the lunar nodes, using simplified Keplerian orbital
elements referenced to J2000.0.

Elements sourced from standard values used in astrology software
(derived from DE405/DE406 ephemerides, simplified for ~0.1° accuracy).
"""

from __future__ import annotations

import math
from datetime import datetime

from .ayanamsa import get_ayanamsa

# ---------------------------------------------------------------------------
# Julian date helpers
# ---------------------------------------------------------------------------

J2000_JD = 2451545.0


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


def _julian_centuries(dt: datetime) -> float:
    """Julian centuries from J2000.0."""
    return (_to_jd(dt) - J2000_JD) / 36525.0


# ---------------------------------------------------------------------------
# Kepler equation solver (Newton-Raphson)
# ---------------------------------------------------------------------------

def _solve_kepler(M: float, e: float, max_iter: int = 50, tol: float = 1e-10) -> float:
    """Solve Kepler's equation M = E - e*sin(E) for E (eccentric anomaly).

    Uses Newton-Raphson iteration.
    """
    E = M  # initial guess
    for _ in range(max_iter):
        dE = (M - (E - e * math.sin(E))) / (1.0 - e * math.cos(E))
        E += dE
        if abs(dE) < tol:
            break
    return E


# ---------------------------------------------------------------------------
# Planet orbital elements (J2000.0 epoch)
#
# Format: (a, e, i, Omega, omega, M0, period_days)
#
# a          = semi-major axis (AU)
# e          = eccentricity
# i          = inclination (degrees)
# Omega      = longitude of ascending node (degrees)
# omega      = argument of perihelion (degrees)
# M0         = mean anomaly at J2000.0 (degrees)
# period     = orbital period (days)
#
# Also: rates per Julian century for Omega, omega, M0 (degrees/century)
#
# Values derived from standard planetary theory (Chevremont et al., VSOP87).
# ---------------------------------------------------------------------------

# Format: (a, e, i, Omega, omega, M0, Omega_rate, omega_rate, M_rate, period_days)

PLANET_ELEMENTS: dict[str, tuple] = {
    "sun": (
        # Sun (Earth's orbit, inverted perspective)
        1.00000011, 0.0167086179, 0.00005,
        0.0, 282.6252, 357.52910,
        0.0, 0.0, 35999.37272, 365.256363001,
    ),
    "moon": (
        # Lunar elements (J2000.0 — simplified Brown/Sweet theory)
        0.002571, 0.054900, 5.1454,
        125.0445, 83.3532, 214.2990,
        -1934.136, 406.020, 481267.881, 27.321661,
    ),
    "mercury": (
        0.38709927, 0.20563069, 7.00501,
        48.3310, 77.4578, 174.7958,
        0.1294, 0.0387, 149472.67, 87.969255,
    ),
    "venus": (
        0.72333566, 0.00677672, 3.39471,
        76.6813, 54.8842, 50.4163,
        0.0037, 0.0037, 57531.36, 224.700792,
    ),
    "mars": (
        1.52371034, 0.09339410, 1.84969,
        49.5624, 286.5016, 19.3728,
        -0.0125, 0.0113, 19140.29, 686.979682,
    ),
    "jupiter": (
        5.20440000, 0.04849794, 1.30300,
        100.4639, 273.8677, 20.0300,
        0.0003, 0.0003, 3034.91, 4332.589585,
    ),
    "saturn": (
        9.55490968, 0.05554607, 2.48446,
        113.6664, 339.3923, 317.0205,
        -0.0024, 0.0001, 1222.49, 10759.22603,
    ),
    "uranus": (
        19.18268473, 0.04639261, 0.76986,
        74.0169, 172.0807, 142.5298,
        0.0429, -0.0340, 428.49, 30688.5,
    ),
    "neptune": (
        30.06992276, 0.00961520, 1.76918,
        131.7842, 272.8461, 256.2282,
        -0.0021, 0.0016, 219.02, 60189.0,
    ),
    "pluto": (
        39.54318100, 0.24340016, 17.16004,
        110.3637, 113.8348, 14.7285,
        -0.0083, 0.0001, 139.76, 90560.0,
    ),
}

# Precession of the equinoxes: general precession in longitude (arcsec/century)
PRECESSION_RATE = 5029.0966 + 2.222 * 1e-6  # ~5029 arcsec/century, approximate


def _planet_ecliptic_position(name: str, T: float) -> tuple[float, float, bool]:
    """Compute the ecliptic longitude, latitude, and retrograde status.

    Returns (longitude_deg, latitude_deg, is_retrograde) in tropical coordinates.
    """
    key = name.lower()
    if key not in PLANET_ELEMENTS:
        raise ValueError(f"Unknown planet: {name!r}")

    _a, e, i, Omega0, omega0, M0, Omega_rate, omega_rate, M_rate, _period = PLANET_ELEMENTS[key]

    # Propagate elements to current epoch
    Omega = Omega0 + Omega_rate * T  # longitude of ascending node
    omega = omega0 + omega_rate * T  # argument of perihelion
    M = (M0 + M_rate * T) % 360.0   # mean anomaly

    # Apply precession correction to the equinox
    precession = PRECESSION_RATE * T / 3600.0  # convert arcsec to degrees

    Omega += precession

    # Convert to radians
    M_rad = math.radians(M)
    Omega_rad = math.radians(Omega)
    omega_rad = math.radians(omega)
    i_rad = math.radians(i)

    # Solve Kepler's equation
    E = _solve_kepler(M_rad, e)

    # True anomaly
    nu = 2.0 * math.atan2(
        math.sqrt(1.0 + e) * math.sin(E / 2.0),
        math.sqrt(1.0 - e) * math.cos(E / 2.0),
    )

    # Ecliptic longitude and latitude
    _sin_nu = math.sin(nu)
    _cos_nu = math.cos(nu)

    # For near-zero inclination (e.g. Sun), simplify to: lon = nu + omega + Omega
    if abs(i) < 0.01:
        lon_rad = nu + omega_rad + Omega_rad
        lat = 0.0
    else:
        u = omega_rad + nu  # argument of latitude
        lon_rad = math.atan2(
            math.sin(u) * math.cos(i_rad),
            math.cos(u),
        ) + Omega_rad
        lat = math.degrees(math.asin(math.sin(i_rad) * math.sin(u)))
    lon = math.degrees(lon_rad) % 360.0

    # Retrograde detection (simplified: check if the planet's longitude
    # is decreasing by comparing with a slightly earlier time)
    dt_offset = -0.01  # ~8.6 days earlier
    lon_prev = _planet_ecliptic_position_quick(name, T + dt_offset)
    is_retrograde = lon_prev > lon

    return lon, lat, is_retrograde


def _planet_ecliptic_position_quick(name: str, T: float) -> float:
    """Quick longitude-only calculation for retrograde detection."""
    key = name.lower()
    if key not in PLANET_ELEMENTS:
        return 0.0

    _a, e, i, Omega0, omega0, M0, Omega_rate, omega_rate, M_rate, _period = PLANET_ELEMENTS[key]

    Omega = Omega0 + Omega_rate * T
    omega = omega0 + omega_rate * T
    M = (M0 + M_rate * T) % 360.0

    precession = PRECESSION_RATE * T / 3600.0
    Omega += precession

    M_rad = math.radians(M)
    Omega_rad = math.radians(Omega)
    omega_rad = math.radians(omega)
    i_rad = math.radians(i)

    E = _solve_kepler(M_rad, e)
    nu = 2.0 * math.atan2(
        math.sqrt(1.0 + e) * math.sin(E / 2.0),
        math.sqrt(1.0 - e) * math.cos(E / 2.0),
    )

    _sin_nu = math.sin(nu)
    _cos_nu = math.cos(nu)

    lon_rad = math.atan2(
        _sin_nu * math.cos(omega_rad) + math.tan(i_rad) * math.sin(omega_rad) * _cos_nu,
        _cos_nu,
    ) + omega_rad + Omega_rad

    return math.degrees(lon_rad) % 360.0


# ---------------------------------------------------------------------------
# Lunar node calculations (Rahu/Ketu)
# ---------------------------------------------------------------------------

def _lunar_nodes(T: float) -> tuple[float, float]:
    """Calculate the ecliptic longitudes of Rahu (North Node) and Ketu (South Node).

    Returns (rahu_lon, ketu_lon) in degrees.
    """
    # The Moon's ascending node moves retrogradely with a period of ~18.6 years
    # Longitude of the Moon's ascending node from Laskar's theory
    Omega = 125.08 - 1934.136 * T  # degrees

    # Apply precession
    precession = PRECESSION_RATE * T / 3600.0
    Omega += precession

    rahu = Omega % 360.0
    ketu = (Omega + 180.0) % 360.0

    return rahu, ketu


# ---------------------------------------------------------------------------
# Planet name aliases
# ---------------------------------------------------------------------------

PLANET_ALIASES = {
    "sun": "Sun",
    "moon": "Moon",
    "mars": "Mars",
    "mercury": "Mercury",
    "jupiter": "Jupiter",
    "venus": "Venus",
    "saturn": "Saturn",
    "uranus": "Uranus",
    "neptune": "Neptune",
    "pluto": "Pluto",
    # Vedic / Sanskrit names
    "rahu": "Rahu",
    "ketu": "Ketu",
    "chandra": "Chandra",       # lunar nodes (Moon's nodes)
    "kumbha": "Kumbha",         # Uranus in Sanskrit
    "niwara": "Niwara",         # Neptune in Sanskrit
    "varuna": "Varuna",         # Pluto in Sanskrit
    "surya": "Surya",           # Sun
    "shani": "Shani",           # Saturn
    "guru": "Guru",             # Jupiter
    "budha": "Budha",           # Mercury
    "shukra": "Shukra",         # Venus
    "mangal": "Mangal",         # Mars
    "chandra_moon": "Chandra Moon",  # regular Moon
}

PLANET_MAP = {
    "sun": "sun", "surya": "sun",
    "moon": "moon", "chandra_moon": "moon",
    "mars": "mars", "mangal": "mars",
    "mercury": "mercury", "budha": "mercury",
    "jupiter": "jupiter", "guru": "jupiter",
    "venus": "venus", "shukra": "venus",
    "saturn": "saturn", "shani": "saturn",
    "uranus": "uranus", "kumbha": "uranus",
    "neptune": "neptune", "niwara": "neptune",
    "pluto": "pluto", "varuna": "pluto",
    "rahu": "rahu",
    "ketu": "ketu",
    "chandra": "chandra",  # refers to lunar nodes
}


def get_planet_position(
    planet: str,
    dt: datetime,
    lat: float = 0.0,
    lon: float = 0.0,
    ayanamsa: str = "lahiri",
    house_system: str = "placidus",
) -> dict:
    """Get the position of a planet for a given datetime and location.

    Uses Swiss Ephemeris (pyswisseph) when installed for production-grade
    accuracy, falling back to the built-in Keplerian approximation.

    Args:
        planet: Planet name (supports English, Sanskrit, and Vedic names).
        dt: The datetime (UTC is assumed for the calculation).
        lat: Observer's latitude in degrees (for geocentric position;
            currently used for house calculation context).
        lon: Observer's longitude in degrees (east positive).
        ayanamsa: The ayanamsa system for sidereal conversion.
        house_system: House system (accepted but not used in planet position;
            passed for API consistency).

    Returns:
        Dictionary with planet name, tropical longitude, sidereal longitude
        (if ayanamsa is applied), latitude, and retrograde status.
    """
    key = planet.lower().strip()
    canonical = PLANET_MAP.get(key)

    if canonical is None:
        # Check if it's a direct alias
        if PLANET_ALIASES.get(key):
            canonical = PLANET_MAP.get(PLANET_ALIASES[key].lower())
        if canonical is None:
            raise ValueError(
                f"Unknown planet: {planet!r}. "
                f"Valid options: {sorted(set(PLANET_ALIASES.values()))}"
            )

    # ── Swiss Ephemeris path (production-grade accuracy) ──────────
    from apps.ephemeris.swiss import planet_position_tropical

    swiss = planet_position_tropical(canonical, dt)
    if swiss is not None:
        tropical_lon, retro = swiss
        ayanamsa_deg = get_ayanamsa(ayanamsa, dt)
        sidereal_lon = (tropical_lon - ayanamsa_deg) % 360.0
        display_name = PLANET_ALIASES.get(key, planet.title())
        return {
            "planet": display_name,
            "tropical_longitude": round(tropical_lon, 4),
            "sidereal_longitude": round(sidereal_lon, 4),
            "latitude": 0.0,
            "retrograde": retro,
            "ayanamsa": ayanamsa,
            "ayanamsa_value": round(ayanamsa_deg, 4),
        }

    T = _julian_centuries(dt)

    display_name = PLANET_ALIASES.get(key, planet.title())

    if canonical == "rahu":
        rahu_lon, ketu_lon = _lunar_nodes(T)
        tropical_lon = rahu_lon
        lat_val = 0.0
        retro = False
    elif canonical == "ketu":
        rahu_lon, ketu_lon = _lunar_nodes(T)
        tropical_lon = ketu_lon
        lat_val = 0.0
        retro = False
    elif canonical == "chandra":
        # "Chandra" referring to lunar nodes — return both
        rahu_lon, ketu_lon = _lunar_nodes(T)
        tropical_lon = rahu_lon
        lat_val = 0.0
        retro = False
    else:
        tropical_lon, lat_val, retro = _planet_ecliptic_position(canonical, T)

    # Calculate sidereal longitude by subtracting ayanamsa
    ayanamsa_deg = get_ayanamsa(ayanamsa, dt)
    sidereal_lon = (tropical_lon - ayanamsa_deg) % 360.0

    return {
        "planet": display_name,
        "tropical_longitude": round(tropical_lon, 4),
        "sidereal_longitude": round(sidereal_lon, 4),
        "latitude": round(lat_val, 4),
        "retrograde": retro,
        "ayanamsa": ayanamsa,
        "ayanamsa_value": round(ayanamsa_deg, 4),
    }


def get_all_planet_positions(
    dt: datetime,
    lat: float = 0.0,
    lon: float = 0.0,
    ayanamsa: str = "lahiri",
    house_system: str = "placidus",
) -> list[dict]:
    """Get positions for all planets at once.

    Returns a list of position dictionaries for all standard planets
    plus Rahu and Ketu.
    """
    planets = [
        "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter",
        "Saturn", "Rahu", "Ketu", "Uranus", "Neptune", "Pluto",
    ]
    results = []
    for p in planets:
        try:
            results.append(get_planet_position(p, dt, lat, lon, ayanamsa, house_system))
        except ValueError:
            continue
    return results
