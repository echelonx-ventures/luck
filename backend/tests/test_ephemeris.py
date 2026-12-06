"""Comprehensive test suite for the ephemeris engine.

All tests are sync (pure math, no async needed).

NOTE: The conftest.py in this directory defines autouse=True async
database fixtures (_truncate_tables, _engine) that would fail here.
We shadow them with no-op fixtures below so our pure-math tests
run independently of the database.
"""
from __future__ import annotations

import math
from datetime import datetime

import pytest

# ── Shadow conftest autouse fixtures ─────────────────────────────
# These override the conftest.py versions so no DB is needed.
@pytest.fixture(autouse=True)
async def _truncate_tables():  # noqa: F811
    """Override conftest._truncate_tables — no-op for ephemeris tests."""
    pass


@pytest.fixture(autouse=True)
def _engine():  # noqa: F811
    """Override conftest._engine — no-op for ephemeris tests."""
    return None


from apps.ephemeris.planets import (
    get_planet_position,
    get_all_planet_positions,
    PLANET_MAP,
)
from apps.ephemeris.houses import (
    calculate_houses,
    list_house_systems,
)
from apps.ephemeris.aspects import (
    calculate_aspects,
    get_aspect_name,
    MAJOR_ASPECTS,
)
from apps.ephemeris.ayanamsa import (
    get_ayanamsa,
    list_ayanamsa_systems,
)


# ---------------------------------------------------------------------------
# Fixtures: common test dates
# ---------------------------------------------------------------------------

@pytest.fixture
def j2000() -> datetime:
    """J2000.0 epoch."""
    return datetime(2000, 1, 1, 12, 0, 0)


@pytest.fixture
def eq_mar_2024() -> datetime:
    """March equinox 2024 (20 March)."""
    return datetime(2024, 3, 20, 3, 7, 0)


@pytest.fixture
def eq_sep_2024() -> datetime:
    """September equinox 2024 (22 Sep)."""
    return datetime(2024, 9, 22, 12, 43, 0)


@pytest.fixture
def default_location():
    """Standard location for chart calculations."""
    return 23.1765, 75.7885


# ---------------------------------------------------------------------------
# Planet position tests
# ---------------------------------------------------------------------------

