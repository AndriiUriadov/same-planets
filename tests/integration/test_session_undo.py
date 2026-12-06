"""Undoing moves in the session: the Z key, the look of the restored field, what clears the history
(feature 007: FR-001 - FR-011; SC-003 - SC-005). Synthetic events, no window."""

import pygame
import pytest

from same_planets.app import Session
from same_planets.core.board import Board, all_groups, group_at
from same_planets.core.engine import group_score, restart, state_from_board
from same_planets.core.types import GameStatus
from same_planets.ui.animation import ViewPhase
from same_planets.ui.i18n import Language

FRAME = 1 / 60


@pytest.fixture(scope="module", autouse=True)
def pygame_headless():
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def session():
    return Session(seed=42, quality="low")


def click(session, pos):
    session.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))


def press(session, key, unicode="", mod=0, scancode=0):
    event = pygame.event.Event(pygame.KEYDOWN, key=key, unicode=unicode, mod=mod, scancode=scancode)
    session.handle_event(event)


def press_z(session, mod=0):
    press(session, pygame.K_z, "z", mod=mod, scancode=pygame.KSCAN_Z)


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


def move(session, group=None):
    """Click a group (the largest by default) and wait for the animation to end."""
    group = group or largest(session)
    click(session, cell_pos(session, min(group)))
    settle(session)


def looks(session):
    """Every planet on screen: cell -> (kind, rotation phase)."""
    return {cell: (s.planet_type, s.phase) for cell, s in session.sprites.items()}


def assert_same_look(session, expected):
    now = looks(session)
    assert now.keys() == expected.keys()
    for cell, (kind, phase) in expected.items():
        assert now[cell][0] is kind
        assert now[cell][1] == pytest.approx(phase, abs=1e-12)


def spin(session, group, frames=20):
    """Hover ``group`` and let it turn for ``frames`` frames."""
    session.set_pointer(cell_pos(session, min(group)))
    for _ in range(frames):
        session.update(FRAME)


def open_menu(session):
    if not session.menu_open:
        click(session, session.layout.menu_button.center)
    assert session.menu_open


def history_in_step(session):
    assert len(session._phases) == session.game.moves


# ---------------------------------------------------------------- the Z key (US1)


def test_z_undoes_the_last_move_at_once(session):  # FR-001, FR-004; SC-003
    before = session.game
    move(session)
    assert session.game.moves == 1
    press_z(session)
    assert session.game is before
    assert session.game.score == 0
    assert session.game.board.remaining == 100
    assert session.view_phase is ViewPhase.IDLE  # no animation
    assert not session.summary_visible
    history_in_step(session)
    session.draw(pygame.Surface(session.layout.window))


def test_planets_come_back_turned_as_before_the_move(session):  # FR-004; SC-003
    first = largest(session)
    spin(session, first, 25)  # the group turns while hovered
    seen = looks(session)
    assert any(phase > 0 for _, phase in seen.values())
    click(session, cell_pos(session, min(first)))
    settle(session)
    spin(session, largest(session), 40)  # other planets turn after the move
    press_z(session)
    assert_same_look(session, seen)
    history_in_step(session)


def test_the_group_under_the_pointer_is_found_at_once(session):  # FR-005
    group = largest(session)
    cell = min(group)
    session.set_pointer(cell_pos(session, cell))
    move(session, group)
    press_z(session)  # no update in between
    assert session.hovered == group_at(session.game.board, cell) == group
    assert session.potential == group_score(len(group))


@pytest.mark.parametrize(
    ("key", "unicode", "mod"),
    [
        (ord("я"), "я", 0),  # Ukrainian layout: the physical Z key
        (pygame.K_z, "Z", pygame.KMOD_LSHIFT),
        (pygame.K_z, "", pygame.KMOD_LCTRL),
        (pygame.K_z, "", pygame.KMOD_LMETA),
    ],
    ids=["ukrainian", "shift", "ctrl", "cmd"],
)
def test_any_layout_and_modifiers(session, key, unicode, mod):  # FR-009; SC-005
    move(session)
    move(session)
    after_one = session.game.previous
    press(session, key, unicode, mod=mod, scancode=pygame.KSCAN_Z)
    assert session.game is after_one  # exactly one move back
    assert session.game.moves == 1


