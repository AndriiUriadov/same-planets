"""Layout at many window sizes: square cells, round spheres, exact hit testing (FR-038, SC-009)."""

import itertools

import numpy as np
import pytest

from same_planets.config import ViewConfig
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, Cell
from same_planets.ui.layout import PANEL_AREAS, Rect, clamp_window, compute_layout
from same_planets.ui.sphere import SphereMaps

VIEW = ViewConfig()
SIZES = [(720, 540), (1040, 760), (2560, 1440), (1600, 600), (760, 1200)]


def inside(inner, outer):
    return (
        inner.x >= outer.x
        and inner.y >= outer.y
        and inner.right <= outer.right
        and inner.bottom <= outer.bottom
    )


@pytest.mark.parametrize("size", SIZES)
def test_geometry_at_every_size(size):
    layout = compute_layout(size, VIEW)
    window = Rect(0, 0, *layout.window)
    assert layout.window == size
    assert layout.field.w == layout.field.h == layout.cell_size * BOARD_COLS
    assert inside(layout.field, window)
    assert inside(layout.panel, window)
    assert not layout.field.intersects(layout.panel)
    for name in PANEL_AREAS:
        assert inside(layout.areas[name], layout.panel), name
    for a, b in itertools.combinations(PANEL_AREAS, 2):
        assert not layout.areas[a].intersects(layout.areas[b]), (a, b)
    assert inside(layout.summary, layout.field)
    assert layout.sphere_diameter % 2 == 0 and layout.sphere_diameter >= 20


# Feature 003 (research R-01): window -> (cell, sphere diameter, gap between neighbouring spheres)
EXPECTED_SIZES = {
    (720, 540): (43, 38, 5),
    (1040, 760): (65, 58, 7),
    (2560, 1440): (135, 124, 11),
    (1600, 600): (56, 50, 6),
    (760, 1200): (45, 40, 5),
}


@pytest.mark.parametrize("size", SIZES)
def test_spheres_fill_almost_the_whole_cell(size):  # FR-001, FR-007, SC-001
    layout = compute_layout(size, VIEW)
    cell, diameter = layout.cell_size, layout.sphere_diameter
    assert (cell, diameter, cell - diameter) == EXPECTED_SIZES[size]
    assert diameter % 2 == 0
    assert diameter >= 0.88 * cell  # SC-001: nominal 0.92, rounded down to even
    assert cell - diameter >= 4


@pytest.mark.parametrize("size", SIZES)
def test_spheres_are_round_at_every_size(size):
    diameter = compute_layout(size, VIEW).sphere_diameter
    alpha = SphereMaps(diameter, 64, 128, VIEW).alpha
    cols = np.nonzero(alpha.max(axis=0))[0]
    rows = np.nonzero(alpha.max(axis=1))[0]
    width, height = cols[-1] - cols[0] + 1, rows[-1] - rows[0] + 1
    assert abs(int(width) - int(height)) <= 1
    assert abs(int(width) - diameter) <= 1


@pytest.mark.parametrize("size", SIZES)
def test_hit_testing_at_every_size(size):
    layout = compute_layout(size, VIEW)
    for col in range(BOARD_COLS):
        for row in range(BOARD_ROWS):
            cell = Cell(col, row)
            rect = layout.cell_rect(cell)
            assert rect.w == rect.h == layout.cell_size
            for point in [
                (rect.x, rect.y),
                (rect.right - 1, rect.y),
                (rect.x, rect.bottom - 1),
                (rect.right - 1, rect.bottom - 1),
                rect.center,
            ]:
                assert layout.cell_at(point) == cell, (size, cell, point)
    f = layout.field
    for point in [(f.x - 1, f.y), (f.right, f.y), (f.x, f.y - 1), (f.x, f.bottom)]:
        assert layout.cell_at(point) is None


@pytest.mark.parametrize("size", [(100, 100), (719, 900), (2000, 539), (0, 0)])
def test_smaller_than_minimum_is_raised_to_minimum(size):
    clamped = clamp_window(size, VIEW)
    assert clamped[0] >= 720 and clamped[1] >= 540
    assert compute_layout(size, VIEW).window == clamped


def test_fonts_grow_with_the_window_within_limits():
    sizes = [compute_layout(s, VIEW).font_px for s in [(720, 540), (1040, 760), (2560, 1440)]]
    assert sizes == sorted(sizes)
    assert sizes[0] >= 11 and sizes[-1] <= 28
