"""Choosing the planet count on the panel (feature 002: FR-001 - FR-005, FR-009, FR-012, FR-017;
SC-002 - SC-004)."""

import time

import pygame
import pytest

from same_planets.app import Session
from same_planets.core.board import all_groups
from same_planets.core.generator import generate_board
from same_planets.core.types import GameStatus, PlanetType
from same_planets.ui.animation import ViewPhase
from same_planets.ui.i18n import Language, text
from same_planets.ui.renderer import summary_lines

FRAME = 1 / 60


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def session():
    return Session(seed=42, quality="high")


def click(session, pos):
    session.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))


def open_menu(session):
    if not session.menu_open:
        click(session, session.layout.menu_button.center)


def press_count(session, k):
    """Choose ``k`` in the menu (feature 005: the selector moved from the side panel)."""
    open_menu(session)
    click(session, session.layout.planet_button_rect(k).center)


def settle(session):
    for _ in range(600):
        if session.animation is None:
            return
        session.update(FRAME)
    raise AssertionError("animation did not finish")


def play_moves(session, count):
    for _ in range(count):
        session.play(min(max(all_groups(session.game.board), key=len)))
        settle(session)


def kinds_on(board):
    return {p for col in board.columns for p in col}


def first_types(k):
    return {PlanetType(i) for i in range(k)}


def test_default_is_five_first_planets(session):  # FR-002, FR-003; feature 004, FR-012
    assert session.game.planet_count == 5
    assert kinds_on(session.game.board) == first_types(5)
    assert session.scene().planet_count == 5


def test_choosing_a_count_restarts_with_the_same_seed(session):  # FR-004
    play_moves(session, 2)
    session.sprites[next(iter(session.sprites))].phase = 0.3
    press_count(session, 4)
    game = session.game
    assert (game.seed, game.planet_count) == (42, 4)
    assert game.board == generate_board(42, planet_count=4)
    assert kinds_on(game.board) == first_types(4)
    assert (game.score, game.moves) == (0, 0)
    assert all(sprite.phase == 0.0 for sprite in session.sprites.values())


def test_choosing_the_current_count_changes_nothing(session):  # FR-005
    play_moves(session, 1)
    before = session.game
    press_count(session, 5)  # the current (default) count
    assert session.game is before


def test_choosing_after_the_game_ended(session):
    while session.game.status is GameStatus.IN_PROGRESS:
        play_moves(session, 1)
    press_count(session, 7)
    assert session.game.status is GameStatus.IN_PROGRESS
    assert (session.game.seed, session.game.planet_count) == (42, 7)


def test_choosing_closes_the_seed_input(session):
    open_menu(session)
    click(session, session.layout.menu_items["seed_input"].center)
    session.handle_event(pygame.event.Event(pygame.KEYDOWN, key=ord("9"), unicode="9", mod=0))
    assert session.seed_input.focused
    press_count(session, 3)
    assert not session.seed_input.focused and session.seed_input.text == ""
    assert session.game.planet_count == 3


def test_buttons_ignored_during_a_move_animation(session):  # FR-012
    session.play(min(max(all_groups(session.game.board), key=len)))
    assert session.view_phase is not ViewPhase.IDLE
    state = session.game
    press_count(session, 3)
    assert session.game is state
    settle(session)
    assert session.game.planet_count == 5


def test_language_toggle_keeps_the_count(session):
    press_count(session, 4)
    open_menu(session)
    click(session, session.layout.menu_items["language_en"].center)
    assert session.language is Language.EN
    assert session.game.planet_count == 4


def test_summary_does_not_show_the_count(session):  # FR-017
    press_count(session, 3)
    while session.game.status is GameStatus.IN_PROGRESS:
        play_moves(session, 1)
    for language in Language:
        session.language = language
        lines = [line for line, _, _ in summary_lines(session.scene())]
        assert lines
        assert not any(text(language, "planets") in line for line in lines)


def test_new_board_is_ready_quickly(session):  # SC-004
    start = time.perf_counter()
    press_count(session, 8)
    session.update(FRAME)
    session.draw(pygame.Surface(session.layout.window))
    assert time.perf_counter() - start < 0.1


def test_drawing_with_every_count(session):
    surface = pygame.Surface(session.layout.window)
    for k in range(3, 9):
        press_count(session, k)
        session.update(FRAME)
        session.draw(surface)
        assert kinds_on(session.game.board) == first_types(k)


# ---------------------------------------------------------------- US2: the count is kept


def click_area(session, name):
    open_menu(session)
    click(session, session.layout.menu_items[name].center)


def type_seed(session, digits):
    click_area(session, "seed_input")
    for ch in digits:
        session.handle_event(pygame.event.Event(pygame.KEYDOWN, key=ord(ch), unicode=ch, mod=0))
    session.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="", mod=0))


def test_new_game_keeps_the_count(session):  # FR-009
    press_count(session, 4)
    click_area(session, "new_game")
    game = session.game
    assert game.planet_count == 4
    assert game.seed != 42 or game.board == generate_board(42, planet_count=4)
    assert game.board == generate_board(game.seed, planet_count=4)


def test_replay_keeps_the_count(session):  # FR-009
    press_count(session, 4)
    initial = session.game.initial_board
    play_moves(session, 2)
    click_area(session, "replay")
    assert session.game.planet_count == 4
    assert session.game.board == initial
    assert kinds_on(session.game.board) == first_types(4)


def test_entering_a_seed_keeps_the_count(session):  # FR-009
    press_count(session, 4)
    type_seed(session, "7")
    assert (session.game.seed, session.game.planet_count) == (7, 4)
    assert session.game.board == generate_board(7, planet_count=4)


def test_same_seed_and_count_same_board():  # SC-003
    a = Session(seed=42, quality="low", planet_count=5)
    b = Session(seed=42, quality="low", planet_count=5)
    assert a.game.board == b.game.board


def test_eight_types_give_the_version_010_board():  # FR-007, SC-002
    from same_planets.core.board import Board

    seed_42_v010 = Board.from_text(  # same literal as in tests/core/test_generator.py
        """
        0044232106
        3666512207
        0404250344
        7106011777
        5424146313
        5573056530
        1117275273
        2024124746
        0455015725
        5166527140
        """
    )
    assert Session(seed=42, quality="low", planet_count=8).game.board == seed_42_v010
