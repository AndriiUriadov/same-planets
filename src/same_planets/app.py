"""Entry point: command line, session and the main loop (contracts/cli.md)."""

from __future__ import annotations

import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import argparse  # noqa: E402
import contextlib  # noqa: E402
import random  # noqa: E402
import sys  # noqa: E402
import warnings  # noqa: E402
from collections.abc import Callable, Sequence  # noqa: E402

import pygame  # noqa: E402

from same_planets import __version__  # noqa: E402
from same_planets.config import (  # noqa: E402
    DEFAULT_PLANET_COUNT,
    MAX_PLANET_COUNT,
    MIN_PLANET_COUNT,
    SEED_MAX,
    GameConfig,
    ViewConfig,
)
from same_planets.core.board import group_at  # noqa: E402
from same_planets.core.engine import (  # noqa: E402
    GameState,
    MoveResult,
    can_undo,
    group_score,
    new_game,
    play,
    restart,
    undo,
)
from same_planets.core.types import Cell, GameStatus, Group, PlanetType  # noqa: E402
from same_planets.ui.animation import (  # noqa: E402
    MoveAnimation,
    Sprites,
    ViewPhase,
    advance_rotation,
    clamp_dt,
    sprites_from_board,
)
from same_planets.ui.assets import AssetError, Fonts, load_ring, load_textures  # noqa: E402
from same_planets.ui.controller import (  # noqa: E402
    ChoosePlanetCount,
    ClickElsewhere,
    CloseMenu,
    Intent,
    MovePointer,
    PlayCell,
    Press,
    Quit,
    Resize,
    SeedBackspace,
    SeedSubmit,
    SeedText,
    ToggleMenu,
    intent_for,
)
from same_planets.ui.frames import FrameCache, reference_frame_maker  # noqa: E402
from same_planets.ui.i18n import DEFAULT_LANGUAGE, Language, text  # noqa: E402
from same_planets.ui.layout import Layout, Point, compute_layout  # noqa: E402
from same_planets.ui.quality import (  # noqa: E402
    Calibration,
    QualityLevel,
    calibrate,
    forced,
    profile_for,
)
from same_planets.ui.renderer import Renderer, Scene  # noqa: E402
from same_planets.ui.widgets import SeedInput, parse_seed  # noqa: E402
from same_planets.ui.window import (  # noqa: E402
    in_full_screen,
    lock_aspect,
    needs_correction,
    proportional_size,
)

QUALITY_CHOICES = ("auto", "low", "medium", "high")


def random_seed() -> int:
    """A fresh seed for a new game; the core itself never reads system randomness."""
    return random.SystemRandom().randint(0, SEED_MAX)


