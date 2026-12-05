"""Initial board generation for 3 ... 8 planet types (feature 001: FR-003, FR-004, FR-006;
feature 002: FR-003, FR-006, FR-008; SC-001, SC-003)."""

import random

import pytest

from same_planets.config import (
    DEFAULT_PLANET_COUNT,
    MAX_PLANET_COUNT,
    MIN_PLANET_COUNT,
    SEED_MAX,
    GameConfig,
)
from same_planets.core.board import Board, has_moves
from same_planets.core.generator import generate_board, repair_fill, validate_planet_count
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, PlanetType

COUNTS = range(MIN_PLANET_COUNT, MAX_PLANET_COUNT + 1)

# Fixed once after the generator was written (feature 001, T023); must never change, so that a
# seed means the same board on every OS and Python version. Eight types = version 0.1.0.
SEED_42 = Board.from_text(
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

# Fixed once after the generator learned the planet count (feature 002, T007); never change.
SEED_42_K6 = Board.from_text(
    """
    0033221105
    2455301105
    0303140233
    5104011555
    4323134212
    4352035320
    1105154152
    1023113534
    0344013513
    3144425130
    """
)


# Fixed in feature 004 from generate_board(42, planet_count=5), before 5 became the default;
# never change.
SEED_42_K5 = Board.from_text(
    """
    0032111104
    2444301104
    0203130222
    4104001444
    3212133111
    3341034310
    1004143142
    1012112423
    0233013413
    3144314120
    """
)


def kinds(count):
    return {PlanetType(i) for i in range(count)}


def types_on(board):
    return {p for col in board.columns for p in col}


def assert_valid_start(board, count):
    assert board.remaining == BOARD_COLS * BOARD_ROWS
    assert types_on(board) == kinds(count)  # exactly the first `count` from the Sun
    assert has_moves(board)


@pytest.mark.parametrize("count", COUNTS)
def test_thousand_seeds_give_valid_boards(count):  # SC-001
    for seed in range(1000):
        assert_valid_start(generate_board(seed, planet_count=count), count)


def test_default_is_five_types():  # feature 004, FR-012; constitution 1.2.0
    assert DEFAULT_PLANET_COUNT == 5
    assert generate_board(42) == generate_board(42, planet_count=5)
    assert_valid_start(generate_board(42), 5)


@pytest.mark.parametrize("count", COUNTS)
def test_same_seed_and_count_same_board(count):  # SC-003
    for seed in (0, 1, 42, 123_456, SEED_MAX):
        assert generate_board(seed, planet_count=count) == generate_board(seed, planet_count=count)


def test_different_seeds_or_counts_differ():
    assert generate_board(1) != generate_board(2)
    boards = {generate_board(42, planet_count=count) for count in COUNTS}
    assert len(boards) == len(COUNTS)


def test_reference_board_for_seed_42_with_eight_types():  # feature 002 FR-007
    assert generate_board(42, planet_count=8) == SEED_42


def test_reference_board_for_seed_42_with_six_types():  # feature 004, FR-014
    assert generate_board(42, planet_count=6) == SEED_42_K6


def test_reference_board_for_seed_42_with_default_count():  # feature 004, FR-012
    assert generate_board(42) == SEED_42_K5


@pytest.mark.parametrize("count", COUNTS)
def test_fallback_when_no_attempts_allowed(count):
    config = GameConfig(max_generation_attempts=0)
    for seed in range(50):
        board = generate_board(seed, config, planet_count=count)
        assert_valid_start(board, count)
        assert board == generate_board(seed, config, planet_count=count)


@pytest.mark.parametrize("seed", [-1, SEED_MAX + 1, 1.5, "7", True, None])
def test_bad_seed_rejected(seed):
    with pytest.raises(ValueError):
        generate_board(seed)


@pytest.mark.parametrize("count", COUNTS)
def test_valid_planet_counts_accepted(count):
    assert validate_planet_count(count) == count


@pytest.mark.parametrize("value", [2, 9, 0, -3, True, False, 5.0, "5", None])
def test_bad_planet_counts_rejected(value):
    with pytest.raises(ValueError):
        validate_planet_count(value)


def test_generate_board_rejects_bad_count():
    with pytest.raises(ValueError):
        generate_board(1, planet_count=9)
    with pytest.raises(ValueError):
        generate_board(1, planet_count=2)


def checkerboard():
    return [[(c + r) % 2 for r in range(BOARD_ROWS)] for c in range(BOARD_COLS)]


@pytest.mark.parametrize("count", COUNTS)
def test_repair_adds_missing_types_and_a_group(count):
    # Two types in a checkerboard: the other types are missing and there is no group at all.
    columns = checkerboard()
    repair_fill(columns, random.Random(5), count)
    assert_valid_start(Board(tuple(tuple(col) for col in columns)), count)


def test_repair_is_deterministic():
    def repaired(seed):
        columns = checkerboard()
        repair_fill(columns, random.Random(seed), 5)
        return columns

    assert repaired(9) == repaired(9)


def test_repair_keeps_a_valid_fill_unchanged():
    columns = [list(col) for col in generate_board(3).columns]
    before = [col[:] for col in columns]
    repair_fill(columns, random.Random(0), DEFAULT_PLANET_COUNT)
    assert columns == before


def test_fallback_after_exhausted_attempts(monkeypatch):
    import same_planets.core.generator as generator

    monkeypatch.setattr(generator, "_is_valid", lambda fill, count: False)
    board = generator.generate_board(8, GameConfig(max_generation_attempts=3), planet_count=4)
    assert_valid_start(board, 4)
