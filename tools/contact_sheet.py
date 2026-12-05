"""Save a contact sheet: 8 planets (rows) x 8 rotation phases (columns), as the game draws them.

Usage:
    uv run python tools/contact_sheet.py
    uv run python tools/contact_sheet.py --diameter 96 --quality low --out reports/sheet_low.png

Rows are in the order Mercury ... Neptune but carry no labels, so the sheet can be used for the
"name the planets without hints" check (SC-005). Rendering uses the game's frame cache, so
Saturn's rings, lighting and the quality profile are exactly those of the game.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402

from same_planets.config import ViewConfig  # noqa: E402
from same_planets.core.types import PlanetType  # noqa: E402
from same_planets.ui.assets import load_ring, load_textures  # noqa: E402
from same_planets.ui.frames import FrameCache  # noqa: E402
from same_planets.ui.quality import QualityLevel, profile_for  # noqa: E402
from same_planets.ui.renderer import FIELD_BG  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PHASES = 8


def build_sheet(diameter: int, level: QualityLevel) -> pygame.Surface:
    view = ViewConfig()
    cell = round(diameter / view.sphere_fraction)
    frames = FrameCache(load_textures(), profile_for(level, view), view, ring=load_ring())
    frames.set_diameter(diameter, cell)
    sheet = pygame.Surface((cell * PHASES, cell * len(PlanetType)))
    sheet.fill(FIELD_BG)
    for row, kind in enumerate(PlanetType):
        for col in range(PHASES):
            image = frames.get(kind, col / PHASES)
            centre = (col * cell + cell // 2, row * cell + cell // 2)
            sheet.blit(image, image.get_rect(center=centre))
    return sheet


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--diameter", type=int, default=64, help="sphere diameter in pixels")
    parser.add_argument(
        "--quality", choices=[level.value for level in QualityLevel], default="high"
    )
    parser.add_argument("--out", type=Path, default=ROOT / "reports" / "contact_sheet.png")
    args = parser.parse_args(argv)
    pygame.init()
    sheet = build_sheet(args.diameter, QualityLevel(args.quality))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(sheet, str(args.out))
    print(f"saved {args.out} ({sheet.get_width()} x {sheet.get_height()})")
    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
