"""Panel controls: buttons and the seed input (FR-005, FR-036, FR-037, FR-044, FR-045).

Pure state and rules; drawing lives in the renderer, key handling in the controller.
"""

from __future__ import annotations

from dataclasses import dataclass

from same_planets.config import SEED_MAX
from same_planets.ui.layout import Point, Rect

SEED_INPUT_MAX = 10
_DIGITS = frozenset("0123456789")


def parse_seed(text: str) -> int | None:
    """The seed written in ``text``: a whole number 0 ... SEED_MAX, else ``None``."""
    if not text or any(ch not in _DIGITS for ch in text):
        return None
    value = int(text)
    return value if value <= SEED_MAX else None


@dataclass(frozen=True, slots=True)
class Button:
    text_id: str
    area: Rect

    def contains(self, point: Point) -> bool:
        return self.area.contains(point)


@dataclass(slots=True)
class SeedInput:
    text: str = ""
    focused: bool = False
    error: str | None = None
    """Text identifier of the message shown when a value was not accepted."""

    def focus(self) -> None:
        self.focused = True
        self.error = None

    def cancel(self) -> None:
        """Esc or a click elsewhere: drop focus, typed text and any error; the game is untouched."""
        self.focused = False
        self.text = ""
        self.error = None

    def type(self, chars: str) -> None:
        if not self.focused:
            return
        for ch in chars:
            if ch in _DIGITS and len(self.text) < SEED_INPUT_MAX:
                self.text += ch
                self.error = None

    def backspace(self) -> None:
        if self.focused and self.text:
            self.text = self.text[:-1]
            self.error = None

    def submit(self) -> int | None:
        """The entered seed, or ``None`` with ``error`` set; on success the field is cleared."""
        value = parse_seed(self.text)
        if value is None:
            self.error = "seed_invalid"
            return None
        self.text = ""
        self.focused = False
        self.error = None
        return value
