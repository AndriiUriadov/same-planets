"""Download planet maps from Solar System Scope and prepare them for the game.

Usage:
    uv run python tools/prepare_textures.py earth saturn saturn_ring
    uv run python tools/prepare_textures.py mercury venus earth mars jupiter saturn uranus neptune
    uv run python tools/prepare_textures.py --reuse ...   # use originals already in assets_src/

The script first checks that the source page still states the CC BY 4.0 licence. If it
does not, nothing is downloaded. Originals go to ``assets_src/`` (not tracked by Git);
prepared copies go to ``src/same_planets/assets/textures/``.

Preparation: maps are shrunk to 1024 x 512. Maps whose rotation would hardly be visible
(banded planets) get subtle added details - wavy brightness disturbances and oval spots
(FR-041, FR-049; decision T012, option B). Visibility is measured exactly as SC-017 defines
it: the mean change of a 64 px sphere frame over half a turn, rendered with the game's own
projection. The details start at strength 0.12 and are raised only as far as needed. They are
periodic in longitude and deterministic: the seed depends only on the planet name.
"""

from __future__ import annotations

import argparse
import os
import sys
import urllib.request
import zlib
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np  # noqa: E402
import pygame  # noqa: E402

from same_planets.config import ViewConfig  # noqa: E402
from same_planets.ui.sphere import SphereMaps, prefilter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "assets_src"
OUT_DIR = ROOT / "src" / "same_planets" / "assets" / "textures"

PAGE_URL = "https://www.solarsystemscope.com/textures/"
DOWNLOAD_URL = PAGE_URL + "download/"
LICENCE_MARKER = "Attribution 4.0 International"
USER_AGENT = "same-planets-asset-tool/0.1"

MAP_SIZE = (1024, 512)
RING_WIDTH = 1024

VISIBLE_TARGET = 4.5
"""Wanted half-turn change of a 64 px frame (SC-017 requires at least 4; 0.5 of margin)."""
DETAIL_STRENGTH = 0.12
DETAIL_MAX_STRENGTH = 0.35
DETAIL_WAVES = 8
DETAIL_SPOTS = 6

# name -> (original file, output file)
RESOURCES: dict[str, tuple[str, str]] = {
    "mercury": ("2k_mercury.jpg", "mercury.jpg"),
    "venus": ("2k_venus_atmosphere.jpg", "venus.jpg"),
    "earth": ("2k_earth_daymap.jpg", "earth.jpg"),
    "mars": ("2k_mars.jpg", "mars.jpg"),
    "jupiter": ("2k_jupiter.jpg", "jupiter.jpg"),
    "saturn": ("2k_saturn.jpg", "saturn.jpg"),
    "uranus": ("2k_uranus.jpg", "uranus.jpg"),
    "neptune": ("2k_neptune.jpg", "neptune.jpg"),
    "saturn_ring": ("2k_saturn_ring_alpha.png", "saturn_ring.png"),
}


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Referer": PAGE_URL})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def licence_still_stated() -> bool:
    page = fetch(PAGE_URL).decode("utf-8", errors="replace")
    return LICENCE_MARKER in page


def longitude_std(rgb: np.ndarray) -> float:
    """Mean over rows of the standard deviation along each row (0 ... 255 scale)."""
    return float(rgb.astype(np.float32).std(axis=1).mean())


def half_turn_change(rgb: np.ndarray, diameter: int = 64) -> float:
    """Mean absolute change of the fully opaque sphere pixels between phase 0 and 0.5 (SC-017)."""
    texture = prefilter(np.ascontiguousarray(rgb), diameter)
    maps = SphereMaps(diameter, texture.shape[0], texture.shape[1], ViewConfig())
    a = maps.frame(texture, 0.0, True)[..., :3].astype(np.float32)
    b = maps.frame(texture, 0.5, True)[..., :3].astype(np.float32)
    return float(np.abs(a - b)[maps.alpha == 255].mean())


