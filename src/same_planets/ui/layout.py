"""Window layout and hit testing (FR-001, FR-022, FR-035, FR-038).

Pure arithmetic, no pygame: ``cell_at`` is the exact inverse of ``cell_rect``, so drawing and
hovering cannot disagree.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from same_planets.config import MAX_PLANET_COUNT, MIN_PLANET_COUNT, ViewConfig
from same_planets.core.types import BOARD_COLS, BOARD_ROWS, Cell

type Point = tuple[int, int]

PANEL_AREAS: tuple[str, ...] = (
    "title",
    "score",
    "potential",
    "remaining",
    "seed",
    "seed_input",
    "message",
    "planets_label",
    "planets",
    "new_game",
    "replay",
    "language",
)
"""Panel elements from top to bottom (contracts/ui.md "Склад екрана")."""

_AREA_WEIGHTS: dict[str, float] = {
    "title": 1.4,
    "score": 1.0,
    "potential": 1.0,
    "remaining": 1.0,
    "seed": 1.0,
    "seed_input": 1.0,
    "message": 1.8,
    "planets_label": 1.0,
    "planets": 1.0,
    "new_game": 1.0,
    "replay": 1.0,
    "language": 1.0,
}
_GAP_WEIGHT = 0.2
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
    panel: Rect
    areas: dict[str, Rect] = field(compare=False)
    summary: Rect
    font_px: int
    """Base text size in pixels for the panel."""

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
        """The button choosing ``count`` planet types: the ``planets`` area split into equal
        buttons for MIN ... MAX_PLANET_COUNT with gaps between them (feature 002, FR-001)."""
        if not MIN_PLANET_COUNT <= count <= MAX_PLANET_COUNT:
            raise ValueError(f"no button for {count} planet types")
        area = self.areas["planets"]
        buttons = MAX_PLANET_COUNT - MIN_PLANET_COUNT + 1
        gap = max(4, area.w // 40)
        width = (area.w - gap * (buttons - 1)) // buttons
        offset = (area.w - (width * buttons + gap * (buttons - 1))) // 2
        index = count - MIN_PLANET_COUNT
        return Rect(area.x + offset + index * (width + gap), area.y, width, area.h)

    def planet_count_at(self, point: Point) -> int | None:
        """The planet count of the button under ``point``; ``None`` in gaps and elsewhere."""
        if not self.areas["planets"].contains(point):
            return None
        for count in range(MIN_PLANET_COUNT, MAX_PLANET_COUNT + 1):
            if self.planet_button_rect(count).contains(point):
                return count
        return None

    def area_at(self, point: Point) -> str | None:
        """The panel area under ``point``; the gaps between planet count buttons belong to none."""
        for name in PANEL_AREAS:
            if self.areas[name].contains(point):
                if name == "planets" and self.planet_count_at(point) is None:
                    return None
                return name
        return None


def clamp_window(size: tuple[int, int], view: ViewConfig = _DEFAULT_VIEW) -> tuple[int, int]:
    """Window size raised to the minimum supported size."""
    return (max(size[0], view.min_window_size[0]), max(size[1], view.min_window_size[1]))


def compute_layout(size: tuple[int, int], view: ViewConfig = _DEFAULT_VIEW) -> Layout:
    width, height = clamp_window(size, view)
    margin = max(12, round(min(width, height) * 0.03))
    panel_w = min(420, max(240, round(width * 0.30)))
    avail = min(width - panel_w - 3 * margin, height - 2 * margin)
    cell_size = max(1, avail // BOARD_COLS)
    side = cell_size * BOARD_COLS

    total_w = side + margin + panel_w
    x0 = max(margin, (width - total_w) // 2)
    y0 = (height - side) // 2
    field_rect = Rect(x0, y0, side, side)
    panel = Rect(field_rect.right + margin, y0, panel_w, side)

    diameter = int(cell_size * view.sphere_fraction)
    diameter -= diameter % 2

    weights = [_AREA_WEIGHTS[name] for name in PANEL_AREAS]
    unit = panel.h / (sum(weights) + _GAP_WEIGHT * (len(weights) - 1))
    areas: dict[str, Rect] = {}
    cursor = float(panel.y)
    for name, weight in zip(PANEL_AREAS, weights, strict=True):
        top = int(cursor)
        bottom = int(cursor + weight * unit)
        areas[name] = Rect(panel.x, top, panel.w, max(1, bottom - top))
        cursor += (weight + _GAP_WEIGHT) * unit

    summary = Rect(
        field_rect.x + side // 10,
        field_rect.y + side * 3 // 10,
        side * 8 // 10,
        side * 4 // 10,
    )
    font_px = max(11, min(round(unit * 0.38), round(panel_w / 16), 28))
    return Layout(
        window=(width, height),
        field=field_rect,
        cell_size=cell_size,
        sphere_diameter=diameter,
        panel=panel,
        areas=areas,
        summary=summary,
        font_px=font_px,
    )
