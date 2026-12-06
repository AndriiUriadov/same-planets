"""Both languages define the same non-empty texts (FR-044)."""

import pytest

from same_planets.ui.i18n import DEFAULT_LANGUAGE, TEXTS, Language, text


def test_same_keys_in_both_languages():
    assert set(TEXTS[Language.UK]) == set(TEXTS[Language.EN])


def test_no_empty_texts():
    for language, texts in TEXTS.items():
        for key, value in texts.items():
            assert value.strip(), (language, key)


def test_default_is_ukrainian_and_toggle_alternates():
    assert DEFAULT_LANGUAGE is Language.UK
    assert Language.UK.other() is Language.EN
    assert Language.EN.other() is Language.UK


def test_language_buttons_name_each_language_in_itself():  # feature 005: two buttons in the menu
    for language in Language:
        assert text(language, "language_uk") == "Українська"
        assert text(language, "language_en") == "English"


def test_unknown_key_raises():
    with pytest.raises(KeyError):
        text(Language.UK, "missing")


def test_planet_count_notice_matches_the_constants():  # feature 002 R-07
    from same_planets.config import DEFAULT_PLANET_COUNT, MAX_PLANET_COUNT, MIN_PLANET_COUNT

    for language in Language:
        message = text(language, "planets_cli_invalid")
        for value in (MIN_PLANET_COUNT, MAX_PLANET_COUNT, DEFAULT_PLANET_COUNT):
            assert str(value) in message, (language, value)
    assert text(Language.UK, "planets") == "Планет на полі"
    assert text(Language.EN, "planets") == "Planets on board"


def test_planet_count_notice_names_five():  # feature 004, FR-013
    assert text(Language.UK, "planets_cli_invalid").endswith("обрано 5")
    assert text(Language.EN, "planets_cli_invalid").endswith("5 is used")


def test_undo_texts():  # feature 007: FR-012, FR-018
    assert text(Language.UK, "undo") == "Скасувати хід"
    assert text(Language.EN, "undo") == "Undo move"
    assert text(Language.UK, "undo_short") == "Скасувати"
    assert text(Language.EN, "undo_short") == "Undo"
