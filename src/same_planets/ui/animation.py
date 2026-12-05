"""Visual state of the planets: rotation phases and move transitions.

Sprites mirror the core board but never change it (FR-034). The rotation phase belongs to
the planet and survives stops, falls and shifts (FR-029). No pygame here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from same_planets.config import ViewConfig
from same_planets.core.board import Board
from same_planets.core.engine import MoveResult
from same_planets.core.types import Cell, Group, PlanetType

type Sprites = dict[Cell, PlanetSprite]


@dataclass(slots=True)
class PlanetSprite:
    planet_type: PlanetType
    cell: Cell
    phase: float = 0.0
    """Fraction of a full turn, always in [0, 1)."""
    offset: tuple[float, float] = (0.0, 0.0)
    """Temporary displacement in cells while falling or shifting (x right, y down)."""
    opacity: float = 1.0
    scale: float = 1.0


def sprites_from_board(board: Board) -> Sprites:
    """Fresh sprites for every planet, all at phase 0."""
    return {
        Cell(c, r): PlanetSprite(kind, Cell(c, r))
        for c, column in enumerate(board.columns)
        for r, kind in enumerate(column)
    }


def clamp_dt(dt: float, view: ViewConfig) -> float:
    """Time step limited to [0, max_dt_s] so a stall does not cause a jump."""
    return min(max(dt, 0.0), view.max_dt_s)


def advance_rotation(sprites: Sprites, hovered: Group, dt: float, view: ViewConfig) -> None:
    """Spin exactly the planets of the hovered group, by time, not by frame count (FR-031)."""
    step = clamp_dt(dt, view) / view.rotation_period_s
    for cell in hovered:
        sprite = sprites.get(cell)
        if sprite is not None:
            sprite.phase = (sprite.phase + step) % 1.0


def apply_move(sprites: Sprites, result: MoveResult) -> Sprites:
    """Sprites after a move: removed ones dropped, the rest moved, phases kept."""
    moved = {cell: sprite for cell, sprite in sprites.items() if cell not in result.removed}
    for movements in (result.falls, result.shifts):
        relocated = {m.src: moved.pop(m.src) for m in movements}
        for m in movements:
            sprite = relocated[m.src]
            sprite.cell = m.dst
            moved[m.dst] = sprite
    return moved


class ViewPhase(Enum):
    """What the view is doing; input is accepted only in ``IDLE`` (FR-014)."""

    IDLE = "idle"
    VANISH = "vanish"
    FALL = "fall"
    SHIFT = "shift"


def _smooth(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


VANISH_MIN_SCALE = 0.6


class MoveAnimation:
    """Plays one move: the group fades out, planets fall, columns slide left (FR-033).

    The core state has already changed; this only catches the picture up with it, so the end
    result is exactly ``result.state.board`` whatever the frame rate (FR-034). Sprite objects are
    reused, so rotation phases are kept (FR-029).
    """

    def __init__(self, sprites: Sprites, result: MoveResult, view: ViewConfig) -> None:
        self._vanishing = [sprites[cell] for cell in sorted(result.removed)]
        after_vanish = {c: s for c, s in sprites.items() if c not in result.removed}
        self._falling = [(after_vanish[m.src], m) for m in result.falls]
        after_fall = dict(after_vanish)
        relocated = {m.src: after_fall.pop(m.src) for m in result.falls}
        for m in result.falls:
            after_fall[m.dst] = relocated[m.src]
        self._shifting = [(after_fall[m.src], m) for m in result.shifts]
        self.final_sprites: Sprites = apply_move(dict(sprites), result)
        # apply_move already moved the sprites' cells; put them back where the animation starts.
        # Shift first, then fall: a planet that falls and then shifts must start at its fall src.
        for sprite, m in self._shifting:
            sprite.cell = m.src
        for sprite, m in self._falling:
            sprite.cell = m.src
        self._steps: list[tuple[ViewPhase, float]] = [(ViewPhase.VANISH, view.vanish_s)]
        if result.falls:
            self._steps.append((ViewPhase.FALL, view.fall_s))
        if result.shifts:
            self._steps.append((ViewPhase.SHIFT, view.shift_s))
        self.duration = sum(seconds for _, seconds in self._steps)
        self.elapsed = 0.0
        self._index = 0
        self._apply()

    @property
    def done(self) -> bool:
        return self._index >= len(self._steps)

    @property
    def phase(self) -> ViewPhase:
        return ViewPhase.IDLE if self.done else self._steps[self._index][0]

    def advance(self, dt: float) -> None:
        if self.done:
            return
        self.elapsed += max(dt, 0.0)
        while not self.done:
            start = sum(seconds for _, seconds in self._steps[: self._index])
            if self.elapsed < start + self._steps[self._index][1]:
                break
            self._finish_step(self._steps[self._index][0])
            self._index += 1
        self._apply()

    def _progress(self) -> float:
        start = sum(seconds for _, seconds in self._steps[: self._index])
        length = self._steps[self._index][1]
        return 1.0 if length <= 0 else (self.elapsed - start) / length

    def _apply(self) -> None:
        if self.done:
            return
        phase, t = self.phase, self._progress()
        if phase is ViewPhase.VANISH:
            for sprite in self._vanishing:
                sprite.opacity = 1.0 - min(max(t, 0.0), 1.0)
                sprite.scale = 1.0 - (1.0 - VANISH_MIN_SCALE) * _smooth(t)
        elif phase is ViewPhase.FALL:
            for sprite, m in self._falling:
                sprite.offset = (0.0, (m.src.row - m.dst.row) * _smooth(t))
        elif phase is ViewPhase.SHIFT:
            for sprite, m in self._shifting:
                sprite.offset = ((m.dst.col - m.src.col) * _smooth(t), 0.0)

    def _finish_step(self, phase: ViewPhase) -> None:
        if phase is ViewPhase.FALL:
            for sprite, m in self._falling:
                sprite.cell, sprite.offset = m.dst, (0.0, 0.0)
        elif phase is ViewPhase.SHIFT:
            for sprite, m in self._shifting:
                sprite.cell, sprite.offset = m.dst, (0.0, 0.0)

    def sprites_now(self) -> list[PlanetSprite]:
        """Sprites to draw at this moment (the vanishing group only while it fades)."""
        moving = list(self.final_sprites.values())
        if self.phase is ViewPhase.VANISH:
            return moving + self._vanishing
        return moving
