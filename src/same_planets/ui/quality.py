"""Start-up speed measurement and the session quality level (FR-046 - FR-048, research R-08).

The level only changes how smooth and detailed the spheres are, never the rotation speed or
the move timings (FR-047). The frame maker and the clock are passed in, so the choice can be
tested with a fake clock. No pygame here.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from same_planets.config import QualityProfile, ViewConfig

_DEFAULT_VIEW = ViewConfig()
_SERIES_LENGTH = 3


class QualityLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True, slots=True)
class Calibration:
    level: QualityLevel
    frame_time_s: float | None
    """Best measured time of one reference frame; ``None`` if the level was forced."""
    elapsed_s: float
    forced: bool


def profile_for(level: QualityLevel, view: ViewConfig = _DEFAULT_VIEW) -> QualityProfile:
    return {QualityLevel.LOW: view.low, QualityLevel.MEDIUM: view.medium}.get(level, view.high)


def level_for(frame_time_s: float, view: ViewConfig = _DEFAULT_VIEW) -> QualityLevel:
    if frame_time_s <= view.high_threshold_s:
        return QualityLevel.HIGH
    if frame_time_s <= view.medium_threshold_s:
        return QualityLevel.MEDIUM
    return QualityLevel.LOW


def forced(level: QualityLevel) -> Calibration:
    """A level chosen on the command line; nothing is measured."""
    return Calibration(level, None, 0.0, True)


def calibrate(
    make_frame: Callable[[int], object],
    clock: Callable[[], float] = time.perf_counter,
    view: ViewConfig = _DEFAULT_VIEW,
) -> Calibration:
    """Time reference frames in short series within the budget; the best series decides.

    A new frame is not started once the budget is used up, or if it would likely cross the
    hard limit. At least one frame is always measured.
    """
    start = clock()
    best = math.inf
    last = 0.0
    series_time = 0.0
    series_count = 0
    index = 0
    while True:
        elapsed = clock() - start
        if index and (
            elapsed >= view.calibration_budget_s or elapsed + last > view.calibration_limit_s
        ):
            break
        t0 = clock()
        make_frame(index)
        last = clock() - t0
        index += 1
        series_time += last
        series_count += 1
        if series_count == _SERIES_LENGTH:
            best = min(best, series_time / series_count)
            series_time, series_count = 0.0, 0
    if series_count:
        best = min(best, series_time / series_count)
    return Calibration(level_for(best, view), best, clock() - start, False)