def add_rotation_details(rgb: np.ndarray, name: str, strength: float) -> np.ndarray:
    """Subtle, longitude-periodic brightness details: wavy disturbances and oval spots."""
    height, width = rgb.shape[:2]
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    x = np.arange(width)[None, :]
    y = np.arange(height)[:, None]
    latitude = (0.5 - (y + 0.5) / height) * 180.0
    pattern = np.zeros((height, width))
    for _ in range(DETAIL_WAVES):
        cycles = rng.integers(2, 8)  # whole number of periods per turn -> seamless
        phase = rng.uniform(0, 2 * np.pi)
        shear = rng.uniform(-0.02, 0.02)
        centre = rng.uniform(-55, 55)
        spread = rng.uniform(5, 14)
        amplitude = rng.uniform(0.5, 1.0) * 0.5
        envelope = np.exp(-0.5 * ((latitude - centre) / spread) ** 2)
        pattern += amplitude * envelope * np.sin(2 * np.pi * cycles * x / width + phase + shear * y)
    for _ in range(DETAIL_SPOTS):
        x0 = rng.uniform(0, width)
        y0 = (0.5 - rng.uniform(-50, 50) / 180.0) * height
        sx = rng.uniform(14, 34)
        sy = sx * rng.uniform(0.35, 0.6)
        amplitude = rng.choice([-1.0, 1.0]) * rng.uniform(0.7, 1.0)
        dx = (x - x0 + width / 2) % width - width / 2  # wrapped -> seamless at the seam
        pattern += amplitude * np.exp(-0.5 * ((dx / sx) ** 2 + ((y - y0) / sy) ** 2))
    multiplier = 1.0 + strength * pattern
    return np.clip(rgb.astype(np.float64) * multiplier[..., None], 0, 255).astype(np.uint8)


def prepare_map(original: Path, target: Path, name: str) -> str:
    surface = pygame.transform.smoothscale(pygame.image.load(str(original)), MAP_SIZE)
    rgb = pygame.surfarray.array3d(surface).transpose(1, 0, 2)
    before = half_turn_change(rgb)
    note = f"lon-std {longitude_std(rgb):.1f}, half-turn change {before:.1f}"
    if before < VISIBLE_TARGET:
        strength = DETAIL_STRENGTH
        detailed = add_rotation_details(rgb, name, strength)
        change = half_turn_change(detailed)
        while change < VISIBLE_TARGET and strength < DETAIL_MAX_STRENGTH:
            strength = min(DETAIL_MAX_STRENGTH, strength * VISIBLE_TARGET / change * 1.02)
            detailed = add_rotation_details(rgb, name, strength)
            change = half_turn_change(detailed)
        rgb = detailed
        note += (
            f" -> lon-std {longitude_std(rgb):.1f}, half-turn change {change:.1f}"
            f" (details added, strength {strength:.3f})"
        )
    pygame.image.save(pygame.surfarray.make_surface(rgb.transpose(1, 0, 2)), str(target))
    return f"{MAP_SIZE} {note}"


def prepare_ring(original: Path, target: Path) -> str:
    image = pygame.image.load(str(original))
    width, height = image.get_size()
    size = (RING_WIDTH, max(1, round(height * RING_WIDTH / width)))
    pygame.image.save(pygame.transform.smoothscale(image, size), str(target))
    return str(size)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="+", choices=sorted(RESOURCES), metavar="NAME")
    parser.add_argument(
        "--reuse", action="store_true", help="use originals already in assets_src/ if present"
    )
    args = parser.parse_args(argv)

    needs_download = not args.reuse or any(
        not (SRC_DIR / RESOURCES[name][0]).is_file() for name in args.names
    )
    if needs_download and not licence_still_stated():
        print(f"Licence text '{LICENCE_MARKER}' not found on {PAGE_URL}; nothing downloaded.")
        return 1

    SRC_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    failures = 0
    for name in args.names:
        original_name, output_name = RESOURCES[name]
        url = DOWNLOAD_URL + original_name
        original = SRC_DIR / original_name
        target = OUT_DIR / output_name
        try:
            if args.reuse and original.is_file():
                source = f"reused {original.relative_to(ROOT)}"
            else:
                data = fetch(url)
                original.write_bytes(data)
                source = f"{url} ({len(data)} bytes)"
            if name == "saturn_ring":
                result = prepare_ring(original, target)
            else:
                result = prepare_map(original, target, name)
        except Exception as error:  # report and continue with the other files
            failures += 1
            print(f"FAIL {name}: {url} -> {error}")
            continue
        print(f"OK   {name}: {source} -> {target.relative_to(ROOT)} {result}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
