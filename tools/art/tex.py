"""Procedural texture helpers (numpy). Our own work; no outside images."""
import numpy as np
from PIL import Image


def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 1442695041 + seed * 2246822519) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffffff).astype(np.float32) / 0xffffff


def noise3(p, scale=1.0, seed=0, period=None):
    """Value noise at points p (..., 3). Range 0..1. `period` (in cells) makes it tile."""
    q = np.asarray(p, np.float32) * np.float32(scale)
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                c = [i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz]
                if period is not None:
                    c = [c[k] % max(1, int(period[k])) for k in range(3)]
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
                out = out + w * _hash(c[0], c[1], c[2], seed)
    return out


def fbm(p, scale=1.0, octaves=4, seed=0, gain=0.5):
    total, amp, norm = 0, 1.0, 0
    for o in range(octaves):
        total = total + amp * noise3(p, scale * 2 ** o, seed + o * 17)
        norm += amp
        amp *= gain
    return total / norm


def tile_fbm(size, cells, octaves=4, seed=0, gain=0.55, cells_y=None):
    """Tileable 2D noise, size=(h, w) or n."""
    h, w = (size, size) if np.isscalar(size) else size
    cy = cells_y or cells
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    total, amp, norm = 0, 1.0, 0
    for o in range(octaves):
        a, b = cells * 2 ** o, cy * 2 ** o
        p = np.stack([x / w * a, y / h * b, np.zeros_like(x)], -1)
        total = total + amp * noise3(p, 1.0, seed + o * 31, period=(a, b, 1))
        norm += amp
        amp *= gain
    return total / norm


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t)[..., None]
    return np.asarray(a, np.float32) * (1 - t) + np.asarray(b, np.float32) * t


def normal_map(height, strength=2.0):
    """Tangent-space normal map (glTF convention, +Y up in texture space) from a height field."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5 * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5 * strength
    n = np.stack([-dx, dy, np.ones_like(height)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def save(path, arr, quality=90):
    a = (np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)
    img = Image.fromarray(a)
    if str(path).endswith('.jpg'):
        img.convert('RGB').save(path, quality=quality)
    else:
        img.save(path, optimize=True)


def load(path, size=None):
    im = Image.open(path).convert('RGBA')
    if size:
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255


def raster_uv(pos, uv, tris, size):
    """Which 3D point each texel covers. uv is glTF style (v=0 at the top). Returns (points, mask)."""
    out = np.zeros((size, size, 3), np.float32)
    mask = np.zeros((size, size), bool)
    P = np.asarray(uv, np.float64) * size - 0.5
    for t in tris:
        a, b, c = P[t]
        lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int) - 1, 0)
        hi = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1, size - 1)
        if (hi < lo).any():
            continue
        x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            continue
        w0 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
        w1 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
        w2 = 1 - w0 - w1
        inside = (w0 >= -0.04) & (w1 >= -0.04) & (w2 >= -0.04)
        xi, yi = x[inside], y[inside]
        out[yi, xi] = w0[inside, None] * pos[t[0]] + w1[inside, None] * pos[t[1]] + w2[inside, None] * pos[t[2]]
        mask[yi, xi] = True
    # bleed outwards so mip levels do not pick up empty texels
    for _ in range(6):
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            grow = np.roll(mask, s, ax) & ~mask
            out[grow] = np.roll(out, s, ax)[grow]
            mask |= grow
    return out, mask
