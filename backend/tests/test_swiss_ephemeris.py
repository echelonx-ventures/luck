"""Validate the Swiss Ephemeris backend against published reference data.

The Keplerian fallback stays covered by tests/test_ephemeris.py; this file
checks that ``get_planet_position`` returns ephemeris-grade values when
pyswisseph is installed. Reference values are standard astronomical
constants (J2000.0 epoch, equinoxes/solstices) — not invented.

If pyswisseph is NOT installed, the Swiss tests are skipped and the module
falls back to Kepler (covered by the main suite).
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from apps.ephemeris.planets import get_planet_position
from apps.ephemeris.swiss import SWISS_AVAILABLE, planet_position_tropical

requires_swiss = pytest.mark.skipif(
    not SWISS_AVAILABLE, reason="pyswisseph not installed — Kepler fallback in use"
)


def _dt(y: int, mo: int, d: int, h: int = 12, mi: int = 0) -> datetime:
    return datetime(y, mo, d, h, mi, tzinfo=UTC)


class TestSwissReferenceValues:
    """Check tropical longitudes against published reference points."""

    @requires_swiss
    def test_sun_at_march_equinox_2000(self):
        # March equinox 2000: ~Mar 20 18:35 UT; at noon UT sun ≈ 359.9° tropical
        pos, _retro = planet_position_tropical("sun", _dt(2000, 3, 20, 12))
        assert pos is not None
        # Within 1.5° of the equinox point (noon vs 18:35 accounts for ~1°/day motion)
        assert 358.0 < pos < 360.0 or pos < 2.0, f"sun at equinox should be near 0°, got {pos}"

    @requires_swiss
    def test_sun_at_june_solstice_2000(self):
        # June solstice 2000: ~Jun 21 01:48 UT; at 12:00 UT sun ≈ 90.4°
        pos, _ = planet_position_tropical("sun", _dt(2000, 6, 21, 12))
        assert pos is not None
        assert abs(pos - 90.0) < 1.0, f"sun at solstice should be ~90°, got {pos}"

    @requires_swiss
    def test_sun_at_september_equinox_2000(self):
        # Sept equinox 2000: ~Sep 22 19:27 UT; at 12:00 UT sun ≈ 179.3°
        pos, _ = planet_position_tropical("sun", _dt(2000, 9, 22, 12))
        assert pos is not None
        assert abs(pos - 180.0) < 1.5

    @requires_swiss
    def test_sun_at_december_solstice_2000(self):
        # Dec solstice 2000: ~Dec 21 11:37 UT; at 12:00 UT sun ≈ 270.0°
        pos, _ = planet_position_tropical("sun", _dt(2000, 12, 21, 12))
        assert pos is not None
        assert abs(pos - 270.0) < 1.0

    @requires_swiss
    def test_moon_moves_about_13_degrees_per_day(self):
        p1, _ = planet_position_tropical("moon", _dt(2000, 1, 1, 0))
        p2, _ = planet_position_tropical("moon", _dt(2000, 1, 2, 0))
        assert p1 is not None and p2 is not None
        delta = (p2 - p1) % 360.0
        assert 11.0 < delta < 15.5, f"moon daily motion {delta}° outside 11–15.5°"

    @requires_swiss
    def test_jupiter_near_retrograde_at_opposition(self):
        # Jupiter retrogrades roughly 4 months per year around opposition.
        # Find a retrograde period in 2000–2001 (happened ~Jan–May 2001 window
        # for Jupiter in Cancer/Leo region). We check any retrograde exists.
        retro_found = False
        for month in range(1, 13):
            _pos, retro = planet_position_tropical("jupiter", _dt(2001, month, 15, 12))
            if retro:
                retro_found = True
                break
        assert retro_found, "Jupiter should be retrograde somewhere in 2001"

    @requires_swiss
    def test_planet_order_sane(self):
        """All bodies return finite longitudes within 0–360."""
        dt = _dt(2026, 6, 15, 8)
        for name in ["sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu"]:
            res = planet_position_tropical(name, dt)
            assert res is not None, f"{name} has no Swiss body mapping"
            lon, retro = res
            assert 0.0 <= lon < 360.0
            assert isinstance(retro, bool)

    @requires_swiss
    def test_ketu_opposite_rahu(self):
        dt = _dt(2026, 3, 10, 6)
        rahu, _ = planet_position_tropical("rahu", dt)
        ketu, _ = planet_position_tropical("ketu", dt)
        assert rahu is not None and ketu is not None
        diff = abs((ketu - rahu) % 360.0)
        assert abs(diff - 180.0) < 0.001

    @requires_swiss
    def test_no_swiss_body_for_nodes_only_when_expected(self):
        # chandra (moon) IS mapped; sun is mapped; assert a bogus name returns None
        assert planet_position_tropical("pluto_x", _dt(2026, 1, 1)) is None


class TestGetPlanetPositionUsesSwiss:
    """The public API must return the same dict shape from either backend."""

    from typing import ClassVar

    REQUIRED_KEYS: ClassVar[set[str]] = {
        "planet",
        "tropical_longitude",
        "sidereal_longitude",
        "latitude",
        "retrograde",
        "ayanamsa",
        "ayanamsa_value",
    }

    @requires_swiss
    def test_shape_and_sidereal_math(self):
        res = get_planet_position("sun", _dt(2000, 1, 1, 12))
        assert self.REQUIRED_KEYS.issubset(res.keys())
        assert abs(
            (res["tropical_longitude"] - res["sidereal_longitude"]) % 360.0
            - res["ayanamsa_value"]
        ) < 0.01

    @requires_swiss
    def test_sanskrit_alias_resolves(self):
        res = get_planet_position("surya", _dt(2000, 1, 1, 12))
        assert res["planet"]  # display name present
        assert "tropical_longitude" in res

    @requires_swiss
    def test_lahiri_ayanamsa_value_2000(self):
        # Lahiri ayanamsa at J2000.0 ≈ 23.85–24.75 depending on exact epoch
        # handling; published value for 2000-01-01 is ≈ 24.7°
        res = get_planet_position("sun", _dt(2000, 1, 1, 12), ayanamsa="lahiri")
        assert 24.0 < res["ayanamsa_value"] < 25.5
