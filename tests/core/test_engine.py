"""Moves, score and game status (FR-009, FR-010, FR-016 - FR-020; A07, A08, A10 - A12)."""

import pytest

from same_planets.config import GameConfig
from same_planets.core.board import Board, group_at
from same_planets.core.engine import group_score, new_game, play, state_from_board, status_of
from same_planets.core.generator import generate_board
from same_planets.core.types import Cell, GameStatus

DEFAULT = GameConfig()


@pytest.mark.parametrize(("size", "points"), [(2, 0), (3, 1), (5, 9), (10, 64)])
def test_group_score_formula(size, points):  # A10
    assert group_score(size, DEFAULT) == points


def test_group_score_never_negative():
    assert group_score(1, DEFAULT) == 0
    assert group_score(1, GameConfig(score_exponent=3)) == 0


def test_group_score_follows_config():  # FR-018
    assert group_score(3, GameConfig(score_offset=1, score_exponent=3)) == 8


def test_new_game():
    state = new_game(42)
    assert state.seed == 42
    assert state.planet_count == 5  # feature 002 FR-002; feature 004 FR-012
    assert state.initial_board == state.board == generate_board(42)
    assert state.score == 0
    assert state.moves == 0
    assert state.status is GameStatus.IN_PROGRESS


def test_new_game_with_planet_count():  # feature 002 FR-004, FR-006
    state = new_game(42, planet_count=4)
    assert state.planet_count == 4
    assert state.board == generate_board(42, planet_count=4)
    assert {p for col in state.board.columns for p in col} == {0, 1, 2, 3}


def test_single_planet_click_changes_nothing():  # A07
    board = Board.from_text(
        """
        2.........
        11........
        """
    )
    state = state_from_board(board)
    assert play(state, Cell(0, 1)) is None
    assert play(state, Cell(5, 5)) is None  # empty cell


def test_valid_move_removes_exactly_the_group():  # A08
    state = new_game(42)
    cell = next(
        Cell(c, r) for c in range(10) for r in range(10) if group_at(state.board, Cell(c, r))
    )
    group = group_at(state.board, cell)
    result = play(state, cell)
    assert result is not None
    assert result.removed == group
    assert result.planet_type == state.board.planet_at(cell)
    assert result.state.board.remaining == state.board.remaining - len(group)
    assert result.gained == group_score(len(group), DEFAULT)
    assert result.bonus == 0
    assert result.state.score == result.gained
    assert result.state.moves == 1
    assert result.state.seed == state.seed
    assert result.state.initial_board == state.initial_board


def test_clearing_the_board_wins_once():  # A11, FR-017, FR-019
    state = state_from_board(Board.from_text("333......."))
    result = play(state, Cell(1, 0))
    assert result is not None
    assert result.bonus == 1000
    assert result.state.score == 1 + 1000
    assert result.state.status is GameStatus.WON
    assert result.state.board.is_empty
    assert play(result.state, Cell(0, 0)) is None  # finished: no further moves, no second bonus


def test_no_moves_left_ends_without_win():  # A12, FR-020
    board = Board.from_text(
        """
        2.........
        113.......
        """
    )
    result = play(state_from_board(board), Cell(0, 0))
    assert result is not None
    assert result.state.status is GameStatus.NO_MOVES
    assert result.bonus == 0
    assert result.state.board.remaining == 2
    assert play(result.state, Cell(0, 0)) is None


def test_config_changes_points_and_bonus():  # FR-018
    config = GameConfig(score_offset=1, score_exponent=1, clear_bonus=50)
    result = play(state_from_board(Board.from_text("33........")), Cell(0, 0), config)
    assert result is not None
    assert result.gained == 1
    assert result.bonus == 50
    assert result.state.score == 51


def test_moves_count_and_score_accumulate():
    board = Board.from_text(
        """
        44........
        3355......
        """
    )
    first = play(state_from_board(board), Cell(0, 0))
    assert first is not None and first.state.moves == 1
    second = play(first.state, Cell(0, 0))
    assert second is not None and second.state.moves == 2
    assert second.state.score == first.state.score + second.gained + second.bonus


def test_status_of():
    assert status_of(Board.empty()) is GameStatus.WON
    assert status_of(Board.from_text("12........")) is GameStatus.NO_MOVES
    assert status_of(Board.from_text("11........")) is GameStatus.IN_PROGRESS


def test_state_from_board_rejects_nothing_but_sets_status():
    state = state_from_board(Board.from_text("12........"), seed=7)
    assert state.seed == 7
    assert state.planet_count == 8
    assert state.status is GameStatus.NO_MOVES
    assert state_from_board(Board.empty(), planet_count=3).planet_count == 3
