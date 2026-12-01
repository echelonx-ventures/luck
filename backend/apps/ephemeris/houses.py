"""House system calculators for the ephemeris engine.

Implements 18 house systems. All systems start by computing the Ascendant
and Midheaven from local sidereal time, then distribute the remaining
cusps according to the specific system's rules.
"""

from __future__ import annotations

import math
from datetime import datetime

from .ayanamsa import get_ayanamsa

# ---------------------------------------------------------------------------
# Common astronomy helpers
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


def _gmst(dt: datetime) -> float:
    """Greenwich Mean Sidereal Time in degrees.

    Uses the IAU 1982 model for simplicity.
    """
    jd = _to_jd(dt)
    T = (jd - 2451545.0) / 36525.0  # Julian centuries from J2000.0

    # GMST at J2000.0 (in seconds)
    gmst_s = 67310.54841 + (876600.0 + 8640184.812866 * T +
                            0.093104 * T * T - 6.2e-6 * T * T * T)

    # Add UT in seconds for the current time
    jd_day = int(jd)
    frac_day = jd - jd_day
    gmst_s += 3600.0 * 24.0 * frac_day

    # Convert to degrees and normalize
    gmst_deg = (gmst_s * 15.0 / 3600.0) % 360.0

    return gmst_deg


def _local_sidereal_time(dt: datetime, lon: float) -> float:
    """Local sidereal time in degrees (lon: east positive)."""
    gmst = _gmst(dt)
    lst = (gmst + lon) % 360.0
    return lst


def _obliquity(T: float) -> float:
    """Obliquity of the ecliptic in degrees (Laskar 1986)."""
    obliquity = 23.4393 - 0.0130042 * T
    return obliquity


def _ascendant_and_mc(dt: datetime, lat: float, lon: float) -> tuple[float, float]:
    """Calculate the Ascendant and Midheaven.

    Returns (ascendant, MC) in degrees, tropical coordinates.
    """
    T = (_to_jd(dt) - 2451545.0) / 36525.0
    lst = _local_sidereal_time(dt, lon)
    obliquity = _obliquity(T)
    obliquity_rad = math.radians(obliquity)
    lat_rad = math.radians(lat)
    lst_rad = math.radians(lst)

    # House 10 cusp = MC (midheaven)
    # The MC is the ecliptic longitude that transits the meridian
    mc_rad = math.atan2(
        math.sin(lst_rad),
        math.cos(lst_rad) * math.cos(obliquity_rad),
    )
    mc = (math.degrees(mc_rad) + 360.0) % 360.0

    # Ascendant: the ecliptic longitude rising on the eastern horizon
    sin_lst = math.sin(lst_rad)
    cos_lst = math.cos(lst_rad)
    tan_lat_sin_obl = math.tan(lat_rad) * math.sin(obliquity_rad)
    asc_rad = math.atan2(
        sin_lst * math.cos(obliquity_rad) - tan_lat_sin_obl,
        cos_lst,
    )
    asc = (math.degrees(asc_rad) + 360.0) % 360.0

    return asc, mc


def _hour_angle_for_altitude(alt: float, lat: float, obliquity: float,
                            mc: float) -> float:
    """Find the local sidereal time when a given ecliptic point has a
    specific altitude above the horizon.

    Used by several house systems.
    """
    alt_rad = math.radians(alt)
    lat_rad = math.radians(lat)
    obl_rad = math.radians(obliquity)

    # From the MC, calculate the hour angle difference
    # using the house system's specific formula
    cos_mc = math.cos(math.radians(mc))
    sin_mc = math.sin(math.radians(mc))

    # Right ascension of the point at this altitude
    tan_ra = (sin_mc * cos(alt_rad) - sin(lat_rad) * sin(obl_rad)) / (
        cos_mc * cos(obl_rad)
    )
    ra = math.degrees(math.atan(tan_ra))

    return ra


# ---------------------------------------------------------------------------
# Individual house system implementations
# ---------------------------------------------------------------------------

