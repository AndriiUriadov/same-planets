"""Planet count buttons on the panel: placement and hit testing (feature 002: FR-001, FR-014)."""

import itertools

import pytest

from same_planets.config import MAX_PLANET_COUNT, MIN_PLANET_COUNT
from same_planets.ui.layout import PANEL_AREAS, compute_layout

SIZES = [(720, 540), (1040, 760), (2560, 1440), (1600, 600), (760, 1200)]
COUNTS = range(MIN_PLANET_COUNT, MAX_PLANET_COUNT + 1)


def inside(inner, outer):
    return (
        inner.x >= outer.x
        and inner.y >= outer.y
        and inner.right <= outer.right
        and inner.bottom <= outer.bottom
    )


def test_new_areas_sit_between_message_and_new_game():
    order = list(PANEL_AREAS)
    assert order.index("message") < order.index("planets_label") < order.index("planets")
    assert order.index("planets") < order.index("new_game")


@pytest.mark.parametrize("size", SIZES)
def test_buttons_inside_area_equal_and_ordered(size):
    layout = compute_layout(size)
    area = layout.areas["planets"]
    assert inside(layout.areas["planets_label"], layout.panel)
    assert inside(area, layout.panel)
    rects = [layout.planet_button_rect(k) for k in COUNTS]
    for rect in rects:
        assert inside(rect, area)
        assert (rect.w, rect.h) == (rects[0].w, rects[0].h)
    for left, right in itertools.pairwise(rects):
        assert left.right <= right.x  # left to right, no overlap
    for a, b in itertools.combinations(rects, 2):
        assert not a.intersects(b)


@pytest.mark.parametrize("size", SIZES)
def test_hit_testing_is_the_inverse_of_the_rects(size):
    layout = compute_layout(size)
    for k in COUNTS:
        rect = layout.planet_button_rect(k)
        for point in [
            rect.center,
            (rect.x, rect.y),
            (rect.right - 1, rect.y),
            (rect.x, rect.bottom - 1),
            (rect.right - 1, rect.bottom - 1),
        ]:
            assert layout.planet_count_at(point) == k, (size, k, point)


@pytest.mark.parametrize("size", SIZES)
def test_gaps_and_outside_hit_nothing(size):
    layout = compute_layout(size)
    for left, right in itertools.pairwise(COUNTS):
        gap_x = layout.planet_button_rect(left).right
        if gap_x < layout.planet_button_rect(right).x:
            y = layout.planet_button_rect(left).center[1]
            assert layout.planet_count_at((gap_x, y)) is None
    area = layout.areas["planets"]
    assert layout.planet_count_at((area.x - 1, area.center[1])) is None
    assert layout.planet_count_at(layout.areas["new_game"].center) is None
    assert layout.planet_count_at(layout.field.center) is None


def test_buttons_are_wide_enough_in_the_smallest_window():
    layout = compute_layout((720, 540))
    assert all(layout.planet_button_rect(k).w >= 24 for k in COUNTS)


def test_bad_count_has_no_button():
    layout = compute_layout((1040, 760))
    with pytest.raises(ValueError):
        layout.planet_button_rect(2)
    with pytest.raises(ValueError):
        layout.planet_button_rect(9)
