"""Measure smoothness in the real game window with scripted input (quickstart scenario 9, SC-007).

Usage:
    uv run python tools/fps_benchmark.py                  # auto, low and high quality
    uv run python tools/fps_benchmark.py --size 1350 1440 # also try a large window (in proportion)

The real main loop runs in a real window; only the input is synthetic: for 10 s the pointer
rests on the largest group (its planets spin), then 5 moves are played, each waiting for its
animation. The game runs with all eight planet types, so Saturn is on the board (the default is
5). The game's own ``--fps-report`` block is printed for every run.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import platform
import subprocess
import sys

import pygame

from same_planets.app import Session, main
from same_planets.core.board import all_groups
from same_planets.ui.animation import ViewPhase

HOVER_FRAMES = 600  # 10 s at 60 fps
MOVES = 5


class Script:
    def __init__(self, size: tuple[int, int] | None) -> None:
        self.size = size
        self.moves = 0
        self.done_at: int | None = None

    def __call__(self, session: Session, frame: int) -> None:
        if frame == 0 and self.size is not None:
            pygame.display.set_mode(self.size, pygame.RESIZABLE)
            session.resize(self.size)
        groups = all_groups(session.game.board)
        if not groups:
            session.running = False
            return
        target = min(max(groups, key=len))
        centre = session.layout.cell_rect(target).center
        if frame < HOVER_FRAMES:
            session.set_pointer(centre)
            return
        if session.view_phase is not ViewPhase.IDLE:
            return
        if self.moves < MOVES:
            session.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=centre))
            self.moves += 1
        elif self.done_at is None:
            self.done_at = frame
        elif frame - self.done_at > 30:
            session.running = False


def run(quality: str, size: tuple[int, int] | None) -> str:
    out = io.StringIO()
    argv = ["--seed", "42", "--planets", "8", "--quality", quality, "--fps-report"]
    with contextlib.redirect_stdout(out):
        main(argv, max_frames=HOVER_FRAMES + 2000, driver=Script(size))
    return out.getvalue().strip()


def machine() -> str:
    chip = subprocess.run(
        ["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True
    ).stdout.strip()
    return (
        f"{chip or platform.processor()}, {platform.system()} {platform.mac_ver()[0]}, "
        f"Python {platform.python_version()}, pygame-ce {pygame.version.ver}"
    )


def main_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--size", type=int, nargs=2, metavar=("W", "H"))
    args = parser.parse_args(argv)
    size = tuple(args.size) if args.size else None
    print(f"machine: {machine()}")
    print(f"window: {size or 'default 1040 x 760'}\n")
    for quality in ("auto", "low", "high"):
        print(f"--- --quality {quality}")
        print(run(quality, size))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main_cli())