def test_z_types_nothing_into_the_seed_input(session):  # FR-010
    move(session)
    state = session.game
    open_menu(session)
    click(session, session.layout.menu_items["seed_input"].center)
    assert session.seed_input.focused
    press_z(session)
    assert session.game is state
    assert session.seed_input.text == ""
    assert session.menu_open and session.seed_input.focused


def test_z_hides_the_launch_notices():  # feature 005, FR-010
    session = Session(seed=42, quality="low", notices=("seed_cli_invalid",))
    press_z(session)  # nothing to undo yet, but it is the player's first action
    assert session.notices == ()


def test_undo_is_refused_while_a_move_animates(session):  # FR-011; SC-004
    click(session, cell_pos(session, min(largest(session))))
    state = session.game
    assert session.view_phase is not ViewPhase.IDLE
    assert session.undo() is False
    press_z(session)
    assert session.game is state
    settle(session)
    assert session.game is state


# ---------------------------------------------------------------- what keeps and clears the history


def new_game_by_key(session):
    press(session, pygame.K_n, "n", scancode=pygame.KSCAN_N)


def replay_by_key(session):
    press(session, pygame.K_r, "r", scancode=pygame.KSCAN_R)


def seed_typed(session):
    open_menu(session)
    click(session, session.layout.menu_items["seed_input"].center)
    for ch in "123":
        press(session, ord(ch), ch)
    press(session, pygame.K_RETURN)


def other_planet_count(session):
    open_menu(session)
    count = 3 if session.game.planet_count != 3 else 4
    click(session, session.layout.planet_button_rect(count).center)


@pytest.mark.parametrize(
    "action",
    [new_game_by_key, replay_by_key, seed_typed, other_planet_count],
    ids=["new_game", "replay", "seed", "planet_count"],
)
def test_a_new_game_clears_the_history(session, action):  # FR-008
    move(session)
    action(session)
    assert session.game.moves == 0
    history_in_step(session)
    state = session.game
    press_z(session)
    assert session.game is state


def switch_language(session):
    open_menu(session)
    click(session, session.layout.menu_items["language_en"].center)
    assert session.language is Language.EN


def open_and_close_menu(session):
    press(session, pygame.K_ESCAPE)
    press(session, pygame.K_ESCAPE)
    assert not session.menu_open


def resize(session):
    session.resize((457, 487))
    session.update(FRAME)


def same_planet_count(session):
    open_menu(session)
    click(session, session.layout.planet_button_rect(session.game.planet_count).center)


@pytest.mark.parametrize(
    "action",
    [switch_language, open_and_close_menu, resize, same_planet_count],
    ids=["language", "menu", "resize", "same_planet_count"],
)
def test_the_history_survives_other_actions(session, action):  # FR-008
    before = session.game
    move(session)
    action(session)
    if session.menu_open:
        press(session, pygame.K_ESCAPE)
    press_z(session)
    assert session.game is before
    history_in_step(session)


# ---------------------------------------------------------------- several moves back (US2)


def test_back_to_the_initial_board(session):  # FR-002, FR-003
    start = session.game
    for _ in range(4):
        move(session)
    for expected_moves in (3, 2, 1, 0):
        press_z(session)
        assert session.game.moves == expected_moves
        history_in_step(session)
    assert session.game is start
    assert session.game == restart(start)
    assert session.game.score == 0
    press_z(session)
    assert session.game is start
    assert session._phases == []


def test_a_new_move_after_undo(session):  # FR-007
    start = session.game
    move(session)
    after_first = session.game
    move(session)
    press_z(session)
    assert session.game is after_first
    other = next(g for g in all_groups(session.game.board) if g != largest(session))
    move(session, other)
    press_z(session)
    assert session.game is after_first
    press_z(session)
    assert session.game is start


def test_quick_presses_undo_one_move_each(session):  # spec: edge cases
    for _ in range(4):
        move(session)
    after_one = session.game.previous.previous.previous
    for _ in range(3):  # no frame in between
        press_z(session)
    assert session.game is after_one
    assert session.game.moves == 1


