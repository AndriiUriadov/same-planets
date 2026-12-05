"""Drawing the field, the panel and the game summary (FR-021, FR-035).

The renderer only reads a ``Scene``; it never changes game state.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import pygame

from same_planets.config import (
    DEFAULT_PLANET_COUNT,
    MAX_PLANET_COUNT,
    MIN_PLANET_COUNT,
    ViewConfig,
)
from same_planets.core.board import Board
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, Cell, GameStatus, Group, PlanetType
from same_planets.ui.animation import PlanetSprite
from same_planets.ui.assets import Fonts
from same_planets.ui.frames import FrameCache, to_surface
from same_planets.ui.glow import glow_rgba
from same_planets.ui.i18n import Language, text
from same_planets.ui.layout import Layout, Rect

BACKGROUND = (10, 12, 22)
FIELD_BG = (16, 19, 34)
GRID = (30, 35, 58)
CONTROL_FILL = (26, 31, 54)
CONTROL_EDGE = (74, 88, 136)
CONTROL_FOCUS = (140, 170, 255)
SELECTED_FILL = (46, 60, 112)
MESSAGE = (240, 176, 120)
PANEL_TEXT = (214, 219, 234)
PANEL_DIM = (140, 148, 172)
OVERLAY = (8, 10, 20, 215)

TITLE_SCALE = 1.4
SUMMARY_TITLE_SCALE = 1.5


def control_padding(size: int) -> int:
    """Horizontal padding inside buttons and the seed input for a text size."""
    return max(6, size // 2)


# Flat colours, used only if no frame cache is given (e.g. lightweight tests).
PLANET_COLOURS: dict[PlanetType, tuple[int, int, int]] = {
    PlanetType.MERCURY: (150, 146, 140),
    PlanetType.VENUS: (226, 200, 140),
    PlanetType.EARTH: (58, 110, 200),
    PlanetType.MARS: (196, 86, 52),
    PlanetType.JUPITER: (200, 150, 104),
    PlanetType.SATURN: (168, 136, 84),
    PlanetType.URANUS: (150, 214, 222),
    PlanetType.NEPTUNE: (62, 84, 206),
}


@dataclass(frozen=True, slots=True)
class Scene:
    """Everything drawn in one frame."""

    layout: Layout
    language: Language
    board: Board
    score: int
    seed: int
    status: GameStatus
    clear_bonus: int
    """Bonus included in the score if the game was won, else 0."""
    sprites: Iterable[PlanetSprite] = ()
    hovered: Group = frozenset()
    potential: int | None = None
    """Points for the hovered group; ``None`` when no group is hovered (FR-028)."""
    frames: FrameCache | None = None
    seed_text: str = ""
    seed_focused: bool = False
    notices: tuple[str, ...] = ()
    """Text identifiers of notices for the player, shown one under another."""
    show_summary: bool = False
    """The game is over and the last move has finished animating (FR-021)."""
    planet_count: int = DEFAULT_PLANET_COUNT
    """Which planet count button is highlighted (feature 002, FR-001)."""


def _rect(rect: Rect) -> pygame.Rect:
    return pygame.Rect(rect.x, rect.y, rect.w, rect.h)


class Renderer:
    def __init__(self, fonts: Fonts, view: ViewConfig | None = None) -> None:
        self.fonts = fonts
        self.view = view or ViewConfig()
        self._glow: tuple[tuple[int, int], pygame.Surface] | None = None
        """Hover glow surface and the (cell, diameter) it was built for (feature 003)."""

    def draw(self, surface: pygame.Surface, scene: Scene) -> None:
        surface.fill(BACKGROUND)
        self._draw_field(surface, scene)
        self._draw_panel(surface, scene)
        if scene.show_summary:
            self._draw_summary(surface, scene)

    # ------------------------------------------------------------------ field

    def _draw_field(self, surface: pygame.Surface, scene: Scene) -> None:
        layout = scene.layout
        pygame.draw.rect(surface, FIELD_BG, _rect(layout.field))
        for i in range(BOARD_COLS + 1):
            x = layout.field.x + i * layout.cell_size
            pygame.draw.line(surface, GRID, (x, layout.field.y), (x, layout.field.bottom - 1))
        for i in range(BOARD_ROWS + 1):
            y = layout.field.y + i * layout.cell_size
            pygame.draw.line(surface, GRID, (layout.field.x, y), (layout.field.right - 1, y))
        if scene.hovered:  # under the planets: the spheres' lighting is untouched (FR-006)
            glow = self._glow_surface(layout)
            for cell in scene.hovered:
                rect = layout.cell_rect(cell)
                surface.blit(glow, (rect.x, rect.y))
        if scene.frames is None:
            radius = layout.sphere_diameter // 2
            for c, column in enumerate(scene.board.columns):
                for r, kind in enumerate(column):
                    center = layout.cell_rect(Cell(c, r)).center
                    pygame.draw.circle(surface, PLANET_COLOURS[kind], center, radius)
            return
        for sprite in scene.sprites:
            self._draw_sprite(surface, layout, scene.frames, sprite)

    def _glow_surface(self, layout: Layout) -> pygame.Surface:
        """Cell-sized glow, built once per (cell, diameter) and rebuilt after a resize."""
        key = (layout.cell_size, layout.sphere_diameter)
        if self._glow is None or self._glow[0] != key:
            view = self.view
            pixels = glow_rgba(
                *key, view.hover_glow_colour, view.hover_glow_alpha, view.hover_glow_width
            )
            self._glow = (key, to_surface(pixels))
        return self._glow[1]

    def _draw_sprite(
        self, surface: pygame.Surface, layout: Layout, frames: FrameCache, sprite: PlanetSprite
    ) -> None:
        image = frames.get(sprite.planet_type, sprite.phase)
        if sprite.scale != 1.0:
            size = max(1, round(image.get_width() * sprite.scale))
            image = pygame.transform.smoothscale(image, (size, size))
        if sprite.opacity < 1.0:
            image = image.copy()
            image.set_alpha(round(255 * max(sprite.opacity, 0.0)))
        cx, cy = layout.cell_rect(sprite.cell).center
        cx += round(sprite.offset[0] * layout.cell_size)
        cy += round(sprite.offset[1] * layout.cell_size)
        surface.blit(image, image.get_rect(center=(cx, cy)))

    # ------------------------------------------------------------------ panel

    def _label(self, scene: Scene, key: str, value: object) -> str:
        return f"{text(scene.language, key)}: {value}"

    def _draw_text(
        self,
        surface: pygame.Surface,
        content: str,
        area: Rect,
        size: int,
        colour: tuple[int, int, int] = PANEL_TEXT,
        bold: bool = False,
        centre: bool = False,
    ) -> None:
        rendered = self.fonts.get(size, bold).render(content, True, colour)
        y = area.y + (area.h - rendered.get_height()) // 2
        x = area.x + (area.w - rendered.get_width()) // 2 if centre else area.x
        surface.blit(rendered, (x, y))

    def _draw_panel(self, surface: pygame.Surface, scene: Scene) -> None:
        layout = scene.layout
        size = layout.font_px
        areas = layout.areas
        self._draw_text(
            surface,
            text(scene.language, "title"),
            areas["title"],
            round(size * TITLE_SCALE),
            bold=True,
        )
        self._draw_text(surface, self._label(scene, "score", scene.score), areas["score"], size)
        if scene.potential is not None:
            potential = self._label(scene, "potential", scene.potential)
            self._draw_text(surface, potential, areas["potential"], size)
        remaining = self._label(scene, "remaining", scene.board.remaining)
        self._draw_text(surface, remaining, areas["remaining"], size)
        seed = self._label(scene, "seed", scene.seed)
        self._draw_text(surface, seed, areas["seed"], size, PANEL_DIM)
        self._draw_seed_input(surface, scene, areas["seed_input"], size)
        if scene.notices:
            paragraphs = [text(scene.language, notice) for notice in scene.notices]
            self._draw_wrapped(surface, paragraphs, areas["message"], size, MESSAGE)
        self._draw_text(surface, text(scene.language, "planets"), areas["planets_label"], size)
        for count in range(MIN_PLANET_COUNT, MAX_PLANET_COUNT + 1):
            rect = layout.planet_button_rect(count)
            current = count == scene.planet_count
            self._control_box(surface, rect, CONTROL_FOCUS if current else CONTROL_EDGE, current)
            self._draw_text(surface, str(count), rect, size, bold=current, centre=True)
        for key in ("new_game", "replay", "language"):
            self._draw_button(surface, text(scene.language, key), areas[key], size)

    def _control_box(
        self,
        surface: pygame.Surface,
        area: Rect,
        edge: tuple[int, int, int],
        selected: bool = False,
    ) -> None:
        rect = _rect(area).inflate(0, -max(2, area.h // 8))
        radius = max(3, rect.h // 4)
        fill = SELECTED_FILL if selected else CONTROL_FILL
        pygame.draw.rect(surface, fill, rect, border_radius=radius)
        pygame.draw.rect(surface, edge, rect, 1, border_radius=radius)

    def _draw_button(self, surface: pygame.Surface, label: str, area: Rect, size: int) -> None:
        self._control_box(surface, area, CONTROL_EDGE)
        self._draw_text(surface, label, area, size, centre=True)

    def _draw_seed_input(
        self, surface: pygame.Surface, scene: Scene, area: Rect, size: int
    ) -> None:
        self._control_box(surface, area, CONTROL_FOCUS if scene.seed_focused else CONTROL_EDGE)
        padding = control_padding(size)
        inner = Rect(area.x + padding, area.y, area.w - 2 * padding, area.h)
        if scene.seed_text or scene.seed_focused:
            content = scene.seed_text + ("|" if scene.seed_focused else "")
            self._draw_text(surface, content, inner, size)
        else:
            placeholder = text(scene.language, "seed_placeholder")
            self._draw_text(surface, placeholder, inner, size, PANEL_DIM)

    def _draw_wrapped(
        self,
        surface: pygame.Surface,
        content: str | Sequence[str],
        area: Rect,
        size: int,
        colour: tuple[int, int, int],
    ) -> None:
        """Word-wrapped text; the size shrinks until the lines fit the area."""
        font, lines = fit_wrapped(self.fonts, content, area, size)
        line_h = font.get_linesize()
        top = area.y + (area.h - len(lines) * line_h) // 2
        for i, line in enumerate(lines):
            surface.blit(font.render(line, True, colour), (area.x, top + i * line_h))

    # ------------------------------------------------------------------ summary

    def _draw_summary(self, surface: pygame.Surface, scene: Scene) -> None:
        box = scene.layout.summary
        overlay = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
        overlay.fill(OVERLAY)
        surface.blit(overlay, (box.x, box.y))
        lines = summary_lines(scene)
        row_h = box.h // (len(lines) + 1)
        top = box.y + row_h // 2
        for i, (content, scale, bold) in enumerate(lines):
            area = Rect(box.x, top + i * row_h, box.w, row_h)
            size = round(scene.layout.font_px * scale)
            self._draw_text(surface, content, area, size, bold=bold, centre=True)


def wrap_text(content: str, font: pygame.font.Font, width: int) -> list[str]:
    """Greedy word wrap; a single word wider than ``width`` stays on its own line."""
    lines: list[str] = []
    current = ""
    for word in content.split():
        candidate = f"{current} {word}".strip()
        if current and font.size(candidate)[0] > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def fit_wrapped(
    fonts: Fonts, content: str | Sequence[str], area: Rect, size: int
) -> tuple[pygame.font.Font, list[str]]:
    """Font and wrapped lines for ``content`` in ``area``, shrinking from ``size`` down to 10 px.

    ``content`` is one text or several paragraphs; each paragraph starts on a new line.
    """
    paragraphs = [content] if isinstance(content, str) else list(content)

    def wrap(font: pygame.font.Font) -> list[str]:
        return [line for paragraph in paragraphs for line in wrap_text(paragraph, font, area.w)]

    font = fonts.get(size)
    lines = wrap(font)
    for smaller in range(size - 1, 9, -1):
        if len(lines) * font.get_linesize() <= area.h:
            break
        font = fonts.get(smaller)
        lines = wrap(font)
    return font, lines


def summary_lines(scene: Scene) -> list[tuple[str, float, bool]]:
    """Lines of the end-of-game summary: (text, size scale, bold). Unchanged from version 0.1.0;
    the planet count is shown on the panel only (feature 002, FR-017)."""
    won = scene.status is GameStatus.WON

    def label(key: str, value: object) -> str:
        return f"{text(scene.language, key)}: {value}"

    lines = [
        (text(scene.language, "won_title" if won else "no_moves_title"), SUMMARY_TITLE_SCALE, True),
        (label("final_score", scene.score), 1.0, False),
        (label("remaining", scene.board.remaining), 1.0, False),
    ]
    if won:
        lines.append((label("clear_bonus", scene.clear_bonus), 1.0, False))
    return lines
