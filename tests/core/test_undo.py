"""Undoing moves in the core (feature 007: FR-001 - FR-003, FR-006 - FR-008; SC-001, SC-002).

Every state after a move remembers the state it was played from; undo returns that very state.
"""

import dataclasses

import pytest

from same_planets.core.board import Board, all_groups
from same_planets.core.engine import (
    GameState,
    can_undo,
    new_game,
    play,
    restart,
    state_from_board,
    undo,
)
from same_planets.core.simulate import Strategy, iter_moves
from same_planets.core.types import Cell, GameStatus

MAX_MOVES = 50  # every move removes at least 2 of the 100 planets


def history(state: GameState) -> int:
    """How many moves can be undone from ``state``."""
    length = 0
    while state.previous is not None:
        state = state.previous
        length += 1
    return length


def largest(state: GameState) -> Cell:
    """A cell of the largest group."""
    return min(max(all_groups(state.board), key=len))


def replay_game(seed: int, planet_count: int) -> tuple[list[GameState], list[Cell]]:
    """A whole game played with ``play`` from a fresh start, the moves chosen at random: the states
    before the first move and after every move, and the cell of every move."""
    states = [new_game(seed, planet_count=planet_count)]
    cells = []
    moves = iter_moves(
        seed, strategy=Strategy.RANDOM, strategy_seed=seed, planet_count=planet_count
    )
    for result in moves:
        cell = min(result.removed)
        move = play(states[-1], cell)
        assert move is not None
        states.append(move.state)
        cells.append(cell)
    return states, cells


def test_undo_returns_the_state_the_move_was_played_from():  # FR-001
    state = new_game(42)
    result = play(state, largest(state))
    assert result is not None
    assert result.state.previous is state
    assert can_undo(result.state)
    assert undo(result.state) is state


@pytest.mark.parametrize(
    "fresh",
    [
        lambda: new_game(7),
        lambda: new_game(7, planet_count=3),
        lambda: restart(play(new_game(7), largest(new_game(7))).state),
        lambda: state_from_board(Board.from_text("0011......")),
    ],
    ids=["new_game", "three_kinds", "restart", "from_board"],
)
def test_a_fresh_game_has_nothing_to_undo(fresh):  # FR-003, FR-008
    state = fresh()
    assert state.previous is None
    assert not can_undo(state)
    assert undo(state) is None


def test_an_invalid_move_keeps_the_history():  # FR-003; constitution III
    state = state_from_board(Board.from_text("2.........\n3.........\n0011......"))
    moved = play(state, Cell(1, 0))
    assert moved is not None
    after = moved.state
    assert play(after, Cell(0, 1)) is None  # a single planet
    assert play(after, Cell(9, 0)) is None  # an empty cell
    assert after.previous is state
    assert undo(after) is state


def test_undoing_a_won_game_takes_back_the_points_and_the_bonus():  # FR-006
    state = state_from_board(Board.from_text("000......."))
    moved = play(state, Cell(0, 0))
    assert moved is not None
    assert moved.state.status is GameStatus.WON
    assert moved.state.score == 1 + 1000
    back = undo(moved.state)
    assert back is state
    assert back.status is GameStatus.IN_PROGRESS
    assert (back.score, back.moves) == (0, 0)


def test_undoing_the_move_that_left_no_moves():  # FR-006
    state = state_from_board(Board.from_text("0001......"))
    moved = play(state, Cell(0, 0))
    assert moved is not None
    assert moved.state.status is GameStatus.NO_MOVES
    assert moved.state.score == 1
    back = undo(moved.state)
    assert back is state
    assert back.status is GameStatus.IN_PROGRESS
    assert back.score == 0


def test_history_does_not_change_equality_hash_or_repr():  # research R-01
    state = new_game(42)
    after = play(state, largest(state)).state
    alone = dataclasses.replace(after, previous=None)
    assert after == alone
    assert hash(after) == hash(alone)
    assert "previous" not in repr(after)
    assert after != state


def test_thousand_games_undone_move_by_move():  # SC-001; FR-001 - FR-003
    games = 0
    for planet_count in range(3, 9):
        for seed in range(167):  # 167 x 6 = 1002 games
            states, _ = replay_game(seed, planet_count)
            state = states[-1]
            assert state.status is not GameStatus.IN_PROGRESS
            assert state.moves == len(states) - 1 <= MAX_MOVES
            for expected in reversed(states[:-1]):
                assert history(state) == state.moves
                back = undo(state)
                assert back is expected
                assert back == expected
                state = back
            assert state == restart(states[-1])
            assert state.previous is None
            assert undo(state) is None
            games += 1
    assert games >= 1000


def test_playing_an_undone_move_again_gives_the_same_result():  # SC-002; FR-007
    checked = 0
    for seed in range(100):
        states, cells = replay_game(seed, 6)
        for before, cell, after in zip(states, cells, states[1:], strict=False):
            first = play(before, cell)
            again = play(undo(after), cell)
            assert first is not None and again is not None
            assert again.state == after
            assert (again.gained, again.bonus) == (first.gained, first.bonus)
            assert (again.falls, again.shifts) == (first.falls, first.shifts)
            checked += 1
    assert checked > 1000


def test_a_new_move_after_undo_drops_the_undone_ones():  # FR-007
    states, cells = replay_game(5, 6)
    start = states[0]
    other = next(min(g) for g in all_groups(start.board) if min(g) != cells[0])
    branch = play(undo(states[1]), other)
    assert branch is not None
    assert branch.state.previous is start
    assert history(branch.state) == 1
    assert undo(undo(branch.state)) is None
