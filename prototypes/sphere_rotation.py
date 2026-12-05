"""Feasibility prototype: Earth and Saturn rotating as 3D spheres (research R-04 - R-08).

Interactive window (default):
    uv run python prototypes/sphere_rotation.py

    Hover a planet to spin it; move away to stop (no phase jump).
    Up/Down       view elevation angle (deg)
    Left/Right    sphere diameter as a fraction of the cell
    [ / ]         ring outer radius (in sphere radii)
    ; / '         ring inner radius (in sphere radii)
    - / =         cell size (px)
    B             toggle bilinear / nearest sampling
    S             save a snapshot to reports/prototype_snapshot.png
    Esc           quit

Benchmark (no window needed):
    uv run python prototypes/sphere_rotation.py --bench

Contact sheet of frames for visual review:
    uv run python prototypes/sphere_rotation.py --sheet reports/prototype_sheet.png

Not part of the game package; the production code will live in src/same_planets/ui/.
"""

from __future__ import annotations

import argparse
import math
import os
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np  # noqa: E402
import pygame  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEXTURES = ROOT / "src" / "same_planets" / "assets" / "textures"
FONT_PATH = ROOT / "src" / "same_planets" / "assets" / "fonts" / "DejaVuSans.ttf"

AMBIENT = 0.10
_light = np.array([-0.55, 0.50, 0.67])
LIGHT = _light / np.linalg.norm(_light)  # view space: x right, y up, z toward the viewer


@dataclass
class Params:
    view_deg: float = 18.0
    sphere_fraction: float = 0.64
    ring_inner: float = 1.15
    ring_outer: float = 1.50
    period_s: float = 8.0
    bilinear: bool = True


# --------------------------------------------------------------------------- textures


def load_rgb(path: Path) -> np.ndarray:
    surface = pygame.image.load(str(path))
    return np.ascontiguousarray(pygame.surfarray.array3d(surface).transpose(1, 0, 2))


def load_rgba(path: Path) -> np.ndarray:
    surface = pygame.image.load(str(path))
    rgb = pygame.surfarray.array3d(surface).transpose(1, 0, 2)
    alpha = pygame.surfarray.array_alpha(surface).T
    return np.ascontiguousarray(np.dstack([rgb, alpha]))