class Session:
    """One running game window: state, layout and input handling, without the OS window.

    Integration tests drive it with synthetic events and an off-screen surface.
    """

    def __init__(
        self,
        seed: int | None = None,
        size: tuple[int, int] | None = None,
        game_config: GameConfig | None = None,
        view: ViewConfig | None = None,
        language: Language = DEFAULT_LANGUAGE,
        quality: str = "auto",
        notices: tuple[str, ...] = (),
        planet_count: int = DEFAULT_PLANET_COUNT,
    ) -> None:
        self.game_config = game_config or GameConfig()
        self.view = view or ViewConfig()
        self.language = language
        self.notices = notices
        """Text identifiers of rejected launch values, shown in the status bar until the player's
        first action (feature 005, FR-010)."""
        self.menu_open = False
        """The menu over the field (feature 005, FR-003)."""
        self.layout: Layout = compute_layout(size or self.view.window_size, self.view)
        self.game: GameState = new_game(
            random_seed() if seed is None else seed, self.game_config, planet_count
        )
        self.running = True
        self.renderer = Renderer(Fonts(), self.view)
        self.seed_input = SeedInput()

        textures = load_textures()
        if quality == "auto":
            maker = reference_frame_maker(textures[PlanetType.EARTH], self.view)
            self.calibration: Calibration = calibrate(maker, view=self.view)
        else:
            self.calibration = forced(QualityLevel(quality))
        profile = profile_for(self.calibration.level, self.view)
        self.frames = FrameCache(textures, profile, self.view, ring=load_ring())
        self.frames.warm_levels()
        self.frames.set_diameter(self.layout.sphere_diameter, self.layout.cell_size)

        self.sprites: Sprites = sprites_from_board(self.game.board)
        self._phases: list[dict[Cell, float]] = []
        """Rotation phases of every planet before each move not undone; as long as the history
        of the game (feature 007: FR-004)."""
        self.animation: MoveAnimation | None = None
        self.pointer: Point | None = None
        self.hovered: Group = frozenset()

    # ------------------------------------------------------------------ input

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            self.notices = ()  # the player's first action hides the launch notices (FR-010)
        locked = self.view_phase is not ViewPhase.IDLE
        intent = intent_for(
            event,
            self.layout,
            self.menu_open,
            self.summary_visible,
            self.seed_input.focused,
            locked,
        )
        if intent is not None:
            self.apply(intent)

    def apply(self, intent: Intent) -> None:
        if isinstance(intent, Quit):
            self.running = False
        elif isinstance(intent, MovePointer):
            self.set_pointer(intent.pos)
        elif isinstance(intent, Resize):
            self.resize(intent.size)
        elif isinstance(intent, ToggleMenu):
            if self.menu_open:
                self.close_menu()
            else:
                self.open_menu()
        elif isinstance(intent, CloseMenu):
            self.close_menu()
        elif isinstance(intent, PlayCell | Press | ChoosePlanetCount | ClickElsewhere):
            self._click(intent)
        elif isinstance(intent, SeedText):
            self.seed_input.type(intent.chars)
        elif isinstance(intent, SeedBackspace):
            self.seed_input.backspace()
        elif isinstance(intent, SeedSubmit):
            self.submit_seed()

    def open_menu(self) -> None:
        self.menu_open = True
        self.hovered = frozenset()

    def close_menu(self) -> None:
        """Close the menu; unfinished seed typing is dropped (feature 005, FR-004)."""
        self.menu_open = False
        self.seed_input.cancel()

    def _click(self, intent: PlayCell | Press | ChoosePlanetCount | ClickElsewhere) -> None:
        on_input = isinstance(intent, Press) and intent.control == "seed_input"
        if self.seed_input.focused and not on_input:
            self.seed_input.cancel()  # a click elsewhere closes the input
        if isinstance(intent, PlayCell):
            self.play(intent.cell)
        elif isinstance(intent, ChoosePlanetCount):
            if intent.count != self.game.planet_count:
                self.choose_planet_count(intent.count)
                self.close_menu()
        elif isinstance(intent, Press):
            control = intent.control
            if control in ("new_game", "summary_new_game"):
                self.start_new_game()
                self.close_menu()
            elif control in ("replay", "summary_replay"):
                self.replay()
                self.close_menu()
            elif control in ("undo", "summary_undo"):
                if self.undo():  # nothing to undo: the menu stays open (feature 007, FR-013)
                    self.close_menu()
            elif control == "language_uk":
                self.language = Language.UK
            elif control == "language_en":
                self.language = Language.EN
            elif control == "seed_input":
                self.seed_input.focus()

    def resize(self, size: tuple[int, int]) -> None:
        """New window size (raised to the minimum). The layout changes at once; sphere maps and
        rings are rebuilt (and cached frames dropped) once per frame in ``update``, however many
        resize events arrived. The game, the animation and the rotation phases are kept."""
        self.layout = compute_layout(size, self.view)

    def _sync_frames(self) -> None:
        self.frames.set_diameter(self.layout.sphere_diameter, self.layout.cell_size)

    def set_pointer(self, pos: Point | None) -> None:
        """Mouse position in window pixels, or ``None`` if the mouse is not over the window."""
        self.pointer = pos

    # ------------------------------------------------------------------ game actions

    @property
    def view_phase(self) -> ViewPhase:
        return ViewPhase.IDLE if self.animation is None else self.animation.phase

    def play(self, cell: Cell) -> MoveResult | None:
        """Exactly one core move per valid click; ``None`` if the click was not a move.

        The game state changes at once; the animation only shows the change (FR-034). While it
        runs, further moves are refused (FR-014).
        """
        if self.animation is not None:
            return None
        result = play(self.game, cell, self.game_config)
        if result is not None:
            self._phases.append({c: sprite.phase for c, sprite in self.sprites.items()})
            self.game = result.state
            self.animation = MoveAnimation(self.sprites, result, self.view)
            self.hovered = frozenset()  # found again once the board has settled (FR-013)
        return result

    @property
    def can_undo(self) -> bool:
        """Whether there is a move to undo (feature 007: FR-003, FR-013)."""
        return can_undo(self.game)

    def undo(self) -> bool:
        """Take back the last move at once, without an animation: the game state from the core,
        every planet in its place and turned as before the move, the hovered group found again.
        ``False`` while a move animates or with nothing to undo (feature 007: FR-001 - FR-005,
        FR-011)."""
        previous = undo(self.game) if self.animation is None else None
        if previous is None:
            return False
        phases = self._phases.pop() if self._phases else {}
        self.game = previous
        self.sprites = sprites_from_board(previous.board)
        for cell, sprite in self.sprites.items():
            sprite.phase = phases.get(cell, 0.0)
        self._refresh_hover()
        return True

    def _begin(self, game: GameState) -> None:
        self.game = game
        self._phases = []
        self.sprites = sprites_from_board(game.board)
        self.animation = None
        self.hovered = frozenset()
        self.notices = ()

    def start_new_game(self, seed: int | None = None) -> None:
        """New game with ``seed`` or a fresh random one, keeping the planet count (FR-036;
        feature 002, FR-009)."""
        seed = random_seed() if seed is None else seed
        self._begin(new_game(seed, self.game_config, self.game.planet_count))

    def choose_planet_count(self, count: int) -> None:
        """A different count starts a new game with the same seed; the same count does nothing
        (feature 002, FR-004, FR-005)."""
        if count != self.game.planet_count:
            self._begin(new_game(self.game.seed, self.game_config, count))

    def replay(self) -> None:
        """The initial board of the current game, score 0 (FR-037)."""
        self._begin(restart(self.game))

    def submit_seed(self) -> None:
        """An accepted seed starts its board and closes the menu; a rejected one shows a message
        under the input and keeps the game and the menu (FR-045; feature 005, FR-004)."""
        seed = self.seed_input.submit()
        if seed is not None:
            self.start_new_game(seed)
            self.close_menu()

    # ------------------------------------------------------------------ frame

    def update(self, dt: float) -> None:
        """Advance time-based state by ``dt`` seconds."""
        self._sync_frames()
        dt = clamp_dt(dt, self.view)
        if self.animation is not None:
            self.animation.advance(dt)
            if not self.animation.done:
                self.hovered = frozenset()  # no rotation or highlight while a move plays
                return
            self.sprites = self.animation.final_sprites
            self.animation = None
        self._refresh_hover()
        advance_rotation(self.sprites, self.hovered, dt, self.view)

    def _refresh_hover(self) -> None:
        if self.menu_open:  # nothing under the menu is highlighted or spun (FR-006)
            self.hovered = frozenset()
            return
        cell = self.layout.cell_at(self.pointer) if self.pointer is not None else None
        self.hovered = group_at(self.game.board, cell) if cell is not None else frozenset()

    @property
    def potential(self) -> int | None:
        return group_score(len(self.hovered), self.game_config) if self.hovered else None

    @property
    def summary_visible(self) -> bool:
        """Game over, shown only after the last move has finished animating (FR-021)."""
        return self.game.status is not GameStatus.IN_PROGRESS and self.animation is None

    def scene(self) -> Scene:
        won = self.game.status is GameStatus.WON
        return Scene(
            layout=self.layout,
            language=self.language,
            board=self.game.board,
            score=self.game.score,
            seed=self.game.seed,
            status=self.game.status,
            clear_bonus=self.game_config.clear_bonus if won else 0,
            sprites=(
                tuple(self.sprites.values())
                if self.animation is None
                else tuple(self.animation.sprites_now())
            ),
            hovered=self.hovered,
            potential=self.potential,
            frames=self.frames,
            seed_text=self.seed_input.text,
            seed_focused=self.seed_input.focused,
            notices=self.notices,
            seed_error=self.seed_input.error,
            show_summary=self.summary_visible,
            planet_count=self.game.planet_count,
            menu_open=self.menu_open,
            can_undo=self.can_undo,
        )

    def draw(self, surface: pygame.Surface) -> None:
        self._sync_frames()
        self.renderer.draw(surface, self.scene())


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="same-planets",
        description="Same Planets: remove groups of identical planets.",
    )
    parser.add_argument(
        "--seed",
        metavar="N",
        help=f"whole number 0 ... {SEED_MAX}: start with the board for this seed",
    )
    parser.add_argument(
        "--planets",
        metavar="K",
        help=(
            f"planet types on the board, {MIN_PLANET_COUNT} ... {MAX_PLANET_COUNT} "
            f"(the first from the Sun); default {DEFAULT_PLANET_COUNT}"
        ),
    )
    parser.add_argument(
        "--quality",
        choices=QUALITY_CHOICES,
        default="auto",
        help="auto: measured at start-up; other values force a level (diagnostics)",
    )
    parser.add_argument(
        "--fps-report",
        action="store_true",
        help="print frame-rate statistics after the window is closed",
    )
    parser.add_argument("--version", action="version", version=f"same-planets {__version__}")
    return parser.parse_args(argv)


