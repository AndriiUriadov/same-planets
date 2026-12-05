"""Start-up calibration and quality level choice with a fake clock (FR-046, SC-015)."""

import pytest

from same_planets.config import ViewConfig
from same_planets.ui.quality import QualityLevel, calibrate, forced, level_for, profile_for

VIEW = ViewConfig()


class FakeMachine:
    """Each frame advances a fake clock by the next cost in the list (the last one repeats)."""

    def __init__(self, costs):
        self.now = 0.0
        self.costs = list(costs)
        self.frames = 0

    def clock(self):
        return self.now

    def make_frame(self, index):
        cost = self.costs[min(index, len(self.costs) - 1)]
        self.now += cost
        self.frames += 1


@pytest.mark.parametrize(
    ("cost", "level"),
    [
        (0.0002, QualityLevel.HIGH),
        (0.00049, QualityLevel.HIGH),
        (0.0010, QualityLevel.MEDIUM),
        (0.00149, QualityLevel.MEDIUM),
        (0.0020, QualityLevel.LOW),
    ],
)
def test_level_follows_reference_frame_time(cost, level):
    machine = FakeMachine([cost])
    result = calibrate(machine.make_frame, machine.clock, VIEW)
    assert result.level is level
    assert result.frame_time_s == pytest.approx(cost)
    assert not result.forced


def test_thresholds_come_from_config():
    assert level_for(VIEW.high_threshold_s, VIEW) is QualityLevel.HIGH
    assert level_for(VIEW.medium_threshold_s, VIEW) is QualityLevel.MEDIUM
    assert level_for(VIEW.medium_threshold_s * 1.01, VIEW) is QualityLevel.LOW


@pytest.mark.parametrize("cost", [0.0001, 0.0004, 0.002, 0.0033, 0.004, 0.0049])
def test_calibration_stays_within_hard_limit(cost):  # SC-015
    machine = FakeMachine([cost])
    result = calibrate(machine.make_frame, machine.clock, VIEW)
    assert result.elapsed_s <= VIEW.calibration_limit_s
    assert machine.now == pytest.approx(result.elapsed_s)
    assert machine.frames >= 1


def test_calibration_uses_its_budget_on_fast_machines():
    machine = FakeMachine([0.0002])
    result = calibrate(machine.make_frame, machine.clock, VIEW)
    assert result.elapsed_s >= VIEW.calibration_budget_s
    assert machine.frames >= 20


def test_best_series_wins_over_a_busy_start():
    machine = FakeMachine([0.001] * 3 + [0.0003] * 50)  # busy first series, then fast
    assert calibrate(machine.make_frame, machine.clock, VIEW).level is QualityLevel.HIGH


def test_forced_level_skips_measurement():
    result = forced(QualityLevel.LOW)
    assert result.level is QualityLevel.LOW
    assert result.forced
    assert result.frame_time_s is None
    assert result.elapsed_s == 0.0


def test_profiles():
    assert profile_for(QualityLevel.LOW, VIEW) == VIEW.low
    assert profile_for(QualityLevel.MEDIUM, VIEW) == VIEW.medium
    assert profile_for(QualityLevel.HIGH, VIEW) == VIEW.high
    assert VIEW.low.positions_per_turn < VIEW.medium.positions_per_turn
    assert VIEW.medium.positions_per_turn < VIEW.high.positions_per_turn
