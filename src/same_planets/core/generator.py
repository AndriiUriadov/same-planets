"""Reproducible initial board from a seed and a planet count (FR-003, FR-004, FR-006;
feature 002: FR-003, FR-006 - FR-008; research R-11, R-12, 002 R-02, R-03).

Only ``random.Random.random()`` is used: its sequence for a given seed is documented as stable
across Python versions, while helpers such as ``choice`` or ``randrange`` are not. The planet
count only changes the range of each draw, never the number or order of draws, so with eight
types the boards are exactly those of version 0.1.0.
"""

from __future__ import annotations

import random

from same_planets.config import (
    DEFAULT_PLANET_COUNT,
    MAX_PLANET_COUNT,
    MIN_PLANET_COUNT,
    SEED_MAX,
    GameConfig,
)
from same_planets.core.board import Board
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, PlanetType

_DEFAULT_CONFIG = GameConfig()

type Fill = list[list[int]]
"""Mutable working grid: ``fill[col][row]`` is a planet type value."""


def validate_seed(seed: object) -> int:
    """Return ``seed`` if it is a whole number 0 ... SEED_MAX, else raise ``ValueError``."""
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= SEED_MAX:
        raise ValueError(f"seed must be a whole number from 0 to {SEED_MAX}: {seed!r}")
    return seed


def validate_planet_count(value: object) -> int:
    """Return ``value`` if it is a whole number MIN ... MAX_PLANET_COUNT, else ``ValueError``."""
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not MIN_PLANET_COUNT <= value <= MAX_PLANET_COUNT
    ):
        raise ValueError(
            f"planet count must be a whole number from {MIN_PLANET_COUNT} to "
            f"{MAX_PLANET_COUNT}: {value!r}"
        )
    return value


def _pick(rng: random.Random, count: int) -> int:
    return int(rng.random() * count)


def _random_fill(rng: random.Random, planet_count: int) -> Fill:
    return [[_pick(rng, planet_count) for _ in range(BOARD_ROWS)] for _ in range(BOARD_COLS)]


def _counts(fill: Fill, planet_count: int) -> list[int]:
    counts = [0] * planet_count
    for col in fill:
        for kind in col:
            counts[kind] += 1
    return counts


def _has_pair(fill: Fill) -> bool:
    for c in range(BOARD_COLS):
        for r in range(BOARD_ROWS):
            kind = fill[c][r]
            if r + 1 < BOARD_ROWS and fill[c][r + 1] == kind:
                return True
            if c + 1 < BOARD_COLS and fill[c + 1][r] == kind:
                return True
    return False


def _is_valid(fill: Fill, planet_count: int) -> bool:
    return all(_counts(fill, planet_count)) and _has_pair(fill)


def repair_fill(fill: Fill, rng: random.Random, planet_count: int) -> None:
    """Deterministic fallback: make ``fill`` contain the first ``planet_count`` types and at least
    one group.

    Only cells whose type occurs more than once are changed, so no type disappears.
    A fill that is already valid is left untouched.
    """
    cells = [(c, r) for c in range(BOARD_COLS) for r in range(BOARD_ROWS)]
    counts = _counts(fill, planet_count)
    for kind in range(planet_count):
        if counts[kind]:
            continue
        donors = [(c, r) for c, r in cells if counts[fill[c][r]] > 1]
        c, r = donors[_pick(rng, len(donors))]
        counts[fill[c][r]] -= 1
        fill[c][r] = kind
        counts[kind] += 1
    if _has_pair(fill):
        return
    # Copy a neighbour's type into a cell whose type is not unique -> a group of two.
    donors = [(c, r) for c, r in cells if counts[fill[c][r]] > 1]
    c, r = donors[_pick(rng, len(donors))]
    neighbours = [
        (nc, nr)
        for nc, nr in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1))
        if 0 <= nc < BOARD_COLS and 0 <= nr < BOARD_ROWS
    ]
    nc, nr = neighbours[_pick(rng, len(neighbours))]
    fill[c][r] = fill[nc][nr]


def generate_board(
    seed: int,
    config: GameConfig = _DEFAULT_CONFIG,
    planet_count: int = DEFAULT_PLANET_COUNT,
) -> Board:
    """Full 10 x 10 board with the first ``planet_count`` types from the Sun and at least one
    group, determined by ``seed`` and ``planet_count``."""
    validate_planet_count(planet_count)
    rng = random.Random(validate_seed(seed))
    fill: Fill | None = None
    for _ in range(config.max_generation_attempts):
        fill = _random_fill(rng, planet_count)
        if _is_valid(fill, planet_count):
            return _to_board(fill)
    if fill is None:
        fill = _random_fill(rng, planet_count)
    repair_fill(fill, rng, planet_count)
    return _to_board(fill)


def _to_board(fill: Fill) -> Board:
    return Board(tuple(tuple(PlanetType(kind) for kind in col) for col in fill))
