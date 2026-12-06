"""Input during the move animation (FR-013 - FR-015, FR-021; SC-004, A13)."""

import pygame
import pytest

from same_planets.app import Session
from same_planets.core.board import all_groups, group_at
from same_planets.core.engine import play
from same_planets.core.types import Cell, GameStatus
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


def click(session, pos):
    session.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))


def cell_pos(session, cell):
    return session.layout.cell_rect(cell).center


def largest(session):
    return max(all_groups(session.game.board), key=len)


def settle(session):
    for _ in range(600):
        if session.view_phase is ViewPhase.IDLE:
            return
        session.update(FRAME)
    raise AssertionError("animation did not finish")


def test_twenty_fast_clicks_make_exactly_one_move(session):  # SC-004, A13
    before = session.game
    target = min(largest(session))
    expected = play(before, target)
    assert expected is not None
    click(session, cell_pos(session, target))
    assert session.view_phase is ViewPhase.VANISH
    for i in range(20):
        some_group = all_groups(session.game.board)[i % len(all_groups(session.game.board))]
        click(session, cell_pos(session, min(some_group)))
        session.update(FRAME / 4)
    settle(session)
    assert session.game == expected.state
    assert session.game.moves == 1


@pytest.mark.parametrize(
    "control",
    ["new_game", "replay", "undo", "language_en", "seed_input", "menu", "key_n", "key_r", "key_z"],
)
def test_controls_are_ignored_while_animating(session, control):  # FR-014; feature 005, FR-009
    click(session, cell_pos(session, min(largest(session))))
    state, language = session.game, session.language
    if control == "menu":
        click(session, session.layout.menu_button.center)  # a click: ignored, menu stays closed
        assert not session.menu_open
    elif control in ("key_n", "key_r", "key_z"):
        letter = control[-1]
        event = pygame.event.Event(pygame.KEYDOWN, key=ord(letter), unicode=letter, mod=0)
        session.handle_event(event)
    else:
        session.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0)
        )
        assert session.menu_open  # Esc still opens the menu during the animation
        click(session, session.layout.menu_items[control].center)
    for ch in "123":
        session.handle_event(pygame.event.Event(pygame.KEYDOWN, key=ord(ch), unicode=ch, mod=0))
    session.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="", mod=0))
    assert session.game == state
    assert session.language is language
    assert not session.seed_input.focused
    settle(session)
    assert session.game == state


def test_z_during_the_animation_is_not_done_later(session):  # feature 007: FR-011; SC-004
    before = session.game
    click(session, cell_pos(session, min(largest(session))))
    after = session.game
    assert session.view_phase is not ViewPhase.IDLE
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_z, unicode="z", mod=0)
    session.handle_event(event)
    settle(session)
    assert session.game is after
    assert session.game.moves == 1
    session.handle_event(event)  # only a new press after the animation undoes the move
    assert session.game is before


def test_quit_works_during_the_animation(session):  # FR-015
    click(session, cell_pos(session, min(largest(session))))
    assert session.view_phase is not ViewPhase.IDLE
    session.handle_event(pygame.event.Event(pygame.QUIT))
    assert not session.running


def test_rotation_paused_and_group_found_again_afterwards(session):  # FR-013
    group = largest(session)
    pointer = cell_pos(session, min(group))
    session.set_pointer(pointer)
    session.update(FRAME)
    click(session, pointer)
    phases = {id(s): s.phase for s in session.sprites.values()}
    for _ in range(10):  # 10 short steps: the animation is still running
        session.update(FRAME / 10)
        assert session.view_phase is not ViewPhase.IDLE
        assert session.hovered == frozenset()
        assert session.potential is None
    assert {id(s): s.phase for s in session.sprites.values()} == phases
    settle(session)
    session.update(FRAME)  # pointer has not moved
    cell = session.layout.cell_at(pointer)
    assert session.hovered == group_at(session.game.board, cell)


def test_summary_waits_for_the_last_animation(session):  # FR-021
    while True:
        groups = all_groups(session.game.board)
        click(session, cell_pos(session, min(max(groups, key=len))))
        if session.game.status is not GameStatus.IN_PROGRESS:
            break
        settle(session)
    assert session.view_phase is not ViewPhase.IDLE
    assert not session.summary_visible
    surface = pygame.Surface(session.layout.window)
    session.draw(surface)  # mid-animation frame draws fine
    settle(session)
    assert session.summary_visible


def test_frames_mid_phase_draw_without_errors(session):
    surface = pygame.Surface(session.layout.window)
    click(session, cell_pos(session, min(largest(session))))
    seen = set()
    while session.view_phase is not ViewPhase.IDLE:
        seen.add(session.view_phase)
        session.draw(surface)
        session.update(FRAME)
    assert ViewPhase.VANISH in seen


def test_sprites_match_board_after_every_animation(session):
    for _ in range(5):
        click(session, cell_pos(session, min(largest(session))))
        settle(session)
        board = session.game.board
        assert set(session.sprites) == {
            Cell(c, r) for c, col in enumerate(board.columns) for r in range(len(col))
        }
        for cell, sprite in session.sprites.items():
            assert sprite.planet_type == board.planet_at(cell)
            assert sprite.offset == (0.0, 0.0)
