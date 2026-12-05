"""With eight types the boards are exactly those of version 0.1.0 (feature 002: FR-007, SC-002).

The functions below are a frozen copy of the board generation of version 0.1.0, taken from
``git show v0.1.0:src/same_planets/core/generator.py`` (tag on commit 581617f).
Frozen copy — do not change, it is the reference the current generator is compared with.
"""

import random

from same_planets.core.generator import generate_board

COLS = ROWS = 10
TYPES = 8


def _pick(rng, count):
    return int(rng.random() * count)


def _random_fill(rng):
    return [[_pick(rng, TYPES) for _ in range(ROWS)] for _ in range(COLS)]


def _counts(fill):
    counts = [0] * TYPES
    for col in fill:
        for kind in col:
            counts[kind] += 1
    return counts


def _has_pair(fill):
    for c in range(COLS):
        for r in range(ROWS):
            kind = fill[c][r]
            if r + 1 < ROWS and fill[c][r + 1] == kind:
                return True
            if c + 1 < COLS and fill[c + 1][r] == kind:
                return True
    return False


def _repair_fill(fill, rng):
    cells = [(c, r) for c in range(COLS) for r in range(ROWS)]
    counts = _counts(fill)
    for kind in range(TYPES):
        if counts[kind]:
            continue
        donors = [(c, r) for c, r in cells if counts[fill[c][r]] > 1]
        c, r = donors[_pick(rng, len(donors))]
        counts[fill[c][r]] -= 1
        fill[c][r] = kind
        counts[kind] += 1
    if _has_pair(fill):
        return
    donors = [(c, r) for c, r in cells if counts[fill[c][r]] > 1]
    c, r = donors[_pick(rng, len(donors))]
    neighbours = [
        (nc, nr)
        for nc, nr in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1))
        if 0 <= nc < COLS and 0 <= nr < ROWS
    ]
    nc, nr = neighbours[_pick(rng, len(neighbours))]
    fill[c][r] = fill[nc][nr]


def v010_columns(seed, attempts=100):
    rng = random.Random(seed)
    fill = None
    for _ in range(attempts):
        fill = _random_fill(rng)
        if all(_counts(fill)) and _has_pair(fill):
            return fill
    if fill is None:
        fill = _random_fill(rng)
    _repair_fill(fill, rng)
    return fill


def test_eight_types_reproduce_version_010_boards():  # SC-002
    for seed in range(1000):
        current = [[int(p) for p in col] for col in generate_board(seed, planet_count=8).columns]
        assert current == v010_columns(seed), seed
