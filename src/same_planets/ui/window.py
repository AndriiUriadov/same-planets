"""Keeping the game window in proportion (feature 005: FR-011 – FR-013; research R-02, R-03).

On macOS the window itself is asked to keep a fixed width : height while the user drags an edge
or a corner (``NSWindow.contentAspectRatio``, through ``ctypes`` and the Objective-C runtime —
SDL 2 has no such function). Everywhere, ``proportional_size`` gives the size the window is set
to right after a resize. No pygame here: the caller passes the native window handle.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import sys
from collections.abc import Sequence
from functools import cache


class _NSSize(ctypes.Structure):
    _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]


def proportional_size(
    requested: tuple[int, int],
    previous: tuple[int, int],
    aspect: tuple[int, int],
    minimum: tuple[int, int],
    maximum: tuple[int, int] | None = None,
) -> tuple[int, int]:
    """The window size in proportion ``aspect`` closest to what the user asked for.

    The dimension that changed more, relative to ``previous``, leads and the other follows. A
    request already in proportion (within 1 px) is kept as it is. The result is at least
    ``minimum`` and, if given, fits ``maximum`` (the screen).
    """
    aw, ah = aspect
    width, height = max(requested[0], 1), max(requested[1], 1)
    if abs(round(width * ah / aw) - height) > 1:
        pw, ph = max(previous[0], 1), max(previous[1], 1)
        if abs(width - pw) / pw >= abs(height - ph) / ph:
            height = round(width * ah / aw)
        else:
            width = round(height * aw / ah)
    if width < minimum[0] or height < minimum[1]:
        width = max(minimum[0], -(-minimum[1] * aw // ah))
        height = max(minimum[1], round(width * ah / aw))
    if maximum is not None and (width > maximum[0] or height > maximum[1]):
        width = min(maximum[0], maximum[1] * aw // ah)
        height = round(width * ah / aw)
    return width, height


@cache
def _objc() -> ctypes.CDLL:
    """The Objective-C runtime (macOS only)."""
    path = ctypes.util.find_library("objc")
    if path is None:
        raise OSError("no Objective-C runtime")
    lib = ctypes.cdll.LoadLibrary(path)
    lib.sel_registerName.restype = ctypes.c_void_p
    lib.sel_registerName.argtypes = [ctypes.c_char_p]
    return lib


def _send_size(handle: int, selector: bytes, size: _NSSize) -> None:
    objc = _objc()
    send = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, _NSSize)(("objc_msgSend", objc))
    send(handle, objc.sel_registerName(selector), size)


def _get_size(handle: int, selector: bytes) -> _NSSize:
    objc = _objc()
    get = ctypes.CFUNCTYPE(_NSSize, ctypes.c_void_p, ctypes.c_void_p)(("objc_msgSend", objc))
    return get(handle, objc.sel_registerName(selector))


def lock_aspect(handle: int, aspect: tuple[int, int]) -> bool:
    """Ask the native window to keep ``aspect`` while it is resized by hand; ``True`` if done.

    Only on macOS and with a real window handle; elsewhere (or on any failure) nothing happens
    and the caller relies on ``proportional_size`` after each resize.
    """
    if sys.platform != "darwin" or not handle:
        return False
    try:
        _send_size(handle, b"setContentAspectRatio:", _NSSize(*map(float, aspect)))
    except (OSError, AttributeError, ValueError, TypeError):
        return False
    return content_aspect(handle) == tuple(map(float, aspect))


_NS_FULL_SCREEN = 1 << 14
"""``NSWindowStyleMaskFullScreen``: the window is in macOS full screen (the green button)."""


def needs_correction(
    requested: tuple[int, int], screens: Sequence[tuple[int, int]], full_screen: bool
) -> bool:
    """Whether a resize is to be corrected to the window proportions: not in full screen and not
    when the window takes a whole screen — there the layout centres the field (FR-012)."""
    return not full_screen and tuple(requested) not in {tuple(size) for size in screens}


def in_full_screen(handle: int) -> bool:
    """Whether the native window is in macOS full screen. pygame does not see this mode (its
    ``is_fullscreen`` stays false), so the window style is read; elsewhere ``False``."""
    if sys.platform != "darwin" or not handle:
        return False
    try:
        objc = _objc()
        get = ctypes.CFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p)(
            ("objc_msgSend", objc)
        )
        mask = get(handle, objc.sel_registerName(b"styleMask"))
    except (OSError, AttributeError, ValueError, TypeError):
        return False
    return bool(mask & _NS_FULL_SCREEN)


class FullScreenTransition:
    """The macOS full-screen transition, as the game sees it (FR-012, review of feature 005).

    The window style changes at once when the transition starts, but the window reports its new
    size only when the animation ends (≈ 0.5 – 0.6 s later); meanwhile the system stretches the
    frames of the old size. ``observe`` is true in between, so the planets can be hidden. A time
    limit makes sure they never stay hidden.
    """

    def __init__(self, limit_s: float = 2.0) -> None:
        self.limit_s = limit_s
        self._settled = False
        """Full screen or not, as of the last size the window reported."""
        self._since: float | None = None

    def observe(self, full_screen: bool, now: float) -> bool:
        """Whether a transition is under way, given the window style at time ``now`` (s)."""
        if full_screen == self._settled:
            self._since = None
            return False
        if self._since is None:
            self._since = now
        if now - self._since > self.limit_s:
            self.resized(full_screen)
            return False
        return True

    def resized(self, full_screen: bool) -> None:
        """The window reported its new size: the transition, if any, is over."""
        self._settled = full_screen
        self._since = None


def content_aspect(handle: int) -> tuple[float, float] | None:
    """The proportions the native window keeps (macOS), or ``None`` if unknown."""
    if sys.platform != "darwin" or not handle:
        return None
    try:
        size = _get_size(handle, b"contentAspectRatio")
    except (OSError, AttributeError, ValueError, TypeError):
        return None
    return (size.width, size.height)
