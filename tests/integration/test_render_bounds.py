"""Nothing drawn for a planet or for the hover glow leaves its cell (feature 003: FR-003, FR-006,
FR-008, SC-002, SC-005). Frames are rendered off-screen and compared pixel by pixel."""

import numpy as np
import pygame
import pytest

from same_planets.config import QualityProfile, ViewConfig
from same_planets.core.generator import generate_board
from same_planets.core.types import Cell, GameStatus, PlanetType
from same_planets.ui.animation import PlanetSprite
from same_planets.ui.assets import Fonts, load_ring
from same_planets.ui.frames import FrameCache
from same_planets.ui.i18n import Language
from same_planets.ui.layout import Layout, compute_layout
from same_planets.ui.renderer import FIELD_BG, Renderer, Scene

VIEW = ViewConfig()
SIZES = [(720, 540), (1040, 760), (2560, 1440)]  # smallest, typical, largest
CELL = Cell(4, 5)
BOARD = generate_board(42)


@pytest.fixture(scope="module")
def renderer():
    pygame.init()
    yield Renderer(Fonts(), VIEW)
    pygame.quit()


def textures():
    rng = np.random.default_rng(3)
    return {kind: rng.integers(0, 256, (64, 128, 3), dtype=np.uint8) for kind in PlanetType}


def frame_cache(layout: Layout, ring: np.ndarray | None = None) -> FrameCache:
    frames = FrameCache(textures(), QualityProfile(36, True), VIEW, ring=ring)
    frames.set_diameter(layout.sphere_diameter, layout.cell_size)
    return frames


def render(renderer, layout, frames, sprites=(), hovered=frozenset()):
    """The whole window as an (H, W, 3) integer array."""
    scene = Scene(
        layout=layout,
        language=Language.UK,
        board=BOARD,
        score=0,
        seed=42,
        status=GameStatus.IN_PROGRESS,
        clear_bonus=0,
        sprites=tuple(sprites),
        hovered=frozenset(hovered),
        frames=frames,
    )
    surface = pygame.Surface(layout.window)
    renderer.draw(surface, scene)
    return pygame.surfarray.array3d(surface).transpose(1, 0, 2).astype(int)


def outside(layout: Layout, *cells: Cell) -> np.ndarray:
    """Mask of window pixels that lie outside all the given cells."""
    mask = np.ones((layout.window[1], layout.window[0]), dtype=bool)
    for cell in cells:
        r = layout.cell_rect(cell)
        mask[r.y : r.bottom, r.x : r.right] = False
    return mask


def centre_distances(layout: Layout, cell: Cell) -> tuple[np.ndarray, tuple[slice, slice]]:
    """Distance of each pixel of the cell from the sphere centre, and the cell's slices."""
    r = layout.cell_rect(cell)
    cx, cy = r.center
    xs = np.arange(r.x, r.right) + 0.5 - cx
    ys = np.arange(r.y, r.bottom) + 0.5 - cy
    return np.hypot(xs[None, :], ys[:, None]), (slice(r.y, r.bottom), slice(r.x, r.right))


# ---------------------------------------------------------------------------- hover glow


@pytest.mark.parametrize("size", SIZES)
def test_glow_stays_inside_its_cell(renderer, size):  # FR-006
    layout = compute_layout(size, VIEW)
    frames = frame_cache(layout)
    plain = render(renderer, layout, frames)
    lit = render(renderer, layout, frames, hovered={CELL})
    mask = outside(layout, CELL)
    assert np.array_equal(plain[mask], lit[mask])  # neighbours are not highlighted


@pytest.mark.parametrize("size", SIZES)
def test_glow_keeps_the_grid_lines(renderer, size):
    layout = compute_layout(size, VIEW)
    frames = frame_cache(layout)
    plain = render(renderer, layout, frames)
    lit = render(renderer, layout, frames, hovered={CELL})
    r = layout.cell_rect(CELL)
    for rows, cols in [
        (slice(r.y, r.y + 1), slice(r.x, r.right)),
        (slice(r.bottom - 1, r.bottom), slice(r.x, r.right)),
        (slice(r.y, r.bottom), slice(r.x, r.x + 1)),
        (slice(r.y, r.bottom), slice(r.right - 1, r.right)),
    ]:
        assert np.array_equal(plain[rows, cols], lit[rows, cols])


@pytest.mark.parametrize("size", SIZES)
def test_glow_is_bright_next_to_the_sphere(renderer, size):  # FR-006, SC-005
    layout = compute_layout(size, VIEW)
    frames = frame_cache(layout)
    plain = render(renderer, layout, frames)
    lit = render(renderer, layout, frames, hovered={CELL})
    d, (rows, cols) = centre_distances(layout, CELL)
    radius = layout.sphere_diameter / 2
    ring = (d >= radius) & (d <= radius + 1)
    gain = (lit[rows, cols][ring] - plain[rows, cols][ring]).sum(axis=1).mean()
    span = sum(c - b for c, b in zip(VIEW.hover_glow_colour, FIELD_BG, strict=True))
    assert gain >= 0.5 * VIEW.hover_glow_alpha / 255 * span