def test_every_undo_restores_the_look_before_its_move(session):  # FR-004; SC-003
    seen = []
    for _ in range(3):
        group = largest(session)
        spin(session, group, 15)
        seen.append(looks(session))
        move(session, group)
    for expected in reversed(seen):
        press_z(session)
        assert_same_look(session, expected)


# ---------------------------------------------------------------- the game summary (US3)


def finish(session):
    while session.game.status is GameStatus.IN_PROGRESS:
        move(session)
    assert session.summary_visible


def test_undo_button_takes_back_the_last_move(session):  # FR-006, FR-018
    finish(session)
    before_last = session.game.previous
    click(session, session.layout.summary_buttons["undo"].center)
    assert session.game is before_last
    assert session.game.status is GameStatus.IN_PROGRESS
    assert not session.summary_visible
    history_in_step(session)


def won_in_one_move(session):
    session._begin(state_from_board(Board.from_text("000.......")))
    move(session)
    assert session.game.status is GameStatus.WON
    assert session.game.score == 1 + session.game_config.clear_bonus
    assert session.summary_visible


@pytest.mark.parametrize("how", ["button", "key"])
def test_undoing_a_win_takes_back_the_bonus(session, how):  # FR-006; US3
    won_in_one_move(session)
    if how == "button":
        click(session, session.layout.summary_buttons["undo"].center)
    else:
        press_z(session)
    assert session.game.status is GameStatus.IN_PROGRESS
    assert session.game.score == 0
    assert session.game.board.remaining == 3
    assert not session.summary_visible


@pytest.mark.parametrize("size", [(457, 487), (690, 736), (1350, 1440)])
@pytest.mark.parametrize("language", list(Language))
def test_the_undo_button_is_drawn(size, language):  # FR-018; SC-006
    session = Session(seed=42, size=size, quality="low", language=language)
    won_in_one_move(session)
    surface = pygame.Surface(session.layout.window)
    session.draw(surface)
    button = session.layout.summary_buttons["undo"]
    pixels = pygame.surfarray.array3d(surface)[button.x : button.right, button.y : button.bottom]
    assert pixels.max() >= 150  # the label is drawn


# ---------------------------------------------------------------- the menu item (US4)


def click_undo_item(session):
    open_menu(session)
    click(session, session.layout.menu_items["undo"].center)


def test_menu_item_undoes_and_closes_the_menu(session):  # FR-012, FR-013
    before = session.game
    move(session)
    click_undo_item(session)
    assert session.game is before
    assert not session.menu_open


def test_z_with_the_menu_open(session):  # FR-013
    before = session.game
    move(session)
    open_menu(session)
    press_z(session)
    assert session.game is before
    assert not session.menu_open


def test_nothing_to_undo_keeps_the_menu_open(session):  # FR-003, FR-013
    state = session.game
    click_undo_item(session)
    assert session.game is state
    assert session.menu_open
    press_z(session)
    assert session.game is state
    assert session.menu_open


def test_the_scene_knows_whether_undo_is_possible(session):  # FR-013
    assert session.scene().can_undo is False
    move(session)
    assert session.scene().can_undo is True
    press_z(session)
    assert session.scene().can_undo is False


def brightest_in_undo_item(session):
    surface = pygame.Surface(session.layout.window)
    session.draw(surface)
    item = session.layout.menu_items["undo"]
    pad = max(2, item.h // 6)  # inside the frame: only the label and the key hint
    area = pygame.surfarray.array3d(surface)[
        item.x + pad : item.right - pad, item.y + pad : item.bottom - pad
    ]
    return int(area.max())


@pytest.mark.parametrize("language", list(Language))
def test_the_item_is_dimmed_without_a_move(language):  # FR-013; research R-06
    session = Session(seed=42, quality="low", language=language)
    open_menu(session)
    assert brightest_in_undo_item(session) <= 130  # DISABLED_TEXT, max channel 122
    press(session, pygame.K_ESCAPE)
    move(session)
    open_menu(session)
    assert brightest_in_undo_item(session) >= 190  # PANEL_TEXT, as "New game"
