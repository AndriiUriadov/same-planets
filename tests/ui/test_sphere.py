"""Sphere projection: round outline, fixed lighting, rotation about a vertical axis unless a tilt
is given (FR-025, FR-030, FR-043, FR-048; features 004, 006)."""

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


def test_light_comes_from_upper_right():  # feature 006: FR-007
    m = maps(64)
    frame = m.frame(np.full((TEX_H, TEX_W, 3), 200, dtype=np.uint8), 0.0, True)
    lit = frame[..., :3].mean(axis=-1)
    disc = frame[..., 3] == 255
    half = 32
    quarters = {
        "upper left": (slice(0, half), slice(0, half)),
        "upper right": (slice(0, half), slice(half, 64)),
        "lower left": (slice(half, 64), slice(0, half)),
        "lower right": (slice(half, 64), slice(half, 64)),
    }
    means = {name: lit[q][disc[q]].mean() for name, q in quarters.items()}
    brightest = means.pop("upper right")
    assert all(brightest > other for other in means.values()), means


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


# ---------------------------------------------------------------- tilted orientation (feature 004)

SATURN = {"tilt_deg": 45.0, "elevation_deg": 23.58}  # 23.58 deg = asin(0.4)


def tilted(diameter=64, **orientation):
    return SphereMaps(diameter, TEX_H, TEX_W, VIEW, **orientation)


@pytest.mark.parametrize("bilinear", [False, True])
def test_default_orientation_is_the_previous_one(bilinear):
    texture = np.random.default_rng(5).integers(0, 256, (TEX_H, TEX_W, 3), dtype=np.uint8)
    plain = maps(64)
    explicit = tilted(64, tilt_deg=0.0, elevation_deg=VIEW.view_elevation_deg)
    for phase in (0.0, 0.13, 0.5):
        assert np.array_equal(
            plain.frame(texture, phase, bilinear), explicit.frame(texture, phase, bilinear)
        )


def test_tilt_keeps_the_outline():  # FR-007, SC-005
    assert np.array_equal(tilted(64, **SATURN).alpha, maps(64).alpha)


def test_tilt_keeps_the_lighting():  # FR-009: light stays upper right, not turned with the planet
    texture = np.full((TEX_H, TEX_W, 3), 200, dtype=np.uint8)
    plain, tilt = maps(64), tilted(64, **SATURN)
    assert np.array_equal(plain.frame(texture, 0.0, False), tilt.frame(texture, 0.3, False))
    difference = plain.frame(texture, 0.0, True).astype(int) - tilt.frame(texture, 0.3, True)
    assert np.abs(difference).max() <= 1  # bilinear: rounding only


def albedo(m, texture):
    """The texture as seen on the disc, lighting divided out; NaN near and outside the limb.

    The whole disc is used (the ambient light keeps the far side above zero), so the curvature of
    the latitude circles cancels out on both sides of the axis.
    """
    white = m.frame(np.full_like(texture, 255), 0.0, False)[..., 0].astype(float)
    seen = m.frame(texture, 0.0, False)[..., 0].astype(float)
    centres = np.arange(m.diameter) + 0.5 - m.diameter / 2
    inner = np.hypot(centres[None, :], centres[:, None]) < 0.9 * m.diameter / 2
    return np.where(inner & (white > 0), seen / np.maximum(white, 1), np.nan)


def band_direction_deg(image):
    """Dominant direction of bands in an image (y up), from the structure tensor, in [0, 180)."""
    gx = image[1:-1, 2:] - image[1:-1, :-2]
    gy = -(image[2:, 1:-1] - image[:-2, 1:-1])  # rows grow downward; y grows upward
    ok = ~(np.isnan(gx) | np.isnan(gy))
    gx, gy = gx[ok], gy[ok]
    jxx, jyy, jxy = (gx * gx).sum(), (gy * gy).sum(), (gx * gy).sum()
    gradient = 0.5 * np.degrees(np.arctan2(2 * jxy, jxx - jyy))
    return (gradient + 90.0) % 180.0


@pytest.mark.parametrize(
    ("orientation", "expected"),
    [({}, 0.0), (SATURN, 45.0)],
)
def test_latitude_bands_follow_the_tilt(orientation, expected):  # FR-002, SC-004
    rows = np.where((np.arange(TEX_H) // 8) % 2 == 0, 0, 255).astype(np.uint8)
    texture = np.repeat(rows[:, None, None], TEX_W, axis=1).repeat(3, axis=2)
    angle = band_direction_deg(albedo(tilted(92, **orientation), texture))
    assert min(abs(angle - expected), 180 - abs(angle - expected)) <= 5.0


def polar_cap_texture():
    texture = np.full((TEX_H, TEX_W, 3), 120, dtype=np.uint8)
    cap = (90.0 - (np.arange(TEX_H) + 0.5) / TEX_H * 180.0) > 80.0
    texture[cap] = (255, 0, 0)
    return texture


def red_centre(frame):
    """Centre of the red pixels relative to the sphere centre, x right and y up, in pixels."""
    rgb = frame[..., :3].astype(int)
    red = (rgb[..., 0] > 2 * rgb[..., 1] + 20) & (frame[..., 3] == 255)
    rows, cols = np.nonzero(red)
    half = frame.shape[0] / 2
    return cols.mean() + 0.5 - half, half - (rows.mean() + 0.5)


def test_north_pole_is_upper_left():  # FR-002
    x, y = red_centre(tilted(92, **SATURN).frame(polar_cap_texture(), 0.0, False))
    assert abs(np.degrees(np.arctan2(y, x)) - 135.0) <= 5.0


# --------------------------------------------- rotation about the tilted axis (feature 004, US2)


def equator_spot_texture():
    texture = np.full((TEX_H, TEX_W, 3), 120, dtype=np.uint8)
    rows = slice(TEX_H // 2 - 3, TEX_H // 2 + 3)  # latitude 0
    cols = slice(TEX_W // 2 - 3, TEX_W // 2 + 3)  # longitude 0: facing the viewer at phase 0
    texture[rows, cols] = (255, 0, 0)
    return texture


def test_surface_moves_along_the_bands():  # FR-008, SC-004
    m = tilted(92, **SATURN)
    texture = equator_spot_texture()
    x0, y0 = red_centre(m.frame(texture, 0.0, False))
    x1, y1 = red_centre(m.frame(texture, 0.02, False))
    angle = np.degrees(np.arctan2(y1 - y0, x1 - x0)) % 180.0
    assert abs(angle - 45.0) <= 5.0
    assert np.hypot(x1 - x0, y1 - y0) > 2.0  # it really moved


def test_pole_stays_in_place_while_turning():  # FR-008: the pole lies on the axis
    m = tilted(92, **SATURN)
    texture = polar_cap_texture()
    x0, y0 = red_centre(m.frame(texture, 0.0, False))
    for phase in (0.25, 0.5):
        x, y = red_centre(m.frame(texture, phase, False))
        assert abs(x - x0) <= 0.5 and abs(y - y0) <= 0.5


@pytest.mark.parametrize("bilinear", [False, True])
def test_tilted_bands_do_not_change_with_rotation(bilinear):  # FR-008
    m = tilted(64, **SATURN)
    rows = (np.arange(TEX_H) * 37 % 256).astype(np.uint8)
    texture = np.repeat(rows[:, None, None], TEX_W, axis=1).repeat(3, axis=2)
    frames = [m.frame(texture, phase, bilinear) for phase in PHASES]
    for frame in frames[1:]:
        assert np.array_equal(frame, frames[0])