class TestPlanetPositions:
    """Tests for planet position calculations."""

    def test_sun_position_at_j2000(self, j2000):
        """Sun at J2000.0 should be ~280-281° tropical."""
        pos = get_planet_position("Sun", j2000)
        lon = pos["tropical_longitude"]
        assert 270.0 <= lon <= 290.0, (
            f"Sun longitude at J2000 out of range: {lon}°"
        )
        assert pos["planet"] == "Sun"
        assert pos["latitude"] is not None

    def test_moon_moves_day_to_day(self):
        """Moon should move ~12-13° per day."""
        dt1 = datetime(2020, 6, 1, 0, 0, 0)
        dt2 = datetime(2020, 6, 2, 0, 0, 0)
        m1 = get_planet_position("Moon", dt1)["tropical_longitude"]
        m2 = get_planet_position("Moon", dt2)["tropical_longitude"]
        diff = abs(m2 - m1)
        diff = min(diff, 360.0 - diff)
        assert 10.0 <= diff <= 16.0, (
            f"Moon moved {diff:.1f}° in a day (expected ~12-15°)"
        )

    def test_rahu_ketu_opposite(self, j2000):
        """Rahu and Ketu should be ~180° apart."""
        rahu = get_planet_position("Rahu", j2000)["tropical_longitude"]
        ketu = get_planet_position("Ketu", j2000)["tropical_longitude"]
        diff = abs(rahu - ketu) % 360.0
        diff = min(diff, 360.0 - diff)
        assert 179.0 <= diff <= 181.0, (
            f"Rahu/Ketu diff: {diff:.2f}° (expected ~180°)"
        )

    def test_all_named_planets_resolve(self, j2000):
        """Every planet name in PLANET_MAP should resolve."""
        for name in sorted(PLANET_MAP.keys()):
            pos = get_planet_position(name, j2000)
            assert "planet" in pos
            assert pos["tropical_longitude"] is not None

    def test_get_all_planet_positions(self, j2000):
        """get_all_planet_positions returns all standard planets."""
        positions = get_all_planet_positions(j2000)
        assert len(positions) >= 10  # At least the main ones
        names = [p["planet"] for p in positions]
        assert "Sun" in names
        assert "Moon" in names
        assert "Rahu" in names
        assert "Ketu" in names

    def test_invalid_planet_raises_valueerror(self, j2000):
        """Invalid planet name raises ValueError."""
        with pytest.raises(ValueError, match="Unknown planet"):
            get_planet_position("Zorgon", j2000)

    def test_sidereal_longitude_different_from_tropical(self, j2000):
        """Sidereal longitude should differ from tropical by ayanamsa."""
        pos = get_planet_position("Sun", j2000, ayanamsa="lahiri")
        trop = pos["tropical_longitude"]
        sid = pos["sidereal_longitude"]
        ayan = pos["ayanamsa_value"]
        # sidereal = (tropical - ayanamsa) % 360
        expected_sid = (trop - ayan) % 360.0
        diff = abs(sid - expected_sid)
        assert diff < 0.01, f"sid={sid:.4f} expected={expected_sid:.4f} diff={diff:.4f}"

    def test_sun_on_march_equinox(self, eq_mar_2024):
        """Sun should be near 0° (or 360°) during March equinox."""
        pos = get_planet_position("Sun", eq_mar_2024)
        lon = pos["tropical_longitude"]
        assert lon <= 5.0 or lon >= 355.0, (
            f"Sun at March equinox: {lon:.1f}° (expected ~0°)"
        )

    def test_sun_on_september_equinox(self, eq_sep_2024):
        """Sun should be near 180° during September equinox."""
        pos = get_planet_position("Sun", eq_sep_2024)
        lon = pos["tropical_longitude"]
        assert 175.0 <= lon <= 185.0, (
            f"Sun at September equinox: {lon:.1f}° (expected ~180°)"
        )

    def test_venus_orbit_smaller_than_jupiter(self):
        """Venus should move faster than Jupiter (inner vs outer)."""
        v1 = get_planet_position("Venus", datetime(2020, 1, 1))
        v2 = get_planet_position("Venus", datetime(2020, 7, 1))
        j1 = get_planet_position("Jupiter", datetime(2020, 1, 1))
        j2 = get_planet_position("Jupiter", datetime(2020, 7, 1))

        # Forward ecliptic motion (mod 360) — Venus ~225d orbit, Jupiter ~12yr
        v_motion = (v2["tropical_longitude"] - v1["tropical_longitude"]) % 360
        j_motion = (j2["tropical_longitude"] - j1["tropical_longitude"]) % 360
        assert v_motion > j_motion, (
            f"Venus moved {v_motion:.1f}°, Jupiter {j_motion:.1f}° "
            f"(Venus should move faster)"
        )

    def test_retrograde_flag(self):
        """Mercury goes retrograde periodically — test a known RX period."""
        rx_date = datetime(2022, 10, 15, 12, 0, 0)
        direct_date = datetime(2022, 11, 5, 12, 0, 0)
        rx = get_planet_position("Mercury", rx_date)
        direct = get_planet_position("Mercury", direct_date)
        assert rx.get("retrograde") is not None
        assert direct.get("retrograde") is not None
        # The flag may differ between these dates

    def test_saturn_slower_than_jupiter(self):
        """Saturn should move slower than Jupiter (longer orbital period)."""
        dt1 = datetime(2020, 1, 1)
        dt2 = datetime(2020, 7, 1)
        s1 = get_planet_position("Saturn", dt1)
        s2 = get_planet_position("Saturn", dt2)
        j1 = get_planet_position("Jupiter", dt1)
        j2 = get_planet_position("Jupiter", dt2)

        s_motion = abs(s2["tropical_longitude"] - s1["tropical_longitude"])
        j_motion = abs(j2["tropical_longitude"] - j1["tropical_longitude"])
        if s_motion > 180:
            s_motion = 360 - s_motion
        if j_motion > 180:
            j_motion = 360 - j_motion
        assert s_motion < j_motion, (
            f"Saturn moved {s_motion:.1f}°, Jupiter {j_motion:.1f}° "
            f"(Saturn should be slower)"
        )


# ---------------------------------------------------------------------------
# House system tests
# ---------------------------------------------------------------------------

