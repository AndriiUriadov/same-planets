"""Logic-only presentation modules must not import pygame (constitution, principle III)."""

import subprocess
import sys

PURE = (
    "same_planets.ui.layout",
    "same_planets.ui.animation",
    "same_planets.ui.i18n",
    "same_planets.ui.quality",
    "same_planets.ui.glow",  # feature 003: NumPy only
    "same_planets.ui.window",  # feature 005: ctypes only
    "same_planets.ui.axes",  # feature 006: math only
)


def test_pure_ui_modules_do_not_import_pygame():
    code = (
        "import importlib, sys\n"
        f"for name in {PURE!r}:\n"
        "    importlib.import_module(name)\n"
        "print('pygame' in sys.modules)\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "False"
