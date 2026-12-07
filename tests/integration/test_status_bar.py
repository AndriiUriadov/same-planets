"""The window shows the field and a status bar only (feature 005: FR-001, FR-002).

Group points come last in the status bar, so that hovering moves nothing before them (feature 008:
FR-001 - FR-004).
"""

import dataclasses

import pygame
import pytest

from same_planets.app import Session
from same_planets.core.board import all_groups
from same_planets.core.engine import group_score
from same_planets.ui.assets import Fonts
from same_planets.ui.i18n import Language, text
from same_planets.ui.renderer import BACKGROUND, NO_GROUP, STATUS_SEPARATOR, fit_line, status_line

FRAME = 1 / 60
SIZES = [(457, 487), (690, 736), (1350, 1440)]  # smallest, default and large
HOVERED_POINTS = [None, 4, 16, 144, 9604]  # a dash and one to four digits


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def session():
    return Session(seed=42, quality="high")


def settle(session):
    for _ in range(600):
        if session.animation is None:
            return
        session.update(FRAME)
    raise AssertionError("animation did not finish")


def test_no_side_panel():  # FR-001
    session = Session(seed=42, quality="low")
    layout = session.layout
    assert not hasattr(layout, "panel")
    assert layout.window == (690, 736)
    surface = pygame.Surface(layout.window)
    session.draw(surface)
    right_of_field = [
        (x, y)
        for x in range(layout.field.right + 2, layout.window[0], 3)
        for y in range(layout.field.y, layout.field.bottom, 7)
    ]
    assert all(surface.get_at(point)[:3] == BACKGROUND for point in right_of_field)


def test_status_bar_shows_the_hovered_group(session):  # FR-002
    group = max(all_groups(session.game.board), key=len)
    session.set_pointer(session.layout.cell_rect(next(iter(group))).center)
    session.update(FRAME)
    scene = session.scene()
    points = group_score(len(group), session.game_config)
    assert scene.potential == points
    line = status_line(scene.language, scene.score, scene.potential, scene.board.remaining)
    assert f": {points}" in line
    session.set_pointer(session.layout.status_text.center)
    session.update(FRAME)
    scene = session.scene()
    assert scene.potential is None
    assert "—" in status_line(scene.language, scene.score, None, scene.board.remaining)


def test_status_bar_after_a_move(session):  # FR-002
    group = max(all_groups(session.game.board), key=len)
    session.play(next(iter(group)))
    settle(session)
    scene = session.scene()
    assert scene.score == group_score(len(group), session.game_config)
    assert scene.board.remaining == 100 - len(group)
    surface = pygame.Surface(session.layout.window)
    session.draw(surface)  # draws without errors


@pytest.mark.parametrize("size", [(457, 487), (690, 736), (1350, 1440), (1040, 760)])
def test_drawing_at_any_size(size):
    session = Session(seed=7, size=size, quality="low")
    surface = pygame.Surface(session.layout.window)
    session.draw(surface)


@pytest.mark.parametrize("language", list(Language))
@pytest.mark.parametrize(
    ("score", "potential", "remaining"), [(0, None, 100), (16, 144, 94), (99999, 9604, 2)]
)
def test_status_line_order(language, score, potential, remaining):  # feature 008: FR-001, FR-002
    points = NO_GROUP if potential is None else str(potential)
    expected = STATUS_SEPARATOR.join(
        [
            f"{text(language, 'score')}: {score}",
            f"{text(language, 'remaining')}: {remaining}",
            f"{text(language, 'potential')}: {points}",
        ]
    )
    assert status_line(language, score, potential, remaining) == expected


def test_status_line_examples():  # feature 008: SC-001, contracts/ui.md
    assert status_line(Language.UK, 0, None, 100) == (
        "Рахунок: 0 · Залишилося планет: 100 · Бали за групу: —"
    )
    assert status_line(Language.EN, 16, 144, 94) == (
        "Score: 16 · Planets left: 94 · Group points: 144"
    )


@pytest.mark.parametrize("language", list(Language))
@pytest.mark.parametrize("size", SIZES)
def test_score_and_remaining_stay_put_while_hovering(size, language):  # feature 008: SC-002
    session = Session(seed=42, size=size, quality="low", language=language)
    layout = session.layout
    area = layout.status_text
    base = session.scene()
    assert base.notices == ()
    prefix = (
        f"{text(language, 'score')}: {base.score}{STATUS_SEPARATOR}"
        f"{text(language, 'remaining')}: {base.board.remaining}"
    )
    line = status_line(language, base.score, None, base.board.remaining)
    font, _ = fit_line(Fonts(), line, area.w, layout.font_px)
    region = pygame.Rect(area.x, area.y, font.size(prefix)[0], area.h)
    shots = []
    for points in HOVERED_POINTS:
        surface = pygame.Surface(layout.window)
        session.renderer.draw(surface, dataclasses.replace(base, potential=points))
        shot = surface.subsurface(region)
        shots.append(pygame.image.tobytes(shot, "RGB"))
        colours = {shot.get_at((x, y))[:3] for x in range(region.w) for y in range(region.h)}
        assert colours - {BACKGROUND}  # the prefix is drawn, not an empty strip
    assert all(shot == shots[0] for shot in shots[1:])