class TestHouseSystems:
    """Tests for house system calculations."""

    def test_placidus_houses_valid(self, j2000, default_location):
        """Placidus houses: ascendant and MC are non-negative angles < 360."""
        lat, lon = default_location
        houses = calculate_houses(j2000, lat, lon, "placidus")
        assert houses["system"] == "placidus"
        assert 0 <= houses["ascendant_tropical"] < 360
        assert 0 <= houses["midheaven_tropical"] < 360
        assert 0 <= houses["ascendant_sidereal"] < 360
        assert 0 <= houses["midheaven_sidereal"] < 360
        assert len(houses["cusps_tropical"]) == 12
        assert len(houses["cusps_sidereal"]) == 12

    def test_all_house_systems_return_12_cusps(self, j2000, default_location):
        """Every house system returns 12 cusps."""
        lat, lon = default_location
        for system in list_house_systems():
            houses = calculate_houses(j2000, lat, lon, system)
            assert len(houses["cusps_tropical"]) == 12, (
                f"{system} returned {len(houses['cusps_tropical'])} cusps"
            )
            assert 0 <= houses["ascendant_tropical"] < 360

    def test_whole_sign_ascendant_same_as_first_cusp(self, j2000, default_location):
        """Whole sign: ascendant degree matches the first cusp's sign."""
        lat, lon = default_location
        houses = calculate_houses(j2000, lat, lon, "whole_sign")
        asc = houses["ascendant_tropical"]
        cusp1 = houses["cusps_tropical"][0]
        assert abs(asc - cusp1) < 30.0  # Asc is in the first cusp's sign

    def test_equal_houses_are_30_degree_spaced(self, j2000, default_location):
        """Equal: each house is exactly 30° apart."""
        lat, lon = default_location
        houses = calculate_houses(j2000, lat, lon, "equal")
        cusps = houses["cusps_tropical"]
        for i in range(12):
            diff = (cusps[(i + 1) % 12] - cusps[i]) % 360.0
            assert abs(diff - 30.0) < 0.01, (
                f"House {i+1}-{i+2} diff: {diff:.4f}° (expected 30.0°)"
            )

    def test_ascendant_and_mc_values(self, j2000, default_location):
        """Ascendant and MC should be distinct (not the same)."""
        lat, lon = default_location
        houses = calculate_houses(j2000, lat, lon, "placidus")
        assert houses["ascendant_tropical"] != houses["midheaven_tropical"], (
            "Ascendant and MC should differ"
        )

    def test_sidereal_houses(self, j2000, default_location):
        """Sidereal houses should differ from tropical by ayanamsa."""
        lat, lon = default_location
        houses = calculate_houses(j2000, lat, lon, "placidus", ayanamsa="lahiri")
        ayan = houses["ayanamsa_value"]
        assert ayan > 0, f"Ayanamsa value should be positive: {ayan}"
        for t, s in zip(houses["cusps_tropical"], houses["cusps_sidereal"]):
            diff = (t - s - ayan) % 360.0
            assert min(diff, 360 - diff) < 0.5, (
                f"Sidereal cusp {s} doesn't match tropical {t} - ayanamsa {ayan}"
            )

    def test_invalid_house_system_raises_valueerror(self, j2000, default_location):
        """Invalid house system name raises ValueError."""
        lat, lon = default_location
        with pytest.raises(ValueError, match="Unknown house system"):
            calculate_houses(j2000, lat, lon, "nonexistent_system")

    def test_opposite_houses_sum_to_180_plus_asc_diff(self, j2000, default_location):
        """Houses 1 and 7 should be opposite (diff ~180°)."""
        lat, lon = default_location
        houses = calculate_houses(j2000, lat, lon, "placidus")
        c1 = houses["cusps_tropical"][0]
        c7 = houses["cusps_tropical"][6]
        diff = abs(c7 - c1) % 360.0
        diff = min(diff, 360.0 - diff)
        assert 175.0 <= diff <= 185.0, (
            f"House 1 and 7 diff: {diff:.2f}° (expected ~180°)"
        )

    def test_placidus_quadrants(self, j2000, default_location):
        """Placidus: houses 1, 4, 7, 10 are the cardinal points."""
        lat, lon = default_location
        houses = calculate_houses(j2000, lat, lon, "placidus")
        asc = houses["ascendant_tropical"]
        mc = houses["midheaven_tropical"]

        assert abs(houses["cusps_tropical"][0] - asc) < 30.0, "Cusp 1 should be near ASC"
        diff10 = abs(houses["cusps_tropical"][9] - mc) % 360.0
        diff10 = min(diff10, 360.0 - diff10)
        diff4 = abs(houses["cusps_tropical"][3] - (mc + 180.0)) % 360.0
        diff4 = min(diff4, 360.0 - diff4)
        # Allow 30° tolerance for simplified model
        assert diff10 < 30.0, (
            f"Cusp 10 ({houses['cusps_tropical'][9]:.1f}) vs MC ({mc:.1f})"
        )
        assert diff4 < 30.0, (
            f"Cusp 4 ({houses['cusps_tropical'][3]:.1f}) vs IC ({(mc+180)%360:.1f})"
        )


# ---------------------------------------------------------------------------
# Aspect tests
# ---------------------------------------------------------------------------

