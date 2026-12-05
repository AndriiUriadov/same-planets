"""Rotation phases: only the hovered group spins, time-based, no jump on stop
(FR-026, FR-027, FR-029, FR-031, FR-047; SC-008, SC-016)."""

import pytest

from same_planets.config import ViewConfig
from same_planets.core.board import Board, group_at
from same_planets.core.engine import play, state_from_board
from same_planets.core.types import Cell
from same_planets.ui.animation import (
    advance_rotation,
    apply_move,
    clamp_dt,
    sprites_from_board,
)

VIEW = ViewConfig()
BOARD = Board.from_text(
    """
    12........
    1123......
    """
)
GROUP = group_at(BOARD, Cell(0, 0))  # the three Venus planets


def run(sprites, hovered, seconds, fps):
    for _ in range(round(seconds * fps)):
        advance_rotation(sprites, hovered, 1 / fps, VIEW)


def test_sprites_start_at_phase_zero():
    sprites = sprites_from_board(BOARD)
    assert set(sprites) == {Cell(0, 0), Cell(0, 1), Cell(1, 0), Cell(1, 1), Cell(2, 0), Cell(3, 0)}
    assert all(s.phase == 0.0 for s in sprites.values())
    assert sprites[Cell(2, 0)].planet_type == BOARD.planet_at(Cell(2, 0))


def test_only_hovered_group_rotates():
    sprites = sprites_from_board(BOARD)
    run(sprites, GROUP, 0.5, 60)
    for cell, sprite in sprites.items():
        if cell in GROUP:
            assert sprite.phase == pytest.approx(0.5 / VIEW.rotation_period_s)
        else:
            assert sprite.phase == 0.0


def test_speed_does_not_depend_on_frame_rate():  # SC-008
    slow, fast = sprites_from_board(BOARD), sprites_from_board(BOARD)
    run(slow, GROUP, 4.0, 30)
    run(fast, GROUP, 4.0, 60)
    a, b = slow[Cell(0, 0)].phase, fast[Cell(0, 0)].phase
    assert a == pytest.approx(4.0 / VIEW.rotation_period_s)
    assert abs(a - b) <= 0.05 * b


def test_stop_keeps_phase_and_resume_continues():  # FR-029
    sprites = sprites_from_board(BOARD)
    run(sprites, GROUP, 1.0, 60)
    stopped = sprites[Cell(0, 0)].phase
    run(sprites, frozenset(), 3.0, 60)
    assert sprites[Cell(0, 0)].phase == stopped
    run(sprites, GROUP, 1 / 60, 60)
    assert sprites[Cell(0, 0)].phase == pytest.approx(stopped + 1 / 60 / VIEW.rotation_period_s)


def test_phase_stays_in_unit_interval():
    sprites = sprites_from_board(BOARD)
    run(sprites, GROUP, 3 * VIEW.rotation_period_s + 0.37, 60)
    for cell in GROUP:
        assert 0.0 <= sprites[cell].phase < 1.0


def test_speed_is_the_same_for_every_quality_level():  # SC-016
    sprites = sprites_from_board(BOARD)
    run(sprites, GROUP, 2.0, 60)
    phase = sprites[Cell(0, 0)].phase
    for profile in (VIEW.low, VIEW.medium, VIEW.high):
        n = profile.positions_per_turn
        shown = int(phase * n) / n  # what the frame cache displays
        assert phase - shown < 1 / n
        assert abs(shown - 2.0 / VIEW.rotation_period_s) <= 1 / n + 1e-9


def test_large_time_steps_are_clamped():
    assert clamp_dt(1.0, VIEW) == VIEW.max_dt_s
    assert clamp_dt(-0.1, VIEW) == 0.0
    assert clamp_dt(0.01, VIEW) == 0.01
    sprites = sprites_from_board(BOARD)
    advance_rotation(sprites, GROUP, 5.0, VIEW)
    assert sprites[Cell(0, 0)].phase == pytest.approx(VIEW.max_dt_s / VIEW.rotation_period_s)


def test_phase_survives_fall_and_shift():
    sprites = sprites_from_board(BOARD)
    # spin the Mars planet at (3, 0) as if it had been hovered
    sprites[Cell(3, 0)].phase = 0.3
    result = play(state_from_board(BOARD), Cell(0, 0))
    assert result is not None
    moved = apply_move(sprites, result)
    assert set(moved) == {
        Cell(c, r) for c, col in enumerate(result.state.board.columns) for r in range(len(col))
    }
    mars = [s for s in moved.values() if s.planet_type == BOARD.planet_at(Cell(3, 0))]
    assert len(mars) == 1 and mars[0].phase == 0.3
    for cell, sprite in moved.items():
        assert sprite.cell == cell
        assert sprite.planet_type == result.state.board.planet_at(cell)
