"""Automatic play for invariant tests and balance measurements (SC-003, SC-012)."""

from __future__ import annotations

import random
from collections.abc import Iterator
from enum import Enum

from same_planets.config import DEFAULT_PLANET_COUNT, GameConfig
from same_planets.core.board import all_groups
from same_planets.core.engine import GameState, MoveResult, new_game, play
from same_planets.core.generator import generate_board

_DEFAULT_CONFIG = GameConfig()


class Strategy(Enum):
    RANDOM = "random"
    """Any group, chosen uniformly with its own seed."""
    LARGEST_FIRST = "largest"
    """The largest group; ties go to the first one found."""


def iter_moves(
    seed: int,
    config: GameConfig = _DEFAULT_CONFIG,
    strategy: Strategy = Strategy.RANDOM,
    strategy_seed: int = 0,
    planet_count: int = DEFAULT_PLANET_COUNT,
) -> Iterator[MoveResult]:
    """Play a whole game from ``seed`` and ``planet_count`` and yield every move."""
    rng = random.Random(strategy_seed)
    state = new_game(seed, config, planet_count)
    while groups := all_groups(state.board):
        if strategy is Strategy.LARGEST_FIRST:
            group = max(groups, key=len)
        else:
            group = groups[int(rng.random() * len(groups))]
        result = play(state, min(group), config)
        assert result is not None
        yield result
        state = result.state


def play_out(
    seed: int,
    config: GameConfig = _DEFAULT_CONFIG,
    strategy: Strategy = Strategy.RANDOM,
    strategy_seed: int = 0,
    planet_count: int = DEFAULT_PLANET_COUNT,
) -> GameState:
    """Final state of an automatically played game."""
    state = new_game(seed, config, planet_count)
    for result in iter_moves(seed, config, strategy, strategy_seed, planet_count):
        state = result.state
    return state


def initial_group_count(
    seed: int, config: GameConfig = _DEFAULT_CONFIG, planet_count: int = DEFAULT_PLANET_COUNT
) -> int:
    return len(all_groups(generate_board(seed, config, planet_count)))
