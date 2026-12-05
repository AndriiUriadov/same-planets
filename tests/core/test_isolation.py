"""Core and balance config must not import pygame or numpy (constitution, principle III)."""

import importlib.util
import pkgutil
import subprocess
import sys

import same_planets.core


def _core_modules() -> list[str]:
    names = [
        m.name for m in pkgutil.walk_packages(same_planets.core.__path__, "same_planets.core.")
    ]
    names.append("same_planets.core")
    if importlib.util.find_spec("same_planets.config") is not None:
        names.append("same_planets.config")
    return sorted(names)


def test_planet_count_constants():  # feature 002 FR-001, FR-002
    from same_planets.config import DEFAULT_PLANET_COUNT, MAX_PLANET_COUNT, MIN_PLANET_COUNT
    from same_planets.core.types import PlanetType

    assert MIN_PLANET_COUNT == 3
    assert MAX_PLANET_COUNT == len(PlanetType) == 8
    assert DEFAULT_PLANET_COUNT == 5  # constitution 1.2.0


def test_core_has_modules():
    assert "same_planets.core.types" in _core_modules()


def test_core_does_not_import_graphics():
    modules = _core_modules()
    code = (
        "import importlib, sys\n"
        f"for name in {modules!r}:\n"
        "    importlib.import_module(name)\n"
        "print(sorted(m for m in ('pygame', 'numpy') if m in sys.modules))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "[]", result.stdout
