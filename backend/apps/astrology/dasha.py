"""Vimshottari Dasha calculator — 120-year planetary period system.

The Vimshottari Dasha uses the Moon's position at birth to determine
the current planetary period. Each of the nine planets governs a
specific number of years, totaling 120 years.

Period lengths (years):
    Ketu: 7   Venus: 20  Sun: 6    Saturn: 19
    Moon: 10  Mercury: 17 Jupiter: 16  Rahu: 18  Mars: 10

Each major period (Mahadasha) has sub-periods (Antardasha) proportional
to the same ratio within the parent's duration.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from apps.ephemeris.planets import get_planet_position

# Planetary periods in years (Vimshottari)
# Order follows the cycle starting from Ketu
DASHA_PLANETS = (
    "ketu", "venus", "sun", "moon", "mars", "rahu",
    "jupiter", "saturn", "mercury",
)

DASHA_YEARS: dict[str, float] = {
    "ketu": 7,
    "venus": 20,
    "sun": 6,
    "moon": 10,
    "mars": 10,
    "rahu": 18,
    "jupiter": 16,
    "saturn": 19,
    "mercury": 17,
}

DASHA_INDEX = {p: i for i, p in enumerate(DASHA_PLANETS)}
DASHA_TOTAL = 123.0  # total cycle in years


@dataclass
class VimshottariDasha:
    """A single dasha period."""

    lord: str
    start: datetime
    end: datetime
    total_years: float
    sub_periods: list[VimshottariDasha] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "lord": self.lord,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "total_years": round(self.total_years, 4),
        }


def _moon_nakshatra_at_birth(
    dt: datetime,
    ayanamsa: str = "lahiri",
) -> tuple[int, float]:
    """Return (nakshatra_index, remaining_balance_in_days).

    Each nakshatra spans 13°20' (13.333...) of ecliptic longitude.
    Each nakshatra has 4 padas (quarters), each 3°20'.
    The balance is the fraction of the current nakshatra already completed.

    Nakshatras are assigned to dasha lords in this order:
    Ashwini, Bharani, Krittika -> Ketu
    Rohini, Mrigashira, Ardra -> Venus
    Punarvasu, Pushya -> Sun
    Ashlesha -> Moon
    Magha, Purva Phalguni -> Mars
    Uttara Phalguni, Hasta -> Rahu
    Chitra, Swati -> Jupiter
    Vishakha, Anuradha -> Saturn
    Jyestha, Mula -> Mercury
    Purva Ashadha, Uttara Ashadha -> Ketu
    Shravana, Dhanishta -> Venus
    Shatabhisha, Purva Bhadrapada -> Sun
    Uttara Bhadrapada, Revati -> Moon
    """
    nakshatras = [
        # (name, lord, start_degree)
        ("ashwini", "ketu", 0),
        ("bharani", "ketu", 13.333333),
        ("krittika", "ketu", 26.666667),
        ("rohini", "venus", 40.0),
        ("mrigashira", "venus", 53.333333),
        ("ardra", "venus", 66.666667),
        ("punarvasu", "sun", 80.0),
        ("pushya", "sun", 93.333333),
        ("ashlesha", "moon", 106.666667),
        ("magha", "mars", 120.0),
        ("purva_phalguni", "mars", 133.333333),
        ("uttara_phalguni", "rahu", 146.666667),
        ("hasta", "rahu", 160.0),
        ("chitra", "jupiter", 173.333333),
        ("swati", "jupiter", 186.666667),
        ("vishakha", "saturn", 200.0),
        ("anuradha", "saturn", 213.333333),
        ("jyestha", "mercury", 226.666667),
        ("mula", "mercury", 240.0),
        ("purva_ashadha", "ketu", 253.333333),
        ("uttara_ashadha", "ketu", 266.666667),
        ("shravana", "venus", 280.0),
        ("dhanishta", "venus", 293.333333),
        ("shatabhisha", "sun", 306.666667),
        ("purva_bhadrapada", "sun", 320.0),
        ("uttara_bhadrapada", "moon", 333.333333),
        ("revati", "moon", 346.666667),
    ]

    moon = get_planet_position("moon", dt, ayanamsa=ayanamsa)
    moon_lon = moon["sidereal_longitude"]

    # Find the current nakshatra
    idx = 0
    for i, (name, lord, start_deg) in enumerate(nakshatras):
        next_start = nakshatras[(i + 1) % len(nakshatras)][2]
        if next_start > start_deg:
            if moon_lon >= start_deg and moon_lon < next_start:
                idx = i
                break
        else:
            # revati wraps around
            if moon_lon >= start_deg or moon_lon < next_start:
                idx = i
                break

    n = nakshatras[idx]
    start_deg = n[2]
    next_idx = (idx + 1) % len(nakshatras)
    next_start = nakshatras[next_idx][2]

    # Handle revati wrapping
    if next_start < start_deg:
        nakshatra_width = (360 - start_deg) + next_start
    else:
        nakshatra_width = next_start - start_deg

    # Completed fraction of this nakshatra
    if moon_lon >= start_deg:
        completed = moon_lon - start_deg
    else:
        completed = (360 - start_deg) + moon_lon

    fraction = completed / nakshatra_width

    # The balance remaining in this nakshatra (in years of the dasha lord)
    lord = n[1]
    lord_years = DASHA_YEARS[lord]
    remaining_fraction = 1.0 - fraction
    remaining_years = remaining_fraction * lord_years

    # Find the index of this nakshatra's lord in the dasha cycle
    lord_order_idx = DASHA_INDEX[lord]

    return lord_order_idx, remaining_years * 365.25  # convert to days


def calculate_dashas(
    dt: datetime,
    ayanamsa: str = "lahiri",
    count: int = 5,
) -> list[VimshottariDasha]:
    """Calculate Vimshottari dasha periods starting from birth.

    Returns a list of major dasha periods covering from birth forward.
    """
    start_lord_idx, remaining_days = _moon_nakshatra_at_birth(dt, ayanamsa)

    dashas: list[VimshottariDasha] = []
    current_date = dt
    remaining = remaining_days

    # First dasha starts at birth with the remaining balance
    first_lord = DASHA_PLANETS[start_lord_idx]
    first_years = remaining / 365.25
    if first_years > 0:
        first_end = dt + timedelta(days=remaining)
        d = VimshottariDasha(
            lord=first_lord,
            start=dt,
            end=first_end,
            total_years=first_years,
        )
        dashas.append(d)
        current_date = first_end

        # If we need more, continue with next planets in the cycle
        next_idx = (start_lord_idx + 1) % len(DASHA_PLANETS)
    else:
        # Already complete, start from next in cycle
        next_idx = (start_lord_idx + 1) % len(DASHA_PLANETS)
        current_date = dt

    # Generate remaining dashas to cover the requested count
    generated = 1 if first_years > 0 else 0
    current_idx = next_idx

    while generated < count:
        lord = DASHA_PLANETS[current_idx]
        years = DASHA_YEARS[lord]
        days = years * 365.25
        end_date = current_date + timedelta(days=days)

        d = VimshottariDasha(
            lord=lord,
            start=current_date,
            end=end_date,
            total_years=years,
        )
        dashas.append(d)
        current_date = end_date
        current_idx = (current_idx + 1) % len(DASHA_PLANETS)
        generated += 1

    return dashas


def get_current_dasha(
    dt: datetime,
    current_date: datetime,
    ayanamsa: str = "lahiri",
) -> VimshottariDasha | None:
    """Find the active dasha at a given date based on birth chart."""
    dashas = calculate_dashas(dt, ayanamsa, count=20)
    for d in dashas:
        if d.start <= current_date < d.end:
            return d
    return None