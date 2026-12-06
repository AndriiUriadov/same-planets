"""Saturn's rings: tilted with the axis, inside the cell, correct overlap with the sphere
(FR-022, FR-023, FR-043; feature 003: FR-003 - FR-005; feature 004: FR-001, FR-003 - FR-006;
feature 006: FR-005 — the rings descend at 45 degrees from upper left to lower right, open 0.4,
and fit the cell entirely)."""

import math

import numpy as np
import pygame
import pytest

from same_planets.config import QualityProfile, ViewConfig
from same_planets.core.types import PlanetType
from same_planets.ui.axes import body_orientation
from same_planets.ui.frames import FrameCache
from same_planets.ui.sphere import ring_layers

VIEW = ViewConfig()
CELL = 100
DIAMETER = 92  # 0.92 of the cell
R = DIAMETER / 2
TILT = -45.0  # feature 006: FR-005, upper end of the axis to the right
OPENNESS = 0.4  # feature 004: FR-003
RING_INNER, RING_OUTER = 1.05, 1.35  # feature 003 and 004: FR-006, in sphere radii
ELEVATION = math.degrees(math.asin(OPENNESS))  # how far from above Saturn is seen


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


def layers(cell=CELL, diameter=DIAMETER):
    tilt, elevation = body_orientation(PlanetType.SATURN, VIEW)
    return ring_layers(strip(), cell, diameter, VIEW, tilt_deg=tilt, elevation_deg=elevation)


def coordinates():
    """Pixel-centre offsets from the sphere centre in pixels: screen (x right, y up) and turned
    into Saturn's frame (xr along the rings' major axis, yr across it)."""
    c = np.arange(CELL) + 0.5 - CELL // 2
    x = np.broadcast_to(c[None, :], (CELL, CELL))
    y = np.broadcast_to(-c[:, None], (CELL, CELL))
    t = math.radians(TILT)
    return x, y, x * math.cos(t) + y * math.sin(t), -x * math.sin(t) + y * math.cos(t)


def principal_axes(alpha):
    """Angle of the major axis (degrees, y up, in [0, 180)) and minor / major axis ratio."""
    x, y, _, _ = coordinates()
    w = alpha.astype(float)
    mx, my = (w * x).sum() / w.sum(), (w * y).sum() / w.sum()
    dx, dy = x - mx, y - my
    cov = np.array(
        [[(w * dx * dx).sum(), (w * dx * dy).sum()], [(w * dx * dy).sum(), (w * dy * dy).sum()]]
    )
    values, vectors = np.linalg.eigh(cov)
    major = vectors[:, 1]
    angle = math.degrees(math.atan2(major[1], major[0])) % 180.0
    return angle, math.sqrt(values[0] / values[1])


def test_saturn_orientation_values():
    assert VIEW.saturn_tilt_deg == TILT
    assert VIEW.saturn_ring_openness == OPENNESS
    assert (VIEW.ring_inner, VIEW.ring_outer) == (RING_INNER, RING_OUTER)
    tilt, elevation = body_orientation(PlanetType.SATURN, VIEW)
    assert tilt == TILT and abs(elevation - ELEVATION) < 1e-9


def test_layers_are_cell_sized_and_inside_the_cell():  # FR-005: nothing is cut off
    back, front = layers()
    assert back.shape == front.shape == (CELL, CELL, 4)
    alpha = np.maximum(back[..., 3], front[..., 3])
    assert alpha[0, :].max() == alpha[-1, :].max() == 0
    assert alpha[:, 0].max() == alpha[:, -1].max() == 0


def test_major_axis_descends_at_45_degrees():  # feature 006: FR-005, SC-004
    back, front = layers()
    angle, _ = principal_axes(np.maximum(back[..., 3], front[..., 3]))
    assert abs(angle - 135.0) <= 2.0  # from upper left to lower right


def test_rings_are_open_as_on_the_reference():  # FR-003, SC-002
    back, front = layers()
    _, ratio = principal_axes(np.maximum(back[..., 3], front[..., 3]))
    assert abs(ratio - OPENNESS) <= 0.04


