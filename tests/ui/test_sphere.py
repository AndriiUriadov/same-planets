"""Sphere projection: round outline, fixed lighting, rotation about a vertical axis
(FR-025, FR-030, FR-043, FR-048)."""

import numpy as np
import pytest

from same_planets.config import ViewConfig
from same_planets.ui.sphere import SphereMaps, prefilter

VIEW = ViewConfig()
TEX_H, TEX_W = 128, 256
PHASES = [i / 12 for i in range(12)]


def maps(diameter=64):
    return SphereMaps(diameter, TEX_H, TEX_W, VIEW)


def extent(alpha):
    cols = np.nonzero(alpha.max(axis=0))[0]
    rows = np.nonzero(alpha.max(axis=1))[0]
    return cols[-1] - cols[0] + 1, rows[-1] - rows[0] + 1


@pytest.mark.parametrize("bilinear", [False, True])
def test_frame_shape_and_round_mask_same_for_all_phases(bilinear):
    m = maps(64)
    texture = np.random.default_rng(1).integers(0, 256, (TEX_H, TEX_W, 3), dtype=np.uint8)
    first = m.frame(texture, 0.0, bilinear)
    assert first.shape == (64, 64, 4)
    assert first.dtype == np.uint8
    width, height = extent(first[..., 3])
    assert abs(int(width) - int(height)) <= 1
    assert width >= 63
    for phase in PHASES:
        assert np.array_equal(m.frame(texture, phase, bilinear)[..., 3], first[..., 3])


@pytest.mark.parametrize("bilinear", [False, True])
def test_uniform_texture_gives_identical_frames(bilinear):
    m = maps(48)
    texture = np.full((TEX_H, TEX_W, 3), 180, dtype=np.uint8)
    frames = [m.frame(texture, phase, bilinear) for phase in PHASES]
    for frame in frames[1:]:
        assert np.array_equal(frame, frames[0])  # lighting does not move with the phase


def test_lighting_is_shaded_not_flat():
    m = maps(64)
    frame = m.frame(np.full((TEX_H, TEX_W, 3), 200, dtype=np.uint8), 0.0, True)
    lit = frame[..., :3][frame[..., 3] == 255].mean(axis=-1)
    assert lit.max() - lit.min() > 100  # terminator: lit side bright, far side dark


def test_light_comes_from_upper_left():
    m = maps(64)
    frame = m.frame(np.full((TEX_H, TEX_W, 3), 200, dtype=np.uint8), 0.0, True)
    upper_left = frame[16, 16, :3].mean()
    lower_right = frame[48, 48, :3].mean()
    assert upper_left > lower_right


@pytest.mark.parametrize("bilinear", [False, True])
def test_horizontal_bands_do_not_change_with_rotation(bilinear):
    m = maps(64)
    rows = (np.arange(TEX_H) * 37 % 256).astype(np.uint8)
    texture = np.repeat(rows[:, None, None], TEX_W, axis=1).repeat(3, axis=2)
    frames = [m.frame(texture, phase, bilinear) for phase in PHASES]
    for frame in frames[1:]:
        assert np.array_equal(frame, frames[0])  # axis is vertical, not in the screen plane


def stripe_x(m, texture, phase, bilinear):
    """Sub-pixel x of the stripe on the row through the disc centre."""
    frame = m.frame(texture, phase, bilinear)
    row = frame[m.diameter // 2, :, :3].astype(float).sum(axis=-1)
    xs = np.arange(len(row))
    return (row * xs).sum() / row.sum()


@pytest.mark.parametrize("bilinear", [False, True])
def test_vertical_stripe_moves_faster_at_centre_than_at_limb(bilinear):
    m = maps(96)
    texture = np.zeros((TEX_H, TEX_W, 3), dtype=np.uint8)
    texture[:, TEX_W // 2 - 2 : TEX_W // 2 + 2] = 255  # stripe at the centre at phase 0
    a, b = stripe_x(m, texture, 0.0, bilinear), stripe_x(m, texture, 0.02, bilinear)
    c, d = stripe_x(m, texture, 0.20, bilinear), stripe_x(m, texture, 0.22, bilinear)
    centre_shift, limb_shift = b - a, d - c
    assert centre_shift > 0  # features move to the right
    assert limb_shift > 0
    assert centre_shift > 2.5 * limb_shift  # foreshortening near the edge: a sphere, not a disc


def test_neighbouring_frames_differ_for_textured_planet():
    m = maps(64)
    texture = np.random.default_rng(3).integers(0, 256, (TEX_H, TEX_W, 3), dtype=np.uint8)
    assert not np.array_equal(m.frame(texture, 0.0, True), m.frame(texture, 1 / 360, True))


def test_prefilter_shrinks_large_textures_to_power_of_two():
    texture = np.random.default_rng(0).integers(0, 256, (512, 1024, 3), dtype=np.uint8)
    small = prefilter(texture, 40)
    assert small.shape[1] < 1024
    assert small.shape[1] & (small.shape[1] - 1) == 0
    assert small.shape[0] * 2 == small.shape[1]
    assert prefilter(texture, 400).shape == texture.shape  # large spheres keep full detail
    assert abs(small.mean() - texture.mean()) < 1.0  # box filter keeps brightness
