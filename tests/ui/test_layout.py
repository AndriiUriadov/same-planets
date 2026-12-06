"""Window layout for the default window: square field, status bar, menu, summary, hit testing
(FR-001, FR-022, SC-009; feature 005: FR-001 – FR-003, FR-005, FR-008, SC-001)."""

import itertools

import pytest

from same_planets.config import ViewConfig
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, Cell
from same_planets.ui.layout import MENU_ITEMS, Rect, compute_layout

TYPICAL = (690, 736)
MENU_CONTROLS = ("new_game", "replay", "undo", "seed_input", "language_uk", "language_en")
SIZES = [(457, 487), (690, 736), (1350, 1440)]  # smallest, default, large (feature 007)


def mock_px(layout, value):
    """Mock-up pixels (at a 65 px cell) at the cell size of ``layout``."""
    return max(1, round(value * layout.cell_size / 65))


def inside(inner: Rect, outer: Rect) -> bool:
    return (
        inner.x >= outer.x
        and inner.y >= outer.y
        and inner.right <= outer.right
        and inner.bottom <= outer.bottom
    )


def test_default_window_and_sizes():  # feature 005: research R-01
    view = ViewConfig()
    assert view.window_size == (690, 736)
    assert view.min_window_size == (457, 487)
    assert view.window_aspect == (690, 736)
    layout = compute_layout(TYPICAL, view)
    assert (layout.cell_size, layout.sphere_diameter) == (65, 58)
    assert layout.field == Rect(20, 20, 650, 650)


def test_field_status_bar_and_menu_button():  # FR-001, FR-002
    layout = compute_layout(TYPICAL)
    window = Rect(0, 0, *TYPICAL)
    f, status, button = layout.field, layout.status, layout.menu_button
    assert f.w == f.h == layout.cell_size * BOARD_COLS
    assert status.y >= f.bottom and (status.x, status.w) == (f.x, f.w)
    assert inside(status, window) and inside(button, status) and inside(layout.status_text, status)
    assert button.w == button.h and button.right <= status.right
    assert button.right >= status.right - 2  # at the right end of the bar
    assert not layout.status_text.intersects(button)
    assert not f.intersects(status)


def test_field_and_status_bar_proportions():  # SC-001
    layout = compute_layout(TYPICAL)
    width, height = TYPICAL
    assert layout.field.w * layout.field.h >= 0.80 * width * height
    assert layout.status.h <= 0.10 * height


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
        layout.status_text.center,
        layout.menu_button.center,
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


def test_menu_above_the_button_inside_the_window():  # FR-003
    layout = compute_layout(TYPICAL)
    menu = layout.menu
    assert inside(menu, Rect(0, 0, *TYPICAL))
    assert menu.right == layout.field.right
    assert menu.bottom <= layout.menu_button.y
    assert not menu.intersects(layout.status)


@pytest.mark.parametrize("size", SIZES)
def test_undo_item_right_after_replay(size):  # feature 007: FR-012, FR-014; SC-006
    layout = compute_layout(size)
    assert MENU_ITEMS.index("undo") == MENU_ITEMS.index("replay") + 1
    replay, undo = layout.menu_items["replay"], layout.menu_items["undo"]
    assert (undo.x, undo.w) == (replay.x, replay.w)
    assert abs(undo.h - replay.h) <= 1  # rows are rounded to whole pixels
    assert abs(undo.y - replay.bottom - mock_px(layout, 10)) <= 1
    menu = layout.menu
    assert abs(menu.h - mock_px(layout, 466)) <= 1
    assert menu.y >= layout.field.y  # the taller menu still sits over the field
    assert inside(menu, Rect(0, 0, *layout.window))
    assert layout.control_at(undo.center, True, False) == "undo"
    assert layout.control_at(undo.center, True, True) == "undo"


def test_menu_items_inside_the_menu_and_disjoint():  # FR-005
    layout = compute_layout(TYPICAL)
    items = layout.menu_items
    assert set(items) == set(MENU_ITEMS)
    for name in MENU_ITEMS:
        assert inside(items[name], layout.menu), name
        assert items[name].w > 0 and items[name].h > 0, name
    for a, b in itertools.combinations(MENU_ITEMS, 2):
        assert not items[a].intersects(items[b]), (a, b)


@pytest.mark.parametrize("size", SIZES)
def test_summary_and_its_buttons(size):  # FR-008; feature 007: FR-018
    layout = compute_layout(size)
    summary = layout.summary
    assert inside(summary, layout.field)
    assert list(layout.summary_buttons) == ["new_game", "replay", "undo"]  # left to right
    buttons = list(layout.summary_buttons.values())
    for button in buttons:
        assert (button.w, button.h) == (mock_px(layout, 140), mock_px(layout, 40))
        assert inside(button, summary)
        assert button.y >= layout.summary_text.bottom
        assert button.y == buttons[0].y
    for left, right in itertools.pairwise(buttons):
        assert right.x - left.right == mock_px(layout, 10)
    assert abs((buttons[0].x - summary.x) - (summary.right - buttons[-1].right)) <= 1  # centred


def test_control_at_depends_on_menu_and_summary():  # FR-003, FR-005, FR-008
    layout = compute_layout(TYPICAL)
    states = list(itertools.product([False, True], [False, True]))
    for menu_open, summary in states:
        assert layout.control_at(layout.menu_button.center, menu_open, summary) == "menu"
    for name in MENU_CONTROLS:
        centre = layout.menu_items[name].center
        assert layout.control_at(centre, True, False) == name
        assert layout.control_at(centre, True, True) == name
        assert layout.control_at(centre, False, False) != name
    for name, rect in layout.summary_buttons.items():
        assert layout.control_at(rect.center, False, True) == f"summary_{name}"
        assert layout.control_at(rect.center, True, True) != f"summary_{name}"
        assert layout.control_at(rect.center, False, False) is None
    for menu_open, summary in states:
        assert layout.control_at(layout.status_text.center, menu_open, summary) is None
        assert layout.control_at((1, 1), menu_open, summary) is None