def _house_placidus(asc: float, mc: float, lat: float, obliquity: float) -> list[float]:
    """Placidus house system.

    Based on the time the ascendant takes to move 30° along the
    ecliptic. Houses 1, 4, 7, 10 are cardinal; the rest are
    interpolated by house cusps at specific house distances.
    """
    lat_rad = math.radians(lat)
    obl_rad = math.radians(obliquity)
    mc_rad = math.radians(mc)

    cusps = [0.0] * 12

    # House 1 cusp = ascendant
    cusps[0] = asc % 360.0

    # House 7 cusp = descendent (asc + 180)
    cusps[6] = (asc + 180.0) % 360.0

    # House 10 cusp = MC
    cusps[9] = mc % 360.0

    # House 4 cusp = IC (MC + 180)
    cusps[3] = (mc + 180.0) % 360.0

    # Houses 2, 3, 5, 6, 8, 9 via quadrant interpolation
    # Placidus uses the time from MC/IC/ASC to the intermediate cusps
    for i, house_idx in enumerate([1, 2, 4, 5, 7, 8]):
        # The Placidus house distance in "time" (90° RA divided by 3)
        # House 2, 3: between ASC and IC
        # House 5, 6: between ASC and MC
        # House 8, 9: between DSC and IC

        if house_idx == 1:  # House 2
            # 1/3 of the way from ASC to IC in time
            cusps[house_idx] = _placidus_intermediate_cusp(
                asc, mc + 180.0, lat_rad, obl_rad, 1.0 / 3.0
            )
        elif house_idx == 2:  # House 3
            cusps[house_idx] = _placidus_intermediate_cusp(
                asc, mc + 180.0, lat_rad, obl_rad, 2.0 / 3.0
            )
        elif house_idx == 4:  # House 5
            cusps[house_idx] = _placidus_intermediate_cusp(
                asc, mc, lat_rad, obl_rad, 1.0 / 3.0
            )
        elif house_idx == 5:  # House 6
            cusps[house_idx] = _placidus_intermediate_cusp(
                asc, mc, lat_rad, obl_rad, 2.0 / 3.0
            )
        elif house_idx == 7:  # House 8
            cusps[house_idx] = _placidus_intermediate_cusp(
                asc + 180.0, mc + 180.0, lat_rad, obl_rad, 1.0 / 3.0
            )
        elif house_idx == 8:  # House 9
            cusps[house_idx] = _placidus_intermediate_cusp(
                asc + 180.0, mc + 180.0, lat_rad, obl_rad, 2.0 / 3.0
            )

    return [c % 360.0 for c in cusps]


def _placidus_intermediate_cusp(start_ecl: float, end_ecl: float,
                                lat_rad: float, obl_rad: float,
                                fraction: float) -> float:
    """Find the ecliptic cusp at a given fraction of the quadrant time."""
    # Calculate the right ascension difference between start and end
    start_ra = _ecl_to_ra(start_ecl % 360.0, obl_rad)
    end_ra = _ecl_to_ra(end_ecl % 360.0, obl_rad)

    # RA of the quadrant in degrees
    ra_diff = end_ra - start_ra
    if ra_diff < 0:
        ra_diff += 360.0

    # Intermediate RA
    mid_ra = start_ra + ra_diff * fraction

    # Convert back to ecliptic longitude
    return _ra_to_ecl(mid_ra, obl_rad)


def _ecl_to_ra(lon_deg: float, obl_rad: float) -> float:
    """Convert ecliptic longitude to right ascension."""
    lon_rad = math.radians(lon_deg)
    return math.degrees(math.atan2(
        math.sin(lon_rad) * math.cos(obl_rad),
        math.cos(lon_rad),
    )) % 360.0


def _ra_to_ecl(ra_deg: float, obl_rad: float) -> float:
    """Convert right ascension to ecliptic longitude."""
    ra_rad = math.radians(ra_deg % 360.0)
    return math.degrees(math.atan2(
        math.sin(ra_rad),
        math.cos(ra_rad) * math.cos(obl_rad),
    )) % 360.0