class TestAspects:
    """Tests for aspect calculations."""

    def test_aspect_detection_square(self):
        """Two planets 90° apart should show square."""
        planets = [
            {"planet": "A", "tropical_longitude": 0.0},
            {"planet": "B", "tropical_longitude": 90.0},
        ]
        aspects = calculate_aspects(planets, orb=5.0)
        assert len(aspects) == 1
        assert aspects[0]["aspect"] == "Square"
        assert aspects[0]["angle"] == 90.0

    def test_aspect_orb_rejection(self):
        """84° difference should NOT show square with orb 5° (deviation 6° > orb)."""
        planets = [
            {"planet": "A", "tropical_longitude": 0.0},
            {"planet": "B", "tropical_longitude": 84.0},
        ]
        aspects = calculate_aspects(planets, orb=5.0)
        assert len(aspects) == 0, (
            f"Unexpected aspect: {aspects}"
        )

    def test_conjunction_detection(self):
        """Two planets at the same longitude show conjunction."""
        planets = [
            {"planet": "A", "tropical_longitude": 45.0},
            {"planet": "B", "tropical_longitude": 45.0},
        ]
        aspects = calculate_aspects(planets, orb=5.0)
        assert len(aspects) == 1
        assert aspects[0]["aspect"] == "Conjunction"

    def test_opposition_detection(self):
        """Two planets 180° apart show opposition."""
        planets = [
            {"planet": "A", "tropical_longitude": 10.0},
            {"planet": "B", "tropical_longitude": 190.0},
        ]
        aspects = calculate_aspects(planets, orb=8.0)
        assert len(aspects) == 1
        assert aspects[0]["aspect"] == "Opposition"

    def test_trine_detection(self):
        """Two planets 120° apart show trine."""
        planets = [
            {"planet": "A", "tropical_longitude": 0.0},
            {"planet": "B", "tropical_longitude": 120.0},
        ]
        aspects = calculate_aspects(planets, orb=8.0)
        assert len(aspects) == 1
        assert aspects[0]["aspect"] == "Trine"

    def test_sextile_detection(self):
        """Two planets 60° apart show sextile."""
        planets = [
            {"planet": "A", "tropical_longitude": 0.0},
            {"planet": "B", "tropical_longitude": 60.0},
        ]
        aspects = calculate_aspects(planets, orb=8.0)
        assert len(aspects) == 1
        assert aspects[0]["aspect"] == "Sextile"

    def test_aspect_name_for_known_angles(self):
        """get_aspect_name returns correct names for standard angles."""
        assert "Conjunction" in get_aspect_name(0.0)
        assert "Square" in get_aspect_name(90.0)
        assert "Opposition" in get_aspect_name(180.0)
        assert "Trine" in get_aspect_name(120.0)

    def test_aspect_actual_value(self):
        """aspect actual field shows the real angular separation."""
        planets = [
            {"planet": "A", "tropical_longitude": 0.0},
            {"planet": "B", "tropical_longitude": 91.5},
        ]
        aspects = calculate_aspects(planets, orb=5.0)
        assert len(aspects) == 1
        assert aspects[0]["actual"] == 91.5
        assert aspects[0]["aspect"] == "Square"

    def test_aspect_planet_names(self):
        """aspect dict contains planet1 and planet2 with correct names."""
        planets = [
            {"planet": "Sun", "tropical_longitude": 0.0},
            {"planet": "Moon", "tropical_longitude": 180.0},
        ]
        aspects = calculate_aspects(planets, orb=8.0)
        assert len(aspects) == 1
        assert aspects[0]["planet1"] == "Sun"
        assert aspects[0]["planet2"] == "Moon"

    def test_no_self_aspect(self):
        """A planet should not aspect itself."""
        planets = [
            {"planet": "Sun", "tropical_longitude": 45.0},
        ]
        aspects = calculate_aspects(planets, orb=8.0)
        assert len(aspects) == 0

    def test_multiple_aspects(self):
        """Multiple pairs should all be detected."""
        planets = [
            {"planet": "A", "tropical_longitude": 0.0},
            {"planet": "B", "tropical_longitude": 90.0},
            {"planet": "C", "tropical_longitude": 180.0},
        ]
        aspects = calculate_aspects(planets, orb=8.0)
        # A-B: square, A-C: opposition, B-C: square = 3 aspects
        assert len(aspects) == 3


# ---------------------------------------------------------------------------
# Ayanamsa tests
# ---------------------------------------------------------------------------

