"""Model how many planet types a 10 x 10 board may have so that ~30 % of games can be cleared.

Usage:
    uv run python tools/clearability.py                       # types 3 ... 8, 300 boards each
    uv run python tools/clearability.py --types 5 6 --boards 500 --tries 100 300 1000

Boards are the game's own boards: ``same_planets.core.generator.generate_board(seed,
planet_count=k)`` (feature 002, SC-006). The tool only reads them; the moves are simulated with a
fast copy of the rules that was checked against the game core on 100 full games.

"Can be cleared" is estimated from below: a board counts as clearable if one of up to N
playouts empties it. Playouts use the TabuColor policy (avoid the most frequent type while
other moves exist, otherwise a random group) and stop as soon as some type is down to a single
planet, because such a board can no longer be cleared. Results for several N show whether the
estimate has converged. A plain random playout is reported as a reference for a casual player.

``--nested R`` adds a stronger check on boards the playouts could not clear: R runs of a
level-1 nested Monte Carlo search (at every step each legal move is tried with one TabuColor
playout and the best one is played). It shows how far the playout estimate is from the truth.
"""

from __future__ import annotations

import argparse
import random
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from same_planets.core.generator import generate_board

type Columns = tuple[tuple[int, ...], ...]


def fill(seed: int, kinds: int) -> Columns:
    """The game's initial board for ``seed`` and ``kinds`` planet types, as plain integers."""
    board = generate_board(seed, planet_count=kinds)
    return tuple(tuple(int(kind) for kind in col) for col in board.columns)


def groups(cols: Columns) -> list[tuple[int, list[tuple[int, int]]]]:
    seen: set[tuple[int, int]] = set()
    found = []
    width = len(cols)
    for c, col in enumerate(cols):
        for r, kind in enumerate(col):
            if (c, r) in seen:
                continue
            seen.add((c, r))
            members = [(c, r)]
            stack = [(c, r)]
            while stack:
                x, y = stack.pop()
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if (
                        0 <= nx < width
                        and 0 <= ny < len(cols[nx])
                        and (nx, ny) not in seen
                        and cols[nx][ny] == kind
                    ):
                        seen.add((nx, ny))
                        members.append((nx, ny))
                        stack.append((nx, ny))
            if len(members) > 1:
                found.append((kind, members))
    return found


def remove(cols: Columns, members: list[tuple[int, int]]) -> Columns:
    gone = set(members)
    kept = (tuple(p for r, p in enumerate(col) if (c, r) not in gone) for c, col in enumerate(cols))
    return tuple(col for col in kept if col)  # empty columns close up


def playout(cols: Columns, rng: random.Random, tabu: bool) -> int:
    """Planets left at the end of one playout (0 = cleared)."""
    counts = Counter(k for col in cols for k in col)
    tabu_kind = counts.most_common(1)[0][0] if tabu else -1
    while True:
        if tabu and 1 in counts.values():
            return sum(counts.values())  # a lone planet of some type: cannot be cleared
        options = groups(cols)
        if not options:
            return sum(counts.values())
        preferred = [g for g in options if g[0] != tabu_kind] or options
        kind, members = preferred[int(rng.random() * len(preferred))]
        cols = remove(cols, members)
        counts[kind] -= len(members)
        if counts[kind] == 0:
            del counts[kind]
        if not cols:
            return 0


def nested_clears(cols: Columns, rng: random.Random) -> bool:
    """One level-1 nested Monte Carlo search run; True if it empties the board."""
    while cols:
        options = groups(cols)
        if not options:
            return False
        best_left, best_cols = 101, cols
        for _, members in options:
            after = remove(cols, members)
            if not after:
                return True
            left = playout(after, rng, tabu=True)
            if left == 0:
                return True
            if left < best_left:
                best_left, best_cols = left, after
        cols = best_cols
    return True


def nested_board(task: tuple[int, int, int]) -> bool:
    seed, kinds, runs = task
    cols = fill(seed, kinds)
    return any(nested_clears(cols, random.Random(seed * 7 + run)) for run in range(runs))


def study_board(task: tuple[int, int, int]) -> tuple[int | None, int, int]:
    """(tries needed for a clear or None, planets left by a random player, best left)."""
    seed, kinds, max_tries = task
    cols = fill(seed, kinds)
    casual = playout(cols, random.Random(seed), tabu=False)
    best = 100
    for attempt in range(max_tries):
        left = playout(cols, random.Random(seed * 100_003 + attempt), tabu=True)
        best = min(best, left)
        if left == 0:
            return attempt + 1, casual, 0
    return None, casual, best


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--types", type=int, nargs="+", default=[3, 4, 5, 6, 7, 8])
    parser.add_argument("--boards", type=int, default=300, help="seeds 0 ... boards-1 per k")
    parser.add_argument("--tries", type=int, nargs="+", default=[100, 300, 1000])
    parser.add_argument(
        "--nested", type=int, default=0, metavar="R", help="nested-search runs on unsolved boards"
    )
    args = parser.parse_args(argv)
    budget = max(args.tries)
    header = " | ".join(f"очищено за ≤ {n} спроб" for n in args.tries)
    print(f"| Видів | Полів | {header} | Випадковий гравець очищує | Найкращий залишок, медіана |")
    print("|---|---|" + "---|" * len(args.tries) + "---|---|")
    start = time.perf_counter()
    with ProcessPoolExecutor() as pool:
        for kinds in args.types:
            tasks = [(seed, kinds, budget) for seed in range(args.boards)]
            results = list(pool.map(study_board, tasks, chunksize=4))
            cells = []
            for n in args.tries:
                cleared = sum(1 for tries, _, _ in results if tries is not None and tries <= n)
                cells.append(f"{100 * cleared / args.boards:.1f} %")
            casual = sum(1 for _, left, _ in results if left == 0)
            best = statistics.median(best for _, _, best in results)
            print(
                f"| {kinds} | {args.boards} | {' | '.join(cells)} "
                f"| {100 * casual / args.boards:.1f} % | {best:g} |",
                flush=True,
            )
            if args.nested:
                unsolved = [seed for seed, (tries, _, _) in enumerate(results) if tries is None]
                extra = sum(pool.map(nested_board, [(s, kinds, args.nested) for s in unsolved]))
                total = args.boards - len(unsolved) + extra
                print(
                    f"|   + вкладений пошук ({args.nested} прогонів) на {len(unsolved)} "
                    f"нерозв'язаних | очищено ще {extra} "
                    f"| разом {100 * total / args.boards:.1f} % |",
                    flush=True,
                )
    print(f"\n(seeds 0 – {args.boards - 1}, {time.perf_counter() - start:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
