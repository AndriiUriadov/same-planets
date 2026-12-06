"""Hovering a group spins exactly that group (A05, A06; FR-027 - FR-029, FR-032; SC-006)."""

import pygame
import pytest

from same_planets.app import Session
from same_planets.core.board import all_groups, group_at
from same_planets.core.engine import group_score
from same_planets.core.types import Cell

FRAME = 1 / 60


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def session():
    return Session(seed=42, quality="high")


def settle(session):
    """Let the current move animation finish (moves are refused while it plays)."""
    for _ in range(600):
        if session.animation is None:
            return
        session.update(1 / 60)
    raise AssertionError("animation did not finish")


def centre(session, cell):
    return session.layout.cell_rect(cell).center


def phases(session):
    return {cell: sprite.phase for cell, sprite in session.sprites.items()}


def largest_group(session):
    return max(all_groups(session.game.board), key=len)


def single_cell(session):
    board = session.game.board
    return next(
        Cell(c, r)
        for c in range(10)
        for r in range(len(board.columns[c]))
        if not group_at(board, Cell(c, r))
    )


def test_hovered_group_and_only_it_rotates(session):  # A05
    group = largest_group(session)
    session.set_pointer(centre(session, min(group)))
    session.update(FRAME)  # SC-006: the very first update after hovering
    assert session.hovered == group
    for cell, phase in phases(session).items():
        assert (phase > 0) == (cell in group), cell
    assert session.potential == group_score(len(group))


@pytest.mark.parametrize("where", ["single", "empty", "panel", "outside", "unfocused"])
def test_no_rotation_without_a_group_under_the_pointer(session, where):  # FR-028
    if where == "empty":
        session.play(min(largest_group(session)))
        settle(session)
        board = session.game.board
        col = next(c for c in range(10) if len(board.columns[c]) < 10)
        pointer = centre(session, Cell(col, len(board.columns[col])))
    elif where == "single":
        pointer = centre(session, single_cell(session))
    elif where == "panel":  # feature 005: the status bar instead of the side panel
        pointer = session.layout.status_text.center
    elif where == "outside":
        pointer = (-10, -10)
    else:
        pointer = None
    before = phases(session)
    session.set_pointer(pointer)
    for _ in range(30):
        session.update(FRAME)
    assert session.hovered == frozenset()
    assert session.potential is None
    assert phases(session) == before


def test_leaving_stops_without_jump_and_keeps_phase(session):  # A06, FR-029
    group = largest_group(session)
    session.set_pointer(centre(session, min(group)))
    for _ in range(30):
        session.update(FRAME)
    spun = phases(session)
    session.set_pointer(None)
    session.update(FRAME)  # SC-006: stops on the first update after leaving
    assert phases(session) == spun
    for _ in range(60):
        session.update(FRAME)
    assert phases(session) == spun
    session.set_pointer(centre(session, min(group)))
    session.update(FRAME)
    cell = min(group)
    assert phases(session)[cell] > spun[cell]


def test_mouse_motion_and_window_leave_events_move_the_pointer(session):
    group = largest_group(session)
    pos = centre(session, min(group))
    session.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=()))
    session.update(FRAME)
    assert session.hovered == group
    session.handle_event(pygame.event.Event(pygame.WINDOWLEAVE))
    session.update(FRAME)
    assert session.hovered == frozenset()


def cell_pixels(surface, session, cell):
    rect = session.layout.cell_rect(cell)
    return pygame.image.tobytes(
        surface.subsurface(pygame.Rect(rect.x, rect.y, rect.w, rect.h)), "RGB"
    )


def test_rotation_is_visible_on_screen(session):
    group = largest_group(session)
    other = next(c for c in session.sprites if c not in group)
    surface = pygame.Surface(session.layout.window)
    session.set_pointer(centre(session, min(group)))
    session.update(FRAME)
    session.draw(surface)
    before_group = cell_pixels(surface, session, min(group))
    before_other = cell_pixels(surface, session, other)
    for _ in range(30):
        session.update(FRAME)
    session.draw(surface)
    assert cell_pixels(surface, session, min(group)) != before_group
    assert cell_pixels(surface, session, other) == before_other


def test_group_under_still_pointer_is_found_again_after_a_move(session):  # FR-013
    group = largest_group(session)
    pointer = centre(session, min(group))
    session.set_pointer(pointer)
    session.update(FRAME)
    session.play(min(group))
    settle(session)
    session.update(FRAME)
    cell = session.layout.cell_at(pointer)
    assert session.hovered == group_at(session.game.board, cell)


def test_auto_quality_runs_calibration():
    auto = Session(seed=1)
    assert not auto.calibration.forced
    assert auto.calibration.frame_time_s is not None
    assert auto.calibration.elapsed_s <= 0.010
