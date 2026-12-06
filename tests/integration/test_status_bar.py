"""The window shows the field and a status bar only (feature 005: FR-001, FR-002)."""

import pygame
import pytest

from same_planets.app import Session
from same_planets.core.board import all_groups
from same_planets.core.engine import group_score
from same_planets.ui.renderer import BACKGROUND, status_line

FRAME = 1 / 60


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


def test_planets_can_be_hidden(session):  # FR-012: during the full-screen transition
    group = max(all_groups(session.game.board), key=len)
    session.set_pointer(session.layout.cell_rect(next(iter(group))).center)
    session.update(FRAME)
    assert session.hovered
    shown = pygame.Surface(session.layout.window)
    session.draw(shown)
    session.planets_hidden = True
    hidden = pygame.Surface(session.layout.window)
    session.draw(hidden)
    empty = Session(seed=42, quality="low")
    empty.sprites = {}
    blank = pygame.Surface(empty.layout.window)
    empty.draw(blank)
    field = session.layout.field
    area = (field.x, field.y, field.w, field.h)
    hidden_field = pygame.image.tobytes(hidden.subsurface(area), "RGB")
    assert hidden_field == pygame.image.tobytes(
        blank.subsurface(area), "RGB"
    )  # no planets, no glow
    assert hidden_field != pygame.image.tobytes(shown.subsurface(area), "RGB")
