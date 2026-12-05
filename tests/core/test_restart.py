"""Replaying the initial board (FR-004, FR-037; A02)."""

from same_planets.core.board import all_groups
from same_planets.core.engine import new_game, play, restart
from same_planets.core.types import GameStatus


def test_restart_returns_the_initial_state():
    start = new_game(42)
    state = start
    for _ in range(3):
        result = play(state, min(all_groups(state.board)[0]))
        assert result is not None
        state = result.state
    assert state.score >= 0 and state.moves == 3
    again = restart(state)
    assert again.seed == 42
    assert again.initial_board == start.initial_board
    assert again.board == start.initial_board
    assert again.score == 0
    assert again.moves == 0
    assert again.status is GameStatus.IN_PROGRESS
    assert again == start


def test_same_seed_same_initial_board():
    assert new_game(1234).initial_board == new_game(1234).initial_board


def test_restart_keeps_seed_and_planet_count():  # feature 002 FR-009
    state = new_game(7, planet_count=5)
    result = play(state, min(all_groups(state.board)[0]))
    assert result is not None
    again = restart(result.state)
    assert (again.seed, again.planet_count) == (7, 5)
    assert again.board == new_game(7, planet_count=5).initial_board
