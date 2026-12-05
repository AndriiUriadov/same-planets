"""Saturn's rings: clipped at the cell, correct overlap with the sphere, seen as an ellipse
(FR-022, FR-023, FR-043; feature 003: FR-003 - FR-005 — the sphere fills 0.92 of the cell and the
rings are cut off by the cell's sides)."""

import math

import numpy as np
import pygame
import pytest

from same_planets.config import QualityProfile, ViewConfig
from same_planets.core.types import PlanetType
from same_planets.ui.frames import FrameCache
from same_planets.ui.sphere import ring_layers

VIEW = ViewConfig()
CELL = 100
DIAMETER = 92  # 0.92 of the cell
R = DIAMETER / 2
SIN_E = math.sin(math.radians(VIEW.view_elevation_deg))
RING_INNER, RING_OUTER = 1.05, 1.35  # feature 003, FR-005: in sphere radii


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


def strip():
    ring = np.zeros((8, 256, 4), dtype=np.uint8)
    ring[..., :3] = 200
    ring[..., 3] = 255  # fully opaque ring: easiest to measure
    return ring


def layers():
    return ring_layers(strip(), CELL, DIAMETER, VIEW)


def nonzero_extent(alpha):
    cols = np.nonzero(alpha.max(axis=0))[0]
    rows = np.nonzero(alpha.max(axis=1))[0]
    return cols[0], cols[-1], rows[0], rows[-1]


def offsets():
    """Pixel-centre offsets from the cell centre in sphere radii: x right, y up; shape (CELL,)."""
    centres = np.arange(CELL) + 0.5 - CELL / 2
    return centres / R, -centres / R


def test_layers_are_cell_sized_and_clipped_at_the_sides():  # FR-003
    for layer in layers():
        assert layer.shape == (CELL, CELL, 4)
    alpha = np.maximum(layers()[0][..., 3], layers()[1][..., 3])
    assert alpha[0, :].max() == alpha[-1, :].max() == 0  # top and bottom stay inside the cell
    assert max(alpha[:, 0].max(), alpha[:, -1].max()) > 0  # the sides are cut off by the cell


def test_back_layer_is_the_far_half_and_front_layer_the_near_half():  # FR-004
    back, front = layers()
    centre = CELL // 2
    back_rows = np.nonzero(back[..., 3].max(axis=1))[0]
    front_rows = np.nonzero(front[..., 3].max(axis=1))[0]
    assert back_rows.max() <= centre  # far half: above the centre on screen
    assert front_rows.min() >= centre - 1  # near half: below the centre on screen


def test_front_layer_only_where_ring_is_nearer_than_the_sphere():  # FR-004
    _, front = layers()
    e = math.radians(VIEW.view_elevation_deg)
    for row, col in zip(*np.nonzero(front[..., 3] > 128), strict=True):
        x = (col + 0.5 - CELL / 2) / R
        y = -(row + 0.5 - CELL / 2) / R
        if x * x + y * y >= 1:
            continue  # outside the disc: nothing to hide behind
        sphere_depth = math.sqrt(1 - x * x - y * y)
        ring_depth = -y * math.cos(e) / math.sin(e)
        assert ring_depth > sphere_depth


def test_rings_look_like_an_ellipse_not_a_line():  # FR-005
    back, front = layers()
    alpha = np.maximum(back[..., 3], front[..., 3])
    left, right, top, bottom = nonzero_extent(alpha)
    height = bottom - top + 1
    expected = 2 * RING_OUTER * R * SIN_E  # full height of the ellipse
    assert abs(height - expected) <= 0.10 * expected
    assert right - left + 1 == CELL  # clipped by the cell, so as wide as the cell


def test_ring_radii_on_the_centre_column():  # FR-005: rings from 1.05 to 1.35 sphere radii
    assert (VIEW.ring_inner, VIEW.ring_outer) == (RING_INNER, RING_OUTER)
    _, front = layers()
    rows = np.nonzero(front[:, CELL // 2, 3] > 128)[0]
    top_edge = rows[0] - CELL / 2  # below the centre, in pixels
    bottom_edge = rows[-1] + 1 - CELL / 2
    assert abs(top_edge - RING_INNER * R * SIN_E) <= 1
    assert abs(bottom_edge - RING_OUTER * R * SIN_E) <= 1


def test_ring_band_is_visible():  # FR-005: crosses the sphere, edges remain in the cell
    _, front = layers()
    x, y = offsets()
    disc = x[None, :] ** 2 + y[:, None] ** 2 < 1
    opaque = front[..., 3] > 128
    assert (opaque & disc).sum() >= 50
    left = np.broadcast_to(x[None, :] < 0, disc.shape)
    assert (opaque & ~disc & left).sum() >= 5
    assert (opaque & ~disc & ~left).sum() >= 5


def test_saturn_frame_keeps_the_common_sphere_diameter():  # FR-002, SC-003
    rng = np.random.default_rng(2)
    textures = {kind: rng.integers(0, 256, (64, 128, 3), dtype=np.uint8) for kind in PlanetType}
    frames = FrameCache(textures, QualityProfile(36, True), VIEW, ring=strip())
    frames.set_diameter(DIAMETER, CELL)
    saturn = frames.get(PlanetType.SATURN, 0.0)
    earth = frames.get(PlanetType.EARTH, 0.0)
    assert saturn.get_size() == (CELL, CELL)
    assert earth.get_size() == (DIAMETER, DIAMETER)
    alpha = pygame.surfarray.array_alpha(saturn).T
    _, _, top, bottom = nonzero_extent(alpha)
    assert abs((bottom - top + 1) - DIAMETER) <= 1  # rings are flatter than the sphere


def test_ring_layers_do_not_depend_on_the_phase():
    rng = np.random.default_rng(4)
    textures = {kind: rng.integers(0, 256, (64, 128, 3), dtype=np.uint8) for kind in PlanetType}
    frames = FrameCache(textures, QualityProfile(36, True), VIEW, ring=strip())
    frames.set_diameter(DIAMETER, CELL)
    a = pygame.surfarray.array_alpha(frames.get(PlanetType.SATURN, 0.0))
    b = pygame.surfarray.array_alpha(frames.get(PlanetType.SATURN, 0.5))
    assert np.array_equal(a, b)


@pytest.mark.parametrize("orientation", [{}, {"tilt_deg": 45.0, "elevation_deg": 23.58}])
def test_rings_are_centred_on_the_sphere_in_an_odd_cell(orientation):  # feature 004, R-02
    # In an odd cell the sphere's centre is cell // 2 from the corner (half a pixel off the middle);
    # the rings must share it, so their outline is symmetric under a half turn about that point.
    cell, diameter = 65, 58
    back, front = ring_layers(strip(), cell, diameter, VIEW, **orientation)
    alpha = back[..., 3].astype(int) + front[..., 3]
    block = alpha[: 2 * (cell // 2), : 2 * (cell // 2)]
    assert np.array_equal(block, np.rot90(block, 2))
