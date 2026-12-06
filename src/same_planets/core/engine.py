"""Game state, move transaction, score and undo (contracts/core-api.md, data-model.md; undo:
feature 007)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from same_planets.config import DEFAULT_PLANET_COUNT, MAX_PLANET_COUNT, GameConfig
from same_planets.core.board import Board, group_at, has_moves, remove_group
from same_planets.core.generator import generate_board, validate_planet_count
from same_planets.core.types import Cell, GameStatus, Group, Movement, PlanetType

_DEFAULT_CONFIG = GameConfig()


@dataclass(frozen=True, slots=True)
class GameState:
    seed: int
    initial_board: Board
    board: Board
    score: int
    status: GameStatus
    moves: int
    planet_count: int = MAX_PLANET_COUNT
    """How many planet types (the first from the Sun) the initial board was generated with."""
    previous: GameState | None = field(default=None, compare=False, repr=False)
    """The state just before the last move; ``None``: nothing to undo (feature 007: FR-001,
    FR-002). Not compared, not shown in ``repr``."""


@dataclass(frozen=True, slots=True)
class MoveResult:
    """Everything the presentation needs to animate one move."""

    removed: Group
    planet_type: PlanetType
    gained: int
    bonus: int
    falls: tuple[Movement, ...]
    shifts: tuple[Movement, ...]
    state: GameState


def group_score(size: int, config: GameConfig = _DEFAULT_CONFIG) -> int:
    """Points for removing a group of ``size`` planets; never negative (FR-016)."""
    return max(0, size - config.score_offset) ** config.score_exponent


def status_of(board: Board) -> GameStatus:
    if board.is_empty:
        return GameStatus.WON
    return GameStatus.IN_PROGRESS if has_moves(board) else GameStatus.NO_MOVES


def state_from_board(
    board: Board, seed: int = 0, planet_count: int = MAX_PLANET_COUNT
) -> GameState:
    """A game starting from an arbitrary board (tests and tools)."""
    validate_planet_count(planet_count)
    return GameState(seed, board, board, 0, status_of(board), 0, planet_count)


def new_game(
    seed: int,
    config: GameConfig = _DEFAULT_CONFIG,
    planet_count: int = DEFAULT_PLANET_COUNT,
) -> GameState:
    """A fresh game; the board is determined by ``seed`` and ``planet_count``."""
    return state_from_board(generate_board(seed, config, planet_count), seed, planet_count)


def restart(state: GameState) -> GameState:
    """The same game from its initial board, score 0; seed and planet count kept (FR-037)."""
    return state_from_board(state.initial_board, state.seed, state.planet_count)


def play(state: GameState, cell: Cell, config: GameConfig = _DEFAULT_CONFIG) -> MoveResult | None:
    """Play ``cell``. Returns ``None`` ("no move") for a finished game, an empty cell or a single
    planet; the state is then unchanged (FR-010)."""
    if state.status is not GameStatus.IN_PROGRESS:
        return None
    group = group_at(state.board, cell)
    if not group:
        return None
    planet_type = state.board.planet_at(cell)
    assert planet_type is not None
    removal = remove_group(state.board, group)
    gained = group_score(len(group), config)
    bonus = config.clear_bonus if removal.board.is_empty else 0
    new_state = replace(
        state,
        board=removal.board,
        score=state.score + gained + bonus,
        status=status_of(removal.board),
        moves=state.moves + 1,
        previous=state,
    )
    return MoveResult(
        removed=group,
        planet_type=planet_type,
        gained=gained,
        bonus=bonus,
        falls=removal.falls,
        shifts=removal.shifts,
        state=new_state,
    )


def undo(state: GameState) -> GameState | None:
    """The state before the last move: board, score, moves and status exactly as they were;
    ``None`` when there is nothing to undo (feature 007: FR-001 - FR-003, FR-006)."""
    return state.previous


def can_undo(state: GameState) -> bool:
    """Whether a move can be undone (feature 007: FR-013)."""
    return state.previous is not None
