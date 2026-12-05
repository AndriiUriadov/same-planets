"""Turning pygame events into game intents (contracts/ui.md "Ввід").

Intents are small immutable values; the session decides what to do with them.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from same_planets.core.types import Cell
from same_planets.ui.layout import Layout, Point

LEFT_BUTTON = 1
PANEL_CONTROLS = ("new_game", "replay", "language", "seed_input")
_ENTER_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)


@dataclass(frozen=True, slots=True)
class Quit:
    pass


@dataclass(frozen=True, slots=True)
class PlayCell:
    cell: Cell


@dataclass(frozen=True, slots=True)
class MovePointer:
    """The mouse moved to ``pos``, or left the window (``None``)."""

    pos: Point | None


@dataclass(frozen=True, slots=True)
class Resize:
    """The window was resized to ``size`` (allowed at any time, FR-038)."""

    size: tuple[int, int]


@dataclass(frozen=True, slots=True)
class Press:
    """A left click on a panel control: one of ``PANEL_CONTROLS``."""

    control: str


@dataclass(frozen=True, slots=True)
class ChoosePlanetCount:
    """A left click on the planet count button ``count`` (feature 002, FR-001)."""

    count: int


@dataclass(frozen=True, slots=True)
class ClickElsewhere:
    """A left click on nothing interactive (still closes the seed input)."""


@dataclass(frozen=True, slots=True)
class SeedText:
    chars: str


@dataclass(frozen=True, slots=True)
class SeedBackspace:
    pass


@dataclass(frozen=True, slots=True)
class SeedSubmit:
    pass


@dataclass(frozen=True, slots=True)
class SeedCancel:
    pass


type Intent = (
    Quit
    | PlayCell
    | MovePointer
    | Resize
    | Press
    | ChoosePlanetCount
    | ClickElsewhere
    | SeedText
    | SeedBackspace
    | SeedSubmit
    | SeedCancel
)


def intent_for(
    event: pygame.event.Event,
    layout: Layout,
    seed_focused: bool = False,
    locked: bool = False,
) -> Intent | None:
    """The intent behind ``event``, or ``None`` if the event means nothing to the game.

    While ``locked`` (a move is being animated) every click and key press is dropped; only
    quitting and pointer tracking get through (FR-014, FR-015).
    """
    if event.type == pygame.QUIT:
        return Quit()
    if event.type == pygame.MOUSEMOTION:
        return MovePointer(event.pos)
    if event.type == pygame.WINDOWLEAVE:
        return MovePointer(None)
    if event.type == pygame.VIDEORESIZE:
        return Resize((event.w, event.h))
    if locked:
        return None
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == LEFT_BUTTON:
        cell = layout.cell_at(event.pos)
        if cell is not None:
            return PlayCell(cell)
        count = layout.planet_count_at(event.pos)
        if count is not None:
            return ChoosePlanetCount(count)
        area = layout.area_at(event.pos)
        if area in PANEL_CONTROLS:
            return Press(area)
        return ClickElsewhere()
    if event.type == pygame.KEYDOWN and seed_focused:
        if event.key in _ENTER_KEYS:
            return SeedSubmit()
        if event.key == pygame.K_ESCAPE:
            return SeedCancel()
        if event.key == pygame.K_BACKSPACE:
            return SeedBackspace()
        if event.unicode:
            return SeedText(event.unicode)
    return None
