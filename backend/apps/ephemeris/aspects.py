"""Aspect calculator for the ephemeris engine.

Detects major and minor aspects between pairs of planets based on
their ecliptic longitudes.
"""

from __future__ import annotations

import math

# Standard major aspects
MAJOR_ASPECTS = [
    (0.0, "Conjunction"),
    (60.0, "Sextile"),
    (72.0, "Quintile"),
    (90.0, "Square"),
    (120.0, "Trine"),
    (144.0, "Biquintile"),
    (150.0, "Quincunx"),
    (180.0, "Opposition"),
]

# Minor aspects
MINOR_ASPECTS = [
    (15.0, "Semi-sextile"),
    (30.0, "Semi-square"),
    (45.0, "Semi-square"),  # alternate name for 45
    (51.43, "Septile"),
    (80.0, "Bi-quintile variant"),  # rarely used
    (108.0, "Bi-quintile"),
    (135.0, "Sesquiquadrate"),
    (165.0, "Contraspect"),
]

# Combined aspect definitions: (angle, name)
ALL_ASPECTS = MAJOR_ASPECTS + MINOR_ASPECTS

ASPECT_ANGLE_MAP: dict[float, str] = {a[0]: a[1] for a in ALL_ASPECTS}


def get_aspect_name(angle: float) -> str:
    """Return the aspect name for a given angle in degrees.

    Matches to the closest known aspect angle.
    """
    angle = angle % 360.0  # keep full circle
    if angle > 180.0:
        angle = 360.0 - angle
    # handle edge: 180 → exactly 180 (mod 360 → 180, then 360-180 = 180)
    # handle 0 → 0
    closest_angle = min(ALL_ASPECTS, key=lambda a: abs(angle - a[0]))
    if abs(angle - closest_angle[0]) < 0.5:
        return closest_angle[1]
    return f"{angle:.1f}°"


def _normalize_angle_diff(a: float, b: float) -> float:
    """Return the smallest angular difference between two ecliptic longitudes.

    Returns a value in [0, 180].
    """
    diff = abs(a - b) % 360.0
    if diff > 180.0:
        diff = 360.0 - diff
    return diff


def calculate_aspects(
    planets: list[dict],
    orb: float = 8.0,
    include_minor: bool = False,
) -> list[dict]:
    """Calculate aspects between all pairs of planets.

    Args:
        planets: List of planet position dicts (each must have
            "planet" and "tropical_longitude" or "sidereal_longitude").
        orb: Maximum orb (tolerance) in degrees for aspect detection.
        include_minor: Whether to include minor aspects.

    Returns:
        List of aspect dicts, each containing:
        - planet1, planet2: the planet names
        - aspect: the aspect name
        - angle: the target aspect angle
        - actual: the actual angular difference
        - orb_used: how much of the orb was consumed
        - applying: True if the aspect is applying (getting tighter),
          False if separating (getting wider)
    """
    aspects = []
    aspects_to_check = MAJOR_ASPECTS if not include_minor else ALL_ASPECTS

    for i in range(len(planets)):
        for j in range(i + 1, len(planets)):
            p1 = planets[i]
            p2 = planets[j]

            # Get the longitudes — prefer sidereal if available
            lon1 = p1.get("sidereal_longitude") or p1.get("tropical_longitude", 0.0)
            lon2 = p2.get("sidereal_longitude") or p2.get("tropical_longitude", 0.0)

            if lon1 is None or lon2 is None:
                continue

            diff = _normalize_angle_diff(lon1, lon2)

            for aspect_angle, aspect_name in aspects_to_check:
                # Check if within orb
                deviation = abs(diff - aspect_angle)
                if deviation <= orb:
                    # Determine if applying or separating
                    # (simplified: based on retrograde status)
                    retro1 = p1.get("retrograde", False)
                    retro2 = p2.get("retrograde", False)
                    applying = retro1 != retro2

                    aspects.append({
                        "planet1": p1.get("planet", f"planet_{i}"),
                        "planet2": p2.get("planet", f"planet_{j}"),
                        "aspect": aspect_name,
                        "angle": aspect_angle,
                        "actual": round(diff, 4),
                        "orb_used": round(deviation, 4),
                        "applying": applying,
                    })
                    break  # Only report the closest aspect for this pair

    return aspects


def get_aspects_for_planet(
    planet: dict,
    other_planets: list[dict],
    orb: float = 8.0,
    include_minor: bool = False,
) -> list[dict]:
    """Calculate aspects from one planet to all others.

    Args:
        planet: The planet position dict to check from.
        other_planets: Other planet dicts to check against.
        orb: Maximum orb in degrees.
        include_minor: Whether to include minor aspects.

    Returns:
        List of aspect dicts.
    """
    return calculate_aspects(
        [planet] + other_planets, orb=orb, include_minor=include_minor
    )
