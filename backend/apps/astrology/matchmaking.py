"""Kundli matchmaking — Ashtakoot Gunam Milan engine.

Computes the traditional 8-criteria (Ashtakoot) compatibility between
two charts based on the moon positions (lunar mansion / nakshatra).
Total possible score: 36 points.
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# Nakshatra data
# ---------------------------------------------------------------------------
# Each nakshatra spans 13°20' (13 + 1/3 degrees) of the ecliptic.
# Gana  — temperament: Brahma (creative), Kshatra (warrior), Vishna (preserver)
# Nadi  — health: Adhima (air), Jyeshtha (fire), Madhyama (water)
# Chara — mobility: Chara (moving), Sthira (fixed)
#
# Paaka (nuclearity) for Graha/Yogi-Dina:
#   Nukta (nuclear), Tiryak (oblique), Sakuna (auspicious), Pashya (auspicious)

NAKSHATRA_DATA: list[dict[str, Any]] = [
    # name               gana          nadi         chara      paaka
    {
        "name": "ashwini",
        "gana": "Kshatra",
        "nadi": "Adhima",
        "chara": "Chara",
        "paaka": "Nukta",
    },
    {
        "name": "bharani",
        "gana": "Vishna",
        "nadi": "Jyeshtha",
        "chara": "Sthira",
        "paaka": "Tiryak",
    },
    {
        "name": "krittika",
        "gana": "Vishna",
        "nadi": "Madhyama",
        "chara": "Chara",
        "paaka": "Nukta",
    },
    {
        "name": "rohini",
        "gana": "Vishna",
        "nadi": "Adhima",
        "chara": "Sthira",
        "paaka": "Sakuna",
    },
    {
        "name": "mrigashira",
        "gana": "Vishna",
        "nadi": "Jyeshtha",
        "chara": "Chara",
        "paaka": "Pashya",
    },
    {
        "name": "ardra",
        "gana": "Brahma",
        "nadi": "Madhyama",
        "chara": "Sthira",
        "paaka": "Nukta",
    },
    {
        "name": "punarvasu",
        "gana": "Vishna",
        "nadi": "Adhima",
        "chara": "Chara",
        "paaka": "Tiryak",
    },
    {
        "name": "pushya",
        "gana": "Auspicious",
        "nadi": "Jyeshtha",
        "chara": "Sthira",
        "paaka": "Nukta",
    },
    {
        "name": "ashlesha",
        "gana": "Vishna",
        "nadi": "Madhyama",
        "chara": "Chara",
        "paaka": "Tiryak",
    },
    {
        "name": "magha",
        "gana": "Brahma",
        "nadi": "Adhima",
        "chara": "Sthira",
        "paaka": "Nukta",
    },
    {
        "name": "purva_phalguni",
        "gana": "Auspicious",
        "nadi": "Jyeshtha",
        "chara": "Chara",
        "paaka": "Sakuna",
    },
    {
        "name": "uttara_phalguni",
        "gana": "Brahma",
        "nadi": "Madhyama",
        "chara": "Sthira",
        "paaka": "Pashya",
    },
    {
        "name": "hasta",
        "gana": "Auspicious",
        "nadi": "Adhima",
        "chara": "Chara",
        "paaka": "Pashya",
    },
    {
        "name": "chitra",
        "gana": "Kshatra",
        "nadi": "Jyeshtha",
        "chara": "Sthira",
        "paaka": "Nukta",
    },
    {
        "name": "swati",
        "gana": "Auspicious",
        "nadi": "Madhyama",
        "chara": "Chara",
        "paaka": "Sakuna",
    },
    {
        "name": "vishakha",
        "gana": "Brahma",
        "nadi": "Adhima",
        "chara": "Sthira",
        "paaka": "Tiryak",
    },
    {
        "name": "anuradha",
        "gana": "Auspicious",
        "nadi": "Jyeshtha",
        "chara": "Chara",
        "paaka": "Pashya",
    },
    {
        "name": "jyestha",
        "gana": "Kshatra",
        "nadi": "Madhyama",
        "chara": "Sthira",
        "paaka": "Tiryak",
    },
    {
        "name": "mula",
        "gana": "Brahma",
        "nadi": "Adhima",
        "chara": "Chara",
        "paaka": "Sakuna",
    },
    {
        "name": "purva_ashadha",
        "gana": "Auspicious",
        "nadi": "Jyeshtha",
        "chara": "Sthira",
        "paaka": "Pashya",
    },
    {
        "name": "uttara_ashadha",
        "gana": "Brahma",
        "nadi": "Madhyama",
        "chara": "Chara",
        "paaka": "Nukta",
    },
    {
        "name": "shravana",
        "gana": "Kshatra",
        "nadi": "Adhima",
        "chara": "Sthira",
        "paaka": "Tiryak",
    },
    {
        "name": "dhanishta",
        "gana": "Kshatra",
        "nadi": "Jyeshtha",
        "chara": "Chara",
        "paaka": "Pashya",
    },
    {
        "name": "shatabhisha",
        "gana": "Brahma",
        "nadi": "Madhyama",
        "chara": "Sthira",
        "paaka": "Sakuna",
    },
    {
        "name": "purva_bhadrapada",
        "gana": "Kshatra",
        "nadi": "Adhima",
        "chara": "Chara",
        "paaka": "Nukta",
    },
    {
        "name": "uttara_bhadrapada",
        "gana": "Brahma",
        "nadi": "Jyeshtha",
        "chara": "Sthira",
        "paaka": "Tiryak",
    },
    {
        "name": "revati",
        "gana": "Vishna",
        "nadi": "Madhyama",
        "chara": "Chara",
        "paaka": "Sakuna",
    },
]

NAKSHATRA_COUNT = len(NAKSHATRA_DATA)  # 27
NAKSHATRA_ARC = 360.0 / NAKSHATRA_COUNT  # 13.333... degrees

# Sign names (used for rashi calculation)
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

# Moola Nakshatra groups: the 27 nakshatras split into 3 groups of 9.
# Group 1: nakshatra index 0-8, Group 2: 9-17, Group 3: 18-26
# Same group = 1 point
MOOLA_NAKSHATRA_GROUPS: list[list[str]] = [
    [n["name"] for n in NAKSHATRA_DATA[0:9]],
    [n["name"] for n in NAKSHATRA_DATA[9:18]],
    [n["name"] for n in NAKSHATRA_DATA[18:27]],
]

# Gana compatibility matrix (value = points out of 4)
# Keys are (gana1, gana2) in any order
GANA_COMPATIBILITY: dict[tuple[str, str], float] = {
    ("Brahma", "Brahma"): 4,
    ("Brahma", "Kshatra"): 2,
    ("Brahma", "Vishna"): 0,
    ("Kshatra", "Kshatra"): 4,
    ("Kshatra", "Vishna"): 2,
    ("Vishna", "Vishna"): 4,
    # Auspicious gana is compatible with any
    ("Auspicious", "Brahma"): 4,
    ("Auspicious", "Kshatra"): 4,
    ("Auspicious", "Vishna"): 4,
    ("Auspicious", "Auspicious"): 4,
}

# Bhakoot: nakshatra distance determines the score (out of 7)
# Distance is counted in nakshatras between the two moon nakshatras.
# The key is the absolute distance (1-13, since max distance wraps to 13).
# 0 = same nakshatra (not usually possible for two different people).
# Distances 2,3,4,5,7,9,10,11,12,13 = 7 (good)
# Distances 1,6,8 = 0 (bad — these are the "poisonous" distances)
BHAKOOT_SCORE: dict[int, float] = {
    1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 0,
    7: 7, 8: 0, 9: 7, 10: 7, 11: 7, 12: 7, 13: 7,
}

# Graha / Yogi-Dina paaka compatibility
# If both have the same paaka, score is 0; otherwise based on combination
GRAHA_YOGI_MATRIX: dict[tuple[str, str], float] = {
    ("Nukta", "Nukta"): 0,
    ("Nukta", "Tiryak"): 1.5,
    ("Nukta", "Sakuna"): 1.5,
    ("Nukta", "Pashya"): 2,
    ("Tiryak", "Nukta"): 1.5,
    ("Tiryak", "Tiryak"): 0,
    ("Tiryak", "Sakuna"): 1,
    ("Tiryak", "Pashya"): 1,
    ("Sakuna", "Nukta"): 1.5,
    ("Sakuna", "Tiryak"): 1,
    ("Sakuna", "Sakuna"): 0,
    ("Sakuna", "Pashya"): 1.5,
    ("Pashya", "Nukta"): 2,
    ("Pashya", "Tiryak"): 1,
    ("Pashya", "Sakuna"): 1.5,
    ("Pashya", "Pashya"): 0,
}

# Compatibility assessment thresholds (out of 36)
COMPATIBILITY_LEVELS = [
    (30, "Excellent"),
    (24, "Good"),
    (18, "Fair"),
    (0, "Not Compatible"),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_zodiac_sign(longitude: float) -> str:
    """Return the zodiac sign for a given ecliptic longitude (0-360)."""
    idx = int(longitude // 30.0) % 12
    return SIGN_NAMES[idx]


def _nakshatra_index(longitude: float) -> int:
    """Return the nakshatra index (0-26) for a given ecliptic longitude."""
    return int(longitude % 360.0 / NAKSHATRA_ARC) % NAKSHATRA_COUNT


def get_nakshatra(degree: float) -> dict[str, Any]:
    """Given a moon longitude in degrees (0-360), return nakshatra info.

    Returns a dict with: name, index (0-26), gana, nadi, chara, paaka,
    start_degree, end_degree, and balance (how far into the nakshatra, 0-1).
    """
    idx = _nakshatra_index(degree)
    n = NAKSHATRA_DATA[idx]
    start = idx * NAKSHATRA_ARC
    end = start + NAKSHATRA_ARC
    # Handle wrap-around
    if end > 360:
        end = end - 360

    normalized = degree % 360.0
    if start < end:
        balance = (normalized - start) / NAKSHATRA_ARC
    else:
        # Nakshatra wraps around 360
        balance = ((360.0 - start) + normalized) / NAKSHATRA_ARC

    return {
        "name": n["name"],
        "index": idx,
        "gana": n["gana"],
        "nadi": n["nadi"],
        "chara": n["chara"],
        "paaka": n["paaka"],
        "start_degree": start,
        "end_degree": end,
        "balance": round(min(balance, 1.0), 4),
    }


# ---------------------------------------------------------------------------
# Individual criteria
# ---------------------------------------------------------------------------

def calculate_moola_nakshatra(moon1: float, moon2: float) -> float:
    """Moola Nakshatra (birth star) compatibility. 0 or 1 point.

    Both moons must fall in the same group of 9 nakshatras.
    """
    idx1 = _nakshatra_index(moon1)
    idx2 = _nakshatra_index(moon2)
    group1 = idx1 // 9
    group2 = idx2 // 9
    return 1.0 if group1 == group2 else 0.0


def calculate_gana(moon1: float, moon2: float) -> float:
    """Gana (temperament) compatibility. 0-4 points.

    Brahma-Brahma = 4, Brahma-Kshatra = 2, Brahma-Vishna = 0,
    Kshatra-Kshatra = 4, Kshatra-Vishna = 2, Vishna-Vishna = 4.
    Auspicious gana is compatible with all.
    """
    n1 = get_nakshatra(moon1)
    n2 = get_nakshatra(moon2)
    g1, g2 = n1["gana"], n2["gana"]
    # Try both orderings
    score = GANA_COMPATIBILITY.get((g1, g2))
    if score is None:
        score = GANA_COMPATIBILITY.get((g2, g1), 0)
    return float(score)


def calculate_bhakoot(moon1: float, moon2: float) -> float:
    """Bhakoot (family welfare) compatibility. 0 or 7 points.

    Based on the nakshatra distance between the two moons.
    Distance 1, 6, 8 → 0 (dangerous for family); else → 7.
    """
    idx1 = _nakshatra_index(moon1)
    idx2 = _nakshatra_index(moon2)
    diff = abs(idx1 - idx2)
    if diff > 13:
        diff = 27 - diff
    # diff is now 0-13; 0 means same nakshatra (treat as best)
    if diff == 0:
        return 7.0
    return BHAKOOT_SCORE.get(diff, 7.0)


def calculate_nadi(moon1: float, moon2: float) -> float:
    """Nadi (health/genetics) compatibility. 0 or 8 points.

    Same nadi = 0 (dangerous — health problems for offspring).
    Different nadi = 8.
    """
    n1 = get_nakshatra(moon1)
    n2 = get_nakshatra(moon2)
    return 0.0 if n1["nadi"] == n2["nadi"] else 8.0


def calculate_graha(moon1: float, moon2: float) -> float:
    """Graha (mascularity) compatibility. 0-2 points.

    Based on the paaka (nuclearity) of the two nakshatras.
    Same paaka = 0; otherwise varies.
    """
    n1 = get_nakshatra(moon1)
    n2 = get_nakshatra(moon2)
    p1, p2 = n1["paaka"], n2["paaka"]
    score = GRAHA_YOGI_MATRIX.get((p1, p2), 0)
    return float(score)


def calculate_yogi_dina(moon1: float, moon2: float) -> float:
    """Yogi/Dina (prosperity) compatibility. 0-3 points.

    Also based on the paaka of the two nakshatras.
    Same paaka = 0; otherwise varies.
    """
    n1 = get_nakshatra(moon1)
    n2 = get_nakshatra(moon2)
    p1, p2 = n1["paaka"], n2["paaka"]
    score = GRAHA_YOGI_MATRIX.get((p1, p2), 0)
    # Scale from 0-2 to 0-3
    return min(float(score) * 1.5, 3.0)


def calculate_rashi(moon1: float, moon2: float) -> float:
    """Rashi (zodiac) compatibility. 0 or 1 point.

    1 if the two moon signs share the same element or are friendly.
    0 otherwise.
    """
    sign1 = _get_zodiac_sign(moon1)
    sign2 = _get_zodiac_sign(moon2)
    el1 = SIGN_ELEMENTS.get(sign1, "")
    el2 = SIGN_ELEMENTS.get(sign2, "")

    # Same element
    if el1 == el2:
        return 1.0

    # Friendly signs: trine (4 signs apart) or semi-sextile
    idx1 = int(moon1 // 30.0) % 12
    idx2 = int(moon2 // 30.0) % 12
    diff = abs(idx1 - idx2)
    if diff > 6:
        diff = 12 - diff

    # Friendly: same element (already checked), trine (4 apart), sextile (2 apart)
    # Fire ↔ Air (semi-compatible), Water ↔ Earth (semi-compatible)
    if (el1 in ("fire", "air") and el2 in ("fire", "air")) or \
       (el1 in ("water", "earth") and el2 in ("water", "earth")):
        return 1.0

    # Trine relationship (4 signs apart)
    if diff == 4:
        return 1.0

    return 0.0


# ---------------------------------------------------------------------------
# Full match
# ---------------------------------------------------------------------------

def match_kundlis(moon1: float, moon2: float) -> dict[str, Any]:
    """Full Kundli matching (Ashtakoot Gunam Milan) for two moon positions.

    Args:
        moon1: Sidereal longitude of the first person's moon (0-360 degrees).
        moon2: Sidereal longitude of the second person's moon (0-360 degrees).

    Returns:
        A dict with each criterion, its score, maximum, and the overall
        assessment.
    """
    n1 = get_nakshatra(moon1)
    n2 = get_nakshatra(moon2)

    moola = calculate_moola_nakshatra(moon1, moon2)
    gana = calculate_gana(moon1, moon2)
    bhakoot = calculate_bhakoot(moon1, moon2)
    nadi = calculate_nadi(moon1, moon2)
    graha = calculate_graha(moon1, moon2)
    yogi_dina = calculate_yogi_dina(moon1, moon2)
    rashi = calculate_rashi(moon1, moon2)

    total = round(moola + gana + bhakoot + nadi + graha + yogi_dina + rashi, 2)

    # Determine compatibility level
    for threshold, level in COMPATIBILITY_LEVELS:
        if total >= threshold:
            assessment = level
            break
    else:
        assessment = "Not Compatible"

    return {
        "person1": {
            "moon_longitude": round(moon1 % 360.0, 4),
            "moon_sign": _get_zodiac_sign(moon1),
            "nakshatra": n1["name"],
            "nakshatra_index": n1["index"],
            "gana": n1["gana"],
            "nadi": n1["nadi"],
            "paaka": n1["paaka"],
        },
        "person2": {
            "moon_longitude": round(moon2 % 360.0, 4),
            "moon_sign": _get_zodiac_sign(moon2),
            "nakshatra": n2["name"],
            "nakshatra_index": n2["index"],
            "gana": n2["gana"],
            "nadi": n2["nadi"],
            "paaka": n2["paaka"],
        },
        "ashtakoot": {
            "moola_nakshatra": {
                "score": moola,
                "max": 1,
                "description": "Birth star group compatibility",
            },
            "gana": {
                "score": gana,
                "max": 4,
                "description": "Temperament compatibility",
            },
            "bhakoot": {
                "score": bhakoot,
                "max": 7,
                "description": "Family welfare and prosperity",
            },
            "nadi": {
                "score": nadi,
                "max": 8,
                "description": "Health and genetic compatibility",
            },
            "graha": {
                "score": graha,
                "max": 2,
                "description": "Mascularity / planetary strength",
            },
            "yogi_dina": {
                "score": yogi_dina,
                "max": 3,
                "description": "Prosperity and spiritual bond",
            },
            "rashi": {
                "score": rashi,
                "max": 1,
                "description": "Zodiac sign compatibility",
            },
            "rashivarg": {
                "score": 0,
                "max": 0,
                "description": "Included in Rashi",
            },
        },
        "total_score": total,
        "max_score": 36,
        "percentage": round((total / 36) * 100, 1),
        "assessment": assessment,
    }
