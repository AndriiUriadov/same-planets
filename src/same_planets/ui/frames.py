"""Cache of ready sphere frames as pygame surfaces (research R-06, FR-047).

Frames are made on demand and kept in a least-recently-used cache with a memory budget. The
rotation phase is quantised to the quality profile's positions per turn; a diameter change
(window resize) drops everything. Saturn's frame is cell-sized: back ring layer, sphere, front
ring layer (FR-023); the ring layers are built once per size and do not depend on the phase.
Saturn is drawn tilted, axis and rings together (feature 004); the other planets are not.
"""

from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Callable, Mapping

import numpy as np
import pygame

from same_planets.config import QualityProfile, ViewConfig
from same_planets.core.types import PlanetType
from same_planets.ui.sphere import SphereMaps, prefilter, ring_layers, target_width

_DEFAULT_VIEW = ViewConfig()

type Orientation = tuple[float, float | None]
"""Tilt in the screen plane and viewing elevation, degrees; ``None`` means the view's own."""


def body_orientation(kind: PlanetType, view: ViewConfig = _DEFAULT_VIEW) -> Orientation:
    """How a planet is turned: Saturn tilted with its rings (feature 004), the others upright."""
    if kind is PlanetType.SATURN:
        return view.saturn_tilt_deg, math.degrees(math.asin(view.saturn_ring_openness))
    return 0.0, None


def to_surface(pixels: np.ndarray) -> pygame.Surface:
    """RGBA array (H, W, 4) to a surface with per-pixel alpha."""
    height, width = pixels.shape[:2]
    surface = pygame.image.frombytes(
        np.ascontiguousarray(pixels).tobytes(), (width, height), "RGBA"
    )
    if pygame.display.get_surface() is not None:
        surface = surface.convert_alpha()
    return surface


class FrameCache:
    def __init__(
        self,
        textures: Mapping[PlanetType, np.ndarray],
        profile: QualityProfile,
        view: ViewConfig = _DEFAULT_VIEW,
        budget_bytes: int | None = None,
        ring: np.ndarray | None = None,
    ) -> None:
        self._source = dict(textures)
        self._levels: dict[tuple[PlanetType, int], np.ndarray] = {}
        """Prefiltered textures by (type, width): a resize only picks a level (research R-06)."""
        self._ring = ring
        self._ring_layers: tuple[pygame.Surface, pygame.Surface] | None = None
        self.cell_size = 0
        self.profile = profile
        self.view = view
        self.budget_bytes = view.frame_cache_bytes if budget_bytes is None else budget_bytes
        self.diameter = 0
        self._textures: dict[PlanetType, np.ndarray] = {}
        self._maps: dict[tuple[tuple[int, int], Orientation], SphereMaps] = {}
        self._frames: OrderedDict[tuple[PlanetType, int], pygame.Surface] = OrderedDict()
        self.size_bytes = 0
        self.hits = 0
        self.misses = 0

    def __len__(self) -> int:
        return len(self._frames)

    def set_diameter(self, diameter: int, cell_size: int | None = None) -> None:
        """Prepare lookup tables for ``diameter`` (and Saturn's rings for ``cell_size``).

        A change drops all cached frames.
        """
        cell_size = cell_size or 0
        if diameter == self.diameter and cell_size == self.cell_size:
            return
        self.diameter = diameter
        self.cell_size = cell_size
        self._ring_layers = None
        if self._ring is not None and cell_size:
            tilt, elevation = body_orientation(PlanetType.SATURN, self.view)
            back, front = ring_layers(
                self._ring, cell_size, diameter, self.view, tilt_deg=tilt, elevation_deg=elevation
            )
            self._ring_layers = (to_surface(back), to_surface(front))
        self._frames.clear()
        self.size_bytes = 0
        self._textures = {kind: self._level(kind, diameter) for kind in self._source}
        self._maps = {}
        for kind in self._textures:
            key = self._maps_key(kind)
            if key not in self._maps:
                shape, orientation = key
                self._maps[key] = SphereMaps(diameter, *shape, self.view, *orientation)

    def _maps_key(self, kind: PlanetType) -> tuple[tuple[int, int], Orientation]:
        shape = self._textures[kind].shape[:2]
        return (shape[0], shape[1]), body_orientation(kind, self.view)

    def warm_levels(self) -> None:
        """Prefilter every texture for all useful widths now, so a later resize is cheap."""
        for diameter in (160, 80, 40, 20):  # target widths 1024, 512, 256, 128; each from the last
            for kind in self._source:
                self._level(kind, diameter)

    def _level(self, kind: PlanetType, diameter: int) -> np.ndarray:
        width = target_width(diameter)
        level = self._levels.get((kind, width))
        if level is None:
            larger = [lvl for (k, w), lvl in self._levels.items() if k == kind and w > width]
            start = min(larger, key=lambda lvl: lvl.shape[1], default=self._source[kind])
            level = prefilter(start, diameter)
            self._levels[(kind, width)] = level
        return level

    def position(self, phase: float) -> int:
        n = self.profile.positions_per_turn
        return int(phase * n) % n

    def get(self, kind: PlanetType, phase: float) -> pygame.Surface:
        key = (kind, self.position(phase))
        surface = self._frames.get(key)
        if surface is not None:
            self._frames.move_to_end(key)
            self.hits += 1
            return surface
        self.misses += 1
        texture = self._textures[kind]
        maps = self._maps[self._maps_key(kind)]
        pixels = maps.frame(
            texture, key[1] / self.profile.positions_per_turn, self.profile.bilinear
        )
        surface = to_surface(pixels)
        if kind is PlanetType.SATURN and self._ring_layers is not None:
            surface = self._with_rings(surface)
        self._frames[key] = surface
        self.size_bytes += _bytes(surface)
        while self.size_bytes > self.budget_bytes and len(self._frames) > 1:
            _, evicted = self._frames.popitem(last=False)
            self.size_bytes -= _bytes(evicted)
        return surface

    def _with_rings(self, sphere: pygame.Surface) -> pygame.Surface:
        assert self._ring_layers is not None
        back, front = self._ring_layers
        composite = pygame.Surface((self.cell_size, self.cell_size), pygame.SRCALPHA)
        composite.blit(back, (0, 0))
        offset = (self.cell_size - self.diameter) // 2
        composite.blit(sphere, (offset, offset))
        composite.blit(front, (0, 0))
        if pygame.display.get_surface() is not None:
            composite = composite.convert_alpha()
        return composite


def _bytes(surface: pygame.Surface) -> int:
    width, height = surface.get_size()
    return width * height * 4


def reference_frame_maker(
    texture: np.ndarray, view: ViewConfig = _DEFAULT_VIEW
) -> Callable[[int], pygame.Surface]:
    """The calibration workload: one bilinear frame of the reference diameter, as a surface."""
    diameter = view.calibration_diameter
    prepared = prefilter(texture, diameter)
    maps = SphereMaps(diameter, prepared.shape[0], prepared.shape[1], view)

    def make(index: int) -> pygame.Surface:
        return to_surface(maps.frame(prepared, (index * 0.0137) % 1.0, True))

    return make
