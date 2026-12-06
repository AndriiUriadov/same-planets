"""Axial tilts of the planets (feature 006: FR-001 - FR-005; research R-01).

Every planet turns about an axis tilted from the perpendicular to its orbit by its obliquity
(NASA Planetary Fact Sheet, "obliquity to orbit"). The game assumes that all orbits lie in one
plane, seen ``view.view_elevation_deg`` from above, so the perpendicular is vertical on screen;
every axis leans sideways, its upper end to the right. An obliquity above 90 degrees means that the
planet turns the other way (Venus, Uranus): the map's north pole stays on the north side of the
orbital plane and the rotation is reversed, so no texture is flipped. Saturn is the exception: its
game tilt and the openness of its rings come from the view settings (feature 004, mirrored in
feature 006).

Screen coordinates: x right, y up, z toward the viewer. An orientation is the tilt of the map's
north pole in the screen plane (degrees, counter-clockwise from vertical) and its elevation toward
the viewer, as ``SphereMaps`` and ``ring_layers`` take them. Only ``math``; no pygame, no NumPy.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from types import MappingProxyType

from same_planets.config import ViewConfig
from same_planets.core.types import PlanetType

_DEFAULT_VIEW = ViewConfig()

type Orientation = tuple[float, float | None]
"""Tilt in the screen plane and viewing elevation, degrees; ``None`` means the view's own."""

OBLIQUITY_DEG: Mapping[PlanetType, float] = MappingProxyType(
    {
        PlanetType.MERCURY: 0.034,
        PlanetType.VENUS: 177.4,
        PlanetType.EARTH: 23.4,
        PlanetType.MARS: 25.2,
        PlanetType.JUPITER: 3.1,
        PlanetType.SATURN: 26.7,
        PlanetType.URANUS: 97.8,
        PlanetType.NEPTUNE: 28.3,
    }
)
"""Axial tilt of each planet to its orbit, degrees (NASA Planetary Fact Sheet). Saturn's value is
kept for the game's description; on screen Saturn uses its game tilt."""


def spin_axis(obliquity_deg: float, view_elevation_deg: float) -> tuple[float, float, float]:
    """The rotation axis (right-hand rule) as a unit vector in screen coordinates.

    The perpendicular to the orbital plane is ``(0, cos e, sin e)`` for the viewing elevation
    ``e``; the axis is turned from it by the obliquity toward the right.
    """
    tilt = math.radians(obliquity_deg)
    elevation = math.radians(view_elevation_deg)
    return (
        math.sin(tilt),
        math.cos(tilt) * math.cos(elevation),
        math.cos(tilt) * math.sin(elevation),
    )


def is_retrograde(kind: PlanetType) -> bool:
    """Whether the planet turns the other way: an obliquity above 90 degrees (Venus, Uranus)."""
    return OBLIQUITY_DEG[kind] > 90.0


def body_orientation(kind: PlanetType, view: ViewConfig = _DEFAULT_VIEW) -> tuple[float, float]:
    """How a planet is turned on screen: tilt and elevation of the map's north pole, degrees."""
    if kind is PlanetType.SATURN:
        return view.saturn_tilt_deg, math.degrees(math.asin(view.saturn_ring_openness))
    x, y, z = spin_axis(OBLIQUITY_DEG[kind], view.view_elevation_deg)
    if is_retrograde(kind):  # the north pole is the other end of the axis
        x, y, z = -x, -y, -z
    return math.degrees(math.atan2(-x, y)), math.degrees(math.asin(max(-1.0, min(1.0, z))))
