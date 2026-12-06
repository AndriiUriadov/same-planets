"""Keeping the window in proportion (feature 005: FR-011, FR-013, SC-004).

The pure resizing rule is tested here; the macOS window property itself is checked on a real
window in the scripted run of the checkpoint (tests run without a display).
"""

import sys

import pytest

from same_planets.ui import window
from same_planets.ui.window import content_aspect, lock_aspect, proportional_size

ASPECT = (690, 736)
MINIMUM = (457, 487)
MAXIMUM = (2560, 1440)
PREVIOUS = (690, 736)


def ratio_error(size):
    return abs(size[0] / size[1] - ASPECT[0] / ASPECT[1]) / (ASPECT[0] / ASPECT[1])


def fit(requested, previous=PREVIOUS, maximum=MAXIMUM):
    return proportional_size(requested, previous, ASPECT, MINIMUM, maximum)


def test_width_leads_when_it_changed_more():
    assert fit((900, 736)) == (900, 960)
    assert fit((900, 800)) == (900, 960)


def test_height_leads_when_it_changed_more():
    assert fit((690, 900)) == (844, 900)
    assert fit((700, 1000)) == (938, 1000)


@pytest.mark.parametrize(
    "requested", [(900, 736), (690, 900), (500, 900), (1200, 500), (777, 777), (2000, 1000)]
)
def test_result_is_in_proportion(requested):  # SC-004: within 1 %
    assert ratio_error(fit(requested)) <= 0.01


@pytest.mark.parametrize("requested", [(690, 736), (1350, 1440), (1351, 1440), (457, 487)])
def test_proportional_request_is_kept(requested):
    assert fit(requested, previous=(600, 600)) == requested


@pytest.mark.parametrize("requested", [(300, 200), (100, 900), (456, 486), (0, 0)])
def test_never_smaller_than_the_minimum(requested):  # FR-013
    width, height = fit(requested)
    assert width >= MINIMUM[0] and height >= MINIMUM[1]
    assert ratio_error((width, height)) <= 0.01


@pytest.mark.parametrize("requested", [(3000, 736), (690, 3000), (5000, 5000)])
def test_never_larger_than_the_screen(requested):
    width, height = fit(requested)
    assert width <= MAXIMUM[0] and height <= MAXIMUM[1]
    assert ratio_error((width, height)) <= 0.01
    assert (width, height) == (1350, 1440)  # the largest that fits a 2560 x 1440 screen


def test_without_a_maximum():
    assert fit((3000, 736), maximum=None) == (3000, 3200)


def test_no_window_handle_does_nothing():
    assert lock_aspect(0, ASPECT) is False
    assert content_aspect(0) is None


def test_other_systems_do_nothing(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")

    def no_system_library():
        raise AssertionError("must not load the Objective-C runtime outside macOS")

    monkeypatch.setattr(window, "_objc", no_system_library)
    assert lock_aspect(12345, ASPECT) is False
    assert content_aspect(12345) is None


# ---------------------------------------------------------- full screen (review remark, T034)


def test_no_correction_in_full_screen_or_at_the_screen_size():  # FR-012
    from same_planets.ui.window import needs_correction

    screens = [(5120, 2160), (1920, 1080)]
    assert needs_correction((900, 700), screens, False) is True
    assert needs_correction((900, 700), screens, True) is False
    assert needs_correction((5120, 2160), screens, False) is False
    assert needs_correction((1920, 1080), screens, False) is False
    assert needs_correction((1920, 1080), [], False) is True


def test_full_screen_query_without_a_window_or_outside_macos(monkeypatch):
    from same_planets.ui.window import in_full_screen

    assert in_full_screen(0) is False
    monkeypatch.setattr(sys, "platform", "win32")

    def no_system_library():
        raise AssertionError("must not load the Objective-C runtime outside macOS")

    monkeypatch.setattr(window, "_objc", no_system_library)
    assert in_full_screen(12345) is False


# ------------------------------------------ the full-screen transition (review remark, T035)


def test_transition_lasts_from_the_style_change_to_the_new_size():  # FR-012
    from same_planets.ui.window import FullScreenTransition

    transition = FullScreenTransition()
    assert transition.observe(False, 0.0) is False  # windowed, nothing happening
    assert transition.observe(True, 1.0) is True  # macOS marked the window: entering
    assert transition.observe(True, 1.3) is True  # still the old size
    transition.resized(True)  # the window got the screen size
    assert transition.observe(True, 1.7) is False
    assert transition.observe(False, 5.0) is True  # leaving full screen
    transition.resized(False)
    assert transition.observe(False, 5.6) is False


def test_transition_has_a_time_limit():  # never hide the planets for good
    from same_planets.ui.window import FullScreenTransition

    transition = FullScreenTransition(limit_s=2.0)
    assert transition.observe(True, 10.0) is True
    assert transition.observe(True, 11.9) is True
    assert transition.observe(True, 12.1) is False
    assert transition.observe(True, 13.0) is False  # settled in full screen
