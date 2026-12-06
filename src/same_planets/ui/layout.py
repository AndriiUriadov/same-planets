"""Window layout and hit testing (FR-001, FR-022, FR-038; feature 005: FR-001 – FR-003, FR-005,
FR-008, FR-012, FR-013).

The window holds a square field and a status bar under it; the menu opens over the field
above the menu button, and the game summary sits in the middle of the field. Everything is
scaled from the approved mock-up (690 x 736 window, 65 px cells) and centred in the window.
Pure arithmetic, no pygame: ``cell_at`` is the exact inverse of ``cell_rect``, so drawing and
hovering cannot disagree.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from same_planets.config import MAX_PLANET_COUNT, MIN_PLANET_COUNT, ViewConfig
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, Cell

type Point = tuple[int, int]

# Reference geometry of the mock-up, in pixels at a 65 px cell (research R-01).
_REF_CELL = 65
_REF_WINDOW = (690, 736)
_MARGIN = 20
_STATUS_H = 46
_MENU_BUTTON = 36
_STATUS_GAP = 12
_MENU_W, _MENU_H = 340, 466  # feature 007: + the Undo row
_MENU_PAD = 18
_MENU_ABOVE_BUTTON = 8
_FONT = 17
_SUMMARY_W = 0.74  # of the field side
_SUMMARY_H = 250
_SUMMARY_BUTTON_W, _SUMMARY_BUTTON_H = 140, 40  # three buttons (feature 007: FR-018)
_SUMMARY_BUTTON_GAP, _SUMMARY_BOTTOM = 10, 26

MENU_ITEMS: tuple[str, ...] = (
    "new_game",
    "replay",
    "undo",
    "seed_label",
    "seed_input",
    "seed_error",
    "planets_label",
    "planets",
    "language_label",
    "language_uk",
    "language_en",
    "close_hint",
)
"""Menu areas from top to bottom (contracts/ui.md of features 005 and 007)."""

# (top, bottom) of each menu row in mock-up pixels from the top of the menu; the two language
# buttons share a row and are split in ``compute_layout``.
_MENU_ROWS: dict[str, tuple[int, int]] = {
    "new_game": (18, 56),
    "replay": (66, 104),
    "undo": (114, 152),  # feature 007: FR-012; the rows below moved down by 48
    "seed_label": (172, 190),
    "seed_input": (196, 232),
    "seed_error": (234, 270),  # two lines: the message is longer than the menu is wide
    "planets_label": (278, 296),
    "planets": (302, 340),
    "language_label": (360, 378),
    "language": (384, 420),
    "close_hint": (434, 452),
}
_MENU_CONTROLS = ("new_game", "replay", "undo", "seed_input", "language_uk", "language_en")
_DEFAULT_VIEW = ViewConfig()


@dataclass(frozen=True, slots=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @property
    def center(self) -> Point:
        return (self.x + self.w // 2, self.y + self.h // 2)

    def contains(self, point: Point) -> bool:
        px, py = point
        return self.x <= px < self.right and self.y <= py < self.bottom

    def intersects(self, other: Rect) -> bool:
        return (
            self.x < other.right
            and other.x < self.right
            and self.y < other.bottom
            and other.y < self.bottom
        )


@dataclass(frozen=True, slots=True)
class Layout:
    window: tuple[int, int]
    field: Rect
    cell_size: int
    sphere_diameter: int
    status: Rect
    """The status bar under the field."""
    status_text: Rect
    """Left part of the status bar, for the score line or the launch notices."""
    menu_button: Rect
    menu: Rect
    """The menu panel when open: over the field, above the menu button."""
    menu_items: dict[str, Rect] = field(compare=False)
    summary: Rect
    summary_text: Rect
    """Upper part of the summary, for its lines; the buttons sit below it."""
    summary_buttons: dict[str, Rect] = field(compare=False)
    font_px: int
    """Base text size in pixels."""

    def cell_rect(self, cell: Cell) -> Rect:
        size = self.cell_size
        return Rect(
            self.field.x + cell.col * size,
            self.field.y + (BOARD_ROWS - 1 - cell.row) * size,
            size,
            size,
        )

    def cell_at(self, point: Point) -> Cell | None:
        if not self.field.contains(point):
            return None
        col = (point[0] - self.field.x) // self.cell_size
        row = BOARD_ROWS - 1 - (point[1] - self.field.y) // self.cell_size
        return Cell(col, row)

    def planet_button_rect(self, count: int) -> Rect:
        """The menu button choosing ``count`` planet types: the ``planets`` row split into equal
        buttons for MIN ... MAX_PLANET_COUNT with gaps between them (feature 002, FR-001)."""
        if not MIN_PLANET_COUNT <= count <= MAX_PLANET_COUNT:
            raise ValueError(f"no button for {count} planet types")
        area = self.menu_items["planets"]
        buttons = MAX_PLANET_COUNT - MIN_PLANET_COUNT + 1
        gap = max(4, area.w // 40)
        width = (area.w - gap * (buttons - 1)) // buttons
        offset = (area.w - (width * buttons + gap * (buttons - 1))) // 2
        index = count - MIN_PLANET_COUNT
        return Rect(area.x + offset + index * (width + gap), area.y, width, area.h)

    def planet_count_at(self, point: Point) -> int | None:
        """The planet count of the menu button under ``point``; ``None`` in gaps and elsewhere."""
        if not self.menu_items["planets"].contains(point):
            return None
        for count in range(MIN_PLANET_COUNT, MAX_PLANET_COUNT + 1):
            if self.planet_button_rect(count).contains(point):
                return count
        return None

    def control_at(self, point: Point, menu_open: bool, summary_visible: bool) -> str | None:
        """The control under ``point``: ``"menu"`` (the menu button), a menu control or
        ``"planets:k"`` while the menu is open, ``"summary_new_game"`` / ``"summary_replay"`` /
        ``"summary_undo"`` while the summary shows and the menu is closed; otherwise ``None``."""
        if self.menu_button.contains(point):
            return "menu"
        if menu_open:
            if not self.menu.contains(point):
                return None
            count = self.planet_count_at(point)
            if count is not None:
                return f"planets:{count}"
            for name in _MENU_CONTROLS:
                if self.menu_items[name].contains(point):
                    return name
            return None
        if summary_visible:
            for name, rect in self.summary_buttons.items():
                if rect.contains(point):
                    return f"summary_{name}"
        return None


def clamp_window(size: tuple[int, int], view: ViewConfig = _DEFAULT_VIEW) -> tuple[int, int]:
    """Window size raised to the minimum supported size."""
    return (max(size[0], view.min_window_size[0]), max(size[1], view.min_window_size[1]))


def compute_layout(size: tuple[int, int], view: ViewConfig = _DEFAULT_VIEW) -> Layout:
    width, height = clamp_window(size, view)
    ref_w, ref_h = _REF_WINDOW
    cell = max(1, min(_REF_CELL * width // ref_w, _REF_CELL * height // ref_h))

    def px(value: float) -> int:
        """Mock-up pixels at this cell size."""
        return max(1, round(value * cell / _REF_CELL))

    side = cell * BOARD_COLS
    margin = px(_MARGIN)
    status_h = px(_STATUS_H)
    block_w, block_h = side + 2 * margin, side + 2 * margin + status_h
    x0, y0 = (width - block_w) // 2, (height - block_h) // 2
    field_rect = Rect(x0 + margin, y0 + margin, side, side)

    status = Rect(field_rect.x, field_rect.bottom + margin // 2, side, status_h)
    button_side = px(_MENU_BUTTON)
    menu_button = Rect(
        status.right - button_side,
        status.y + (status_h - button_side) // 2,
        button_side,
        button_side,
    )
    status_text = Rect(status.x, status.y, status.w - button_side - px(_STATUS_GAP), status_h)

    menu_w, menu_h = px(_MENU_W), px(_MENU_H)
    menu = Rect(
        field_rect.right - menu_w, menu_button.y - px(_MENU_ABOVE_BUTTON) - menu_h, menu_w, menu_h
    )
    pad = px(_MENU_PAD)
    inner_w = menu_w - 2 * pad

    def row(top: int, bottom: int) -> tuple[int, int]:
        y = menu.y + round(top * cell / _REF_CELL)
        return y, menu.y + round(bottom * cell / _REF_CELL) - y

    items: dict[str, Rect] = {}
    for name, (top, bottom) in _MENU_ROWS.items():
        y, h = row(top, bottom)
        if name == "language":
            gap = px(8)
            half = (inner_w - gap) // 2
            items["language_uk"] = Rect(menu.x + pad, y, half, h)
            items["language_en"] = Rect(menu.x + pad + half + gap, y, half, h)
        else:
            items[name] = Rect(menu.x + pad, y, inner_w, h)

    summary_w, summary_h = round(side * _SUMMARY_W), px(_SUMMARY_H)
    summary = Rect(
        field_rect.x + (side - summary_w) // 2,
        field_rect.y + (side - summary_h) // 2,
        summary_w,
        summary_h,
    )
    button_w, button_h = px(_SUMMARY_BUTTON_W), px(_SUMMARY_BUTTON_H)
    gap = px(_SUMMARY_BUTTON_GAP)
    buttons_y = summary.bottom - px(_SUMMARY_BOTTOM) - button_h
    names = ("new_game", "replay", "undo")  # left to right (feature 007: FR-018)
    buttons_w = len(names) * button_w + (len(names) - 1) * gap
    first_x = summary.x + (summary.w - buttons_w) // 2
    summary_buttons = {
        name: Rect(first_x + i * (button_w + gap), buttons_y, button_w, button_h)
        for i, name in enumerate(names)
    }

    diameter = int(cell * view.sphere_fraction)
    diameter -= diameter % 2
    font_px = max(11, min(28, px(_FONT)))
    return Layout(
        window=(width, height),
        field=field_rect,
        cell_size=cell,
        sphere_diameter=diameter,
        status=status,
        status_text=status_text,
        menu_button=menu_button,
        menu=menu,
        menu_items=items,
        summary=summary,
        summary_text=Rect(summary.x, summary.y, summary.w, buttons_y - px(6) - summary.y),
        summary_buttons=summary_buttons,
        font_px=font_px,
    )
