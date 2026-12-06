"""Layout at many window sizes: square cells, round spheres, exact hit testing (FR-038, SC-009;
feature 005: FR-012, FR-013, SC-001, SC-004 — field and status bar centred, any window size)."""

import itertools

import numpy as np
import pytest

from same_planets.config import ViewConfig
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, Cell
from same_planets.ui.layout import MENU_ITEMS, Rect, clamp_window, compute_layout
from same_planets.ui.sphere import SphereMaps

VIEW = ViewConfig()
PROPORTIONAL = {  # window -> (cell, sphere diameter); feature 005, research R-01
    (457, 487): (43, 38),
    (690, 736): (65, 58),
    (1350, 1440): (127, 116),
}
OTHER = [(1040, 760), (720, 540), (2560, 1440), (760, 1200)]  # not in proportion: centred block
SIZES = [*PROPORTIONAL, *OTHER]


def inside(inner, outer):
    return (
        inner.x >= outer.x
        and inner.y >= outer.y
        and inner.right <= outer.right
        and inner.bottom <= outer.bottom
    )


def expected_cell(size):
    width, height = clamp_window(size, VIEW)
    return min(65 * width // 690, 65 * height // 736)


@pytest.mark.parametrize("size", sorted(PROPORTIONAL))
def test_proportional_windows(size):  # SC-001, FR-013
    layout = compute_layout(size, VIEW)
    assert (layout.cell_size, layout.sphere_diameter) == PROPORTIONAL[size]
    width, height = size
    assert layout.field.w * layout.field.h >= 0.80 * width * height
    assert layout.status.h <= 0.10 * height


@pytest.mark.parametrize("size", SIZES)
def test_geometry_at_every_size(size):
    layout = compute_layout(size, VIEW)
    window = Rect(0, 0, *layout.window)
    assert layout.window == size
    assert layout.cell_size == expected_cell(size)
    assert layout.field.w == layout.field.h == layout.cell_size * BOARD_COLS
    for rect in (layout.field, layout.status, layout.menu_button, layout.menu, layout.summary):
        assert inside(rect, window)
    assert not layout.field.intersects(layout.status)
    for name in MENU_ITEMS:
        assert inside(layout.menu_items[name], layout.menu), name
    for a, b in itertools.combinations(MENU_ITEMS, 2):
        assert not layout.menu_items[a].intersects(layout.menu_items[b]), (a, b)
    assert inside(layout.summary, layout.field)
    assert layout.sphere_diameter % 2 == 0 and layout.sphere_diameter >= 20


@pytest.mark.parametrize("size", SIZES)
def test_field_and_status_bar_are_centred(size):  # FR-012: the rest of the window is background
    layout = compute_layout(size, VIEW)
    width, height = layout.window
    margin = round(20 * layout.cell_size / 65)
    block = Rect(
        layout.field.x - margin,
        layout.field.y - margin,
        layout.field.w + 2 * margin,
        layout.status.bottom + (margin - margin // 2) - (layout.field.y - margin),
    )
    assert abs(block.x - (width - block.right)) <= 1
    assert abs(block.y - (height - block.bottom)) <= 1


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


@pytest.mark.parametrize("size", [(100, 100), (456, 900), (2000, 486), (0, 0)])
def test_smaller_than_minimum_is_raised_to_minimum(size):  # FR-013
    clamped = clamp_window(size, VIEW)
    assert clamped == (max(size[0], 457), max(size[1], 487))
    layout = compute_layout(size, VIEW)
    assert layout.window == clamped
    assert layout.cell_size >= 43


def test_fonts_grow_with_the_window_within_limits():
    sizes = [compute_layout(s, VIEW).font_px for s in [(457, 487), (690, 736), (1350, 1440)]]
    assert sizes == sorted(sizes)
    assert sizes[0] >= 11 and sizes[-1] <= 28
