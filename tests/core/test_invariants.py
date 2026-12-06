"""Invariants over at least 1000 automatically played games (feature 001 SC-003), for 3, 6 and 8
planet types (feature 002 SC-007)."""

from same_planets.config import DEFAULT_PLANET_COUNT
from same_planets.core.board import all_groups, has_moves
from same_planets.core.engine import new_game
from same_planets.core.simulate import Strategy, iter_moves, play_out
from same_planets.core.types import BOARD_COLS, GameStatus

COUNTS = (3, 6, 8)
GAMES_PER_STRATEGY = 167  # x 2 strategies x 3 counts = 1002 games


def reference_after(columns, removed):
    """Expected columns after a move, computed independently with plain lists."""
    kept = [
        [p for r, p in enumerate(col) if (c, r) not in removed] for c, col in enumerate(columns)
    ]
    kept = [tuple(col) for col in kept if col]
    return kept + [()] * (BOARD_COLS - len(kept))


def check_shape(board):
    seen_empty = False
    for col in board.columns:
        if not col:
            seen_empty = True
        else:
            assert not seen_empty, "empty column between filled ones"


def play_and_check(seed, strategy, count=DEFAULT_PLANET_COUNT):
    state = new_game(seed, planet_count=count)
    moves = 0
    for result in iter_moves(seed, strategy=strategy, strategy_seed=seed, planet_count=count):
        before = state.board
        removed = {(cell.col, cell.row) for cell in result.removed}
        after = result.state.board
        assert after.remaining == before.remaining - len(result.removed)
        assert list(after.columns) == reference_after(before.columns, removed)
        check_shape(after)
        state = result.state
        moves += 1
    assert state.moves == moves
    undoable, back = 0, state  # feature 007: every move can be undone, and only those
    while back.previous is not None:
        undoable, back = undoable + 1, back.previous
    assert undoable == moves
    if state.board.is_empty:
        assert state.status is GameStatus.WON
    else:
        assert not has_moves(state.board)
        assert all_groups(state.board) == ()
        assert state.status is GameStatus.NO_MOVES
    return state


def test_invariants_over_thousand_games():
    games = 0
    for count in COUNTS:
        for strategy in (Strategy.RANDOM, Strategy.LARGEST_FIRST):
            for seed in range(GAMES_PER_STRATEGY):
                play_and_check(seed, strategy, count)
                games += 1
    assert games >= 1000


def test_play_out_matches_iterated_moves():
    for strategy in (Strategy.RANDOM, Strategy.LARGEST_FIRST):
        final = play_and_check(11, strategy)
        assert play_out(11, strategy=strategy, strategy_seed=11) == final
        final4 = play_and_check(11, strategy, 4)
        assert play_out(11, strategy=strategy, strategy_seed=11, planet_count=4) == final4
        assert final4.planet_count == 4


def test_strategies_are_deterministic():
    assert play_out(5, strategy=Strategy.RANDOM, strategy_seed=1) == play_out(
        5, strategy=Strategy.RANDOM, strategy_seed=1
    )


def test_initial_group_count():
    from same_planets.core.generator import generate_board
    from same_planets.core.simulate import initial_group_count

    for seed in range(20):
        assert initial_group_count(seed) == len(all_groups(generate_board(seed))) > 0
        for count in COUNTS:
            board = generate_board(seed, planet_count=count)
            assert initial_group_count(seed, planet_count=count) == len(all_groups(board))
