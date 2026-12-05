"""Board state, group search, gravity and column compaction (contracts/core-api.md).

The board is stored as ten columns, each listing its planets from the bottom up. Holes can
therefore not exist inside a column, and empty columns are kept to the right.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from same_planets.core.types import BOARD_COLS, BOARD_ROWS, Cell, Group, Movement, PlanetType

type Column = tuple[PlanetType, ...]

# Cell instances are immutable; building them once keeps the hot paths cheap.
_CELLS: tuple[tuple[Cell, ...], ...] = tuple(
    tuple(Cell(c, r) for r in range(BOARD_ROWS)) for c in range(BOARD_COLS)
)
_EMPTY_GROUP: Group = frozenset()


@dataclass(frozen=True, slots=True)
class Board:
    """Immutable 10 x 10 board. ``columns[c][r]`` is the planet at column ``c``, row ``r``."""

    columns: tuple[Column, ...]

    def __post_init__(self) -> None:
        if len(self.columns) != BOARD_COLS:
            raise ValueError(f"a board has exactly {BOARD_COLS} columns")
        normalised: list[Column] = []
        seen_empty = False
        for col in self.columns:
            if len(col) > BOARD_ROWS:
                raise ValueError(f"a column holds at most {BOARD_ROWS} planets")
            if col and seen_empty:
                raise ValueError("empty columns must be to the right of filled ones")
            seen_empty = seen_empty or not col
            normalised.append(tuple(PlanetType(p) for p in col))
        object.__setattr__(self, "columns", tuple(normalised))

    @classmethod
    def empty(cls) -> Board:
        return cls(((),) * BOARD_COLS)

    @classmethod
    def from_text(cls, text: str) -> Board:
        """Build a board from lines (top row first); digits 0-7 are planet types, '.' is empty."""
        lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
        if len(lines) > BOARD_ROWS:
            raise ValueError(f"at most {BOARD_ROWS} rows")
        for line in lines:
            if len(line) != BOARD_COLS:
                raise ValueError(f"each row has exactly {BOARD_COLS} characters: {line!r}")
            if any(char != "." and not char.isdigit() for char in line):
                raise ValueError(f"unexpected character in {line!r}")
        columns: list[Column] = []
        for c in range(BOARD_COLS):
            col: list[PlanetType] = []
            gap = False
            for line in reversed(lines):  # bottom row first
                if line[c] == ".":
                    gap = True
                elif gap:
                    raise ValueError(f"hole below a planet in column {c}")
                else:
                    col.append(PlanetType(int(line[c])))
            columns.append(tuple(col))
        return cls(tuple(columns))

    def to_text(self) -> str:
        height = max((len(col) for col in self.columns), default=0)
        rows = []
        for r in reversed(range(height)):
            rows.append("".join(str(int(col[r])) if r < len(col) else "." for col in self.columns))
        return "\n".join(rows)

    def planet_at(self, cell: Cell) -> PlanetType | None:
        col = self.columns[cell.col]
        return col[cell.row] if cell.row < len(col) else None

    @property
    def remaining(self) -> int:
        return sum(len(col) for col in self.columns)

    @property
    def is_empty(self) -> bool:
        return not self.columns[0]


@dataclass(frozen=True, slots=True)
class Removal:
    """Board after removing a group, plus the planet movements for the animation."""

    board: Board
    falls: tuple[Movement, ...]
    """Moves down within a column."""
    shifts: tuple[Movement, ...]
    """Moves left after the fall; ``src`` is the position after the fall."""


def _flood(columns: tuple[Column, ...], col: int, row: int) -> list[tuple[int, int]]:
    kind = columns[col][row]
    seen = {(col, row)}
    stack = [(col, row)]
    while stack:
        c, r = stack.pop()
        for nc, nr in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
            if (nc, nr) in seen or not 0 <= nc < BOARD_COLS:
                continue
            neighbour = columns[nc]
            if 0 <= nr < len(neighbour) and neighbour[nr] == kind:
                seen.add((nc, nr))
                stack.append((nc, nr))
    return sorted(seen)


def _to_group(pairs: Iterable[tuple[int, int]]) -> Group:
    return frozenset(_CELLS[c][r] for c, r in pairs)


def group_at(board: Board, cell: Cell) -> Group:
    """The group containing ``cell``; empty for an empty cell or a single planet (FR-008)."""
    if cell.row >= len(board.columns[cell.col]):
        return _EMPTY_GROUP
    pairs = _flood(board.columns, cell.col, cell.row)
    return _to_group(pairs) if len(pairs) >= 2 else _EMPTY_GROUP


def all_groups(board: Board) -> tuple[Group, ...]:
    """Every group once, ordered by its first cell (column by column, bottom up)."""
    seen: set[tuple[int, int]] = set()
    groups: list[Group] = []
    for c, col in enumerate(board.columns):
        for r in range(len(col)):
            if (c, r) in seen:
                continue
            pairs = _flood(board.columns, c, r)
            seen.update(pairs)
            if len(pairs) >= 2:
                groups.append(_to_group(pairs))
    return tuple(groups)


def has_moves(board: Board) -> bool:
    """True if at least one group exists."""
    for c, col in enumerate(board.columns):
        right = board.columns[c + 1] if c + 1 < BOARD_COLS else ()
        for r, kind in enumerate(col):
            if r + 1 < len(col) and col[r + 1] == kind:
                return True
            if r < len(right) and right[r] == kind:
                return True
    return False


def remove_group(board: Board, group: Group) -> Removal:
    """Remove ``group``, let planets fall, close empty columns (FR-009, FR-011, FR-012)."""
    if len(group) < 2:
        raise ValueError("only a group of at least two planets can be removed")
    first = min(group)
    if group_at(board, first) != group:
        raise ValueError("not a group on this board")

    removed = {(cell.col, cell.row) for cell in group}
    falls: list[Movement] = []
    fallen: list[Column] = []
    for c, col in enumerate(board.columns):
        kept: list[PlanetType] = []
        for r, kind in enumerate(col):
            if (c, r) in removed:
                continue
            if r != len(kept):
                falls.append(Movement(_CELLS[c][r], _CELLS[c][len(kept)]))
            kept.append(kind)
        fallen.append(tuple(kept))

    shifts: list[Movement] = []
    compacted: list[Column] = []
    for c, col in enumerate(fallen):
        if not col:
            continue
        target = len(compacted)
        if target != c:
            shifts.extend(Movement(_CELLS[c][r], _CELLS[target][r]) for r in range(len(col)))
        compacted.append(col)
    compacted.extend(() for _ in range(BOARD_COLS - len(compacted)))
    return Removal(Board(tuple(compacted)), tuple(falls), tuple(shifts))
