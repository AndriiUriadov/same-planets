"""--fps-report output format (contracts/cli.md; SC-007, SC-015)."""

import re

from same_planets.app import FrameStats, main
from same_planets.ui.quality import Calibration, QualityLevel

PATTERN = (
    r"quality: (low|medium|high) \((auto|forced)\)\n"
    r"calibration_ms: \d+\.\d{2}\n"
    r"frames: \d+\n"
    r"avg_fps: \d+\.\d\n"
    r"p1_low_fps: \d+\.\d\n"
    r"max_frame_ms: \d+\.\d"
)


def test_report_numbers():
    stats = FrameStats()
    for _ in range(99):
        stats.add(1 / 60)
    stats.add(0.05)  # one slow frame: the slowest 1 %
    report = stats.report(Calibration(QualityLevel.HIGH, 0.0002, 0.0051, False))
    assert re.fullmatch(PATTERN, report)
    values = dict(line.split(": ", 1) for line in report.splitlines())
    assert values["quality"] == "high (auto)"
    assert values["calibration_ms"] == "5.10"
    assert values["frames"] == "100"
    assert values["p1_low_fps"] == "20.0"
    assert values["max_frame_ms"] == "50.0"
    assert 55 < float(values["avg_fps"]) < 60


def test_report_for_forced_level_and_no_frames():
    report = FrameStats().report(Calibration(QualityLevel.LOW, None, 0.0, True))
    assert re.fullmatch(PATTERN, report)
    assert report.startswith("quality: low (forced)\ncalibration_ms: 0.00\nframes: 0")


def test_main_prints_the_report_after_exit(capsys):
    seen = []
    assert (
        main(
            ["--seed", "42", "--quality", "low", "--fps-report"],
            max_frames=12,
            driver=lambda session, frame: seen.append(frame),
        )
        == 0
    )
    out = capsys.readouterr().out.strip()
    assert re.fullmatch(PATTERN, out), out
    assert "frames: 11" in out
    assert seen == list(range(12))


def test_main_prints_nothing_without_the_flag(capsys):
    assert main(["--seed", "1", "--quality", "low"], max_frames=3) == 0
    assert capsys.readouterr().out == ""
