# Same Planets

> A demo project for the author's training course *Dramatic Pythonology*
> («Драматична пайтонологія»). Course and game by Andrii Uriadov. The game was built with
> Spec-Driven Development — see "How the game was made".

A desktop puzzle game in the spirit of Same GNOME: a 10 × 10 board is filled with planets of the
Solar System — three to eight types, chosen by the player (five by default). Click a group of
identical adjacent planets (vertically or horizontally, at least two) — the group disappears, the
planets above it fall down, and empty columns shift to the left.
Hover over a group and its planets spin as 3D spheres about their real tilted axes (see "Planet
rotation") and show how many points the move will give.

![Hovering a group of Earths makes them spin; a click removes the group and the planets above fall](docs/demo.webp)

- A group of N planets gives (N − 2)² points; clearing the whole board gives a one-time bonus
  of 1000.
- The game is won when the board is empty and ends when no groups are left.
- **Number of planet types** — 3 to 8; the planets closest to the Sun are used (3 — Mercury,
  Venus, Earth; 5, the default, — up to Jupiter; 8 — all of them). Saturn with its tilted rings
  appears from 6 types (`--planets 6` or the "6" button in the menu). A board is fully defined by
  the pair "seed + number of types".
- **Not every board can be cleared completely.** With 8 types a full clear is practically
  impossible; with 5 types a computer search cleared 95 % of the game's generated boards, with
  6 — 37 % (`tools/clearability.py`). Finding a solution is not easy: from 4 types up, random
  play does not clear the board.

## Requirements

- Python 3.12 or newer.
- [uv](https://docs.astral.sh/uv/).
- Network access is needed only to install dependencies; the game works offline.

## Installation

```bash
uv sync
```

## Running

```bash
uv run same-planets
uv run same-planets --seed 42          # reproducible board for seed 0 … 4294967295
uv run same-planets --planets 4        # number of planet types 3 … 8 (default 5)
uv run same-planets --seed 42 --planets 8   # the version 0.1.0 board for seed 42
uv run same-planets --fps-report       # prints smoothness statistics on exit
uv run same-planets --quality low      # force a quality level: low, medium, high
uv run same-planets --version
python -m same_planets                 # the same, with the environment activated
```

Without `--quality` the game measures the computer's speed in a few milliseconds at startup and
picks the image quality level itself. The level affects only smoothness and detail, not the
rotation speed or the rules.

## Controls

The window shows the board and the status bar below it: score, planets left, points for the
hovered group, and the ☰ menu button. Everything else is in the menu, which opens over the board.
The interface starts in Ukrainian; switch to English in the menu.

| Action | Result |
|--------|--------|
| Hover over a group | the group's planets spin and glow; the status bar shows the points for the move |
| Left-click a group | make the move |
| ☰ or Esc | open or close the menu; a click outside the menu also closes it |
| N | new game: a new random board with the same number of types |
| R | replay: the same board from the start, score 0 |
| Z | undo: each press takes one more move back, down to the starting board; the score is restored |
| Menu: "New game", "Replay this board" | the same as N and R |
| Menu: "Undo move" | the same as Z; dimmed when there is nothing to undo |
| Menu: seed field, digits, Enter | a new game with this seed |
| Menu: "Planets on board", buttons 3 … 8 | a new game with the same seed and the chosen number of types |
| Menu: "Українська" / "English" | interface language |
| End of game | the summary has "New game", "Replay" and "Undo" buttons |
| Resizing the window | the window keeps its proportions (690 × 736 by default, 457 × 487 at least); on macOS also while dragging |

While a move is animating, clicks and keys are ignored except Esc (menu); the window can always
be closed.

## Planet rotation

Each planet spins about its own axis, tilted by the real angle — the axial tilt (obliquity), the
angle between the axis and the perpendicular to the orbital plane. The game assumes all orbits lie
in one plane, which we view slightly from above (18°); all axes lean the same way — the top end to
the right. Light comes from the upper right.

| Planet | Axial tilt | Rotation |
|--------|------------|----------|
| Mercury | 0.034° | prograde |
| Venus | 177.4° | retrograde |
| Earth | 23.4° | prograde |
| Mars | 25.2° | prograde |
| Jupiter | 3.1° | prograde |
| Saturn | 26.7° (45° in the game) | prograde |
| Uranus | 97.8° | retrograde |
| Neptune | 28.3° | prograde |

- An angle above 90° means retrograde rotation. Venus is effectively upside down: its north pole
  is at the top, yet it spins the other way from Earth. Uranus lies on its side: the north pole is
  on the left, and the surface on the visible side moves from top to bottom.
- The rotation speed is a game speed, the same for all planets (one turn in 8 s). The real
  periods — from 10 hours for Jupiter to 243 days for Venus — are not reproduced, otherwise Venus
  would not visibly turn at all.
- Saturn is the exception: its axis is tilted by 45° rather than 26.7°, so that the rings are
  clearly visible.
- Mercury and Jupiter stand almost upright — their tilts really are small.

Source of the angles: [NASA Planetary Fact Sheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/).

## How the game was made

The game was built with Spec-Driven Development, using GitHub Spec Kit. Every version went through
the same steps:

1. **Specification** — what changes for the player and why: scenarios, requirements, success
   criteria.
2. **Plan** — how to do it in code, which decisions were made and why.
3. **Task list.**
4. **Implementation**: tests first, then code; after each stage, all tests and static analysis.
5. **Acceptance**: every success criterion is checked, including measured smoothness.

No code is written until the specification and the plan are approved. The game core
(`src/same_planets/core/`) does not depend on the display (`src/same_planets/ui/`) and has at
least 95 % test coverage. Markers such as `FR-018` in code comments are requirement numbers from
the specifications. The specification documents themselves are not part of this repository.

Each Git tag is a finished step: its own specification, tests and checks. To run an earlier
version: `git checkout v0.4.0`, then `uv run same-planets`; to return — `git checkout main`.

## Checks

```bash
uv run pytest                                              # all tests
uv run pytest --cov=same_planets.core --cov-fail-under=95  # core coverage
uv run ruff check .                                        # static analysis
uv run ruff format --check .                               # formatting
```

## Tools

```bash
uv run python tools/balance_report.py --games 1000 --planets 6   # balance: groups, clears, leftovers
uv run python tools/clearability.py                  # how many planet types give solvable boards
uv run python tools/contact_sheet.py                  # "8 planets × 8 phases" sheet in reports/
uv run python tools/fps_benchmark.py                  # smoothness in a real window
uv run python tools/fps_benchmark.py --size 1350 1440 # the same in a large window
uv run python tools/prepare_textures.py --reuse mercury venus earth mars jupiter saturn uranus neptune saturn_ring
```

`tools/play_offline.py` plays a scripted game for an offline check.
`prototypes/sphere_rotation.py` is a prototype of the Earth and Saturn rotation.

## Assets and credits

Game and code by Andrii Uriadov.
Planet textures — Solar System Scope (<https://www.solarsystemscope.com/textures/>), licensed
under CC BY 4.0; resized, with subtle details of our own added to the Saturn, Uranus and Neptune
maps. Fonts — DejaVu Sans (Bitstream Vera license / public domain). The full list of files,
sources, licenses and changes is in [ASSETS.md](ASSETS.md).

## License

Code — [MIT](LICENSE). The planet textures and fonts have their own licenses — see
[ASSETS.md](ASSETS.md).

## Platforms

Target OS: macOS, Linux, Windows.
