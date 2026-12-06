"""Frame cache: reuse, LRU eviction within a memory budget, reset on resize (FR-047)."""

import numpy as np
import pygame
import pytest

from same_planets.config import QualityProfile, ViewConfig
from same_planets.core.types import PlanetType
from same_planets.ui.axes import body_orientation
from same_planets.ui.frames import FrameCache, reference_frame_maker
from same_planets.ui.sphere import SphereMaps

VIEW = ViewConfig()
PROFILE = QualityProfile(positions_per_turn=36, bilinear=False)


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


def textures():
    rng = np.random.default_rng(7)
    return {kind: rng.integers(0, 256, (64, 128, 3), dtype=np.uint8) for kind in PlanetType}


def cache(diameter=16, budget=None):
    frames = FrameCache(textures(), PROFILE, VIEW, budget_bytes=budget)
    frames.set_diameter(diameter)
    return frames


def test_same_type_and_position_reuses_the_frame():
    frames = cache()
    first = frames.get(PlanetType.EARTH, 0.10)
    again = frames.get(PlanetType.EARTH, 0.10 + 0.2 / PROFILE.positions_per_turn)  # same slot
    assert again is first
    assert frames.misses == 1
    assert frames.hits == 1
    assert first.get_size() == (16, 16)


def test_phase_is_quantised_to_profile_positions():
    frames = cache()
    n = PROFILE.positions_per_turn
    assert frames.position(0.0) == 0
    assert frames.position(0.999999) == n - 1
    assert frames.position(1.0) == 0
    assert frames.position(1.5 / n) == 1
    assert frames.get(PlanetType.MARS, 1.5 / n) is not frames.get(PlanetType.MARS, 2.5 / n)


def test_least_recently_used_frames_are_evicted():
    frame_bytes = 16 * 16 * 4
    frames = cache(budget=3 * frame_bytes)
    n = PROFILE.positions_per_turn
    for slot in range(3):
        frames.get(PlanetType.EARTH, slot / n)
    frames.get(PlanetType.EARTH, 0 / n)  # touch slot 0 -> slot 1 is now the oldest
    frames.get(PlanetType.EARTH, 3 / n)  # over budget -> evict slot 1
    assert len(frames) == 3
    assert frames.size_bytes <= 3 * frame_bytes
    misses = frames.misses
    frames.get(PlanetType.EARTH, 0 / n)
    assert frames.misses == misses  # still cached
    frames.get(PlanetType.EARTH, 1 / n)
    assert frames.misses == misses + 1  # had been evicted


def test_diameter_change_resets_the_cache():
    frames = cache(16)
    frames.get(PlanetType.VENUS, 0.0)
    assert len(frames) == 1
    frames.set_diameter(16)  # unchanged -> kept
    assert len(frames) == 1
    frames.set_diameter(24)
    assert len(frames) == 0
    assert frames.get(PlanetType.VENUS, 0.0).get_size() == (24, 24)


def test_frames_have_transparent_corners():
    surface = cache(32).get(PlanetType.NEPTUNE, 0.0)
    assert surface.get_at((0, 0)).a == 0
    assert surface.get_at((16, 16)).a == 255


def test_reference_frame_maker_builds_calibration_frames():
    make = reference_frame_maker(textures()[PlanetType.EARTH], VIEW)
    for index in range(3):
        surface = make(index)
        assert surface.get_size() == (VIEW.calibration_diameter, VIEW.calibration_diameter)


def test_prefiltered_levels_are_reused_across_resizes():
    frames = cache(16)
    first = frames._textures[PlanetType.EARTH]
    frames.set_diameter(40)
    frames.set_diameter(16)
    assert frames._textures[PlanetType.EARTH] is first


# ------------------------------------------------- orientation by kind (features 004 and 006)


def rgba(surface):
    """Surface pixels as an (H, W, 4) array."""
    rgb = pygame.surfarray.array3d(surface).transpose(1, 0, 2)
    alpha = pygame.surfarray.array_alpha(surface).T
    return np.dstack([rgb, alpha])


def test_every_kind_has_its_own_orientation():  # feature 006: FR-001, FR-002
    orientations = {kind: body_orientation(kind, VIEW) for kind in PlanetType}
    assert len(set(orientations.values())) == len(PlanetType)
    frames = cache(diameter=16)  # all textures have one size: one table per orientation
    assert {orientation for _, orientation in frames._maps} == set(orientations.values())


def test_cache_draws_every_kind_with_its_orientation():  # feature 006: FR-001, FR-002
    frames = cache(diameter=16)  # no ring strip: Saturn's frame is the bare sphere
    tex = textures()
    for kind in (PlanetType.EARTH, PlanetType.JUPITER, PlanetType.SATURN, PlanetType.NEPTUNE):
        maps = SphereMaps(16, 64, 128, VIEW, *body_orientation(kind, VIEW))
        expected = maps.frame(tex[kind], 0.0, PROFILE.bilinear)
        assert np.array_equal(rgba(frames.get(kind, 0.0)), expected), kind
    plain = SphereMaps(16, 64, 128, VIEW).frame(tex[PlanetType.EARTH], 0.0, PROFILE.bilinear)
    assert not np.array_equal(rgba(frames.get(PlanetType.EARTH, 0.0)), plain)
