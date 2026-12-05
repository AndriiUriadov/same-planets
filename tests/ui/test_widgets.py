"""Seed input and buttons (FR-005, FR-045)."""

import pytest

from same_planets.ui.layout import Rect
from same_planets.ui.widgets import SEED_INPUT_MAX, Button, SeedInput, parse_seed


def typed(text):
    field = SeedInput()
    field.focus()
    field.type(text)
    return field


def test_only_digits_are_accepted():
    assert typed("4a2 -x").text == "42"
    assert typed("٣").text == ""  # non-ASCII digits are rejected too


def test_at_most_ten_characters():
    assert SEED_INPUT_MAX == 10
    assert typed("123456789012345").text == "1234567890"


@pytest.mark.parametrize("text", ["", "4294967296", "99999999999"])
def test_invalid_values_are_rejected(text):
    field = typed(text)
    assert field.submit() is None
    assert field.error == "seed_invalid"
    assert field.focused  # the player can correct the value


@pytest.mark.parametrize(("text", "value"), [("0", 0), ("42", 42), ("4294967295", 4294967295)])
def test_valid_values_are_accepted(text, value):
    field = typed(text)
    assert field.submit() == value
    assert field.error is None
    assert not field.focused
    assert field.text == ""


def test_backspace_and_typing_clear_the_error():
    field = typed("")
    field.submit()
    assert field.error == "seed_invalid"
    field.type("7")
    assert field.error is None
    field.backspace()
    assert field.text == ""
    field.backspace()  # nothing to delete: no error
    assert field.text == ""


def test_cancel_drops_focus_text_and_error():
    field = typed("123")
    field.cancel()
    assert not field.focused
    assert field.text == ""
    rejected = typed("")
    rejected.submit()
    rejected.cancel()
    assert rejected.error is None


def test_typing_without_focus_is_ignored():
    field = SeedInput()
    field.type("5")
    assert field.text == ""


def test_parse_seed():
    assert parse_seed("17") == 17
    assert parse_seed(" 17") is None
    assert parse_seed("-1") is None
    assert parse_seed("1.5") is None
    assert parse_seed("") is None


def test_button_hit_test():
    button = Button("new_game", Rect(10, 20, 100, 30))
    assert button.contains((10, 20))
    assert button.contains((109, 49))
    assert not button.contains((110, 20))
    assert not button.contains((9, 25))
