"""Measure the balance of the generator and the rules over many automatic games (SC-012).

Usage:
    uv run python tools/balance_report.py --games 1000
    uv run python tools/balance_report.py --games 1000 --planets 8

For each strategy ("random move" and "largest group first") the seeds 0 ... games-1 are played
to the end. Prints a Markdown table. MVP sets no thresholds: the numbers go into the report.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time

from same_planets.config import DEFAULT_PLANET_COUNT, MAX_PLANET_COUNT, MIN_PLANET_COUNT, GameConfig
from same_planets.core.engine import GameState
from same_planets.core.simulate import Strategy, initial_group_count, play_out
from same_planets.core.types import GameStatus

LABELS = {Strategy.RANDOM: "випадковий хід", Strategy.LARGEST_FIRST: "найбільша група першою"}


def measure(games: int, config: GameConfig, planet_count: int = DEFAULT_PLANET_COUNT) -> str:
    groups = [initial_group_count(seed, config, planet_count) for seed in range(games)]
    rows = [
        "| Стратегія | Партій | Початкових груп, середнє (мін – макс) | Повне очищення | "
        "Залишилось планет, середнє | Медіана | Рахунок, середнє | Ходів, середнє |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for strategy in (Strategy.RANDOM, Strategy.LARGEST_FIRST):
        finals: list[GameState] = [
            play_out(seed, config, strategy, strategy_seed=seed, planet_count=planet_count)
            for seed in range(games)
        ]
        won = sum(state.status is GameStatus.WON for state in finals)
        left = [state.board.remaining for state in finals]
        rows.append(
            f"| {LABELS[strategy]} | {games} "
            f"| {statistics.mean(groups):.1f} ({min(groups)} – {max(groups)}) "
            f"| {won} ({100 * won / games:.1f} %) "
            f"| {statistics.mean(left):.1f} | {statistics.median(left):g} "
            f"| {statistics.mean(s.score for s in finals):.1f} "
            f"| {statistics.mean(s.moves for s in finals):.1f} |"
        )
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=1000, help="seeds 0 ... games-1")
    parser.add_argument(
        "--planets",
        type=int,
        default=DEFAULT_PLANET_COUNT,
        choices=range(MIN_PLANET_COUNT, MAX_PLANET_COUNT + 1),
        metavar="K",
        help=f"planet types on the board, {MIN_PLANET_COUNT} ... {MAX_PLANET_COUNT}",
    )
    args = parser.parse_args(argv)
    start = time.perf_counter()
    table = measure(args.games, GameConfig(), args.planets)
    print(f"Видів планет: {args.planets}\n")
    print(table)
    print(f"\n(seeds 0 – {args.games - 1}, {time.perf_counter() - start:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
