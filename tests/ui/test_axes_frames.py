"""Every planet drawn about its own tilted axis, as the frame cache makes it (feature 006: FR-001,
FR-002, FR-006, FR-008; SC-001, SC-005). Surfaces only, no window."""

import math

import numpy as np
import pygame
import pytest

from same_planets.config import QualityProfile, ViewConfig
from same_planets.core.types import PlanetType
from same_planets.ui.frames import FrameCache
from same_planets.ui.sphere import SphereMaps

VIEW = ViewConfig()
PROFILE = QualityProfile(positions_per_turn=36, bilinear=False)
TEX_H, TEX_W = 128, 256
DIAMETERS = (38, 58, 116)  # windows 457 x 487, 690 x 736 and 1350 x 1440

POLE_DIRECTION = {  # where the map's north pole is seen from the disc centre, degrees (y up)
    PlanetType.MERCURY: 89.96,
    PlanetType.VENUS: 92.73,
    PlanetType.EARTH: 65.53,
    PlanetType.MARS: 63.67,
    PlanetType.JUPITER: 86.74,
    PlanetType.SATURN: 90.0 + VIEW.saturn_tilt_deg,  # game tilt; its value: test_rings.py
    PlanetType.URANUS: 172.58,
    PlanetType.NEPTUNE: 60.48,
}


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


def latitudes():
    """Latitude of each texture row, degrees."""
    return 90.0 - (np.arange(TEX_H) + 0.5) / TEX_H * 180.0


def north_texture():
    """Brightness grows smoothly toward the north pole: 255 * max(0, sin latitude) ** 8."""
    rows = 255.0 * np.maximum(0.0, np.sin(np.radians(latitudes()))) ** 8
    return np.repeat(np.rint(rows).astype(np.uint8)[:, None, None], TEX_W, axis=1).repeat(3, axis=2)


def uniform(value):
    return np.full((TEX_H, TEX_W, 3), value, dtype=np.uint8)


def cache(texture, diameter):
    frames = FrameCache({kind: texture for kind in PlanetType}, PROFILE, VIEW, ring=None)
    frames.set_diameter(diameter)
    return frames


def rgba(surface):
    """Surface pixels as an (H, W, 4) array."""
    rgb = pygame.surfarray.array3d(surface).transpose(1, 0, 2)
    alpha = pygame.surfarray.array_alpha(surface).T
    return np.dstack([rgb, alpha])


def angle_between(a, b):
    """Smallest difference of two directions, degrees."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def pole_direction(seen, white):
    """Direction from the disc centre to the weighted centre of the texture, degrees (y up).

    The lighting is divided out with the frame of a white texture; the limb is left out.
    """
    d = seen.shape[0]
    centres = np.arange(d) + 0.5 - d / 2
    x = np.broadcast_to(centres[None, :], (d, d))
    y = np.broadcast_to(-centres[:, None], (d, d))
    lit = white[..., 0].astype(float)
    inner = (np.hypot(x, y) < 0.9 * d / 2) & (white[..., 3] == 255) & (lit > 0)
    weight = np.where(inner, seen[..., 0] / np.maximum(lit, 1.0), 0.0)
    return math.degrees(math.atan2((weight * y).sum(), (weight * x).sum()))


@pytest.mark.parametrize("diameter", DIAMETERS)
@pytest.mark.parametrize("kind", list(PlanetType))
def test_axis_direction_on_the_frame(kind, diameter):  # FR-002, SC-001
    seen = rgba(cache(north_texture(), diameter).get(kind, 0.0))
    white = rgba(cache(uniform(255), diameter).get(kind, 0.0))
    assert angle_between(pole_direction(seen, white), POLE_DIRECTION[kind]) <= 2.0


@pytest.mark.parametrize("diameter", DIAMETERS)
def test_every_sphere_is_round_and_the_same(diameter):  # FR-008, SC-005
    frames = cache(uniform(200), diameter)
    outline = SphereMaps(diameter, TEX_H, TEX_W, VIEW).alpha.T  # surfarray order: x, y
    for kind in PlanetType:
        alpha = pygame.surfarray.array_alpha(frames.get(kind, 0.0))
        assert np.array_equal(alpha, outline), kind
        cols, rows = np.nonzero(alpha.max(axis=1))[0], np.nonzero(alpha.max(axis=0))[0]
        assert abs(len(cols) - len(rows)) <= 1


@pytest.mark.parametrize("kind", list(PlanetType))
def test_outline_and_lighting_do_not_move_while_turning(kind):  # FR-006, SC-005
    frames = cache(uniform(180), 58)
    first = rgba(frames.get(kind, 0.0))
    for position in (9, 18, 27):
        assert np.array_equal(rgba(frames.get(kind, position / 36)), first), position
