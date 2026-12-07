"""Every interface text fits its area in both languages (FR-044, SC-014; feature 005: SC-002 —
status bar, menu and summary instead of the side panel)."""

import pygame
import pytest

from same_planets.ui.assets import Fonts
from same_planets.ui.i18n import TEXTS, Language, text
from same_planets.ui.layout import compute_layout
from same_planets.ui.renderer import (
    SUMMARY_TITLE_SCALE,
    control_padding,
    fit_line,
    fit_wrapped,
    hint_size,
    notice_text,
    status_line,
)

SIZES = [(457, 487), (690, 736), (1350, 1440)]  # smallest, default and large (feature 007)


@pytest.fixture(scope="module")
def fonts():
    pygame.init()
    yield Fonts()
    pygame.quit()


def width(fonts, content, size, bold=False):
    return fonts.get(size, bold).size(content)[0]


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("language", list(Language))
def test_status_line_fits_with_the_worst_numbers(fonts, size, language):  # SC-002
    layout = compute_layout(size)
    line = status_line(language, 99999, 9604, 100)
    font, points = fit_line(fonts, line, layout.status_text.w, layout.font_px)
    assert points >= 11
    assert font.size(line)[0] <= layout.status_text.w
    assert font.get_linesize() <= layout.status_text.h


WIDTHS = range(457, 2401)  # every window width, the height in proportion (feature 005: FR-011)
LONGEST = [(0, 9604, 100), (99999, 9604, 99)]  # no score before the first move; 99999 with a margin


@pytest.mark.parametrize("language", list(Language))
def test_hovering_never_changes_the_status_text_size(fonts, language):
    """Group points never shrink the status text at any window width (feature 008: FR-003,
    SC-003); "99999 with 100 planets left" cannot happen and is not checked."""
    for w in WIDTHS:
        layout = compute_layout((w, round(w * 736 / 690)))
        area = layout.status_text
        _, plain = fit_line(fonts, status_line(language, 0, None, 100), area.w, layout.font_px)
        for score, points, remaining in LONGEST:
            line = status_line(language, score, points, remaining)
            font, size = fit_line(fonts, line, area.w, layout.font_px)
            assert size == plain, (w, score, points, remaining)
            assert font.size(line)[0] <= area.w, (w, score, points, remaining)


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("language", list(Language))
def test_status_line_without_a_group_shows_a_dash(size, language):
    line = status_line(language, 0, None, 100)
    assert f"{text(language, 'potential')}: —" in line


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("language", list(Language))
@pytest.mark.parametrize(
    "keys",
    [("seed_cli_invalid",), ("planets_cli_invalid",), ("seed_cli_invalid", "planets_cli_invalid")],
)
def test_launch_notices_fit_the_status_bar(fonts, size, language, keys):  # FR-010
    layout = compute_layout(size)
    area = layout.status_text
    font, lines = fit_wrapped(fonts, notice_text(language, keys), area, layout.font_px)
    assert len(lines) * font.get_linesize() <= area.h
    assert all(font.size(line)[0] <= area.w for line in lines)
    assert font.get_height() >= 10


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("language", list(Language))
def test_menu_texts_fit(fonts, size, language):  # SC-002
    layout = compute_layout(size)
    px, hint = layout.font_px, hint_size(layout.font_px)
    items = layout.menu_items
    pad = 2 * control_padding(px)
    for key, key_hint in (("new_game", "N"), ("replay", "R"), ("undo", "Z")):  # + feature 007
        room = items[key].w - pad - width(fonts, key_hint, hint) - control_padding(px)
        assert width(fonts, text(language, key), px) <= room, (language, key)
        assert fonts.get(px).get_height() <= items[key].h
    assert width(fonts, f"{text(language, 'seed')}: 4294967295", px) <= items["seed_label"].w
    for content in (text(language, "seed_placeholder"), "4294967295|"):
        assert width(fonts, content, px) <= items["seed_input"].w - pad
    area = items["seed_error"]
    font, lines = fit_wrapped(fonts, text(language, "seed_invalid"), area, hint)
    assert len(lines) * font.get_linesize() <= area.h
    assert all(font.size(line)[0] <= area.w for line in lines)
    assert width(fonts, text(language, "planets"), px) <= items["planets_label"].w
    for k in range(3, 9):
        assert width(fonts, str(k), px) <= layout.planet_button_rect(k).w - 4
    assert width(fonts, text(language, "language_label"), px) <= items["language_label"].w
    for key in ("language_uk", "language_en"):
        assert width(fonts, text(language, key), px) <= items[key].w - pad, (language, key)
    assert width(fonts, text(language, "menu_close_hint"), hint) <= items["close_hint"].w


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("language", list(Language))
def test_summary_texts_fit(fonts, size, language):  # SC-002
    layout = compute_layout(size)
    px = layout.font_px
    box = layout.summary_text
    for key in ("won_title", "no_moves_title"):
        assert width(fonts, text(language, key), round(px * SUMMARY_TITLE_SCALE), True) <= box.w
    for key, value in (("final_score", "99999"), ("remaining", "100"), ("clear_bonus", "1000")):
        assert width(fonts, f"{text(language, key)}: {value}", px) <= box.w
    rows = (
        fonts.get(round(px * SUMMARY_TITLE_SCALE), True).get_linesize()
        + 3 * fonts.get(px).get_linesize()
    )
    assert rows <= box.h  # title and up to three lines (won: score, left, bonus)
    hint, pad = hint_size(px), control_padding(px)
    buttons = (
        ("new_game", "new_game", "N"),
        ("replay", "replay_short", "R"),
        ("undo", "undo_short", "Z"),  # feature 007: FR-018
    )
    for key, label, key_hint in buttons:
        button = layout.summary_buttons[key]
        room = button.w - 3 * pad - width(fonts, key_hint, hint)
        assert width(fonts, text(language, label), px) <= room, (language, key)


def test_font_has_every_letter(fonts):
    font = fonts.get(16)

    def bitmap(ch):
        return pygame.image.tobytes(font.render(ch, True, (255, 255, 255), (0, 0, 0)), "RGB")

    missing_glyph = bitmap("")  # private-use code point: drawn as the placeholder box
    letters = {ch for texts in TEXTS.values() for value in texts.values() for ch in value}
    letters |= set("0123456789|:·—")
    for ch in sorted(letters - {" "}):
        assert bitmap(ch) != missing_glyph, repr(ch)
