"""Orthographic sphere projection of an equirectangular map (research R-04, R-05).

Per diameter the lookup tables are built once: for each pixel of the disc the texture row,
the base texture column, the Lambert shading and the anti-aliased edge alpha. A frame for a
rotation phase only shifts the texture columns, so the outline and the lighting cannot move
(FR-025, FR-030). The rotation axis is vertical on screen unless an orientation is given
(feature 004: tilt in the screen plane and elevation toward the viewer; feature 006: every planet
has its own, see ``ui/axes.py``). NumPy only, no pygame.
"""

from __future__ import annotations

import math

import numpy as np

from same_planets.config import ViewConfig

_DEFAULT_VIEW = ViewConfig()


def target_width(diameter: int) -> int:
    """Texture width at which one texel covers about one screen pixel of the sphere."""
    return 1 << max(7, math.ceil(math.log2(1.5 * math.pi * max(diameter, 1))))


def prefilter(texture: np.ndarray, diameter: int) -> np.ndarray:
    """Box-filter the map by halves until a texel is about one screen pixel (less shimmer)."""
    target = target_width(diameter)
    result = texture
    while result.shape[1] > target and result.shape[1] % 2 == 0 and result.shape[0] % 2 == 0:
        h, w, channels = result.shape
        blocks = result.reshape(h // 2, 2, w // 2, 2, channels).astype(np.uint16).sum(axis=(1, 3))
        result = ((blocks + 2) // 4).astype(np.uint8)
    return result


class SphereMaps:
    """Lookup tables for one diameter and one texture size."""

    def __init__(
        self,
        diameter: int,
        tex_h: int,
        tex_w: int,
        view: ViewConfig = _DEFAULT_VIEW,
        tilt_deg: float = 0.0,
        elevation_deg: float | None = None,
    ) -> None:
        """``tilt_deg`` turns the body (axis and surface) counter-clockwise in the screen plane;
        ``elevation_deg`` is how far from above the body is seen (default: the view's angle).
        Lighting and outline use the untilted screen normal, so neither depends on them.
        """
        self.diameter = d = diameter
        self.tex_h, self.tex_w = tex_h, tex_w
        radius = d / 2
        centres = np.arange(d) + 0.5 - radius
        x = np.broadcast_to(centres[None, :] / radius, (d, d))
        y = np.broadcast_to(-centres[:, None] / radius, (d, d))  # y up
        dist_px = np.sqrt(x * x + y * y) * radius
        cover = np.clip(radius - dist_px + 0.5, 0.0, 1.0)
        ys, xs = np.nonzero(cover > 0)
        xv, yv = x[ys, xs].copy(), y[ys, xs].copy()
        rr = xv * xv + yv * yv
        scale = np.where(rr > 1.0, 1.0 / np.sqrt(np.maximum(rr, 1e-12)), 1.0)
        xv *= scale  # edge pixels just outside the disc sample the rim
        yv *= scale
        zv = np.sqrt(np.clip(1.0 - xv * xv - yv * yv, 0.0, 1.0))

        xr, yr = _untilt(xv, yv, tilt_deg)  # into the frame of the (possibly tilted) body
        elevation = math.radians(
            view.view_elevation_deg if elevation_deg is None else elevation_deg
        )
        px = xr
        py = yr * math.cos(elevation) + zv * math.sin(elevation)
        pz = -yr * math.sin(elevation) + zv * math.cos(elevation)
        lat = np.arcsin(np.clip(py, -1.0, 1.0))
        lon = np.arctan2(px, pz)
        rowf = np.clip((0.5 - lat / math.pi) * tex_h - 0.5, 0.0, tex_h - 1.0)
        self._colf = ((lon / (2 * math.pi) + 0.5) * tex_w - 0.5).astype(np.float32)
        self._row_nearest = np.rint(rowf).astype(np.int32)
        row0 = np.floor(rowf).astype(np.int32)
        self._row0 = row0
        self._row1 = np.minimum(row0 + 1, tex_h - 1)
        self._row_frac = (rowf - row0).astype(np.float32)[:, None]

        light = np.array(view.light_direction, dtype=float)
        light /= np.linalg.norm(light)
        lambert = np.clip(xv * light[0] + yv * light[1] + zv * light[2], 0.0, 1.0)
        self._shade = (view.ambient + (1.0 - view.ambient) * lambert).astype(np.float32)[:, None]
        self._flat = (ys * d + xs).astype(np.intp)
        self._template = np.zeros((d * d, 4), dtype=np.uint8)
        self._template[self._flat, 3] = np.rint(cover[ys, xs] * 255).astype(np.uint8)

    @property
    def alpha(self) -> np.ndarray:
        return self._template[:, 3].reshape(self.diameter, self.diameter)

    def frame(self, texture: np.ndarray, phase: float, bilinear: bool) -> np.ndarray:
        """RGBA pixels, shape (D, D, 4), for a rotation phase in [0, 1)."""
        if texture.shape[:2] != (self.tex_h, self.tex_w):
            raise ValueError("texture size does not match these maps")
        w = self.tex_w
        flat_tex = texture.reshape(-1, texture.shape[2])[:, :3]
        colf = self._colf - np.float32(phase * w)
        if bilinear:
            c0f = np.floor(colf)
            frac = (colf - c0f)[:, None]
            c0 = c0f.astype(np.int32) % w
            c1 = (c0 + 1) % w
            r0, r1 = self._row0 * w, self._row1 * w
            top = flat_tex[r0 + c0] * (1 - frac) + flat_tex[r0 + c1] * frac
            bottom = flat_tex[r1 + c0] * (1 - frac) + flat_tex[r1 + c1] * frac
            rgb = top * (1 - self._row_frac) + bottom * self._row_frac
        else:
            col = np.floor(colf + 0.5).astype(np.int32) % w
            rgb = flat_tex[self._row_nearest * w + col].astype(np.float32)
        out = self._template.copy()
        out[self._flat, :3] = np.minimum(rgb * self._shade + 0.5, 255).astype(np.uint8)
        return out.reshape(self.diameter, self.diameter, 4)


def _untilt(x: np.ndarray, y: np.ndarray, tilt_deg: float) -> tuple[np.ndarray, np.ndarray]:
    """Screen coordinates turned by ``-tilt_deg``: the frame of a body tilted by ``tilt_deg``."""
    if tilt_deg == 0.0:
        return x, y
    t = math.radians(tilt_deg)
    return x * math.cos(t) + y * math.sin(t), -x * math.sin(t) + y * math.cos(t)


def ring_layers(
    ring: np.ndarray,
    cell: int,
    diameter: int,
    view: ViewConfig = _DEFAULT_VIEW,
    supersample: int = 4,
    tilt_deg: float = 0.0,
    elevation_deg: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Saturn's rings as two cell-sized RGBA layers (research R-05).

    The back layer (far half of the rings) is drawn before the sphere, the front layer (near
    half) after it. A ring point at the near half is always in front of the sphere surface
    because the rings lie outside the sphere, so splitting by depth sign is exact. The rings
    are rotationally symmetric, so the layers do not depend on the rotation phase.
    ``ring`` is the strip from the inner (x = 0) to the outer edge, RGBA. The centre is
    ``cell // 2`` from the corner — where the sphere's centre is in Saturn's frame, also in an odd
    cell. ``tilt_deg`` and ``elevation_deg`` orient the rings like the body (see ``SphereMaps``).
    """
    radius = diameter / 2
    n = cell * supersample
    centres = (np.arange(n) + 0.5) / supersample - cell // 2
    x, y = _untilt(
        np.broadcast_to(centres[None, :] / radius, (n, n)),
        np.broadcast_to(-centres[:, None] / radius, (n, n)),  # y up
        tilt_deg,
    )
    elevation = math.radians(view.view_elevation_deg if elevation_deg is None else elevation_deg)
    sin_e, cos_e = math.sin(elevation), math.cos(elevation)
    r = np.sqrt(x * x + (y / sin_e) ** 2)  # radius in the ring plane
    depth = -y * cos_e / sin_e  # > 0: nearer to the viewer than the planet's centre
    s = (r - view.ring_inner) / (view.ring_outer - view.ring_inner)
    inside = (s >= 0.0) & (s <= 1.0)
    strip = ring[ring.shape[0] // 2]  # the strip is constant across its height
    col = np.clip(np.rint(s * (strip.shape[0] - 1)), 0, strip.shape[0] - 1).astype(np.intp)
    texel = strip[col].astype(np.float32)
    texel[..., :3] *= view.ring_brightness
    texel[..., 3] *= inside
    layers = []
    for front in (False, True):
        part = texel.copy()
        part[..., 3] *= (depth > 0) if front else (depth <= 0)
        alpha = part[..., 3:4] / 255.0
        premultiplied = np.concatenate([part[..., :3] * alpha, alpha], axis=-1)
        averaged = premultiplied.reshape(cell, supersample, cell, supersample, 4).mean(axis=(1, 3))
        a = averaged[..., 3:4]
        rgb = np.where(a > 0, averaged[..., :3] / np.maximum(a, 1e-6), 0.0)
        rgba = np.concatenate([rgb, a * 255.0], axis=-1)
        layers.append(np.clip(np.rint(rgba), 0, 255).astype(np.uint8))
    return layers[0], layers[1]
