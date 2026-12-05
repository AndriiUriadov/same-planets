"""Move animation: vanish, fall, shift, timed by seconds (FR-029, FR-033, FR-034)."""

import pytest

from same_planets.config import ViewConfig
from same_planets.core.board import Board
from same_planets.core.engine import play, state_from_board
from same_planets.core.types import Cell
from same_planets.ui.animation import MoveAnimation, ViewPhase, sprites_from_board

VIEW = ViewConfig()
# Removing the Venus group (type 1) at the bottom makes planets fall and a column shift.
BOARD = Board.from_text(
    """
    2.4.......
    1153......
    1167......
    """
)


ORIGIN = Cell(0, 0)


def start(board=BOARD, cell=ORIGIN):
    sprites = sprites_from_board(board)
    result = play(state_from_board(board), cell)
    assert result is not None
    return sprites, result, MoveAnimation(sprites, result, VIEW)


def run(animation, fps):
    phases, frames = [], 0
    while not animation.done:
        phases.append(animation.phase)
        animation.advance(1 / fps)
        frames += 1
    return phases, frames / fps


def test_phase_sequence_and_durations():
    _, result, animation = start()
    assert result.falls and result.shifts
    phases, seconds = run(animation, 60)
    order = [p for i, p in enumerate(phases) if i == 0 or phases[i - 1] is not p]
    assert order == [ViewPhase.VANISH, ViewPhase.FALL, ViewPhase.SHIFT]
    total = VIEW.vanish_s + VIEW.fall_s + VIEW.shift_s
    assert animation.duration == pytest.approx(total)
    assert total <= seconds < total + 1 / 60 + 1e-9
    assert animation.phase is ViewPhase.IDLE


def test_fall_and_shift_are_skipped_when_nothing_moves():
    board = Board.from_text("1123......")
    _, result, animation = start(board, Cell(0, 0))
    assert not result.falls and result.shifts
    phases, _ = run(animation, 60)
    assert ViewPhase.FALL not in phases
    assert animation.duration == pytest.approx(VIEW.vanish_s + VIEW.shift_s)

    board = Board.from_text("2.........\n2.........\n3311......")
    _, result, animation = start(board, Cell(2, 0))
    assert not result.falls and not result.shifts
    phases, _ = run(animation, 60)
    assert set(phases) == {ViewPhase.VANISH}


def test_duration_does_not_depend_on_frame_rate():  # FR-033
    _, _, slow = start()
    _, _, fast = start()
    _, slow_s = run(slow, 30)
    _, fast_s = run(fast, 60)
    assert abs(slow_s - fast_s) <= 1 / 30 + 1e-9


def test_sprites_end_exactly_on_the_new_board():  # FR-034
    _, result, animation = start()
    run(animation, 37)
    final = animation.final_sprites
    board = result.state.board
    expected = {Cell(c, r) for c, col in enumerate(board.columns) for r in range(len(col))}
    assert set(final) == expected
    for cell, sprite in final.items():
        assert sprite.cell == cell
        assert sprite.planet_type == board.planet_at(cell)
        assert sprite.offset == (0.0, 0.0)
        assert sprite.opacity == 1.0 and sprite.scale == 1.0


def test_phases_survive_the_animation():  # FR-029
    sprites, result, animation = start()
    for i, sprite in enumerate(sprites.values()):
        sprite.phase = (i + 1) / 20
    remembered = {id(s): s.phase for c, s in sprites.items() if c not in result.removed}
    run(animation, 60)
    assert {id(s): s.phase for s in animation.final_sprites.values()} == remembered


def test_vanishing_planets_fade_and_falling_planets_move_down():
    _, result, animation = start()
    animation.advance(VIEW.vanish_s / 2)
    assert animation.phase is ViewPhase.VANISH
    vanishing = [s for s in animation.sprites_now() if s.cell in result.removed]
    assert vanishing and all(0.0 < s.opacity < 1.0 and s.scale < 1.0 for s in vanishing)
    animation.advance(VIEW.vanish_s / 2 + VIEW.fall_s / 2)
    assert animation.phase is ViewPhase.FALL
    drawn = animation.sprites_now()
    assert not any(s.cell in result.removed and s.opacity < 1.0 for s in drawn)
    falling = {m.src for m in result.falls}
    moving = [s for s in drawn if s.cell in falling]
    assert moving and all(s.offset[1] > 0 for s in moving)  # screen y grows downwards
    animation.advance(VIEW.fall_s / 2 + VIEW.shift_s / 2)
    assert animation.phase is ViewPhase.SHIFT
    shifting = [s for s in animation.sprites_now() if s.offset[0] < 0]
    assert len(shifting) == len(result.shifts)


def test_large_steps_finish_cleanly():
    _, _, animation = start()
    animation.advance(10.0)
    assert animation.done
    assert animation.phase is ViewPhase.IDLE
