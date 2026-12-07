"""Drawing the field, the status bar, the menu and the game summary (FR-021, FR-035; feature 005:
FR-001 – FR-003, FR-005, FR-008, FR-010; feature 007: FR-012, FR-013, FR-018).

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
DISABLED_TEXT = (84, 92, 122)
"""Label and key hint of a control that does nothing now (feature 007: FR-013)."""
DISABLED_EDGE = (44, 52, 84)
OVERLAY = (8, 10, 20, 215)
MENU_DIM = (8, 10, 20, 150)
MENU_FILL = (18, 22, 40)

SUMMARY_TITLE_SCALE = 1.5
STATUS_SEPARATOR = " · "
NO_GROUP = "—"
MIN_STATUS_FONT = 11


def control_padding(size: int) -> int:
    """Horizontal padding inside buttons and the seed input for a text size."""
    return max(6, size // 2)


def hint_size(size: int) -> int:
    """Text size of key hints, the menu closing hint and the seed error."""
    return max(10, size - 2)


def status_line(language: Language, score: int, potential: int | None, remaining: int) -> str:
    """The status bar: score, planets left and, last, points for the hovered group (a dash without
    one), so that hovering moves nothing before them (feature 008)."""
    points = NO_GROUP if potential is None else str(potential)
    return STATUS_SEPARATOR.join(
        [
            f"{text(language, 'score')}: {score}",
            f"{text(language, 'remaining')}: {remaining}",
            f"{text(language, 'potential')}: {points}",
        ]
    )


def notice_text(language: Language, keys: Sequence[str]) -> str:
    """Launch notices shown in the status bar, one after another (FR-010)."""
    return STATUS_SEPARATOR.join(text(language, key) for key in keys)


def fit_line(
    fonts: Fonts, content: str, width: int, size: int, minimum: int = MIN_STATUS_FONT
) -> tuple[pygame.font.Font, int]:
    """The largest text size from ``size`` down to ``minimum`` at which ``content`` fits."""
    for points in range(size, minimum - 1, -1):
        font = fonts.get(points)
        if font.size(content)[0] <= width:
            return font, points
    return fonts.get(minimum), minimum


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
    """Launch notices shown in the status bar until the player's first action (FR-010)."""
    seed_error: str | None = None
    """Message under the seed input in the menu."""
    show_summary: bool = False
    """The game is over and the last move has finished animating (FR-021)."""
    planet_count: int = DEFAULT_PLANET_COUNT
    """Which planet count button is highlighted (feature 002, FR-001)."""
    menu_open: bool = False
    can_undo: bool = False
    """The menu's Undo item is active; dimmed otherwise (feature 007: FR-013)."""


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
        self._draw_status(surface, scene)
        if scene.show_summary:
            self._draw_summary(surface, scene)
        if scene.menu_open:
            self._draw_menu(surface, scene)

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

    # ------------------------------------------------------------------ text and controls

    def _draw_text(
        self,
        surface: pygame.Surface,
        content: str,
        area: Rect,
        size: int,
        colour: tuple[int, int, int] = PANEL_TEXT,
        bold: bool = False,
        centre: bool = False,
        right: bool = False,
    ) -> None:
        rendered = self.fonts.get(size, bold).render(content, True, colour)
        y = area.y + (area.h - rendered.get_height()) // 2
        if centre:
            x = area.x + (area.w - rendered.get_width()) // 2
        elif right:
            x = area.right - rendered.get_width()
        else:
            x = area.x
        surface.blit(rendered, (x, y))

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

    def _draw_button(
        self,
        surface: pygame.Surface,
        label: str,
        area: Rect,
        size: int,
        hint: str | None = None,
        selected: bool = False,
        enabled: bool = True,
    ) -> None:
        """A button: label centred, or label on the left and a key hint on the right; a button
        that does nothing now is dimmed (feature 007: FR-013)."""
        edge = CONTROL_FOCUS if selected else CONTROL_EDGE if enabled else DISABLED_EDGE
        self._control_box(surface, area, edge, selected)
        colour, hint_colour = (PANEL_TEXT, PANEL_DIM) if enabled else (DISABLED_TEXT, DISABLED_TEXT)
        if hint is None:
            self._draw_text(surface, label, area, size, colour, bold=selected, centre=True)
            return
        pad = control_padding(size)
        inner = Rect(area.x + pad, area.y, area.w - 2 * pad, area.h)
        self._draw_text(surface, label, inner, size, colour)
        self._draw_text(surface, hint, inner, hint_size(size), hint_colour, right=True)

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

    # ------------------------------------------------------------------ status bar

    def _draw_status(self, surface: pygame.Surface, scene: Scene) -> None:
        layout = scene.layout
        area = layout.status_text
        if scene.notices:
            content = notice_text(scene.language, scene.notices)
            self._draw_wrapped(surface, content, area, layout.font_px, MESSAGE)
        else:
            line = status_line(scene.language, scene.score, scene.potential, scene.board.remaining)
            font, _ = fit_line(self.fonts, line, area.w, layout.font_px)
            rendered = font.render(line, True, PANEL_TEXT)
            surface.blit(rendered, (area.x, area.y + (area.h - rendered.get_height()) // 2))
        self._draw_menu_button(surface, layout.menu_button, scene.menu_open)

    def _draw_menu_button(self, surface: pygame.Surface, area: Rect, active: bool) -> None:
        rect = _rect(area)
        radius = max(3, rect.h // 6)
        pygame.draw.rect(surface, CONTROL_FILL, rect, border_radius=radius)
        edge = CONTROL_FOCUS if active else CONTROL_EDGE
        pygame.draw.rect(surface, edge, rect, 2 if active else 1, border_radius=radius)
        thickness = max(1, round(area.h / 18))
        left, right = rect.x + area.w // 3 - 1, rect.right - area.w // 3
        for dy in (-area.h // 5, 0, area.h // 5):
            y = rect.centery + dy
            pygame.draw.line(surface, PANEL_TEXT, (left, y), (right, y), thickness)

    # ------------------------------------------------------------------ menu

    def _draw_menu(self, surface: pygame.Surface, scene: Scene) -> None:
        layout = scene.layout
        dim = pygame.Surface(layout.window, pygame.SRCALPHA)
        dim.fill(MENU_DIM)
        surface.blit(dim, (0, 0))
        self._draw_menu_button(surface, layout.menu_button, True)
        menu = _rect(layout.menu)
        radius = max(4, layout.cell_size // 6)
        pygame.draw.rect(surface, MENU_FILL, menu, border_radius=radius)
        pygame.draw.rect(surface, CONTROL_EDGE, menu, 1, border_radius=radius)

        size = layout.font_px
        items = layout.menu_items
        language = scene.language
        self._draw_button(surface, text(language, "new_game"), items["new_game"], size, "N")
        self._draw_button(surface, text(language, "replay"), items["replay"], size, "R")
        undo = text(language, "undo")
        self._draw_button(surface, undo, items["undo"], size, "Z", enabled=scene.can_undo)
        line_y = (items["undo"].bottom + items["seed_label"].y) // 2
        left, right = items["undo"].x, items["undo"].right - 1
        pygame.draw.line(surface, CONTROL_EDGE, (left, line_y), (right, line_y))
        seed = f"{text(language, 'seed')}: {scene.seed}"
        self._draw_text(surface, seed, items["seed_label"], size, PANEL_DIM)
        self._draw_seed_input(surface, scene, items["seed_input"], size)
        if scene.seed_error:
            error = text(language, scene.seed_error)
            self._draw_wrapped(surface, error, items["seed_error"], hint_size(size), MESSAGE)
        self._draw_text(surface, text(language, "planets"), items["planets_label"], size, PANEL_DIM)
        for count in range(MIN_PLANET_COUNT, MAX_PLANET_COUNT + 1):
            current = count == scene.planet_count
            self._draw_button(
                surface, str(count), layout.planet_button_rect(count), size, selected=current
            )
        label = text(language, "language_label")
        self._draw_text(surface, label, items["language_label"], size, PANEL_DIM)
        for key, value in (("language_uk", Language.UK), ("language_en", Language.EN)):
            current = language is value
            self._draw_button(surface, text(language, key), items[key], size, selected=current)
        hint = text(language, "menu_close_hint")
        self._draw_text(surface, hint, items["close_hint"], hint_size(size), PANEL_DIM, centre=True)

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

    # ------------------------------------------------------------------ summary

    def _draw_summary(self, surface: pygame.Surface, scene: Scene) -> None:
        layout = scene.layout
        box = layout.summary
        overlay = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
        overlay.fill(OVERLAY)
        surface.blit(overlay, (box.x, box.y))
        pygame.draw.rect(surface, CONTROL_EDGE, _rect(box), 1, border_radius=max(4, box.h // 30))
        lines = summary_lines(scene)
        area = layout.summary_text
        row_h = area.h // (len(lines) + 1)
        top = area.y + row_h // 2
        for i, (content, scale, bold) in enumerate(lines):
            row = Rect(area.x, top + i * row_h, area.w, row_h)
            size = round(layout.font_px * scale)
            self._draw_text(surface, content, row, size, bold=bold, centre=True)
        size = layout.font_px
        buttons = layout.summary_buttons
        language = scene.language
        self._draw_button(surface, text(language, "new_game"), buttons["new_game"], size, "N")
        self._draw_button(surface, text(language, "replay_short"), buttons["replay"], size, "R")
        self._draw_button(surface, text(language, "undo_short"), buttons["undo"], size, "Z")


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
    the planet count is shown in the menu only (feature 002, FR-017); the buttons are drawn
    under these lines (feature 005, FR-008)."""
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
