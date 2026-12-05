"""Soft glow around a sphere of the hovered group (feature 003: FR-006, research R-03).

The glow is a cell-sized RGBA image drawn under the sphere: brightest right at the sphere's
edge, fading outward, transparent under the sphere and on the cell's border. Because it never
reaches past its own cell, a neighbouring planet outside the group is never lit, and because it
lies under the sphere, the sphere's lighting is untouched. NumPy only; no pygame.
"""

from __future__ import annotations

import numpy as np

MIN_WIDTH_PX = 3.0
"""Smallest reach of the glow beyond the sphere's edge, in pixels."""


def glow_rgba(
    cell: int, diameter: int, colour: tuple[int, int, int], max_alpha: int, width: float
) -> np.ndarray:
    """Glow image of shape (cell, cell, 4), dtype uint8.

    ``width`` is the reach beyond the sphere's edge as a fraction of the cell side (at least
    ``MIN_WIDTH_PX`` pixels). The centre is ``cell // 2`` from the cell's corner: that is where
    the renderer puts the centre of an even-diameter sphere, also when the cell is odd.
    """
    radius = diameter / 2
    reach = max(MIN_WIDTH_PX, cell * width)
    coords = np.arange(cell) + 0.5 - cell // 2
    distance = np.hypot(coords[None, :], coords[:, None])

    beyond = (distance - radius) / reach  # 0 at the sphere's edge, 1 where the glow ends
    strength = np.where(beyond < 0, 1.0, np.clip(1.0 - beyond, 0.0, 1.0) ** 2)
    strength[distance < radius - 1] = 0.0  # under the sphere's opaque part: nothing
    alpha = np.rint(max_alpha * strength).astype(np.uint8)
    alpha[0, :] = alpha[-1, :] = alpha[:, 0] = alpha[:, -1] = 0  # the cell's border stays free

    image = np.empty((cell, cell, 4), dtype=np.uint8)
    image[..., :3] = colour
    image[..., 3] = alpha
    return image