def texture_for_diameter(texture: np.ndarray, diameter: int) -> np.ndarray:
    """Pre-filter the map so a screen pixel covers roughly one texel (less shimmering)."""
    height, width = texture.shape[:2]
    target = 1 << max(7, math.ceil(math.log2(1.5 * math.pi * diameter)))
    if target >= width:
        return texture
    surface = pygame.surfarray.make_surface(texture.transpose(1, 0, 2))
    small = pygame.transform.smoothscale(surface, (target, target // 2))
    return np.ascontiguousarray(pygame.surfarray.array3d(small).transpose(1, 0, 2))


# --------------------------------------------------------------------------- sphere


class SphereMaps:
    """Per-diameter lookup tables. Outline and lighting do not depend on the phase."""

    def __init__(self, diameter: int, view_deg: float, tex_h: int, tex_w: int) -> None:
        self.diameter = d = diameter
        self.tex_h, self.tex_w = tex_h, tex_w
        radius = d / 2
        centers = np.arange(d) + 0.5 - radius
        x = np.broadcast_to(centers[None, :] / radius, (d, d))
        y = np.broadcast_to(-centers[:, None] / radius, (d, d))
        dist_px = np.sqrt(x * x + y * y) * radius
        cover = np.clip(radius - dist_px + 0.5, 0.0, 1.0)
        ys, xs = np.nonzero(cover > 0)
        xv, yv = x[ys, xs].copy(), y[ys, xs].copy()
        rr = xv * xv + yv * yv
        scale = np.where(rr > 1.0, 1.0 / np.sqrt(np.maximum(rr, 1e-12)), 1.0)
        xv *= scale
        yv *= scale
        zv = np.sqrt(np.clip(1.0 - xv * xv - yv * yv, 0.0, 1.0))
        e = math.radians(view_deg)
        px = xv
        py = yv * math.cos(e) + zv * math.sin(e)
        pz = -yv * math.sin(e) + zv * math.cos(e)
        lat = np.arcsin(np.clip(py, -1.0, 1.0))
        lon = np.arctan2(px, pz)
        rowf = np.clip((0.5 - lat / math.pi) * tex_h - 0.5, 0.0, tex_h - 1.0)
        self.colf = ((lon / (2 * math.pi) + 0.5) * tex_w - 0.5).astype(np.float32)
        self.row_nearest = np.rint(rowf).astype(np.int32)
        r0 = np.floor(rowf).astype(np.int32)
        self.row0 = r0
        self.row1 = np.minimum(r0 + 1, tex_h - 1)
        self.row_frac = (rowf - r0).astype(np.float32)[:, None]
        lambert = np.clip(xv * LIGHT[0] + yv * LIGHT[1] + zv * LIGHT[2], 0.0, 1.0)
        self.shade = (AMBIENT + (1.0 - AMBIENT) * lambert).astype(np.float32)[:, None]
        self.flat = (ys * d + xs).astype(np.int64)
        self.template = np.zeros((d * d, 4), dtype=np.uint8)
        self.template[self.flat, 3] = np.rint(cover[ys, xs] * 255).astype(np.uint8)

    def frame(self, texture: np.ndarray, phase: float, bilinear: bool) -> np.ndarray:
        """RGBA pixels (D*D, 4) for a rotation phase in [0, 1)."""
        w = self.tex_w
        flat_tex = texture.reshape(-1, 3)
        colf = self.colf - np.float32(phase * w)
        if bilinear:
            c0f = np.floor(colf)
            frac = (colf - c0f)[:, None]
            c0 = c0f.astype(np.int32) % w
            c1 = (c0 + 1) % w
            top = flat_tex[self.row0 * w + c0] * (1 - frac) + flat_tex[self.row0 * w + c1] * frac
            bottom = flat_tex[self.row1 * w + c0] * (1 - frac) + flat_tex[self.row1 * w + c1] * frac
            rgb = top * (1 - self.row_frac) + bottom * self.row_frac
        else:
            col = np.floor(colf + 0.5).astype(np.int32) % w
            rgb = flat_tex[self.row_nearest * w + col].astype(np.float32)
        out = self.template.copy()
        out[self.flat, :3] = np.minimum(rgb * self.shade + 0.5, 255).astype(np.uint8)
        return out


def rgba_to_surface(pixels: np.ndarray, size: tuple[int, int]) -> pygame.Surface:
    return pygame.image.frombytes(pixels.tobytes(), size, "RGBA")


# --------------------------------------------------------------------------- rings


def ring_layers(
    ring: np.ndarray, cell: int, diameter: int, params: Params, supersample: int = 4
) -> tuple[pygame.Surface, pygame.Surface]:
    """Back (drawn before the sphere) and front (after) ring layers, cell-sized, static."""
    radius = diameter / 2
    n = cell * supersample
    centers = (np.arange(n) + 0.5) / supersample - cell / 2
    x = np.broadcast_to(centers[None, :] / radius, (n, n))
    y = np.broadcast_to(-centers[:, None] / radius, (n, n))
    sin_e = math.sin(math.radians(params.view_deg))
    r = np.sqrt(x * x + (y / sin_e) ** 2)
    depth = -y * math.cos(math.radians(params.view_deg)) / sin_e  # > 0: nearer than the centre
    s = (r - params.ring_inner) / (params.ring_outer - params.ring_inner)
    inside = (s >= 0) & (s <= 1)
    col = np.clip(np.rint(s * (ring.shape[1] - 1)), 0, ring.shape[1] - 1).astype(np.int32)
    texel = ring[ring.shape[0] // 2, col].astype(np.float32)  # strip is constant vertically
    texel[..., :3] *= 0.92
    texel[..., 3] *= inside
    layers = []
    for front in (False, True):
        part = texel.copy()
        part[..., 3] *= (depth > 0) if front else (depth <= 0)
        # average the supersamples (premultiplied, then un-premultiply)
        a = part[..., 3:4] / 255.0
        pre = np.concatenate([part[..., :3] * a, a], axis=-1)
        pre = pre.reshape(cell, supersample, cell, supersample, 4).mean(axis=(1, 3))
        alpha = pre[..., 3:4]
        rgb = np.where(alpha > 0, pre[..., :3] / np.maximum(alpha, 1e-6), 0)
        rgba = np.concatenate([rgb, alpha * 255], axis=-1)
        rgba = np.clip(np.rint(rgba), 0, 255).astype(np.uint8)
        layers.append(rgba_to_surface(rgba.reshape(-1, 4), (cell, cell)))
    return layers[0], layers[1]


# --------------------------------------------------------------------------- planet view


class PlanetView:
    def __init__(self, name: str, texture: np.ndarray, ring: np.ndarray | None) -> None:
        self.name = name
        self.full_texture = texture
        self.ring = ring
        self.phase = 0.0
        self.cell = 0
        self.diameter = 0
        self.texture = texture
        self.maps: SphereMaps | None = None
        self.layers: tuple[pygame.Surface, pygame.Surface] | None = None

    def rebuild(self, cell: int, params: Params) -> None:
        self.cell = cell
        d = int(round(cell * params.sphere_fraction))
        self.diameter = d - (d % 2)
        self.texture = texture_for_diameter(self.full_texture, self.diameter)
        h, w = self.texture.shape[:2]
        self.maps = SphereMaps(self.diameter, params.view_deg, h, w)
        if self.ring is not None:
            self.layers = ring_layers(self.ring, cell, self.diameter, params)

    def draw(self, target: pygame.Surface, topleft: tuple[int, int], params: Params) -> None:
        assert self.maps is not None
        d = self.diameter
        pixels = self.maps.frame(self.texture, self.phase, params.bilinear)
        sphere = rgba_to_surface(pixels, (d, d))
        offset = (self.cell - d) // 2
        if self.layers:
            target.blit(self.layers[0], topleft)
        target.blit(sphere, (topleft[0] + offset, topleft[1] + offset))
        if self.layers:
            target.blit(self.layers[1], topleft)


def make_planets() -> list[PlanetView]:
    earth = PlanetView("Earth", load_rgb(TEXTURES / "earth.jpg"), None)
    saturn = PlanetView(
        "Saturn", load_rgb(TEXTURES / "saturn.jpg"), load_rgba(TEXTURES / "saturn_ring.png")
    )
    return [earth, saturn]


# --------------------------------------------------------------------------- modes


def run_window(params: Params, smoke_frames: int = 0) -> None:
    """Interactive loop. smoke_frames > 0: scripted run (keys, hover) that exits by itself."""
    pygame.init()
    cell = 220
    margin = 30
    font = pygame.font.Font(str(FONT_PATH), 15)
    planets = make_planets()

    def layout() -> pygame.Surface:
        size = (margin * 3 + cell * 2, margin * 2 + cell + 110)
        screen = pygame.display.set_mode(size)
        for planet in planets:
            planet.rebuild(cell, params)
        return screen

    screen = layout()
    pygame.display.set_caption("Same Planets - sphere rotation prototype")
    clock = pygame.time.Clock()
    frame_ms: list[float] = []
    smoke_keys = [
        pygame.K_UP, pygame.K_DOWN, pygame.K_RIGHT, pygame.K_LEFT, pygame.K_RIGHTBRACKET,
        pygame.K_LEFTBRACKET, pygame.K_QUOTE, pygame.K_SEMICOLON, pygame.K_EQUALS,
        pygame.K_MINUS, pygame.K_b, pygame.K_b,
    ]  # fmt: skip
    frame_no = 0
    phase_at_stop = 0.0
    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.25)
        frame_no += 1
        if smoke_frames:
            if frame_no <= len(smoke_keys):
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=smoke_keys[frame_no - 1]))
            if frame_no >= smoke_frames:
                running = False
        rebuild = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                key = event.key
                if key == pygame.K_ESCAPE:
                    running = False
                elif key == pygame.K_UP:
                    params.view_deg = min(45.0, params.view_deg + 1)
                elif key == pygame.K_DOWN:
                    params.view_deg = max(5.0, params.view_deg - 1)
                elif key == pygame.K_RIGHT:
                    params.sphere_fraction = min(0.95, params.sphere_fraction + 0.01)
                elif key == pygame.K_LEFT:
                    params.sphere_fraction = max(0.30, params.sphere_fraction - 0.01)
                elif key == pygame.K_RIGHTBRACKET:
                    params.ring_outer += 0.02
                elif key == pygame.K_LEFTBRACKET:
                    params.ring_outer = max(params.ring_inner + 0.05, params.ring_outer - 0.02)
                elif key == pygame.K_QUOTE:
                    params.ring_inner = min(params.ring_outer - 0.05, params.ring_inner + 0.02)
                elif key == pygame.K_SEMICOLON:
                    params.ring_inner = max(1.0, params.ring_inner - 0.02)
                elif key == pygame.K_EQUALS:
                    cell = min(400, cell + 20)
                    screen = layout()
                elif key == pygame.K_MINUS:
                    cell = max(40, cell - 20)
                    screen = layout()
                elif key == pygame.K_b:
                    params.bilinear = not params.bilinear
                elif key == pygame.K_s:
                    out = ROOT / "reports" / "prototype_snapshot.png"
                    out.parent.mkdir(exist_ok=True)
                    pygame.image.save(screen, str(out))
                    print(f"saved {out.relative_to(ROOT)}")
                rebuild = rebuild or key in (
                    pygame.K_UP,
                    pygame.K_DOWN,
                    pygame.K_LEFT,
                    pygame.K_RIGHT,
                    pygame.K_LEFTBRACKET,
                    pygame.K_RIGHTBRACKET,
                    pygame.K_QUOTE,
                    pygame.K_SEMICOLON,
                )
        if rebuild:
            for planet in planets:
                planet.rebuild(cell, params)

        mouse = pygame.mouse.get_pos()
        focused = pygame.mouse.get_focused()
        screen.fill((12, 14, 24))
        start = time.perf_counter()
        for i, planet in enumerate(planets):
            rect = pygame.Rect(margin + i * (cell + margin), margin, cell, cell)
            hovered = focused and rect.collidepoint(mouse)
            if smoke_frames:
                hovered = i == 0 and 20 <= frame_no < 80
            if hovered:
                planet.phase = (planet.phase + dt / params.period_s) % 1.0
            pygame.draw.rect(screen, (40, 46, 70) if hovered else (26, 30, 46), rect, 1)
            planet.draw(screen, rect.topleft, params)
        frame_ms.append((time.perf_counter() - start) * 1000)
        frame_ms[:] = frame_ms[-60:]

        lines = [
            f"view {params.view_deg:.0f} deg | sphere {params.sphere_fraction:.2f} of cell "
            f"(D = {planets[0].diameter} px, cell {cell} px)",
            f"rings {params.ring_inner:.2f} .. {params.ring_outer:.2f} R | "
            f"{'bilinear' if params.bilinear else 'nearest'} | "
            f"render {statistics.mean(frame_ms):.2f} ms | {clock.get_fps():.0f} fps",
            "Up/Down view, Left/Right size, [ ] outer, ; ' inner, -/= cell, B sampling, S save",
        ]
        for i, text in enumerate(lines):
            surface = font.render(text, True, (200, 205, 220))
            screen.blit(surface, (margin, margin * 2 + cell + i * 24))
        pygame.display.flip()
        if smoke_frames and frame_no == 80:
            phase_at_stop = planets[0].phase
    if smoke_frames:
        print(
            f"smoke: {frame_no} frames; Earth phase after hover {phase_at_stop:.4f}, "
            f"at exit {planets[0].phase:.4f}; Saturn phase {planets[1].phase:.4f}; "
            f"params {params}"
        )
    pygame.quit()