def test_front_layer_is_the_near_half_and_back_layer_the_far_half():  # FR-004
    back, front = layers()
    _, _, _, yr = coordinates()
    assert yr[front[..., 3] > 128].max() <= 0.5  # near half: lower left of the major axis
    assert yr[back[..., 3] > 128].min() >= -0.5  # far half: upper right of it


def test_front_layer_only_where_ring_is_nearer_than_the_sphere():  # FR-004
    _, front = layers()
    x, y, _, yr = coordinates()
    e = math.radians(ELEVATION)
    opaque = front[..., 3] > 128
    for px, py, pyr in zip(x[opaque] / R, y[opaque] / R, yr[opaque] / R, strict=True):
        if px * px + py * py >= 1:
            continue  # outside the disc: nothing to hide behind
        sphere_depth = math.sqrt(1 - px * px - py * py)
        ring_depth = -pyr * math.cos(e) / math.sin(e)
        assert ring_depth > sphere_depth


def test_ring_radii_along_the_minor_axis():  # FR-006: rings from 1.05 to 1.35 sphere radii
    _, front = layers()
    centre = CELL // 2
    distances = [
        (k + 0.5) * math.sqrt(2)
        for k in range(CELL - centre)
        if front[centre + k, centre - 1 - k, 3] > 128
    ]  # the diagonal to the lower left is the minor axis on the near side
    assert abs(min(distances) - RING_INNER * R * OPENNESS) <= 1.5
    assert abs(max(distances) - RING_OUTER * R * OPENNESS) <= 1.5


def test_ring_band_is_visible():  # FR-005: crosses the sphere, both ends show beside it
    _, front = layers()
    x, y, xr, _ = coordinates()
    disc = (x / R) ** 2 + (y / R) ** 2 < 1
    opaque = front[..., 3] > 128
    assert (opaque & disc).sum() >= 50
    assert (opaque & ~disc & (xr < 0)).sum() >= 5  # upper-left end
    assert (opaque & ~disc & (xr > 0)).sum() >= 5  # lower-right end


@pytest.mark.parametrize(
    "orientation",
    [{}, {"tilt_deg": 45.0, "elevation_deg": 23.58}, {"tilt_deg": -45.0, "elevation_deg": 23.58}],
)
def test_rings_are_centred_on_the_sphere_in_an_odd_cell(orientation):  # feature 004, R-02
    # In an odd cell the sphere's centre is cell // 2 from the corner (half a pixel off the middle);
    # the rings must share it, so their outline is symmetric under a half turn about that point.
    cell, diameter = 65, 58
    back, front = ring_layers(strip(), cell, diameter, VIEW, **orientation)
    alpha = back[..., 3].astype(int) + front[..., 3]
    block = alpha[: 2 * (cell // 2), : 2 * (cell // 2)]
    assert np.array_equal(block, np.rot90(block, 2))


def frame_cache():
    rng = np.random.default_rng(2)
    textures = {kind: rng.integers(0, 256, (64, 128, 3), dtype=np.uint8) for kind in PlanetType}
    frames = FrameCache(textures, QualityProfile(36, True), VIEW, ring=strip())
    frames.set_diameter(DIAMETER, CELL)
    return frames


def test_saturn_frame_is_cell_sized_other_frames_sphere_sized():  # FR-002, SC-005
    frames = frame_cache()
    assert frames.get(PlanetType.SATURN, 0.0).get_size() == (CELL, CELL)
    assert frames.get(PlanetType.EARTH, 0.0).get_size() == (DIAMETER, DIAMETER)


def test_ring_layers_do_not_depend_on_the_phase():
    frames = frame_cache()
    a = pygame.surfarray.array_alpha(frames.get(PlanetType.SATURN, 0.0))
    b = pygame.surfarray.array_alpha(frames.get(PlanetType.SATURN, 0.5))
    assert np.array_equal(a, b)