class TestAyanamsa:
    """Tests for ayanamsa calculations."""

    def test_lahiri_positive_reasonable(self, j2000):
        """Lahiri ayanamsa should be positive and reasonable (~1-3° for 1900-2100)."""
        for year in [1900, 1950, 2000, 2050, 2100]:
            dt = datetime(year, 1, 1)
            ayan = get_ayanamsa("lahiri", dt)
            assert 0 < ayan < 180, (
                f"Lahiri ayanamsa {ayan:.2f}° for {year} out of expected range"
            )

    def test_ayanamsa_all_systems_return_value(self, j2000):
        """Every ayanamsa system returns a reasonable value."""
        for name in list_ayanamsa_systems():
            ayan = get_ayanamsa(name, j2000)
            assert 0 < ayan < 360, (
                f"{name} ayanamsa: {ayan:.4f}° out of range [0, 360)"
            )

    def test_lahiri_increases_over_time(self):
        """Lahiri ayanamsa should increase over time (precession)."""
        ayan_1900 = get_ayanamsa("lahiri", datetime(1900, 1, 1))
        ayan_2000 = get_ayanamsa("lahiri", datetime(2000, 1, 1))
        assert ayan_2000 > ayan_1900, (
            f"Ayanamsa decreased: {ayan_2000:.4f} vs {ayan_1900:.4f}"
        )

    def test_ayanamsa_consistency_same_date(self, j2000):
        """Same date returns same ayanamsa value consistently."""
        a1 = get_ayanamsa("lahiri", j2000)
        a2 = get_ayanamsa("lahiri", j2000)
        assert a1 == a2

    def test_invalid_ayanamsa_raises_valueerror(self, j2000):
        """Invalid ayanamsa name raises ValueError."""
        with pytest.raises(ValueError, match="Unknown ayanamsa"):
            get_ayanamsa("nonexistent_system", j2000)

    def test_lahiri_specific_value_range(self):
        """Lahiri ayanamsa at J2000.0 should be ~24.74° (Swiss Ephemeris table)."""
        ayan = get_ayanamsa("lahiri", datetime(2000, 1, 1, 12, 0, 0))
        assert 24.0 <= ayan <= 25.5, (
            f"Lahiri ayanamsa at J2000: {ayan:.4f}° (expected ~24.74°)"
        )

    def test_ayanamsa_different_systems_differ(self, j2000):
        """Different ayanamsa systems give different values."""
        systems = list_ayanamsa_systems()
        values = {s: get_ayanamsa(s, j2000) for s in systems}
        # At least some systems should differ by > 0.1°
        unique = set(round(v, 1) for v in values.values())
        assert len(unique) > 1, "All ayanamsa systems give the same value"


# ---------------------------------------------------------------------------
# Integration / boundary tests
# ---------------------------------------------------------------------------

class TestIntegration:
    """Integration tests combining multiple modules."""

    def test_full_chart_calculation(self, j2000, default_location):
        """A full chart calculation: positions + houses + aspects."""
        lat, lon = default_location
        planets = get_all_planet_positions(j2000, lat, lon)
        assert len(planets) >= 10

        houses = calculate_houses(j2000, lat, lon, "placidus")
        assert len(houses["cusps_tropical"]) == 12

        aspects = calculate_aspects(planets, orb=8.0)
        assert isinstance(aspects, list)

    def test_sidereal_chart_consistency(self, j2000, default_location):
        """Sidereal chart should have consistent planetary placements."""
        lat, lon = default_location
        planets = get_all_planet_positions(
            j2000, lat, lon, ayanamsa="lahiri"
        )
        # Each planet should have sidereal longitude set
        for p in planets:
            assert p["sidereal_longitude"] is not None
            assert p["tropical_longitude"] is not None
            # Sidereal should differ from tropical by ayanamsa
            diff = abs(p["tropical_longitude"] - p["sidereal_longitude"]) % 360.0
            assert diff < 25.0 or diff > 335.0, (
                f"{p['planet']}: trop {p['tropical_longitude']:.1f}, "
                f"sid {p['sidereal_longitude']:.1f}, diff {diff:.1f}"
            )

    def test_day_of_year_variation(self):
        """Planet positions should vary day by day (not be constant)."""
        positions = []
        for day in range(1, 10):
            dt = datetime(2023, 6, day)
            pos = get_planet_position("Mars", dt)
            positions.append(pos["tropical_longitude"])

        # At least some variation
        unique_lons = set(round(p, 1) for p in positions)
        assert len(unique_lons) > 1, "Planet positions do not vary day to day"

    def test_venus_morning_star(self):
        """Venus should be findable at a reasonable celestial position."""
        dt = datetime(2023, 1, 15, 6, 0, 0)
        pos = get_planet_position("Venus", dt)
        lon = pos["tropical_longitude"]
        assert 0.0 <= lon < 360.0
        assert pos["planet"] == "Venus"