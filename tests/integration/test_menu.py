"""The menu over the field and the N, R keys (feature 005: FR-003 – FR-007, FR-009; SC-003,
SC-005, SC-006). Driven through the session with synthetic events, no window."""

import pygame
import pytest

from same_planets.app import Session
from same_planets.core.board import all_groups
from same_planets.core.generator import generate_board
from same_planets.core.types import GameStatus
from same_planets.ui.animation import ViewPhase
from same_planets.ui.i18n import Language

FRAME = 1 / 60


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def session():
    return Session(seed=42, quality="low")


def click(session, pos):
    session.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))


def press(session, key, unicode=""):
    session.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=unicode, mod=0))


def open_menu(session):
    if not session.menu_open:
        click(session, session.layout.menu_button.center)
    assert session.menu_open


def click_control(session, name):
    open_menu(session)
    click(session, session.layout.menu_items[name].center)


def largest(session):
    return max(all_groups(session.game.board), key=len)


def settle(session):
    for _ in range(600):
        if session.view_phase is ViewPhase.IDLE:
            return
        session.update(FRAME)
    raise AssertionError("animation did not finish")


def play_move(session):
    session.play(min(largest(session)))
    settle(session)


def test_menu_button_and_escape_open_and_close_the_menu(session):  # FR-003, FR-004
    assert not session.menu_open
    click(session, session.layout.menu_button.center)
    assert session.menu_open
    click(session, session.layout.menu_button.center)
    assert not session.menu_open
    press(session, pygame.K_ESCAPE)
    assert session.menu_open
    press(session, pygame.K_ESCAPE)
    assert not session.menu_open


def test_click_on_the_field_closes_the_menu_without_a_move(session):  # FR-006, SC-005
    before = session.game
    open_menu(session)
    click(session, session.layout.cell_rect(min(largest(session))).center)
    assert not session.menu_open
    assert session.game is before and session.animation is None


def test_click_outside_closes_and_inside_keeps_the_menu(session):  # FR-004
    open_menu(session)
    click(session, session.layout.menu_items["seed_label"].center)  # inside, not a control
    assert session.menu_open
    click(session, session.layout.status_text.center)  # outside
    assert not session.menu_open


def test_no_hover_while_the_menu_is_open(session):  # FR-006
    open_menu(session)
    session.set_pointer(session.layout.cell_rect(min(largest(session))).center)
    session.update(FRAME)
    assert session.hovered == frozenset()
    assert session.potential is None
    assert session.scene().menu_open


def test_new_game_from_the_menu(session):  # FR-005, SC-006
    play_move(session)
    before = session.game
    click_control(session, "new_game")
    game = session.game
    assert game is not before and game.score == 0 and game.moves == 0
    assert game.planet_count == before.planet_count
    assert game.board == generate_board(game.seed, planet_count=game.planet_count)
    assert not session.menu_open


def test_replay_from_the_menu(session):  # FR-005, SC-006
    initial = session.game.initial_board
    play_move(session)
    click_control(session, "replay")
    assert session.game.board == initial and session.game.score == 0
    assert not session.menu_open


def type_digits(session, digits):
    click_control(session, "seed_input")
    assert session.seed_input.focused
    for ch in digits:
        press(session, ord(ch), ch)
    press(session, pygame.K_RETURN)


def test_seed_entered_in_the_menu(session):  # FR-005
    type_digits(session, "123")
    assert session.game.seed == 123 and session.game.board == generate_board(123)
    assert not session.menu_open


def test_rejected_seed_keeps_the_game_and_the_menu(session):  # FR-005, FR-010
    before = session.game
    type_digits(session, "4294967296")
    assert session.game is before
    assert session.menu_open
    assert session.scene().seed_error == "seed_invalid"


def test_escape_closes_the_menu_and_discards_typing(session):
    before = session.game
    click_control(session, "seed_input")
    press(session, ord("7"), "7")
    press(session, pygame.K_ESCAPE)
    assert not session.menu_open
    assert not session.seed_input.focused and session.seed_input.text == ""
    assert session.game is before


def test_planet_count_in_the_menu(session):  # FR-005
    open_menu(session)
    click(session, session.layout.planet_button_rect(8).center)
    assert (session.game.seed, session.game.planet_count) == (42, 8)
    assert not session.menu_open
    before = session.game
    open_menu(session)
    click(session, session.layout.planet_button_rect(8).center)  # the current count
    assert session.game is before
    assert session.menu_open


