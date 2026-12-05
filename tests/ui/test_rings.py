"""Saturn's rings: inside the cell, correct overlap with the sphere, seen as an ellipse
(FR-022, FR-023, FR-043)."""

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
DIAMETER = 64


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


def test_layers_are_cell_sized_and_transparent_at_the_border():
    for layer in layers():
        assert layer.shape == (CELL, CELL, 4)
        alpha = layer[..., 3]
        assert alpha[0, :].max() == alpha[-1, :].max() == 0
        assert alpha[:, 0].max() == alpha[:, -1].max() == 0


def test_back_layer_is_the_far_half_and_front_layer_the_near_half():
    back, front = layers()
    centre = CELL // 2
    back_rows = np.nonzero(back[..., 3].max(axis=1))[0]
    front_rows = np.nonzero(front[..., 3].max(axis=1))[0]
    assert back_rows.max() <= centre  # far half: above the centre on screen
    assert front_rows.min() >= centre - 1  # near half: below the centre on screen


def test_front_layer_only_where_ring_is_nearer_than_the_sphere():
    _, front = layers()
    radius = DIAMETER / 2
    e = math.radians(VIEW.view_elevation_deg)
    for row, col in zip(*np.nonzero(front[..., 3] > 128), strict=True):
        x = (col + 0.5 - CELL / 2) / radius
        y = -(row + 0.5 - CELL / 2) / radius
        if x * x + y * y >= 1:
            continue  # outside the disc: nothing to hide behind
        sphere_depth = math.sqrt(1 - x * x - y * y)
        ring_depth = -y * math.cos(e) / math.sin(e)
        assert ring_depth > sphere_depth


def test_rings_look_like_an_ellipse_not_a_line():
    back, front = layers()
    alpha = np.maximum(back[..., 3], front[..., 3])
    left, right, top, bottom = nonzero_extent(alpha)
    width, height = right - left + 1, bottom - top + 1
    ratio = height / width
    expected = math.sin(math.radians(VIEW.view_elevation_deg))
    assert abs(ratio - expected) <= 0.10 * expected
    assert width <= CELL - 2


def test_saturn_frame_keeps_the_common_sphere_diameter():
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
