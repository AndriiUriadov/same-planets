"""All tunable parameters in one place (FR-018).

``GameConfig`` holds the balance parameters used by the deterministic core. ``ViewConfig``
holds presentation parameters approved after the prototype (research.md, T012). This module
imports neither pygame nor numpy.
"""

from __future__ import annotations

from dataclasses import dataclass

SEED_MAX = 4_294_967_295
"""Largest accepted seed; seeds are whole numbers 0 ... SEED_MAX."""

# Planet types on the board (constitution 1.2.0, principle II): the player chooses 3 ... 8, the
# first ones from the Sun are used, 5 by default. Changing these needs the user's approval.
MIN_PLANET_COUNT = 3
MAX_PLANET_COUNT = 8
"""The whole set: Mercury ... Neptune."""
DEFAULT_PLANET_COUNT = 5
"""Chosen from reports/clearability.md: at least 30 % of 10 x 10 boards can be cleared (95 % for
5 types on the game's generator)."""


@dataclass(frozen=True, slots=True)
class GameConfig:
    """Balance parameters (proposed values, adjustable without touching the rules)."""

    score_offset: int = 2
    """Points for a group of N planets: (N - score_offset) ** score_exponent, never negative."""
    score_exponent: int = 2
    clear_bonus: int = 1000
    """One-off bonus for emptying the board (FR-017)."""
    max_generation_attempts: int = 100
    """Uniform random fills tried before the deterministic fallback (FR-006)."""


@dataclass(frozen=True, slots=True)
class QualityProfile:
    positions_per_turn: int
    bilinear: bool


@dataclass(frozen=True, slots=True)
class ViewConfig:
    """Presentation parameters. None of them changes game rules, score or the board."""

    # Rotation (FR-031; feature 006: FR-001 - FR-004, axial tilts in ui/axes.py)
    rotation_period_s: float = 8.0
    view_elevation_deg: float = 18.0
    # Sphere and rings, relative sizes (FR-022, FR-023; feature 003: FR-001, FR-005)
    sphere_fraction: float = 0.92
    """Sphere diameter: the largest even whole number <= cell side x this fraction."""
    ring_inner: float = 1.05
    ring_outer: float = 1.35
    ring_brightness: float = 0.92
    # Saturn's orientation (feature 004: FR-001, FR-003; feature 006: FR-005)
    saturn_tilt_deg: float = -45.0
    """Saturn's axis and rings turned in the screen plane, degrees counter-clockwise; negative: the
    upper end of the axis to the right, like the other planets (a game tilt, not the real 26.7)."""
    saturn_ring_openness: float = 0.4
    """Minor / major axis of the rings' ellipse; Saturn is seen from asin(0.4) = 23.58 deg above."""
    # Soft glow around the spheres of the hovered group, drawn under them (feature 003, FR-006)
    hover_glow_colour: tuple[int, int, int] = (140, 170, 255)
    """Light blue, like the focus frame of the panel controls."""
    hover_glow_alpha: int = 180
    """Largest opacity (0 ... 255), right at the sphere's edge; about 70 %."""
    hover_glow_width: float = 0.12
    """How far the glow reaches beyond the sphere's edge, as a fraction of the cell side."""
    # Fixed lighting in view space: x right, y up, z toward the viewer (FR-025)
    light_direction: tuple[float, float, float] = (0.55, 0.50, 0.67)
    """From the upper right, like the axes lean (feature 006: FR-007)."""
    ambient: float = 0.10
    # Move animation, seconds (FR-033)
    vanish_s: float = 0.18
    fall_s: float = 0.22
    shift_s: float = 0.18
    # Frame timing
    target_fps: int = 60
    max_dt_s: float = 0.25
    # Frame cache budget (research R-06)
    frame_cache_bytes: int = 128 * 1024 * 1024
    # Window, logical pixels (feature 005: field with a status bar, research R-01)
    window_size: tuple[int, int] = (690, 736)
    """Default window: 65 px cells."""
    min_window_size: tuple[int, int] = (457, 487)
    """Smallest window: 43 px cells (FR-013)."""
    window_aspect: tuple[int, int] = (690, 736)
    """Width : height the window keeps when resized (FR-011)."""
    # Start-up calibration (FR-046, research R-08)
    calibration_budget_s: float = 0.005
    calibration_limit_s: float = 0.010
    calibration_diameter: int = 64
    high_threshold_s: float = 0.0005
    """Reference frame at most this long -> HIGH."""
    medium_threshold_s: float = 0.0015
    """Reference frame at most this long -> MEDIUM; slower -> LOW."""
    low: QualityProfile = QualityProfile(positions_per_turn=90, bilinear=False)
    medium: QualityProfile = QualityProfile(positions_per_turn=180, bilinear=False)
    high: QualityProfile = QualityProfile(positions_per_turn=360, bilinear=True)