def test_language_switch_keeps_the_menu_open(session):  # FR-004, FR-005
    before = session.game
    click_control(session, "language_en")
    assert session.language is Language.EN and session.menu_open
    click_control(session, "language_uk")
    assert session.language is Language.UK and session.menu_open
    assert session.game is before


@pytest.mark.parametrize("menu", [False, True])
def test_keys_n_and_r(session, menu):  # FR-007, SC-003
    initial = session.game.initial_board
    play_move(session)
    if menu:
        open_menu(session)
    press(session, pygame.K_r, "r")
    assert session.game.board == initial and session.game.score == 0
    assert not session.menu_open
    if menu:
        open_menu(session)
    before = session.game
    press(session, pygame.K_n, "n")
    assert session.game is not before and session.game.board.remaining == 100
    assert not session.menu_open


def test_keys_go_into_the_seed_input_when_it_is_active(session):  # FR-007
    before = session.game
    click_control(session, "seed_input")
    press(session, pygame.K_n, "n")
    press(session, pygame.K_r, "r")
    press(session, ord("4"), "4")
    assert session.game is before
    assert session.seed_input.text == "4"
    assert session.menu_open


def test_during_a_move_only_escape_works(session):  # FR-009, constitution III
    session.play(min(largest(session)))
    assert session.view_phase is not ViewPhase.IDLE
    state = session.game
    click(session, session.layout.menu_button.center)
    assert not session.menu_open  # clicks are ignored while a move plays
    press(session, pygame.K_n, "n")
    press(session, pygame.K_r, "r")
    assert session.game is state
    press(session, pygame.K_ESCAPE)
    assert session.menu_open
    click(session, session.layout.menu_items["new_game"].center)
    click(session, session.layout.status_text.center)
    assert session.game is state and session.menu_open
    press(session, pygame.K_ESCAPE)
    assert not session.menu_open
    session.handle_event(pygame.event.Event(pygame.QUIT))
    assert not session.running
    settle(session)
    assert session.game is state


def test_menu_after_the_game_ended(session):
    while session.game.status is GameStatus.IN_PROGRESS:
        play_move(session)
    click_control(session, "replay")
    assert session.game.status is GameStatus.IN_PROGRESS


@pytest.mark.parametrize("size", [(457, 487), (690, 736)])
@pytest.mark.parametrize("language", list(Language))
def test_menu_draws(size, language):
    session = Session(seed=3, size=size, quality="low", language=language)
    open_menu(session)
    click(session, session.layout.menu_items["seed_input"].center)
    for ch in "99999999999":
        press(session, ord(ch), ch)
    press(session, pygame.K_RETURN)
    session.draw(pygame.Surface(session.layout.window))


# ---------------------------------------------------------------- the summary buttons (FR-008)


def finish(session):
    while session.game.status is GameStatus.IN_PROGRESS:
        session.play(min(largest(session)))
        if session.game.status is not GameStatus.IN_PROGRESS:
            break
        settle(session)


def test_summary_buttons_appear_after_the_last_animation(session):
    finish(session)
    layout = session.layout
    centre = layout.summary_buttons["new_game"].center
    assert session.animation is not None and not session.summary_visible
    before = session.game
    click(session, centre)  # the last move still animates: nothing to press yet
    assert session.game is before
    settle(session)
    assert session.summary_visible
    assert layout.control_at(centre, False, True) == "summary_new_game"
    assert (
        layout.control_at(layout.summary_buttons["replay"].center, False, True) == "summary_replay"
    )
    assert layout.control_at(layout.summary_buttons["undo"].center, False, True) == "summary_undo"


def test_summary_new_game(session):
    finish(session)
    settle(session)
    before = session.game
    click(session, session.layout.summary_buttons["new_game"].center)
    game = session.game
    assert game is not before and game.status is GameStatus.IN_PROGRESS
    assert game.planet_count == before.planet_count and game.score == 0


def test_summary_replay(session):
    initial = session.game.initial_board
    finish(session)
    settle(session)
    click(session, session.layout.summary_buttons["replay"].center)
    assert session.game.board == initial and session.game.score == 0
    assert session.game.status is GameStatus.IN_PROGRESS


def test_summary_buttons_do_nothing_under_the_open_menu(session):
    finish(session)
    settle(session)
    open_menu(session)
    click(session, session.layout.summary_buttons["replay"].center)
    assert session.game.status is not GameStatus.IN_PROGRESS  # no replay from under the menu
    state = session.game
    click(session, session.layout.summary_buttons["undo"].center)
    assert session.game is state  # no undo from under the menu either (feature 007)
