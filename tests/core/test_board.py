"""Board rules: groups, gravity, column compaction (FR-008, FR-011, FR-012; A03, A04, A09)."""

import random

import pytest

from same_planets.core.board import Board, all_groups, group_at, has_moves, remove_group
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, Cell, Movement, PlanetType

# Board text: lines from the top row down to row 0; digits are PlanetType values, '.' is empty.


def cells(*pairs):
    return frozenset(Cell(c, r) for c, r in pairs)


BRANCHED = Board.from_text(
    """
    3.........
    3.3.......
    333.......
    1234......
    """
)


# ----------------------------------------------------------------------------- board basics


def test_from_text_builds_columns_bottom_up():
    assert BRANCHED.columns[0] == (1, 3, 3, 3)
    assert BRANCHED.columns[1] == (2, 3)
    assert BRANCHED.columns[2] == (3, 3, 3)
    assert BRANCHED.columns[3] == (4,)
    assert all(col == () for col in BRANCHED.columns[4:])
    assert BRANCHED.planet_at(Cell(0, 3)) is PlanetType.MARS
    assert BRANCHED.planet_at(Cell(1, 2)) is None
    assert BRANCHED.remaining == 10
    assert not BRANCHED.is_empty


def test_text_round_trip():
    assert Board.from_text(BRANCHED.to_text()) == BRANCHED


def test_empty_board():
    board = Board.empty()
    assert board.is_empty
    assert board.remaining == 0
    assert not has_moves(board)
    assert all_groups(board) == ()


@pytest.mark.parametrize(
    "columns",
    [
        ((0,),) * 9,  # 9 columns
        ((0,) * 11,) + ((),) * 9,  # column taller than 10
        ((), (1,)) + ((),) * 8,  # empty column left of a filled one
        ((9,),) + ((),) * 9,  # not a planet type
    ],
)
def test_invalid_boards_rejected(columns):
    with pytest.raises(ValueError):
        Board(columns)


def test_text_with_hole_rejected():
    with pytest.raises(ValueError):
        Board.from_text("1.........\n..........")


def test_text_with_bad_width_rejected():
    with pytest.raises(ValueError):
        Board.from_text("123")


def test_text_with_bad_char_rejected():
    with pytest.raises(ValueError):
        Board.from_text("x.........")


def test_text_with_too_many_rows_rejected():
    with pytest.raises(ValueError):
        Board.from_text("\n".join(["0000000000"] * 11))


# ----------------------------------------------------------------------------- groups


def test_branched_group_found_from_any_member():  # A03
    expected = cells((0, 1), (0, 2), (0, 3), (1, 1), (2, 0), (2, 1), (2, 2))
    for cell in expected:
        assert group_at(BRANCHED, cell) == expected


def test_diagonal_neighbours_do_not_join():  # A04
    board = Board.from_text(
        """
        .5........
        56........
        """
    )
    assert group_at(board, Cell(0, 0)) == frozenset()
    assert group_at(board, Cell(1, 1)) == frozenset()
    assert not has_moves(board)


def test_diagonal_with_orthogonal_path_joins():
    board = Board.from_text(
        """
        55........
        56........
        """
    )
    assert group_at(board, Cell(0, 0)) == cells((0, 0), (0, 1), (1, 1))


def test_single_planet_and_empty_cell_have_no_group():
    assert group_at(BRANCHED, Cell(0, 0)) == frozenset()  # single Venus
    assert group_at(BRANCHED, Cell(5, 5)) == frozenset()  # empty


def test_cell_outside_board_rejected():
    with pytest.raises(ValueError):
        group_at(BRANCHED, Cell(-1, 0))
    with pytest.raises(ValueError):
        Cell(0, BOARD_ROWS)


def test_all_groups_each_once():
    board = Board.from_text(
        """
        1.5.0.....
        00203.....
        30604.....
        """
    )
    groups = all_groups(board)
    assert len(groups) == len(set(groups))
    assert set(groups) == {cells((0, 1), (1, 0), (1, 1)), cells((3, 0), (3, 1))}
    assert has_moves(board)


def test_no_moves_on_alternating_board():
    board = Board.from_text("\n".join("0101010101" if r % 2 else "1010101010" for r in range(10)))
    assert board.remaining == 100
    assert not has_moves(board)


