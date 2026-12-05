"""Packaged planet resources: present, documented, distinguishable, visibly rotating
(FR-024, FR-040, FR-041, FR-049; SC-017)."""

import itertools
from importlib import resources
from pathlib import Path

import numpy as np
import pygame
import pytest

from same_planets.config import ViewConfig
from same_planets.core.types import PlanetType
from same_planets.ui.assets import load_ring, load_textures
from same_planets.ui.frames import body_orientation
from same_planets.ui.sphere import SphereMaps, prefilter

ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = resources.files("same_planets").joinpath("assets")


@pytest.fixture(scope="module")
def textures():
    pygame.init()
    yield load_textures()
    pygame.quit()


def packaged_files():
    found = []
    for folder in ("textures", "fonts"):
        for entry in ASSETS_DIR.joinpath(folder).iterdir():
            if entry.is_file() and not entry.name.startswith("."):
                found.append(f"{folder}/{entry.name}")
    return sorted(found)


def test_eight_maps_and_the_ring_strip(textures):
    assert set(textures) == set(PlanetType)
    for kind, texture in textures.items():
        assert texture.shape == (512, 1024, 3), kind
    ring = load_ring()
    assert ring.shape[1] == 1024 and ring.shape[2] == 4
    assert ring[..., 3].max() > 0


def test_every_packaged_file_is_documented():
    text = (ROOT / "ASSETS.md").read_text(encoding="utf-8")
    files = packaged_files()
    assert len(files) == 12  # 8 maps, ring strip, 2 fonts, font licence
    for name in files:
        assert f"`{name}`" in text, name
    assert "CC BY 4.0" in text
    assert "https://www.solarsystemscope.com/textures/" in text
    assert "https://creativecommons.org/licenses/by/4.0/" in text
    assert "LICENSE-DejaVu.txt" in text


def test_mean_colours_differ(textures):
    means = {kind: tex.reshape(-1, 3).mean(axis=0) for kind, tex in textures.items()}
    for a, b in itertools.combinations(means, 2):
        assert np.linalg.norm(means[a] - means[b]) > 25, (a, b)


def test_rotation_is_visible_for_every_planet(textures):  # SC-017
    view = ViewConfig()
    for kind, texture in textures.items():
        prepared = prefilter(texture, 64)
        # as the game draws it: Saturn tilted with its rings (feature 004)
        maps = SphereMaps(
            64, prepared.shape[0], prepared.shape[1], view, *body_orientation(kind, view)
        )
        a = maps.frame(prepared, 0.0, True)[..., :3].astype(float)
        b = maps.frame(prepared, 0.5, True)[..., :3].astype(float)
        change = np.abs(a - b)[maps.alpha == 255].mean()
        assert change >= 4.0, (kind, round(change, 2))
