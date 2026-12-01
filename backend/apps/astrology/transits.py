"""Transit calculator — compare current sky positions with a natal chart.

Transits compare where planets are now (transit) with where they were
at the moment of birth (natal), looking for meaningful aspects.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from apps.ephemeris.planets import get_planet_position
from apps.ephemeris.aspects import MAJOR_ASPECTS


@dataclass
class TransitAspect:
    """A single transit aspect between a transiting planet and a natal planet."""

    transit_planet: str
    natal_planet: str
    aspect: str
    orb: float
    applying: bool  # True if the aspect is tightening

    def to_dict(self) -> dict:
        return {
            "transit_planet": self.transit_planet,
            "natal_planet": self.natal_planet,
            "aspect": self.aspect,
            "orb": round(self.orb, 2),
            "applying": self.applying,
        }


@dataclass
class TransitAnalyzer:
    """Analyze transits from a natal chart."""

    natal_dt: datetime
    transit_dt: datetime
    ayanamsa: str = "lahiri"
    orb: float = 8.0

    _natal_positions: dict[str, float] = field(default_factory=dict)
    _transit_positions: dict[str, float] = field(default_factory=dict)

    def _compute_positions(self) -> None:
        """Compute natal and transit positions for all planets."""
        PLANETS = (
            "sun", "moon", "mercury", "venus", "mars",
            "jupiter", "saturn", "uranus", "neptune",
        )
        for p in PLANETS:
            self._natal_positions[p] = get_planet_position(
                p, self.natal_dt, ayanamsa=self.ayanamsa
            )["sidereal_longitude"]
            self._transit_positions[p] = get_planet_position(
                p, self.transit_dt, ayanamsa=self.ayanamsa
            )["sidereal_longitude"]

    def _is_applying(
        self,
        planet: str,
        transit_lon: float,
        natal_lon: float,
        aspect_angle: float,
    ) -> bool:
        """Check if a transit aspect is applying (getting tighter).

        We check if the transiting planet is moving toward the exact aspect
        by comparing its current position with where it was 7 days ago.
        """
        if "moon" in planet.lower():
            past_days = 1
        else:
            past_days = 7

        past_dt = self.transit_dt - __import__("datetime").timedelta(days=past_days)
        past_lon = get_planet_position(
            planet, past_dt, ayanamsa=self.ayanamsa
        )["sidereal_longitude"]

        # Current distance to exact aspect
        current_diff = transit_lon - natal_lon - aspect_angle
        current_diff = (current_diff + 540) % 360 - 180
        current_dist = abs(current_diff)

        # Past distance
        past_diff = past_lon - natal_lon - aspect_angle
        past_diff = (past_diff + 540) % 360 - 180
        past_dist = abs(past_diff)

        return current_dist < past_dist

    def find_active_transits(self) -> list[TransitAspect]:
        """Find all active transit aspects between current sky and natal chart.

        Only outer planets and the moon are used as transiting bodies
        for meaningful transit analysis. The sun and personal planets
        are also included.
        """
        self._compute_positions()

        results: list[TransitAspect] = []
        transit_planets = list(self._transit_positions.keys())
        natal_planets = list(self._natal_positions.keys())

        for tp in transit_planets:
            for np_name in natal_planets:
                t_lon = self._transit_positions[tp]
                n_lon = self._natal_positions[np_name]

                for aspect_angle, aspect_name in MAJOR_ASPECTS:
                    diff = t_lon - n_lon - aspect_angle
                    diff = (diff + 540) % 360 - 180
                    orb = abs(diff)

                    if orb <= self.orb:
                        # Determine applying/retrograde
                        app = self._is_applying(tp, t_lon, n_lon, aspect_angle)
                        results.append(TransitAspect(
                            transit_planet=tp,
                            natal_planet=np_name,
                            aspect=aspect_name,
                            orb=orb,
                            applying=app,
                        ))

        return results


def calculate_transits(
    natal_dt: datetime,
    transit_dt: datetime,
    ayanamsa: str = "lahiri",
    orb: float = 8.0,
) -> list[TransitAspect]:
    """Calculate active transits for a birth chart at a given date."""
    analyzer = TransitAnalyzer(
        natal_dt=natal_dt,
        transit_dt=transit_dt,
        ayanamsa=ayanamsa,
        orb=orb,
    )
    return analyzer.find_active_transits()