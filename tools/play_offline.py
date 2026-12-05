"""Play one whole game in the real window with scripted clicks and report the outcome.

Used for the offline check (reports/offline.md), run inside a no-network sandbox:
    sandbox-exec -p '(version 1)(allow default)(deny network*)' \\
      .venv/bin/python tools/play_offline.py
The first output line shows whether the network is reachable at all.
"""

from __future__ import annotations

import socket
import sys

import pygame

from same_planets.app import Session, main
from same_planets.core.board import all_groups
from same_planets.ui.animation import ViewPhase


def network_status() -> str:
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=3).close()
    except OSError as error:
        return f"network: blocked -> {error}"
    return "network: reachable (not offline)"


def run() -> int:
    print(network_status())
    result: dict[str, object] = {}

    def driver(session: Session, frame: int) -> None:
        if session.view_phase is not ViewPhase.IDLE:
            return
        groups = all_groups(session.game.board)
        if not groups:
            result.update(
                status=session.game.status.name,
                score=session.game.score,
                remaining=session.game.board.remaining,
                moves=session.game.moves,
                summary=session.summary_visible,
            )
            session.running = False
            return
        pos = session.layout.cell_rect(min(max(groups, key=len))).center
        session.set_pointer(pos)
        if frame % 20 == 0:
            event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
            session.handle_event(event)

    code = main(["--seed", "42"], max_frames=6000, driver=driver)
    print("exit code:", code, "| result:", result)
    return code


if __name__ == "__main__":
    sys.exit(run())