def parse_planet_count(value: str) -> int | None:
    """The planet count written in ``value``: a whole number 3 ... 8, else ``None``."""
    if not value.isdigit() or not value.isascii():
        return None
    count = int(value)
    return count if MIN_PLANET_COUNT <= count <= MAX_PLANET_COUNT else None


def start_session(args: argparse.Namespace) -> Session:
    """Session for the parsed command line. A rejected ``--seed`` falls back to a random seed and
    a rejected ``--planets`` to the default count; each adds a notice in the window and a line on
    stderr (contracts/cli.md; feature 002 contracts/cli.md)."""
    seed: int | None = None
    planet_count = DEFAULT_PLANET_COUNT
    notices: list[str] = []
    if args.seed is not None:
        seed = parse_seed(args.seed)
        if seed is None:
            notices.append("seed_cli_invalid")
    if args.planets is not None:
        parsed = parse_planet_count(args.planets)
        if parsed is None:
            notices.append("planets_cli_invalid")
        else:
            planet_count = parsed
    for notice in notices:
        print(f"same-planets: {text(DEFAULT_LANGUAGE, notice)}", file=sys.stderr)
    return Session(
        seed=seed, quality=args.quality, notices=tuple(notices), planet_count=planet_count
    )


def _game_window() -> pygame.Window | None:
    """The OS window of the display module. The bridge is marked deprecated; without it (older
    pygame) the session still clamps the layout and the main loop enforces the minimum size."""
    with warnings.catch_warnings(), contextlib.suppress(AttributeError, pygame.error):
        warnings.simplefilter("ignore", DeprecationWarning)
        return pygame.Window.from_display_module()
    return None


