"""Turning pygame events into game intents (contracts/ui.md "Ввід"; feature 005: the status bar,
the menu, the summary buttons and the N, R keys; feature 007: the Z key undoes a move).

Intents are small immutable values; the session decides what to do with them.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from same_planets.core.types import Cell
from same_planets.ui.layout import Layout, Point

LEFT_BUTTON = 1
_ENTER_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)
_KEY_ACTIONS = {pygame.K_n: "new_game", pygame.K_r: "replay", pygame.K_z: "undo"}
_SCANCODE_ACTIONS = {pygame.KSCAN_N: "new_game", pygame.KSCAN_R: "replay", pygame.KSCAN_Z: "undo"}
"""Physical keys, so N, R and Z also work with a non-Latin keyboard layout."""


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
class ToggleMenu:
    """The menu button or Esc: open the menu, or close it if it is open (feature 005, FR-003)."""


@dataclass(frozen=True, slots=True)
class CloseMenu:
    """A click outside the open menu (feature 005, FR-004)."""


@dataclass(frozen=True, slots=True)
class Press:
    """A menu control (``new_game``, ``replay``, ``undo``, ``seed_input``, ``language_uk``,
    ``language_en``), a summary button (``summary_new_game``, ``summary_replay``,
    ``summary_undo``) or the N, R, Z keys (``new_game``, ``replay``, ``undo``)."""

    control: str


@dataclass(frozen=True, slots=True)
class ChoosePlanetCount:
    """A left click on the planet count button ``count`` in the menu (feature 002, FR-001)."""

    count: int


@dataclass(frozen=True, slots=True)
class ClickElsewhere:
    """A left click inside the open menu but on no control (closes the seed input)."""


@dataclass(frozen=True, slots=True)
class SeedText:
    chars: str


@dataclass(frozen=True, slots=True)
class SeedBackspace:
    pass


@dataclass(frozen=True, slots=True)
class SeedSubmit:
    pass


type Intent = (
    Quit
    | PlayCell
    | MovePointer
    | Resize
    | ToggleMenu
    | CloseMenu
    | Press
    | ChoosePlanetCount
    | ClickElsewhere
    | SeedText
    | SeedBackspace
    | SeedSubmit
)


def intent_for(
    event: pygame.event.Event,
    layout: Layout,
    menu_open: bool = False,
    summary_visible: bool = False,
    seed_focused: bool = False,
    locked: bool = False,
) -> Intent | None:
    """The intent behind ``event``, or ``None`` if the event means nothing to the game.

    While ``locked`` (a move is being animated) every click and every key except Esc is dropped;
    quitting, pointer tracking and resizing get through (FR-014, FR-015; feature 005, FR-009 and
    constitution III: clicks are ignored during a move, the menu opens and closes with Esc only).
    """
    if event.type == pygame.QUIT:
        return Quit()
    if event.type == pygame.MOUSEMOTION:
        return MovePointer(event.pos)
    if event.type == pygame.WINDOWLEAVE:
        return MovePointer(None)
    if event.type == pygame.VIDEORESIZE:
        return Resize((event.w, event.h))
    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
        return ToggleMenu()
    if locked:
        return None
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == LEFT_BUTTON:
        return _click(event.pos, layout, menu_open, summary_visible)
    if event.type == pygame.KEYDOWN:
        return _key(event, seed_focused)
    return None


def _click(point: Point, layout: Layout, menu_open: bool, summary_visible: bool) -> Intent | None:
    control = layout.control_at(point, menu_open, summary_visible)
    if control == "menu":
        return ToggleMenu()
    if menu_open:
        if control is not None and control.startswith("planets:"):
            return ChoosePlanetCount(int(control.split(":")[1]))
        if control is not None:
            return Press(control)
        return ClickElsewhere() if layout.menu.contains(point) else CloseMenu()
    if control is not None:
        return Press(control)
    cell = layout.cell_at(point)
    return PlayCell(cell) if cell is not None else None


def _key(event: pygame.event.Event, seed_focused: bool) -> Intent | None:
    if seed_focused:
        if event.key in _ENTER_KEYS:
            return SeedSubmit()
        if event.key == pygame.K_BACKSPACE:
            return SeedBackspace()
        return SeedText(event.unicode) if event.unicode else None
    action = _KEY_ACTIONS.get(event.key) or _SCANCODE_ACTIONS.get(getattr(event, "scancode", -1))
    return Press(action) if action is not None else None
