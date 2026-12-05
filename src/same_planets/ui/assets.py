"""Loading packaged resources: fonts and planet textures (FR-039).

Everything is read from the installed package via ``importlib.resources``; nothing is fetched
from the network.
"""

from __future__ import annotations

from importlib import resources
from importlib.resources.abc import Traversable

import numpy as np
import pygame

from same_planets.core.types import PlanetType

_PACKAGE = "same_planets"
FONT_REGULAR = "assets/fonts/DejaVuSans.ttf"
FONT_BOLD = "assets/fonts/DejaVuSans-Bold.ttf"
RING_TEXTURE = "assets/textures/saturn_ring.png"


def texture_path(kind: PlanetType) -> str:
    return f"assets/textures/{kind.name.lower()}.jpg"


class AssetError(RuntimeError):
    """A packaged resource is missing or unreadable."""


def resource(relative: str) -> Traversable:
    """A packaged file; ``AssetError`` if it does not exist."""
    path = resources.files(_PACKAGE).joinpath(relative)
    if not path.is_file():
        raise AssetError(f"missing game resource: {_PACKAGE}/{relative}")
    return path


class Fonts:
    """Font cache keyed by (size, bold)."""

    def __init__(self) -> None:
        self._cache: dict[tuple[int, bool], pygame.font.Font] = {}
        self._data = {False: resource(FONT_REGULAR), True: resource(FONT_BOLD)}

    def get(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        font = self._cache.get(key)
        if font is None:
            if not pygame.font.get_init():
                pygame.font.init()
            with resources.as_file(self._data[bold]) as path:
                font = pygame.font.Font(str(path), size)
            self._cache[key] = font
        return font

    def clear(self) -> None:
        self._cache.clear()


def _load_image(relative: str) -> pygame.Surface:
    with resources.as_file(resource(relative)) as path:
        try:
            return pygame.image.load(str(path))
        except (pygame.error, OSError) as error:
            raise AssetError(f"unreadable game resource: {_PACKAGE}/{relative}: {error}") from error


def load_textures() -> dict[PlanetType, np.ndarray]:
    """The eight planet maps as RGB arrays (H, W, 3), uint8."""
    textures = {}
    for kind in PlanetType:
        surface = _load_image(texture_path(kind))
        textures[kind] = np.ascontiguousarray(pygame.surfarray.array3d(surface).transpose(1, 0, 2))
    return textures


def load_ring() -> np.ndarray:
    """Saturn's ring strip as an RGBA array (H, W, 4); x runs from the inner to the outer edge."""
    surface = _load_image(RING_TEXTURE)
    rgb = pygame.surfarray.array3d(surface).transpose(1, 0, 2)
    alpha = pygame.surfarray.array_alpha(surface).T
    return np.ascontiguousarray(np.dstack([rgb, alpha]))
