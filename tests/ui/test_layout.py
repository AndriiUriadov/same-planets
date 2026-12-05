"""Window layout and hit testing for the typical window (FR-001, FR-022, SC-009)."""

import itertools

from same_planets.config import ViewConfig
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, Cell
from same_planets.ui.layout import PANEL_AREAS, Rect, compute_layout

TYPICAL = (1040, 760)


def inside(inner: Rect, outer: Rect) -> bool:
    return (
        inner.x >= outer.x
        and inner.y >= outer.y
        and inner.right <= outer.right
        and inner.bottom <= outer.bottom
    )


def test_field_is_square_grid_inside_window():
    layout = compute_layout(TYPICAL)
    window = Rect(0, 0, *TYPICAL)
    assert layout.field.w == layout.field.h == layout.cell_size * BOARD_COLS
    assert layout.cell_size * BOARD_ROWS == layout.field.h
    assert inside(layout.field, window)
    assert inside(layout.panel, window)
    assert not layout.field.intersects(layout.panel)


def test_panel_areas_inside_panel_and_disjoint():
    layout = compute_layout(TYPICAL)
    assert set(layout.areas) == set(PANEL_AREAS)
    for name in PANEL_AREAS:
        assert inside(layout.areas[name], layout.panel), name
        assert layout.areas[name].w > 0 and layout.areas[name].h > 0
    for a, b in itertools.combinations(PANEL_AREAS, 2):
        assert not layout.areas[a].intersects(layout.areas[b]), (a, b)


def test_cells_square_and_row_zero_at_bottom():
    layout = compute_layout(TYPICAL)
    bottom_left = layout.cell_rect(Cell(0, 0))
    top_left = layout.cell_rect(Cell(0, BOARD_ROWS - 1))
    assert bottom_left.w == bottom_left.h == layout.cell_size
    assert bottom_left.bottom == layout.field.bottom
    assert top_left.y == layout.field.y
    assert layout.cell_rect(Cell(BOARD_COLS - 1, 0)).right == layout.field.right


def test_cell_at_corners_edges_and_centres_of_every_cell():
    layout = compute_layout(TYPICAL)
    for col in range(BOARD_COLS):
        for row in range(BOARD_ROWS):
            cell = Cell(col, row)
            rect = layout.cell_rect(cell)
            probes = [
                (rect.x, rect.y),
                (rect.right - 1, rect.y),
                (rect.x, rect.bottom - 1),
                (rect.right - 1, rect.bottom - 1),
                (rect.x + rect.w // 2, rect.y),
                (rect.x, rect.y + rect.h // 2),
                rect.center,
            ]
            for point in probes:
                assert layout.cell_at(point) == cell, (cell, point)


def test_cell_at_outside_field_is_none():
    layout = compute_layout(TYPICAL)
    f = layout.field
    for point in [
        (f.x - 1, f.y),
        (f.x, f.y - 1),
        (f.right, f.y),
        (f.x, f.bottom),
        (f.right, f.bottom),
        (-5, -5),
        (TYPICAL[0] - 1, TYPICAL[1] - 1),
        layout.panel.center,
    ]:
        assert layout.cell_at(point) is None, point


def test_sphere_diameter_even_and_from_config():
    view = ViewConfig()
    assert view.sphere_fraction == 0.92  # feature 003, FR-001
    layout = compute_layout(TYPICAL, view)
    assert layout.sphere_diameter % 2 == 0
    assert 0 < layout.sphere_diameter <= layout.cell_size * view.sphere_fraction
    assert layout.sphere_diameter >= layout.cell_size * view.sphere_fraction - 2
    assert layout.sphere_diameter >= 0.88 * layout.cell_size  # SC-001 (0.92, even)
    assert (layout.cell_size, layout.sphere_diameter) == (65, 58)
