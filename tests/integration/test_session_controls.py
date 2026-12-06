"""New game, replay, seed entry, language and --seed (FR-005, FR-036, FR-037, FR-044, FR-045;
A01, A02, SC-002)."""

import pygame
import pytest

from same_planets.app import Session, parse_args, start_session
from same_planets.core.board import all_groups
from same_planets.core.generator import generate_board
from same_planets.core.types import GameStatus
from same_planets.ui.i18n import Language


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


def click_area(session, name):
    """Open the menu if it is closed and click one of its controls (feature 005: the side panel
    moved into the menu; the expected results are those of version 0.4.0, SC-006)."""
    if not session.menu_open:
        click(session, session.layout.menu_button.center)
    click(session, session.layout.menu_items[name].center)


def press(session, key, unicode=""):
    session.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=unicode, mod=0))


def type_seed(session, digits):
    click_area(session, "seed_input")
    for ch in digits:
        press(session, ord(ch), ch)
    press(session, pygame.K_RETURN)


def make_moves(session, count):
    for _ in range(count):
        session.play(min(max(all_groups(session.game.board), key=len)))
        for _ in range(600):
            if session.animation is None:
                break
            session.update(1 / 60)


def test_new_game_starts_a_fresh_full_board(session):  # A01, FR-036
    make_moves(session, 2)
    old_seed = session.game.seed
    session.sprites[next(iter(session.sprites))].phase = 0.4
    click_area(session, "new_game")
    game = session.game
    assert game.seed != old_seed
    assert game.board == generate_board(game.seed)
    assert game.board.remaining == 100
    assert game.score == 0 and game.moves == 0
    assert all(sprite.phase == 0.0 for sprite in session.sprites.values())


def test_replay_restores_the_initial_board(session):  # FR-037
    initial = session.game.initial_board
    make_moves(session, 3)
    assert session.game.board != initial
    click_area(session, "replay")
    assert session.game.board == initial
    assert session.game.seed == 42
    assert session.game.score == 0
    assert (
        set(session.sprites) == {sprite.cell for sprite in session.sprites.values()}
        and len(session.sprites) == 100
    )


def test_entering_a_seed_starts_that_board(session):  # FR-005, SC-002
    make_moves(session, 1)
    type_seed(session, "123")
    assert session.game.seed == 123
    assert session.game.board == generate_board(123)
    assert session.game.score == 0
    assert not session.seed_input.focused
    assert session.notices == ()


@pytest.mark.parametrize("digits", ["", "4294967296"])
def test_invalid_seed_keeps_the_game(session, digits):  # FR-045
    make_moves(session, 1)
    before = session.game
    type_seed(session, digits)
    assert session.game == before
    assert session.seed_input.error == "seed_invalid"


def test_escape_and_outside_click_discard_typing(session):
    before = session.game
    click_area(session, "seed_input")
    press(session, ord("7"), "7")
    press(session, pygame.K_ESCAPE)
    assert not session.seed_input.focused and session.seed_input.text == ""
    click_area(session, "seed_input")
    press(session, ord("8"), "8")
    click(session, session.layout.status_text.center)  # click outside the menu
    assert not session.seed_input.focused and session.seed_input.text == ""
    assert session.game == before


def test_digits_do_nothing_without_focus(session):
    before = session.game
    press(session, ord("5"), "5")
    press(session, pygame.K_RETURN)
    assert session.game == before


def test_language_toggle_changes_only_texts(session):  # FR-044
    make_moves(session, 1)
    before = session.game
    assert session.language is Language.UK
    click_area(session, "language_en")
    assert session.language is Language.EN
    assert session.game == before
    surface = pygame.Surface(session.layout.window)
    session.draw(surface)
    click_area(session, "language_uk")
    assert session.language is Language.UK


def test_controls_work_after_the_game_ended(session):
    while session.game.status is GameStatus.IN_PROGRESS:
        make_moves(session, 1)
    click_area(session, "replay")
    assert session.game.status is GameStatus.IN_PROGRESS
    assert session.game.board == session.game.initial_board


def test_seed_matching_current_game_replays_it(session):
    make_moves(session, 2)
    type_seed(session, "42")
    assert session.game.board == session.game.initial_board == generate_board(42)
    assert session.game.score == 0


def test_launch_seed_gives_the_same_board_as_typing_it(capsys):  # SC-002
    launched = start_session(parse_args(["--seed", "42", "--quality", "low"]))
    typed = Session(seed=7, quality="low")
    type_seed(typed, "42")
    assert launched.game.board == typed.game.board
    assert launched.notices == ()
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("value", ["abc", "-1", "4294967296"])
def test_invalid_launch_seed_falls_back_to_random(capsys, value):
    launched = start_session(parse_args(["--seed", value, "--quality", "low"]))
    assert launched.notices == ("seed_cli_invalid",)
    assert launched.game.board == generate_board(launched.game.seed)
    assert "seed" in capsys.readouterr().err.lower()