def time_frames(maps: SphereMaps, texture: np.ndarray, bilinear: bool, count: int) -> float:
    """Mean seconds per frame including the pygame Surface creation."""
    d = maps.diameter
    start = time.perf_counter()
    for i in range(count):
        rgba_to_surface(maps.frame(texture, (i * 0.0137) % 1.0, bilinear), (d, d))
    return (time.perf_counter() - start) / count


def calibrate_once(maps: SphereMaps, texture: np.ndarray, budget_s: float) -> tuple[float, float]:
    """Best per-frame time within a time budget (short series), and the elapsed time."""
    d = maps.diameter
    start = time.perf_counter()
    best = math.inf
    i = 0
    while True:
        t0 = time.perf_counter()
        for _ in range(3):
            rgba_to_surface(maps.frame(texture, (i * 0.0137) % 1.0, True), (d, d))
            i += 1
        best = min(best, (time.perf_counter() - t0) / 3)
        if time.perf_counter() - start >= budget_s:
            break
    return best, time.perf_counter() - start


def run_bench() -> None:
    pygame.init()
    planets = make_planets()
    earth = planets[0].full_texture
    print("Frame creation time (ms, mean, incl. Surface), Earth texture pre-filtered per D")
    print("| D (px) | texture | nearest | bilinear |")
    print("|---|---|---|---|")
    for d in (48, 64, 96, 160):
        tex = texture_for_diameter(earth, d)
        maps = SphereMaps(d, 18.0, *tex.shape[:2])
        time_frames(maps, tex, True, 20)  # warm-up
        nearest = time_frames(maps, tex, False, 300) * 1000
        bilinear = time_frames(maps, tex, True, 300) * 1000
        print(f"| {d} | {tex.shape[1]}x{tex.shape[0]} | {nearest:.3f} | {bilinear:.3f} |")

    tex = texture_for_diameter(earth, 64)
    maps = SphereMaps(64, 18.0, *tex.shape[:2])
    print("\nStart-up calibration, 20 repeats, budget 5 ms, reference frame D = 64 bilinear")
    print("| run | best frame (ms) | elapsed (ms) |")
    print("|---|---|---|")
    bests, elapsed = [], []
    for run in range(20):
        best, spent = calibrate_once(maps, tex, 0.005)
        bests.append(best * 1000)
        elapsed.append(spent * 1000)
        print(f"| {run + 1} | {best * 1000:.3f} | {spent * 1000:.2f} |")
    print(
        f"\nbest frame: min {min(bests):.3f}, median {statistics.median(bests):.3f}, "
        f"max {max(bests):.3f} ms; elapsed max {max(elapsed):.2f} ms"
    )

    rebuild_start = time.perf_counter()
    for d in (48, 64, 96, 160):
        for planet in planets:
            planet.rebuild(int(d / 0.64), Params())
    rebuild_s = time.perf_counter() - rebuild_start
    print(f"rebuild maps + rings for 4 sizes x 2 planets: {rebuild_s:.2f} s")