def _open_window(view: ViewConfig) -> pygame.Surface:
    screen = pygame.display.set_mode(view.window_size, pygame.RESIZABLE)
    pygame.display.set_caption("Same Planets")
    window = _game_window()
    if window is not None:
        window.minimum_size = view.min_window_size
        lock_aspect(window.handle, view.window_aspect)  # macOS: proportions while dragging
    return screen


def _keep_in_proportion(event: pygame.event.Event, session: Session) -> pygame.event.Event:
    """A resize event, corrected to the window proportions; the window is set to that size
    (feature 005, FR-011). Full screen — pygame's or macOS's own, which pygame does not see — and
    a window as large as the screen are left alone: the layout centres the field (FR-012)."""
    if event.type != pygame.VIDEORESIZE:
        return event
    window = _game_window()
    screens = pygame.display.get_desktop_sizes()
    full_screen = pygame.display.is_fullscreen() or (
        window is not None and in_full_screen(window.handle)
    )
    if not needs_correction((event.w, event.h), screens, full_screen):
        return event
    view = session.view
    size = proportional_size(
        (event.w, event.h),
        session.layout.window,
        view.window_aspect,
        view.min_window_size,
        screens[0] if screens else None,
    )
    if size == (event.w, event.h) or window is None:
        return event
    window.size = size
    return pygame.event.Event(pygame.VIDEORESIZE, size=size, w=size[0], h=size[1])