@pytest.mark.parametrize("size", SIZES)
def test_glow_does_not_change_the_sphere(renderer, size):  # FR-006: lighting untouched
    layout = compute_layout(size, VIEW)
    frames = frame_cache(layout)
    earth = [PlanetSprite(PlanetType.EARTH, CELL)]
    plain = render(renderer, layout, frames, earth)
    lit = render(renderer, layout, frames, earth, hovered={CELL})
    image = frames.get(PlanetType.EARTH, 0.0)
    rect = image.get_rect(center=layout.cell_rect(CELL).center)
    opaque = pygame.surfarray.array_alpha(image).T == 255
    window = (slice(rect.y, rect.bottom), slice(rect.x, rect.right))
    assert opaque.sum() > 0.7 * rect.w * rect.h
    assert np.array_equal(plain[window][opaque], lit[window][opaque])


# ---------------------------------------------------------------------------- Saturn's rings


def opaque_ring() -> np.ndarray:
    """A fully opaque ring strip: the worst case for staying inside the cell."""
    ring = np.zeros((8, 256, 4), dtype=np.uint8)
    ring[..., :3] = 200
    ring[..., 3] = 255
    return ring


RINGS = {"opaque": opaque_ring, "real": load_ring}
NEIGHBOUR = Cell(5, 5)  # right of CELL, same row


@pytest.mark.parametrize("ring", RINGS)
@pytest.mark.parametrize("size", SIZES)
def test_saturn_stays_inside_its_cell(renderer, size, ring):  # FR-003, SC-002
    layout = compute_layout(size, VIEW)
    frames = frame_cache(layout, RINGS[ring]())
    empty = render(renderer, layout, frames)
    saturn = render(renderer, layout, frames, [PlanetSprite(PlanetType.SATURN, CELL)])
    mask = outside(layout, CELL)
    assert np.array_equal(empty[mask], saturn[mask])
    assert (empty[~mask] != saturn[~mask]).any()  # and Saturn was drawn


@pytest.mark.parametrize("ring", RINGS)
@pytest.mark.parametrize("size", SIZES)
def test_hovered_saturn_stays_inside_its_cell(renderer, size, ring):  # FR-003, FR-006
    layout = compute_layout(size, VIEW)
    frames = frame_cache(layout, RINGS[ring]())
    empty = render(renderer, layout, frames)
    lit = render(renderer, layout, frames, [PlanetSprite(PlanetType.SATURN, CELL)], hovered={CELL})
    mask = outside(layout, CELL)
    assert np.array_equal(empty[mask], lit[mask])


@pytest.mark.parametrize("ring", RINGS)
@pytest.mark.parametrize("size", SIZES)
def test_neighbouring_saturns_do_not_overlap(renderer, size, ring):  # FR-003, edge case
    layout = compute_layout(size, VIEW)
    frames = frame_cache(layout, RINGS[ring]())
    left = PlanetSprite(PlanetType.SATURN, CELL)
    right = PlanetSprite(PlanetType.SATURN, NEIGHBOUR)
    empty = render(renderer, layout, frames)
    both = render(renderer, layout, frames, [left, right])
    only_left = render(renderer, layout, frames, [left])
    only_right = render(renderer, layout, frames, [right])
    in_left = ~outside(layout, CELL)
    in_right = ~outside(layout, NEIGHBOUR)
    assert np.array_equal(both[in_left], only_left[in_left])
    assert np.array_equal(both[in_right], only_right[in_right])
    rest = outside(layout, CELL, NEIGHBOUR)
    assert np.array_equal(both[rest], empty[rest])


DIAGONAL = Cell(5, 6)  # upper right of CELL: where its rings point (feature 004)


@pytest.mark.parametrize("ring", RINGS)
@pytest.mark.parametrize("size", SIZES)
def test_rings_do_not_touch_the_cell_border(renderer, size, ring):  # feature 004: FR-005, SC-003
    layout = compute_layout(size, VIEW)
    frames = frame_cache(layout, RINGS[ring]())
    empty = render(renderer, layout, frames)
    saturn = render(renderer, layout, frames, [PlanetSprite(PlanetType.SATURN, CELL)])
    r = layout.cell_rect(CELL)
    for rows, cols in [
        (slice(r.y, r.y + 1), slice(r.x, r.right)),
        (slice(r.bottom - 1, r.bottom), slice(r.x, r.right)),
        (slice(r.y, r.bottom), slice(r.x, r.x + 1)),
        (slice(r.y, r.bottom), slice(r.right - 1, r.right)),
    ]:
        assert np.array_equal(empty[rows, cols], saturn[rows, cols])


@pytest.mark.parametrize("ring", RINGS)
@pytest.mark.parametrize("size", SIZES)
def test_diagonal_saturns_do_not_overlap(renderer, size, ring):  # feature 004, edge case
    layout = compute_layout(size, VIEW)
    frames = frame_cache(layout, RINGS[ring]())
    lower = PlanetSprite(PlanetType.SATURN, CELL)
    upper = PlanetSprite(PlanetType.SATURN, DIAGONAL)
    empty = render(renderer, layout, frames)
    both = render(renderer, layout, frames, [lower, upper])
    only_lower = render(renderer, layout, frames, [lower])
    only_upper = render(renderer, layout, frames, [upper])
    in_lower = ~outside(layout, CELL)
    in_upper = ~outside(layout, DIAGONAL)
    assert np.array_equal(both[in_lower], only_lower[in_lower])
    assert np.array_equal(both[in_upper], only_upper[in_upper])
    rest = outside(layout, CELL, DIAGONAL)
    assert np.array_equal(both[rest], empty[rest])
