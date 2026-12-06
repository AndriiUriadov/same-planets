"""Axial tilts of the planets (feature 006: FR-001 - FR-003, FR-005; research R-01).

The orientation of every planet follows from its obliquity: all orbits in one plane seen 18
degrees from above, every axis leaning sideways with its upper end to the right, the map's north
pole on the north side of the orbital plane. Saturn keeps its game tilt from the view settings.
"""

import math

import pytest

from same_planets.config import ViewConfig
from same_planets.core.types import PlanetType
from same_planets.ui.axes import OBLIQUITY_DEG, body_orientation, is_retrograde, spin_axis

VIEW = ViewConfig()

NASA = {  # NASA Planetary Fact Sheet, obliquity to orbit, degrees (FR-001)
    PlanetType.MERCURY: 0.034,
    PlanetType.VENUS: 177.4,
    PlanetType.EARTH: 23.4,
    PlanetType.MARS: 25.2,
    PlanetType.JUPITER: 3.1,
    PlanetType.SATURN: 26.7,
    PlanetType.URANUS: 97.8,
    PlanetType.NEPTUNE: 28.3,
}

EXPECTED = {  # (tilt counter-clockwise from vertical, elevation toward the viewer), degrees
    PlanetType.MERCURY: (-0.04, 18.00),
    PlanetType.VENUS: (2.73, 17.98),
    PlanetType.EARTH: (-24.47, 16.48),
    PlanetType.MARS: (-26.33, 16.24),
    PlanetType.JUPITER: (-3.26, 17.97),
    PlanetType.URANUS: (82.58, 2.40),
    PlanetType.NEPTUNE: (-29.52, 15.79),
}


def north_on_screen(tilt_deg, elevation_deg):
    """The map's north pole in screen coordinates for an orientation (as ``SphereMaps`` uses it)."""
    t, e = math.radians(tilt_deg), math.radians(elevation_deg)
    return (-math.sin(t) * math.cos(e), math.cos(t) * math.cos(e), math.sin(e))


def test_obliquity_table():  # FR-001
    assert dict(OBLIQUITY_DEG) == NASA
    assert set(OBLIQUITY_DEG) == set(PlanetType)
    assert all(0.0 <= value <= 180.0 for value in OBLIQUITY_DEG.values())
    with pytest.raises(TypeError):
        OBLIQUITY_DEG[PlanetType.EARTH] = 0.0  # type: ignore[index]


@pytest.mark.parametrize("obliquity", [0.0, 23.4, 90.0, 177.4])
def test_spin_axis(obliquity):
    e, v = math.radians(obliquity), math.radians(18.0)
    expected = (math.sin(e), math.cos(e) * math.cos(v), math.cos(e) * math.sin(v))
    axis = spin_axis(obliquity, 18.0)
    assert axis == pytest.approx(expected, abs=1e-12)
    assert math.hypot(*axis) == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize("kind", list(EXPECTED))
def test_orientation_of_each_planet(kind):  # FR-002: the table of the specification
    tilt, elevation = body_orientation(kind, VIEW)
    assert tilt == pytest.approx(EXPECTED[kind][0], abs=0.01)
    assert elevation == pytest.approx(EXPECTED[kind][1], abs=0.01)


@pytest.mark.parametrize("kind", list(EXPECTED))
def test_north_pole_is_the_spin_axis_or_its_opposite(kind):  # FR-003
    north = north_on_screen(*body_orientation(kind, VIEW))
    spin = spin_axis(OBLIQUITY_DEG[kind], VIEW.view_elevation_deg)
    sign = -1.0 if is_retrograde(kind) else 1.0
    assert north == pytest.approx(tuple(sign * c for c in spin), abs=1e-9)
    assert north[1] > 0.0  # always on the north side of the orbital plane: upper half of the view


def test_saturn_orientation_comes_from_the_view_settings():  # FR-005
    tilt, elevation = body_orientation(PlanetType.SATURN, VIEW)
    assert tilt == VIEW.saturn_tilt_deg
    assert elevation == pytest.approx(math.degrees(math.asin(VIEW.saturn_ring_openness)))
    other = ViewConfig(saturn_tilt_deg=30.0, saturn_ring_openness=0.5)
    assert body_orientation(PlanetType.SATURN, other) == pytest.approx((30.0, 30.0))


def test_only_venus_and_uranus_turn_backwards():  # FR-003
    assert {kind for kind in PlanetType if is_retrograde(kind)} == {
        PlanetType.VENUS,
        PlanetType.URANUS,
    }


@pytest.mark.parametrize("kind", list(PlanetType))
def test_no_axis_points_at_the_viewer(kind):  # constitution, principle V
    _, elevation = body_orientation(kind, VIEW)
    assert 0.0 <= elevation <= 24.0


def test_orientation_follows_the_viewing_angle():
    side_on = ViewConfig(view_elevation_deg=0.0)
    assert body_orientation(PlanetType.EARTH, side_on) == pytest.approx((-23.4, 0.0), abs=1e-9)
    assert body_orientation(PlanetType.VENUS, side_on) == pytest.approx((2.6, 0.0), abs=1e-9)
