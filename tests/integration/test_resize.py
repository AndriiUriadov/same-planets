"""Resizing the window mid-game, while spinning and while a move plays (FR-038)."""

import pygame
import pytest

from same_planets.app import Session
from same_planets.core.board import all_groups, group_at
from same_planets.ui.animation import ViewPhase

FRAME = 1 / 60


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def session():
    return Session(seed=42, quality="high")


def resize(session, size):
    session.handle_event(pygame.event.Event(pygame.VIDEORESIZE, size=size, w=size[0], h=size[1]))


def largest(session):
    return max(all_groups(session.game.board), key=len)


def test_resize_mid_game_keeps_the_game(session):
    session.play(min(largest(session)))
    while session.animation is not None:
        session.update(FRAME)
    state = session.game
    old_layout = session.layout
    session.frames.get(next(iter(session.sprites.values())).planet_type, 0.0)
    assert len(session.frames) > 0
    resize(session, (1400, 900))
    resize(session, (1600, 1000))  # several events in one frame: one rebuild
    session.update(0.0)
    assert session.game == state
    assert session.layout != old_layout
    assert session.layout.window == (1600, 1000)
    assert session.frames.diameter == session.layout.sphere_diameter
    assert len(session.frames) == 0  # cache dropped for the new size
    surface = pygame.Surface(session.layout.window)
    session.draw(surface)


def test_resize_while_spinning_keeps_phases_and_rehovers(session):
    group = largest(session)
    session.set_pointer(session.layout.cell_rect(min(group)).center)
    for _ in range(30):
        session.update(FRAME)
    phases = {cell: sprite.phase for cell, sprite in session.sprites.items()}
    resize(session, (900, 700))
    assert {cell: sprite.phase for cell, sprite in session.sprites.items()} == phases
    # the same screen point now lies over a different cell of the new layout
    pointer = session.pointer
    session.update(FRAME)
    cell = session.layout.cell_at(pointer)
    expected = group_at(session.game.board, cell) if cell is not None else frozenset()
    assert session.hovered == expected


def test_resize_during_a_move_animation(session):
    session.play(min(largest(session)))
    session.update(FRAME)
    assert session.view_phase is not ViewPhase.IDLE
    state = session.game
    resize(session, (2560, 1440))
    assert session.game == state
    surface = pygame.Surface(session.layout.window)
    while session.view_phase is not ViewPhase.IDLE:
        session.draw(surface)
        session.update(FRAME)
    board = session.game.board
    assert len(session.sprites) == board.remaining


def test_resize_below_minimum_is_clamped(session):
    resize(session, (300, 200))
    assert session.layout.window == (457, 487)  # feature 005, FR-013