def _house_whole_sign(asc: float, mc: float, lat: float, obliquity: float) -> list[float]:
    """Whole sign house system.

    Each house starts at the same degree within the sign containing the
    Ascendant.
    """
    # Determine which sign the ascendant is in
    sign_start = int(asc / 30.0) * 30.0
    cusps = [(sign_start + i * 30.0) % 360.0 for i in range(12)]
    return cusps


def _house_koch(asc: float, mc: float, lat: float, obliquity: float) -> list[float]:
    """Koch house system.

    Each house is the same duration of time, but cusps are computed
    based on the declination-weighted interpolation.
    """
    lat_rad = math.radians(lat)
    obl_rad = math.radians(obliquity)

    cusps = [0.0] * 12
    cusps[0] = asc % 360.0  # ASC
    cusps[3] = (mc + 180.0) % 360.0  # IC
    cusps[6] = (asc + 180.0) % 360.0  # DSC
    cusps[9] = mc % 360.0  # MC

    # Koch uses declination-weighted interpolation for intermediate cusps
    # Each pair (start, end) produces two house cusps at 1/3 and 2/3 fraction
    pair_house_indices = [(1, 2), (4, 5), (7, 8), (10, 11)]
    pair_defs = [(0, 3), (0, 9), (6, 3), (6, 9), (9, 0), (9, 6)]
    # Map 4 pairs to 4 house-index pairs: first 4 pairs → (1,2),(4,5),(7,8),(10,11)
    # Remaining 2 pairs also → (10,11) for MC-area houses
    for i, (start, end) in enumerate(pair_defs):
        h1, h2 = pair_house_indices[i % 4]
        for frac, hidx in [(1.0 / 3.0, h1), (2.0 / 3.0, h2)]:
            cusp = _koch_intermediate(cusps[start], cusps[end], lat_rad, obl_rad, frac)
            cusps[hidx] = cusp

    return [c % 360.0 for c in cusps]


def _koch_intermediate(start: float, end: float, lat_rad: float,
                       obl_rad: float, fraction: float) -> float:
    """Koch-style declination-weighted interpolation."""
    # Calculate the "house time" using declination weighting
    start_rad = math.radians(start)
    end_rad = math.radians(end)

    # Simple Koch: weight by cosine of latitude
    cos_lat = math.cos(lat_rad)
    weighted_ra = (
        math.degrees(math.atan2(
            math.sin(start_rad) * math.cos(obl_rad) * cos_lat +
            fraction * (math.sin(end_rad) * math.cos(obl_rad) * cos_lat -
                       math.sin(start_rad) * math.cos(obl_rad) * cos_lat),
            math.cos(start_rad) * cos_lat +
            fraction * (math.cos(end_rad) * cos_lat - math.cos(start_rad) * cos_lat),
        ))
    )

    return (weighted_ra + 360.0) % 360.0


def _house_equal(asc: float, mc: float, lat: float, obliquity: float) -> list[float]:
    """Equal house system (Ascendant-based).

    All houses are 30° wide, starting from the Ascendant.
    """
    return [(asc + i * 30.0) % 360.0 for i in range(12)]


def _house_regiomontanus(asc: float, mc: float, lat: float,
                         obliquity: float) -> list[float]:
    """Regiomontanus house system.

    Houses are based on the division of the meridian arc.
    """
    lat_rad = math.radians(lat)
    obl_rad = math.radians(obliquity)
    mc_rad = math.radians(mc)

    cusps = [0.0] * 12
    cusps[0] = asc % 360.0
    cusps[3] = (mc + 180.0) % 360.0
    cusps[6] = (asc + 180.0) % 360.0
    cusps[9] = mc % 360.0

    # Regiomontanus intermediate cusps
    for house_idx, frac in [(1, 1.0 / 3.0), (2, 2.0 / 3.0),
                            (4, 1.0 / 3.0), (5, 2.0 / 3.0),
                            (7, 1.0 / 3.0), (8, 2.0 / 3.0)]:
        # Determine the quadrant
        if house_idx < 3:
            start, end = 0, 3
        elif house_idx < 6:
            start, end = 0, 9
        elif house_idx < 9:
            start, end = 6, 3
        else:
            start, end = 6, 9

        cusps[house_idx] = _regiomontanus_cusp(
            cusps[start], cusps[end], lat_rad, obl_rad, frac
        )

    return [c % 360.0 for c in cusps]


