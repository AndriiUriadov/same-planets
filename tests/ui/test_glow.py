"""Soft glow around the hovered group's spheres: inside the cell only, nothing under the sphere,
fading outward (feature 003, FR-006, research R-03)."""

import numpy as np
import pytest

from same_planets.config import ViewConfig
from same_planets.ui.glow import glow_rgba

VIEW = ViewConfig()
# (cell, sphere diameter): smallest, typical and largest window, and a round test size
SIZES = [(43, 38), (65, 58), (100, 92), (135, 124)]


def glow(cell, diameter):
    return glow_rgba(
        cell, diameter, VIEW.hover_glow_colour, VIEW.hover_glow_alpha, VIEW.hover_glow_width
    )


def distances(cell):
    """Distance of every pixel centre from the sphere centre, shape (cell, cell).

    The renderer centres an even-diameter sphere at ``cell // 2`` from the cell's corner (half a
    pixel off the middle when the cell is odd); the glow must share that centre.
    """
    coords = np.arange(cell) + 0.5 - cell // 2
    return np.hypot(coords[None, :], coords[:, None])


def border_mask(cell):
    mask = np.zeros((cell, cell), dtype=bool)
    mask[0, :] = mask[-1, :] = mask[:, 0] = mask[:, -1] = True
    return mask


@pytest.mark.parametrize(("cell", "diameter"), SIZES)
def test_shape_and_type(cell, diameter):
    image = glow(cell, diameter)
    assert image.shape == (cell, cell, 4)
    assert image.dtype == np.uint8


@pytest.mark.parametrize(("cell", "diameter"), SIZES)
def test_nothing_on_the_cell_border(cell, diameter):
    alpha = glow(cell, diameter)[..., 3]
    assert alpha[border_mask(cell)].max() == 0  # the grid lines stay visible


@pytest.mark.parametrize(("cell", "diameter"), SIZES)
def test_nothing_under_the_sphere(cell, diameter):
    alpha = glow(cell, diameter)[..., 3]
    assert alpha[distances(cell) < diameter / 2 - 1].max() == 0


@pytest.mark.parametrize(("cell", "diameter"), SIZES)
def test_visible_next_to_the_sphere(cell, diameter):
    alpha = glow(cell, diameter)[..., 3]
    radius = diameter / 2
    d = distances(cell)
    ring = (d >= radius) & (d <= radius + 1) & ~border_mask(cell)
    assert ring.any()
    assert alpha[ring].min() >= 0.5 * VIEW.hover_glow_alpha
    assert alpha.max() <= VIEW.hover_glow_alpha


@pytest.mark.parametrize(("cell", "diameter"), SIZES)
def test_fades_outward_and_is_gone_in_the_corners(cell, diameter):
    alpha = glow(cell, diameter)[..., 3].astype(int)
    radius = diameter / 2
    diagonal = np.array([alpha[i, i] for i in range(cell // 2)])[::-1]  # centre -> corner
    d = distances(cell)
    centre_to_corner = [d[i, i] for i in range(cell // 2)][::-1]
    outside = [a for a, dist in zip(diagonal, centre_to_corner, strict=True) if dist >= radius]
    assert all(a >= b for a, b in zip(outside, outside[1:], strict=False))
    width = max(3.0, cell * VIEW.hover_glow_width)
    far = d >= radius + width
    assert far.any()  # the corners are farther than the glow reaches
    assert alpha[far].max() == 0


@pytest.mark.parametrize(("cell", "diameter"), SIZES)
def test_colour_and_symmetry(cell, diameter):
    image = glow(cell, diameter)
    lit = image[..., 3] > 0
    assert (image[lit][:, :3] == VIEW.hover_glow_colour).all()
    assert np.array_equal(image, image.transpose(1, 0, 2))
    # symmetric around the sphere centre, apart from the cleared cell border
    inner = slice(1, 2 * (cell // 2) - 1)
    block = image[inner, inner]
    assert np.array_equal(block, block[::-1, :, :])
    assert np.array_equal(block, block[:, ::-1, :])


def test_same_arguments_same_image():
    assert np.array_equal(glow(65, 58), glow(65, 58))
