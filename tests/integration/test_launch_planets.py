"""--planets on the command line (feature 002: FR-002, FR-010, FR-011, FR-015; SC-003)."""

import pygame
import pytest

from same_planets.app import Session, parse_args, parse_planet_count, start_session
from same_planets.core.types import PlanetType


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


def launch(*argv):
    return start_session(parse_args([*argv, "--quality", "low"]))


def kinds_on(board):
    return {p for col in board.columns for p in col}


def test_planets_three(capsys):  # FR-010
    session = launch("--planets", "3")
    assert session.game.planet_count == 3
    assert kinds_on(session.game.board) == {PlanetType(0), PlanetType(1), PlanetType(2)}
    assert session.notices == ()
    assert capsys.readouterr().err == ""


def test_default_without_the_option():  # FR-002, FR-015
    assert launch().game.planet_count == 5  # feature 004, FR-012


def test_launch_matches_choosing_in_the_game():  # SC-003
    launched = launch("--seed", "42", "--planets", "4")
    typed = Session(seed=7, quality="low")
    typed.choose_planet_count(4)
    typed.start_new_game(42)
    assert launched.game.board == typed.game.board
    assert (launched.game.seed, launched.game.planet_count) == (42, 4)


@pytest.mark.parametrize("value", ["9", "2", "x", "5.5", "", "-4"])
def test_invalid_count_falls_back_to_five(capsys, value):  # FR-011; feature 004, FR-012
    session = launch("--planets", value)
    assert session.game.planet_count == 5
    assert session.notices == ("planets_cli_invalid",)
    err = capsys.readouterr().err
    assert "планет" in err.lower()


def test_both_invalid_give_both_notices(capsys):
    session = launch("--seed", "abc", "--planets", "x")
    assert session.notices == ("seed_cli_invalid", "planets_cli_invalid")
    assert session.game.planet_count == 5
    err_lines = [line for line in capsys.readouterr().err.splitlines() if line.strip()]
    assert len(err_lines) == 2


def test_notices_stay_until_the_first_action():  # feature 005, FR-010
    session = launch("--planets", "x")
    assert session.scene().notices == ("planets_cli_invalid",)
    session.draw(pygame.Surface(session.layout.window))
    session.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(5, 5), rel=(0, 0), buttons=()))
    size = session.layout.window
    session.handle_event(pygame.event.Event(pygame.VIDEORESIZE, size=size, w=size[0], h=size[1]))
    assert session.scene().notices == ("planets_cli_invalid",)  # pointer and resize do not count
    session.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LSHIFT, unicode="", mod=0))
    assert session.scene().notices == ()


def test_a_click_also_clears_the_notices():  # feature 005, FR-010
    session = launch("--seed", "abc", "--planets", "x")
    assert session.scene().notices == ("seed_cli_invalid", "planets_cli_invalid")
    pos = session.layout.status_text.center
    session.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
    assert session.scene().notices == ()


def test_seed_error_is_separate_from_the_notices():  # feature 005, FR-010
    session = launch("--planets", "x")
    session.seed_input.focus()
    session.seed_input.submit()  # empty -> error
    scene = session.scene()
    assert scene.seed_error == "seed_invalid"
    assert scene.notices == ("planets_cli_invalid",)


@pytest.mark.parametrize(
    ("text", "value"),
    [("3", 3), ("8", 8), ("6", 6), ("9", None), ("2", None), ("x", None), (" 5", None)],
)
def test_parse_planet_count(text, value):
    assert parse_planet_count(text) == value
