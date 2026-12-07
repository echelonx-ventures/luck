"""Full chart matchmaking service.

Takes two complete birth charts and produces a comprehensive compatibility
report: Ashtakoot Gunam Milan, Manglik Dosha, planetary compatibilities,
and an overall assessment with recommendations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.astrology.matchmaking import match_kundlis

# Signs in order
SIGN_NAMES = (
    "aries", "taurus", "gemini", "cancer",
    "leo", "virgo", "libra", "scorpio",
    "sagittarius", "capricorn", "aquarius", "pisces",
)

SIGN_ELEMENTS: dict[str, str] = {
    "aries": "fire", "leo": "fire", "sagittarius": "fire",
    "taurus": "earth", "virgo": "earth", "capricorn": "earth",
    "gemini": "air", "libra": "air", "aquarius": "air",
    "cancer": "water", "scorpio": "water", "pisces": "water",
}

# Manglik houses from lagna (ascendant)
MANGLIK_HOUSES = {1, 2, 4, 7, 8, 12}


def _sign_index(sign: str) -> int:
    """Return 0-11 index for a sign name."""
    try:
        return SIGN_NAMES.index(sign.lower())
    except ValueError:
        return -1


def _element_compatible(el1: str, el2: str) -> bool:
    """Check if two elements are friendly or compatible."""
    if el1 == el2:
        return True
    # Fire-Air and Water-Earth are friendly combinations
    friendly_pairs = {("fire", "air"), ("water", "earth")}
    return (min(el1, el2), max(el1, el2)) in friendly_pairs


def _angle_between(lon1: float, lon2: float) -> float:
    """Shortest angular distance between two longitudes."""
    diff = abs(lon1 - lon2) % 360
    if diff > 180:
        diff = 360 - diff
    return diff


def _aspect_score(lon1: float, lon2: float) -> dict[str, Any]:
    """Calculate compatibility between two planet positions.

    Considers conjunction, trine, sextile, square and opposition aspects,
    plus same-element signs.
    """
    angle = _angle_between(lon1, lon2)

    # Aspect type
    if angle < 8:
        aspect_type = "conjunction"
        base_score = 3.0
    elif abs(angle - 60) < 8:
        aspect_type = "sextile"
        base_score = 2.0
    elif abs(angle - 90) < 8:
        aspect_type = "square"
        base_score = -1.0
    elif abs(angle - 120) < 8:
        aspect_type = "trine"
        base_score = 4.0
    elif abs(angle - 180) < 8:
        aspect_type = "opposition"
        base_score = 1.0
    else:
        aspect_type = "none"
        base_score = 0.0

    # Element compatibility bonus
    sign1 = SIGN_NAMES[int(lon1 // 30) % 12]
    sign2 = SIGN_NAMES[int(lon2 // 30) % 12]
    el1 = SIGN_ELEMENTS.get(sign1, "")
    el2 = SIGN_ELEMENTS.get(sign2, "")
    element_bonus = 1.0 if _element_compatible(el1, el2) else 0.0

    # Scale to 0-10
    raw = base_score + element_bonus
    score = max(0.0, min(10.0, raw * 2.0))

    return {
        "score": round(score, 1),
        "aspect": aspect_type,
        "angle": round(angle, 1),
        "sign1": sign1,
        "sign2": sign2,
        "element_compatible": _element_compatible(el1, el2),
    }


def _get_planet_by_name(planets: list[dict], name: str) -> dict | None:
    """Find a planet dict by name (case-insensitive)."""
    for p in planets:
        p_name = p.get("name", p.get("planet", "")).lower()
        if p_name == name.lower():
            return p
    return None


def _get_planet_longitude(p: dict | None) -> float | None:
    """Extract longitude from a planet dict (try multiple key names)."""
    if p is None:
        return None
    for key in ("longitude", "sidereal_longitude", "deg", "degrees"):
        val = p.get(key)
        if val is not None:
            return float(val)
    return None


def _get_planet_sign(p: dict | None) -> str:
    """Extract sign from a planet dict."""
    if p is None:
        return "unknown"
    return p.get("sign", "").lower()


def _house_from_longitude(lon: float, ascendant: float) -> int:
    """Determine house number of a planet based on ascendant (whole-sign style)."""
    if lon < 0 or lon > 360 or ascendant < 0 or ascendant > 360:
        return -1
    # Relative position from ascendant
    rel = (lon - ascendant) % 360
    house = int(rel // 30.0) + 1
    house = min(house, 12)
    return house


def _check_manglik_dosha(planets: list[dict], ascendant: float) -> dict[str, Any]:
    """Check Manglik Dosha (Mangal Dosh).

    Mars in houses 1, 2, 4, 7, 8, or 12 from Lagna (ascendant).

    Returns dict with is_manglik, house, intensity, and description.
    """
    mars = _get_planet_by_name(planets, "mars")
    mars_lon = _get_planet_longitude(mars)

    if mars_lon is None:
        return {
            "is_manglik": False,
            "mars_house": None,
            "mars_sign": _get_planet_sign(mars),
            "intensity": "none",
            "description": "Mars position not available — cannot determine Manglik Dosha",
        }

    mars_house = _house_from_longitude(mars_lon, ascendant)
    is_manglik = mars_house in MANGLIK_HOUSES

    # Intensity levels
    if not is_manglik:
        intensity = "none"
        description = "No Manglik Dosha — Mars is in a benign house"
    elif mars_house in {1, 8}:
        intensity = "high"
        description = (
            f"Strong Manglik Dosha — Mars in the {mars_house}st house "
            f"(very intense energy, may cause aggression in relationships)"
        )
    elif mars_house in {4, 7, 12}:
        intensity = "medium"
        description = (
            f"Moderate Manglik Dosha — Mars in the {mars_house}th house "
            f"(affects marriage timing and stability)"
        )
    else:
        intensity = "low"
        description = (
            f"Mild Manglik Dosha — Mars in the {mars_house}rd house "
            f"(minor effects, easily mitigated)"
        )

    return {
        "is_manglik": is_manglik,
        "mars_house": mars_house,
        "mars_sign": _get_planet_sign(mars),
        "mars_longitude": round(mars_lon, 2),
        "intensity": intensity,
        "description": description,
    }


def _planetary_compatibility(
    planets1: list[dict], planets2: list[dict],
    planet: str, label: str,
) -> dict[str, Any]:
    """Compute compatibility between a specific planet in both charts.

    Args:
        planets1, planets2: Planet lists from both charts.
        planet: Planet name (e.g. "venus").
        label: Human-readable label (e.g. "love and romance").

    Returns a dict with score (0-10), aspect info, and description.
    """
    p1 = _get_planet_by_name(planets1, planet)
    p2 = _get_planet_by_name(planets2, planet)
    lon1 = _get_planet_longitude(p1)
    lon2 = _get_planet_longitude(p2)

    if lon1 is None or lon2 is None:
        return {
            "planet": planet,
            "label": label,
            "score": 5.0,
            "aspect": "unknown",
            "description": f"{planet.title()} position not available in one or both charts",
            "missing": True,
        }

    aspect_info = _aspect_score(lon1, lon2)
    score = aspect_info["score"]

    # Generate description
    descriptions: dict[float, str] = {
        8: f"Excellent {label} compatibility — {planet.title()} forms a harmonious bond",
        6: f"Very good {label} compatibility — {planet.title()} is well-aligned",
        4: f"Good {label} compatibility — {planet.title()} has a positive connection",
        3: f"Average {label} compatibility — moderate {planet.title()} alignment",
        2: f"Fair {label} compatibility — some tension between {planet.title()} positions",
        0: f"Challenging {label} compatibility — {planet.title()} positions are in conflict",
    }

    # Pick description by score threshold
    desc = "Moderate compatibility"
    for threshold in [8, 6, 4, 3, 2, 0]:
        if score >= threshold:
            desc = descriptions[threshold]
            break

    return {
        "planet": planet,
        "label": label,
        "score": score,
        "aspect": aspect_info["aspect"],
        "angle": aspect_info["angle"],
        "sign1": aspect_info["sign1"],
        "sign2": aspect_info["sign2"],
        "element_compatible": aspect_info["element_compatible"],
        "description": desc,
        "missing": False,
    }


@dataclass
class Matchmaker:
    """Full chart matchmaking service.

    Produces comprehensive compatibility reports from two complete birth charts.
    """

    min_ashtakoot_score: float = 18.0  # Minimum score for "compatible"

    def match(self, chart1: dict, chart2: dict) -> dict[str, Any]:
        """Match two birth charts and return a full compatibility report.

        Args:
            chart1: First person's chart dict. Must contain:
                - "planets": list of planet dicts with at least {name, longitude}
                - "ascendant" or "ascendant_degree": ascendant longitude
            chart2: Second person's chart dict (same format).

        Returns:
            A rich dict suitable for JSON serialization and UI display.
        """
        # Extract moon positions
        moon1_data = _get_planet_by_name(
            chart1.get("planets", []), "moon"
        )
        moon2_data = _get_planet_by_name(
            chart2.get("planets", []), "moon"
        )

        moon1_lon = _get_planet_longitude(moon1_data) or 0.0
        moon2_lon = _get_planet_longitude(moon2_data) or 0.0

        # Ascendant positions
        asc1 = chart1.get("ascendant_degree", chart1.get("ascendant", 0.0))
        asc2 = chart2.get("ascendant_degree", chart2.get("ascendant", 0.0))

        planets1 = chart1.get("planets", [])
        planets2 = chart2.get("planets", [])

        # --- Ashtakoot ---
        ashtakoot_result = match_kundlis(moon1_lon, moon2_lon)

        # --- Manglik Dosha ---
        manglik1 = _check_manglik_dosha(planets1, asc1)
        manglik2 = _check_manglik_dosha(planets2, asc2)

        # Manglik compatibility note
        if manglik1["is_manglik"] and manglik2["is_manglik"]:
            manglik_note = (
                "Both are Manglik — this can actually neutralise the dosha "
                "and is traditionally considered auspicious"
            )
        elif manglik1["is_manglik"] != manglik2["is_manglik"]:
            manglik_note = (
                "Only one partner is Manglik — may require remedial measures "
                "for a harmonious marriage"
            )
        else:
            manglik_note = "Neither is Manglik — no Manglik Dosha concerns"

        # --- Planetary compatibilities ---
        venus_compat = _planetary_compatibility(
            planets1, planets2, "venus", "love and romance"
        )
        mercury_compat = _planetary_compatibility(
            planets1, planets2, "mercury", "mental and communication"
        )
        jupiter_compat = _planetary_compatibility(
            planets1, planets2, "jupiter", "spiritual and wisdom"
        )
        mars_compat = _planetary_compatibility(
            planets1, planets2, "mars", "energy and passion"
        )

        # --- Overall assessment ---
        total = ashtakoot_result["total_score"]
        percentage = ashtakoot_result["percentage"]

        # Weighted composite score (0-100)
        planetary_avg = (
            venus_compat["score"] + mercury_compat["score"]
            + jupiter_compat["score"] + mars_compat["score"]
        ) / 4.0
        composite = (percentage * 0.6) + (planetary_avg * 10 * 0.4)

        # Assessment levels
        if composite >= 75:
            overall = "Excellent"
            overall_desc = (
                "This is a highly compatible match with strong potential for a "
                "lasting, harmonious relationship"
            )
        elif composite >= 55:
            overall = "Good"
            overall_desc = (
                "A good match with solid foundations; some areas may need "
                "attention and understanding"
            )
        elif composite >= 35:
            overall = "Fair"
            overall_desc = (
                "Moderate compatibility; the relationship will require effort, "
                "patience and mutual growth"
            )
        else:
            overall = "Not Compatible"
            overall_desc = (
                "Significant challenges in compatibility; careful consideration "
                "and possibly remedial measures advised"
            )

        # --- Recommendations ---
        recommendations = self._generate_recommendations(
            total, percentage, manglik1, manglik2,
            venus_compat, mercury_compat, jupiter_compat, mars_compat,
        )

        return {
            "ashtakoot": ashtakoot_result,
            "manglik_dosha": {
                "person1": manglik1,
                "person2": manglik2,
                "compatibility_note": manglik_note,
            },
            "planetary_compatibility": {
                "venus": venus_compat,
                "mercury": mercury_compat,
                "jupiter": jupiter_compat,
                "mars": mars_compat,
            },
            "planetary_average_score": round(planetary_avg, 1),
            "composite_score": round(composite, 1),
            "assessment": {
                "level": overall,
                "description": overall_desc,
            },
            "recommendations": recommendations,
            "summary": {
                "ashtakoot_score": total,
                "ashtakoot_max": 36,
                "ashtakoot_percentage": percentage,
                "planetary_score": round(planetary_avg, 1),
                "planetary_max": 10,
                "composite_score": round(composite, 1),
                "composite_max": 100,
                "manglik_match": manglik1["is_manglik"] == manglik2["is_manglik"],
                "overall_assessment": overall,
            },
        }

    def _generate_recommendations(
        self,
        total: float,
        percentage: float,
        manglik1: dict,
        manglik2: dict,
        venus: dict,
        mercury: dict,
        jupiter: dict,
        mars: dict,
    ) -> list[dict[str, str]]:
        """Generate actionable recommendations based on the match analysis."""
        recs: list[dict[str, str]] = []

        if total < 18:
            recs.append({
                "type": "warning",
                "title": "Low Ashtakoot Score",
                "detail": (
                    f"Ashtakoot score is {total}/36 ({percentage}%). "
                    f"A score below 18 is traditionally considered below the "
                    f"minimum for a harmonious marriage. Consider consulting an "
                    f"astrologer for remedial measures."
                ),
            })

        if venus["score"] < 4 and not venus.get("missing"):
            recs.append({
                "type": "advice",
                "title": "Romantic Compatibility Needs Work",
                "detail": (
                    f"Venus compatibility is low ({venus['score']}/10). "
                    f"Focus on building emotional intimacy and understanding "
                    f"each other's love languages."
                ),
            })

        if mercury["score"] < 4 and not mercury.get("missing"):
            recs.append({
                "type": "advice",
                "title": "Communication May Be Challenging",
                "detail": (
                    f"Mercury alignment is weak ({mercury['score']}/10). "
                    f"Practice active listening and be patient in expressing "
                    f"your thoughts."
                ),
            })

        if jupiter["score"] < 4 and not jupiter.get("missing"):
            recs.append({
                "type": "advice",
                "title": "Spiritual Alignment Is Weak",
                "detail": (
                    f"Jupiter compatibility is low ({jupiter['score']}/10). "
                    f"Shared spiritual or philosophical practices could "
                    f"strengthen your bond."
                ),
            })

        if mars["score"] < 4 and not mars.get("missing"):
            recs.append({
                "type": "advice",
                "title": "Energy and Passion May Clash",
                "detail": (
                    f"Mars alignment is challenging ({mars['score']}/10). "
                    f"Find healthy outlets for physical energy and practice "
                    f"conflict resolution."
                ),
            })

        if manglik1["is_manglik"] and manglik2["is_manglik"]:
            recs.append({
                "type": "positive",
                "title": "Manglik Dosha Cancelled",
                "detail": (
                    "Both partners have Manglik Dosha, which traditionally "
                    "neutralises each other. This is considered auspicious "
                    "for marriage."
                ),
            })
        elif manglik1["is_manglik"] or manglik2["is_manglik"]:
            recs.append({
                "type": "warning",
                "title": "Partial Manglik Dosha",
                "detail": (
                    "Only one partner has Manglik Dosha. Traditional remedies "
                    "include marrying at an older age, specific rituals, or "
                    "wearing gemstones."
                ),
            })
        else:
            recs.append({
                "type": "positive",
                "title": "No Manglik Dosha",
                "detail": (
                    "Neither partner has Manglik Dosha — this removes a "
                    "common obstacle to marital harmony."
                ),
            })

        if total >= 24:
            recs.append({
                "type": "positive",
                "title": "Strong Ashtakoot Match",
                "detail": (
                    f"Your Ashtakoot score of {total}/36 indicates strong "
                    f"compatibility in temperament, health, and family "
                    f"welfare."
                ),
            })

        if not recs:
            recs.append({
                "type": "info",
                "title": "Balanced Match",
                "detail": (
                    "Your charts show a reasonably balanced match. Focus on "
                    "mutual respect, understanding, and growing together."
                ),
            })

        return recs
