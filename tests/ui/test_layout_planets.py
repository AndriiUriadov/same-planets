"""Planet count buttons in the menu: placement and hit testing (feature 002: FR-001, FR-014;
feature 005: FR-005 — the selector moved from the side panel into the menu)."""

import itertools

import pytest

from same_planets.config import MAX_PLANET_COUNT, MIN_PLANET_COUNT
from same_planets.ui.layout import compute_layout

SIZES = [(457, 487), (690, 736), (1350, 1440)]
COUNTS = range(MIN_PLANET_COUNT, MAX_PLANET_COUNT + 1)


def inside(inner, outer):
    return (
        inner.x >= outer.x
        and inner.y >= outer.y
        and inner.right <= outer.right
        and inner.bottom <= outer.bottom
    )


@pytest.mark.parametrize("size", SIZES)
def test_buttons_inside_the_menu_row_equal_and_ordered(size):
    layout = compute_layout(size)
    row = layout.menu_items["planets"]
    assert inside(row, layout.menu)
    rects = [layout.planet_button_rect(k) for k in COUNTS]
    for rect in rects:
        assert inside(rect, row)
        assert (rect.w, rect.h) == (rects[0].w, rects[0].h)
    for left, right in itertools.pairwise(rects):
        assert left.right <= right.x  # left to right, no overlap


@pytest.mark.parametrize("size", SIZES)
def test_control_at_finds_every_button_and_nothing_in_gaps(size):
    layout = compute_layout(size)
    for k in COUNTS:
        rect = layout.planet_button_rect(k)
        corners = [
            rect.center,
            (rect.x, rect.y),
            (rect.right - 1, rect.y),
            (rect.x, rect.bottom - 1),
            (rect.right - 1, rect.bottom - 1),
        ]
        for point in corners:
            assert layout.control_at(point, True, False) == f"planets:{k}", (size, k, point)
            assert layout.planet_count_at(point) == k
        assert layout.control_at(rect.center, False, False) is None  # menu closed
    for left, right in itertools.pairwise(layout.planet_button_rect(k) for k in COUNTS):
        if right.x > left.right:
            gap = (left.right, left.y + left.h // 2)
            assert layout.control_at(gap, True, False) is None
            assert layout.planet_count_at(gap) is None


def test_buttons_wide_enough_in_the_smallest_window():
    layout = compute_layout((457, 487))
    assert all(layout.planet_button_rect(k).w >= 24 for k in COUNTS)


def test_no_button_outside_the_range():
    layout = compute_layout((690, 736))
    for k in (MIN_PLANET_COUNT - 1, MAX_PLANET_COUNT + 1):
        with pytest.raises(ValueError):
            layout.planet_button_rect(k)