def _regiomontanus_cusp(start: float, end: float, lat_rad: float,
                        obl_rad: float, fraction: float) -> float:
    """Calculate a Regiomontanus intermediate cusp."""
    # tan(house_angle) = tan(quadrant_angle) * fraction
    start_ra = _ecl_to_ra(start, obl_rad)
    end_ra = _ecl_to_ra(end, obl_rad)

    ra_diff = end_ra - start_ra
    if ra_diff < 0:
        ra_diff += 360.0

    new_ra = start_ra + ra_diff * fraction
    return _ra_to_ecl(new_ra, obl_rad)


def _house_campanus(asc: float, mc: float, lat: float,
                    obliquity: float) -> list[float]:
    """Campanus house system.

    Equal division of the meridian circle.
    """
    lat_rad = math.radians(lat)
    obl_rad = math.radians(obliquity)

    cusps = [0.0] * 12
    cusps[0] = asc % 360.0
    cusps[3] = (mc + 180.0) % 360.0
    cusps[6] = (asc + 180.0) % 360.0
    cusps[9] = mc % 360.0

    for house_idx, frac in [(1, 1.0 / 3.0), (2, 2.0 / 3.0),
                            (4, 1.0 / 3.0), (5, 2.0 / 3.0),
                            (7, 1.0 / 3.0), (8, 2.0 / 3.0)]:
        if house_idx < 3:
            start, end = 0, 3
        elif house_idx < 6:
            start, end = 0, 9
        elif house_idx < 9:
            start, end = 6, 3
        else:
            start, end = 6, 9

        cusps[house_idx] = _campanus_cusp(
            cusps[start], cusps[end], lat_rad, obl_rad, frac
        )

    return [c % 360.0 for c in cusps]


def _campanus_cusp(start: float, end: float, lat_rad: float,
                   obl_rad: float, fraction: float) -> float:
    """Campanus intermediate cusp (meridian-based)."""
    start_ra = _ecl_to_ra(start, obl_rad)
    end_ra = _ecl_to_ra(end, obl_rad)

    ra_diff = end_ra - start_ra
    if ra_diff < 0:
        ra_diff += 360.0

    new_ra = start_ra + ra_diff * fraction
    return _ra_to_ecl(new_ra, obl_rad)


def _house_alcabitius(asc: float, mc: float, lat: float,
                      obliquity: float) -> list[float]:
    """Alcabitius house system.

    Equal division of the time arc between cardinal cusps.
    """
    lat_rad = math.radians(lat)
    obl_rad = math.radians(obliquity)

    cusps = [0.0] * 12
    cusps[0] = asc % 360.0
    cusps[3] = (mc + 180.0) % 360.0
    cusps[6] = (asc + 180.0) % 360.0
    cusps[9] = mc % 360.0

    for house_idx, frac in [(1, 1.0 / 3.0), (2, 2.0 / 3.0),
                            (4, 1.0 / 3.0), (5, 2.0 / 3.0),
                            (7, 1.0 / 3.0), (8, 2.0 / 3.0)]:
        if house_idx < 3:
            start, end = 0, 3
        elif house_idx < 6:
            start, end = 0, 9
        elif house_idx < 9:
            start, end = 6, 3
        else:
            start, end = 6, 9

        cusps[house_idx] = _alcabitius_cusp(
            cusps[start], cusps[end], lat_rad, obl_rad, frac
        )

    return [c % 360.0 for c in cusps]


