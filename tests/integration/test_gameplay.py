"""Playing through the session with synthetic events, no window (A07, A08, A12, FR-021)."""

import pygame
import pytest

from same_planets.app import Session, main
from same_planets.core.board import all_groups, group_at
from same_planets.core.engine import play
from same_planets.core.types import Cell, GameStatus


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


def settle(session):
    """Let the current move animation finish (moves are refused while it plays)."""
    for _ in range(600):
        if session.animation is None:
            return
        session.update(1 / 60)
    raise AssertionError("animation did not finish")


def click(session, cell, button=1):
    pos = session.layout.cell_rect(cell).center
    session.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=pos))


def first_cell(board, with_group):
    for c in range(10):
        for r in range(len(board.columns[c])):
            cell = Cell(c, r)
            if bool(group_at(board, cell)) == with_group:
                return cell
    raise AssertionError("no such cell")


def surface_for(session):
    return pygame.Surface(session.layout.window)


def test_click_on_group_matches_core_play():  # A08
    session = Session(seed=42)
    before = session.game
    cell = first_cell(before.board, with_group=True)
    click(session, cell)
    expected = play(before, cell)
    assert expected is not None
    assert session.game == expected.state


def test_clicks_that_are_not_moves_change_nothing():  # A07
    session = Session(seed=42)
    before = session.game
    click(session, first_cell(before.board, with_group=False))  # single planet
    click(session, first_cell(before.board, with_group=True), button=3)  # right button
    click(session, first_cell(before.board, with_group=True), button=2)  # middle button
    outside = session.layout.status_text.center  # feature 005: no side panel
    session.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=outside))
    assert session.game == before


def test_click_on_empty_cell_changes_nothing():
    session = Session(seed=42)
    click(session, first_cell(session.game.board, with_group=True))
    settle(session)
    state = session.game
    col = next(c for c in range(10) if len(state.board.columns[c]) < 10)
    empty = Cell(col, len(state.board.columns[col]))
    assert state.board.planet_at(empty) is None
    click(session, empty)
    assert session.game == state


def test_scripted_game_to_the_end_shows_summary():  # A12, FR-021
    session = Session(seed=7)
    surface = surface_for(session)
    session.draw(surface)
    while session.game.status is GameStatus.IN_PROGRESS:
        group = max(all_groups(session.game.board), key=len)
        moves = session.game.moves
        click(session, min(group))
        assert session.game.moves == moves + 1
        session.update(1 / 60)
        session.draw(surface)
        settle(session)
    assert session.summary_visible
    buttons = session.layout.summary_buttons  # feature 005, FR-008: drawn under the lines
    assert session.layout.control_at(buttons["new_game"].center, False, True) == "summary_new_game"
    finished = session.game
    for c in range(10):
        click(session, Cell(c, 0))
    assert session.game == finished
    session.draw(surface)


def test_quit_event_stops_the_session():
    session = Session(seed=1)
    session.handle_event(pygame.event.Event(pygame.QUIT))
    assert not session.running


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert "same-planets 0.5.0" in capsys.readouterr().out


def test_unknown_flag_exits_with_code_2(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--bogus"])
    assert exit_info.value.code == 2