# ----------------------------------------------------------------------------- removal


def test_removal_drops_planets_and_shifts_columns():
    board = Board.from_text(
        """
        1.2.5.....
        00204.....
        30604.....
        """
    )
    group = group_at(board, Cell(1, 0))
    assert group == cells((0, 1), (1, 0), (1, 1))
    result = remove_group(board, group)
    assert result.board == Board.from_text(
        """
        .2.5......
        1204......
        3604......
        """
    )
    assert result.falls == (Movement(Cell(0, 2), Cell(0, 1)),)
    shifted = {(m.src.col, m.src.row, m.dst.col, m.dst.row) for m in result.shifts}
    assert shifted == {
        (2, 0, 1, 0), (2, 1, 1, 1), (2, 2, 1, 2),
        (3, 0, 2, 0), (3, 1, 2, 1),
        (4, 0, 3, 0), (4, 1, 3, 1), (4, 2, 3, 2),
    }  # fmt: skip


def test_removal_closes_several_non_adjacent_empty_columns():
    board = Board.from_text(
        """
        070.......
        0003......
        """
    )
    result = remove_group(board, group_at(board, Cell(0, 0)))
    assert result.board == Board.from_text("73........")
    assert result.falls == (Movement(Cell(1, 1), Cell(1, 0)),)
    assert set(result.shifts) == {
        Movement(Cell(1, 0), Cell(0, 0)),
        Movement(Cell(3, 0), Cell(1, 0)),
    }


def test_fall_keeps_column_order():
    board = Board(((5, 5, 1, 2, 3), (6,)) + ((),) * 8)
    result = remove_group(board, group_at(board, Cell(0, 0)))
    assert result.board.columns[0] == (1, 2, 3)
    assert result.falls == (
        Movement(Cell(0, 2), Cell(0, 0)),
        Movement(Cell(0, 3), Cell(0, 1)),
        Movement(Cell(0, 4), Cell(0, 2)),
    )
    assert result.shifts == ()


def test_remove_group_rejects_non_groups():
    with pytest.raises(ValueError):
        remove_group(BRANCHED, frozenset())
    with pytest.raises(ValueError):
        remove_group(BRANCHED, cells((0, 0)))  # single planet
    with pytest.raises(ValueError):
        remove_group(BRANCHED, cells((0, 1), (0, 2)))  # part of a larger group


# ----------------------------------------------------------------------------- cross-check


def reference_group(columns, start):
    """Independent flood fill on plain lists."""
    col, row = start
    if row >= len(columns[col]):
        return set()
    kind = columns[col][row]
    seen, stack = {start}, [start]
    while stack:
        c, r = stack.pop()
        for nc, nr in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
            if (nc, nr) in seen or not (0 <= nc < BOARD_COLS and 0 <= nr < len(columns[nc])):
                continue
            if columns[nc][nr] == kind:
                seen.add((nc, nr))
                stack.append((nc, nr))
    return seen if len(seen) >= 2 else set()


def reference_remove(columns, removed):
    kept = [
        [p for r, p in enumerate(col) if (c, r) not in removed] for c, col in enumerate(columns)
    ]
    kept = [col for col in kept if col]
    return [tuple(col) for col in kept] + [()] * (BOARD_COLS - len(kept))


def random_columns(rng, kinds):
    heights = [rng.randint(0, BOARD_ROWS) for _ in range(BOARD_COLS)]
    filled = [h for h in heights if h] + [0] * heights.count(0)
    return tuple(tuple(rng.choice(kinds) for _ in range(h)) for h in filled)


def test_groups_and_removal_match_reference_on_random_boards():
    rng = random.Random(2026)
    for _ in range(300):
        columns = random_columns(rng, [0, 1, 2])
        board = Board(columns)
        for c in range(BOARD_COLS):
            for r in range(BOARD_ROWS):
                expected = reference_group(columns, (c, r))
                assert {(x.col, x.row) for x in group_at(board, Cell(c, r))} == expected
        for group in all_groups(board):
            result = remove_group(board, group)
            removed = {(x.col, x.row) for x in group}
            assert list(result.board.columns) == reference_remove(columns, removed)
            assert result.board.remaining == board.remaining - len(group)