class FrameStats:
    """Frame-to-frame times for ``--fps-report`` (SC-007)."""

    def __init__(self) -> None:
        self.times: list[float] = []

    def add(self, seconds: float) -> None:
        if seconds > 0:
            self.times.append(seconds)

    def report(self, calibration: Calibration) -> str:
        """The block printed after exit, in the format of contracts/cli.md."""
        times = self.times
        total = sum(times)
        avg_fps = len(times) / total if total else 0.0
        slowest = sorted(times, reverse=True)[: max(1, len(times) // 100)] if times else []
        p1_low = len(slowest) / sum(slowest) if slowest else 0.0
        mode = "forced" if calibration.forced else "auto"
        return "\n".join(
            [
                f"quality: {calibration.level.value} ({mode})",
                f"calibration_ms: {calibration.elapsed_s * 1000:.2f}",
                f"frames: {len(times)}",
                f"avg_fps: {avg_fps:.1f}",
                f"p1_low_fps: {p1_low:.1f}",
                f"max_frame_ms: {max(times, default=0.0) * 1000:.1f}",
            ]
        )


type Driver = Callable[[Session, int], None]
"""Test and benchmark hook: called every frame after real input, before the update."""


def main(
    argv: Sequence[str] | None = None,
    *,
    max_frames: int | None = None,
    driver: Driver | None = None,
) -> int:
    """Run the game. ``max_frames`` and ``driver`` are for tests and tools, not the CLI."""
    args = parse_args(argv)
    pygame.init()
    screen = _open_window(ViewConfig())
    try:
        session = start_session(args)
    except AssetError as error:
        print(f"same-planets: {error}", file=sys.stderr)
        pygame.quit()
        return 1
    stats = FrameStats()
    clock = pygame.time.Clock()
    clock.tick()
    frame = 0
    while session.running:
        dt = clock.tick(session.view.target_fps) / 1000.0
        if frame:
            stats.add(dt)
        for event in pygame.event.get():
            session.handle_event(_keep_in_proportion(event, session))
        session.set_pointer(pygame.mouse.get_pos() if pygame.mouse.get_focused() else None)
        if driver is not None:
            driver(session, frame)
        session.update(dt)
        screen = pygame.display.get_surface()
        if screen.get_size() != session.layout.window:  # below the minimum: enforce it
            screen = pygame.display.set_mode(session.layout.window, pygame.RESIZABLE)
        session.draw(screen)
        pygame.display.flip()
        frame += 1
        if max_frames is not None and frame >= max_frames:
            session.running = False
    pygame.quit()
    if args.fps_report:
        print(stats.report(session.calibration))
    return 0


if __name__ == "__main__":
    sys.exit(main())