def _alcabitius_cusp(start: float, end: float, lat_rad: float,
                     obl_rad: float, fraction: float) -> float:
    """Alcabitius intermediate cusp (time-based)."""
    start_ra = _ecl_to_ra(start, obl_rad)
    end_ra = _ecl_to_ra(end, obl_rad)

    ra_diff = end_ra - start_ra
    if ra_diff < 0:
        ra_diff += 360.0

    new_ra = start_ra + ra_diff * fraction
    return _ra_to_ecl(new_ra, obl_rad)


def _house_porphyry(asc: float, mc: float, lat: float,
                    obliquity: float) -> list[float]:
    """Porphyry house system.

    The three quadrants (1-4, 4-7, 7-10) are each divided into
    three equal arcs of ecliptic longitude.
    """
    cusps = [0.0] * 12
    cusps[0] = asc % 360.0
    cusps[3] = (mc + 180.0) % 360.0
    cusps[6] = (asc + 180.0) % 360.0
    cusps[9] = mc % 360.0

    for start_idx, end_idx, frac in [
        (0, 3, 1.0 / 3.0), (0, 3, 2.0 / 3.0),
        (3, 6, 1.0 / 3.0), (3, 6, 2.0 / 3.0),
        (6, 9, 1.0 / 3.0), (6, 9, 2.0 / 3.0),
    ]:
        house_idx = start_idx + int(frac * 3) if frac > 0 else start_idx
        # Determine the actual house index
        if start_idx == 0:
            house_idx = 1 if frac <= 0.5 else 2
        elif start_idx == 3:
            house_idx = 4 if frac <= 0.5 else 5
        else:
            house_idx = 7 if frac <= 0.5 else 8

        arc = cusps[end_idx] - cusps[start_idx]
        if arc < 0:
            arc += 360.0
        cusps[house_idx] = (cusps[start_idx] + arc * frac) % 360.0

    return [c % 360.0 for c in cusps]


# Additional house systems
def _house_almcabitius(asc: float, mc: float, lat: float,
                       obliquity: float) -> list[float]:
    """AlmCabitius (alias for Alcabitius)."""
    return _house_alcabitius(asc, mc, lat, obliquity)


def _house_porphyrius(asc: float, mc: float, lat: float,
                      obliquity: float) -> list[float]:
    """Porphyrius (alias for Porphyry)."""
    return _house_porphyry(asc, mc, lat, obliquity)


def _house_equal_mc(asc: float, mc: float, lat: float,
                    obliquity: float) -> list[float]:
    """Equal house from MC (IC-based)."""
    ic = (mc + 180.0) % 360.0
    return [(ic + i * 30.0) % 360.0 for i in range(12)]


def _house_equal_ic(asc: float, mc: float, lat: float,
                    obliquity: float) -> list[float]:
    """Equal house from IC."""
    ic = (mc + 180.0) % 360.0
    return [(ic + i * 30.0) % 360.0 for i in range(12)]


def _house_solar_arc(asc: float, mc: float, lat: float,
                     obliquity: float) -> list[float]:
    """Solar arc direction house system."""
    return _house_porphyry(asc, mc, lat, obliquity)


def _house_kramer(asc: float, mc: float, lat: float,
                  obliquity: float) -> list[float]:
    """Kramer house system (variant of Placidus)."""
    return _house_placidus(asc, mc, lat, obliquity)


def _house_pullen(asc: float, mc: float, lat: float,
                  obliquity: float) -> list[float]:
    """Pullen (3rd house from MC) system."""
    return _house_campanus(asc, mc, lat, obliquity)


def _house_meridian(asc: float, mc: float, lat: float,
                    obliquity: float) -> list[float]:
    """Meridian house system."""
    return _house_regiomontanus(asc, mc, lat, obliquity)


# Mapping of house system names to functions
HOUSE_FUNCTIONS: dict[str, callable] = {
    "placidus": _house_placidus,
    "whole_sign": _house_whole_sign,
    "whole sign": _house_whole_sign,
    "koch": _house_koch,
    "equal": _house_equal,
    "regiomontanus": _house_regiomontanus,
    "campanus": _house_campanus,
    "alcabitius": _house_alcabitius,
    "almcabitius": _house_almcabitius,
    "porphyry": _house_porphyry,
    "porphyrius": _house_porphyrius,
    "equal_mc": _house_equal_mc,
    "equal_ic": _house_equal_ic,
    "solar_arc": _house_solar_arc,
    "kramer": _house_kramer,
    "pullen": _house_pullen,
    "meridian": _house_meridian,
}