def run_sheet(path: Path, params: Params) -> None:
    pygame.init()
    planets = make_planets()
    cell = 160
    phases = [i / 8 for i in range(8)]
    sheet = pygame.Surface((cell * len(phases), cell * len(planets)))
    sheet.fill((12, 14, 24))
    for row, planet in enumerate(planets):
        planet.rebuild(cell, params)
        for col, phase in enumerate(phases):
            planet.phase = phase
            planet.draw(sheet, (col * cell, row * cell), params)
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(sheet, str(path))
    print(f"saved {path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Sphere rotation feasibility prototype")
    parser.add_argument("--bench", action="store_true", help="measure frame times, no window")
    parser.add_argument("--sheet", type=Path, help="save a contact sheet PNG and exit")
    parser.add_argument("--smoke", type=int, default=0, help="scripted window run of N frames")
    parser.add_argument("--view", type=float, default=Params.view_deg)
    parser.add_argument("--fraction", type=float, default=Params.sphere_fraction)
    args = parser.parse_args()
    params = Params(view_deg=args.view, sphere_fraction=args.fraction)
    if args.bench:
        run_bench()
    elif args.sheet:
        run_sheet(args.sheet, params)
    else:
        run_window(params, args.smoke)
    return 0


if __name__ == "__main__":
    sys.exit(main())
