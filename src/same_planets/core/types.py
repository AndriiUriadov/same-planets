"""Basic value types of the game core (data-model.md, "Ядро")."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum

BOARD_COLS = 10
BOARD_ROWS = 10


class PlanetType(IntEnum):
    """Exactly eight planet types, ordered from the Sun (FR-002)."""

    MERCURY = 0
    VENUS = 1
    EARTH = 2
    MARS = 3
    JUPITER = 4
    SATURN = 5
    URANUS = 6
    NEPTUNE = 7


@dataclass(frozen=True, slots=True, order=True)
class Cell:
    """A board position.

    ``col`` is 0 ... 9, left to right; ``row`` is 0 ... 9, bottom to top (0 is the bottom row).
    """

    col: int
    row: int

    def __post_init__(self) -> None:
        if not (0 <= self.col < BOARD_COLS and 0 <= self.row < BOARD_ROWS):
            raise ValueError(f"cell outside the board: col={self.col}, row={self.row}")


type Group = frozenset[Cell]
"""A maximal orthogonally connected set of at least two same-type planets; empty if none."""


class GameStatus(Enum):
    IN_PROGRESS = "in_progress"
    WON = "won"
    NO_MOVES = "no_moves"


@dataclass(frozen=True, slots=True)
class Movement:
    """A planet moving from ``src`` to ``dst`` during the fall or the column shift."""

    src: Cell
    dst: Cell