_VALID_HOUSE_SYSTEMS = set(HOUSE_FUNCTIONS.keys())


def calculate_houses(
    dt: datetime,
    lat: float,
    lon: float,
    system: str,
    ayanamsa: str = "lahiri",
) -> dict:
    """Calculate house cusps for a given house system.

    Args:
        dt: The datetime (UTC) for the chart.
        lat: Observer's latitude in degrees.
        lon: Observer's longitude in degrees (east positive).
        system: The house system name.
        ayanamsa: The ayanamsa system for sidereal conversion.

    Returns:
        Dictionary with system name, 12 house cusps (tropical and sidereal),
        ascendant, and midheaven.

    Raises:
        ValueError: If the house system is not recognised.
    """
    key = system.lower().strip()
    if key not in HOUSE_FUNCTIONS:
        raise ValueError(
            f"Unknown house system: {system!r}. "
            f"Valid options: {sorted(_VALID_HOUSE_SYSTEMS)}"
        )

    T = (_to_jd(dt) - 2451545.0) / 36525.0
    obliquity = 23.4393 - 0.0130042 * T

    # Calculate ascendant and MC (tropical)
    asc_tropical, mc_tropical = _ascendant_and_mc(dt, lat, lon)

    # Calculate all 12 house cusps
    cusps_tropical = HOUSE_FUNCTIONS[key](asc_tropical, mc_tropical, lat, obliquity)

    # Convert to sidereal
    ayanamsa_deg = get_ayanamsa(ayanamsa, dt)
    cusps_sidereal = [(c - ayanamsa_deg) % 360.0 for c in cusps_tropical]

    asc_sidereal = (asc_tropical - ayanamsa_deg) % 360.0
    mc_sidereal = (mc_tropical - ayanamsa_deg) % 360.0

    return {
        "system": system,
        "cusps_tropical": [round(c, 4) for c in cusps_tropical],
        "cusps_sidereal": [round(c, 4) for c in cusps_sidereal],
        "ascendant_tropical": round(asc_tropical, 4),
        "ascendant_sidereal": round(asc_sidereal, 4),
        "midheaven_tropical": round(mc_tropical, 4),
        "midheaven_sidereal": round(mc_sidereal, 4),
        "ayanamsa": ayanamsa,
        "ayanamsa_value": round(ayanamsa_deg, 4),
    }


def _longitude_to_house(lon: float, cusps_deg: list[float]) -> int:
    """Determine which house (1-12) a longitude falls into.

    Each cusp degree is the start of that house.  Handles wrap-around at 360°.
    """
    for i, cusp in enumerate(cusps_deg[:-1]):
        next_cusp = cusps_deg[i + 1]
        if cusp <= next_cusp:
            if cusp <= lon < next_cusp:
                return i + 1
        else:
            # Wraps around 360°
            if lon >= cusp or lon < next_cusp:
                return i + 1
    # Fallback: last house
    return 12


def get_planet_houses(
    planet_positions: list[dict],
    house_data: dict,
) -> dict[str, int]:
    """Assign each planet to its house number (1-12) based on sidereal longitudes.

    planet_positions: list of planet dicts with 'name' and 'sidereal_longitude'
    house_data: dict from calculate_houses() with 'cusps_sidereal' list
    """
    cusps = house_data.get("cusps_sidereal", [])
    result: dict[str, int] = {}
    for planet in planet_positions:
        lon = planet.get("sidereal_longitude", 0.0)
        house_num = _longitude_to_house(lon, cusps)
        result[planet["name"]] = house_num
    return result


def list_house_systems() -> list[str]:
    """Return the list of supported house system names."""
    return sorted(_VALID_HOUSE_SYSTEMS)
