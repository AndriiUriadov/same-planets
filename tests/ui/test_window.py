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
