"""Every interface text fits its area in both languages (FR-044, SC-014)."""

import pygame
import pytest

from same_planets.ui.assets import Fonts
from same_planets.ui.i18n import TEXTS, Language, text
from same_planets.ui.layout import compute_layout
from same_planets.ui.renderer import (
    SUMMARY_TITLE_SCALE,
    TITLE_SCALE,
    control_padding,
    fit_wrapped,
)

SIZES = [(720, 540), (1040, 760)]
WORST = {"score": "99999", "potential": "9604", "remaining": "100", "seed": "4294967295"}


@pytest.fixture(scope="module")
def fonts():
    pygame.init()
    yield Fonts()
    pygame.quit()


def width(fonts, content, size, bold=False):
    return fonts.get(size, bold).size(content)[0]


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("language", list(Language))
def test_panel_texts_fit(fonts, size, language):
    layout = compute_layout(size)
    px = layout.font_px
    areas = layout.areas
    title = text(language, "title")
    assert width(fonts, title, round(px * TITLE_SCALE), True) <= areas["title"].w
    for key, value in WORST.items():
        label = f"{text(language, key)}: {value}"
        assert width(fonts, label, px) <= areas[key].w, (language, key)
    pad = 2 * control_padding(px)
    for key in ("new_game", "replay", "language"):
        assert width(fonts, text(language, key), px) <= areas[key].w - pad, (language, key)
    for content in (text(language, "seed_placeholder"), "4294967295|"):
        assert width(fonts, content, px) <= areas["seed_input"].w - pad
    # feature 002: planet count label and buttons (FR-013, FR-014; SC-005)
    assert width(fonts, text(language, "planets"), px) <= areas["planets_label"].w
    for k in range(3, 9):
        rect = layout.planet_button_rect(k)
        assert width(fonts, str(k), px) <= rect.w - 4
        assert fonts.get(px).get_height() <= rect.h


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("language", list(Language))
@pytest.mark.parametrize("key", ["seed_invalid", "seed_cli_invalid", "planets_cli_invalid"])
def test_messages_wrap_inside_their_area(fonts, size, language, key):
    layout = compute_layout(size)
    area = layout.areas["message"]
    font, lines = fit_wrapped(fonts, text(language, key), area, layout.font_px)
    assert len(lines) * font.get_linesize() <= area.h
    assert all(font.size(line)[0] <= area.w for line in lines)
    assert font.get_height() >= 10


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("language", list(Language))
def test_summary_texts_fit(fonts, size, language):
    layout = compute_layout(size)
    px = layout.font_px
    box = layout.summary.w
    for key in ("won_title", "no_moves_title"):
        assert width(fonts, text(language, key), round(px * SUMMARY_TITLE_SCALE), True) <= box
    for key, value in (("final_score", "99999"), ("remaining", "100"), ("clear_bonus", "1000")):
        assert width(fonts, f"{text(language, key)}: {value}", px) <= box


def test_font_has_every_letter(fonts):
    font = fonts.get(16)

    def bitmap(ch):
        return pygame.image.tobytes(font.render(ch, True, (255, 255, 255), (0, 0, 0)), "RGB")

    missing_glyph = bitmap("\ue000")  # private-use code point: drawn as the placeholder box
    letters = {ch for texts in TEXTS.values() for value in texts.values() for ch in value}
    letters |= set("0123456789|:")
    for ch in sorted(letters - {" "}):
        assert bitmap(ch) != missing_glyph, repr(ch)


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("language", list(Language))
def test_two_launch_notices_fit_together(fonts, size, language):  # feature 002 FR-011
    layout = compute_layout(size)
    area = layout.areas["message"]
    paragraphs = [text(language, k) for k in ("seed_cli_invalid", "planets_cli_invalid")]
    font, lines = fit_wrapped(fonts, paragraphs, area, layout.font_px)
    assert len(lines) * font.get_linesize() <= area.h
    assert all(font.size(line)[0] <= area.w for line in lines)
