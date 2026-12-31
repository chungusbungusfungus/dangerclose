"""Albedo, normal and roughness for the head and neck.

The stock body texture gives the face only a few hundred pixels, so the head gets its own atlas.
Features are placed in the stock layout's UV space (u runs forehead to chin, v across the face),
grain and grime in metres on the 3D surface.
"""
import glob
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

import tex

SIZE = 2048
MID = 0.5162          # v of the face's centre line
EYE_U, EYE_DV = 0.836, 0.0375


# ---------------------------------------------------------------- atlas
def atlas_uv(uv, tris):
    """New coordinates: the face magnified, neck base and mouth cavity packed down one side."""
    out = np.zeros_like(uv)
    head = (uv[:, 0] > 0.62) & (uv[:, 1] < 0.853)
    bag = (uv[:, 0] > 0.62) & ~head
    rest = ~head & ~bag
    out[head, 0] = np.interp(uv[head, 0], [0.630, 0.765, 0.970, 1.0], [0.002, 0.15, 0.73, 0.75])
    out[head, 1] = np.interp(uv[head, 1], [0.08, 0.34, 0.42, 0.61, 0.69, 0.86], [0.002, 0.14, 0.23, 0.77, 0.86, 0.998])
    out[rest, 0] = np.interp(uv[rest, 0], [0.0, 0.52], [0.765, 0.995])
    out[rest, 1] = np.interp(uv[rest, 1], [0.0, 0.47], [0.005, 0.30])
    out[bag, 0] = np.interp(uv[bag, 0], [0.62, 1.0], [0.765, 0.995])
    out[bag, 1] = np.interp(uv[bag, 1], [0.85, 1.0], [0.34, 0.50])
    return out


def sample(img, u, v):
    """Bilinear lookup of img at glTF uv."""
    h, w = img.shape[:2]
    x, y = np.clip(u * w - 0.5, 0, w - 1.001), np.clip(v * h - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    return ((img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx) * (1 - fy)
            + (img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx) * fy)


def blur(a, r):
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255


def cells(P, scale, seed):
    """Distance to the nearest of one jittered point per cell (cells of 1/scale metres), and that cell's random number."""
    q = P.astype(np.float32) * np.float32(scale)
    base = np.floor(q).astype(np.int64)
    best = np.full(q.shape[:-1], 9.0, np.float32)
    rnd = np.zeros(q.shape[:-1], np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = base + (dx, dy, dz)
                h = [tex._hash(c[..., 0], c[..., 1], c[..., 2], seed + k) for k in range(3)]
                d = sum((c[..., k] + h[k] - q[..., k]) ** 2 for k in range(3))
                near = d < best
                best = np.where(near, d, best)
                rnd = np.where(near, tex._hash(c[..., 0], c[..., 1], c[..., 2], seed + 9), rnd)
    return np.sqrt(best), rnd


class Face:
    """Soft masks in the stock layout: across = |v - centre|, down = u."""

    def __init__(self, src):
        self.u, self.v = src[..., 0], src[..., 1]
        self.x = self.v - MID
        self.on = (self.u > 0.62) & (self.v < 0.853)

    def blob(self, u, dv, ru, rv, mirror=True):
        x = np.abs(self.x) if mirror else self.x
        return np.exp(-(((self.u - u) / ru) ** 2 + ((x - dv) / rv) ** 2) ** 1.5) * self.on

    def line(self, points, width, mirror=True, taper=True):
        """A soft stroke through (u, dv) points: creases and furrows."""
        x = np.abs(self.x) if mirror else self.x
        best = np.full(self.u.shape, 9.0, np.float32)
        along = np.zeros(self.u.shape, np.float32)
        n = len(points) - 1
        for i in range(n):
            (au, av), (bu, bv) = points[i], points[i + 1]
            du, dv = bu - au, bv - av
            t = np.clip(((self.u - au) * du + (x - av) * dv) / (du * du + dv * dv), 0, 1)
            d = np.hypot(self.u - au - t * du, x - av - t * dv)
            near = d < best
            best = np.where(near, d, best)
            along = np.where(near, (i + t) / n, along)
        m = np.exp(-(best / width) ** 2) * self.on
        if taper:
            m *= np.clip(np.minimum(along, 1 - along) * 4 + 0.15, 0, 1)
        return m


SOURCES = {
    # tone to aim for, the skin whose grain and wrinkles we borrow, and the one underneath
    'weathered_light': dict(base='middleage_caucasian_male', detail='onlytheghosts_old_eurasian_male',
                            tone=(0.600, 0.455, 0.375)),
    'weathered_dark': dict(base='middleage_african_male', detail='old_african_male', tone=None),
}


def source_skin(PKG, key):
    """Diffuse of a CC0 skin from the official packs (system pack or an extra one beside it)."""
    folder = PKG.official.skins.get(key)
    if folder is None:
        raise KeyError(f'skin {key} not in MH_PACKS; see tools/art/README.md')
    for line in next(folder.glob('*.mhmat')).read_text(errors='replace').splitlines():
        if line.startswith('diffuseTexture'):
            return tex.load(folder / line.split()[1])[..., :3]


def paint(PKG, f, pos, uv, atlas, tris, TMP, name):
    seed = f['seed']
    src3 = np.c_[uv, np.zeros(len(uv))]
    src, mask = tex.raster_uv(src3, atlas, tris, SIZE)
    P, _ = tex.raster_uv(pos, atlas, tris, SIZE)
    F = Face(src)
    u, v = F.u, F.v

    kind = SOURCES[f['skin']]
    base = sample(source_skin(PKG, kind['base']), u, v)
    try:
        old = sample(source_skin(PKG, kind['detail']), u, v)
    except KeyError:
        old = base
    low_old = np.dstack([blur(old[..., i], 14) for i in range(3)])
    detail = old - low_old                                   # pores, wrinkles, blotches
    low_base = np.dstack([blur(base[..., i], 14) for i in range(3)])
    col = low_base * 0.8 + low_old * 0.2 + detail * 0.85
    col = col * 0.82 + col.mean(-1, keepdims=True) * 0.18   # less pink
    if kind['tone'] is not None:
        face = (F.blob(0.865, 0.04, 0.06, 0.05) > 0.5) & mask
        col = col * (np.array(kind['tone'], np.float32) / np.median(col[face], axis=0))
    col = np.clip(col, 0, 1)

    h = np.zeros(mask.shape, np.float32)                     # height in metres
    rough = np.full(mask.shape, 0.50, np.float32)

    def tint(colour, amount):
        nonlocal col
        col = tex.mix(col, np.asarray(colour, np.float32), np.clip(amount, 0, 1))

    def mul(colour, amount):
        nonlocal col
        col = col * (1 + (np.asarray(colour, np.float32) - 1) * np.clip(amount, 0, 1)[..., None])

    light = f['skin'] == 'weathered_light'
    n1, n2, n3 = tex.fbm(P, 90, 4, seed + 1), tex.fbm(P, 220, 3, seed + 2), tex.fbm(P, 36, 3, seed + 3)

    # blood under the skin and sun on top of it
    ruddy = (F.blob(0.868, 0.0, 0.016, 0.016, False) * 0.4 + F.blob(0.862, 0.052, 0.022, 0.026) * 0.5
             + F.blob(0.855, 0.152, 0.040, 0.028) * 0.4 + F.blob(0.950, 0.0, 0.016, 0.022, False) * 0.5)
    mul((1.02, 0.94, 0.92) if light else (1.02, 0.86, 0.84), ruddy * (0.5 + n1))
    mul((1.04, 1.0, 0.86), F.blob(0.775, 0.0, 0.035, 0.085, False) * 0.6)     # yellower forehead
    mul((0.93, 0.87, 0.81), tex.smooth(0.42, 0.68, n3) * (0.45 + F.blob(0.80, 0.0, 0.05, 0.1, False)
                                                        + F.blob(0.865, 0.0, 0.03, 0.03, False)))  # tan
    mul((0.93, 0.97, 1.0), tex.smooth(0.52, 0.78, 1 - n1) * 0.7)
    mul((1.04, 0.96, 0.94), tex.smooth(0.55, 0.75, n2) * 0.7)

    # eye sockets: tired, slightly violet, and shaded under the brow
    under = F.line([(0.846, 0.018), (0.855, 0.038), (0.846, 0.060)], 0.006)
    mul((0.80, 0.70, 0.74), under * 0.55 + F.blob(0.851, 0.038, 0.011, 0.024) * 0.2)
    mul((0.84, 0.80, 0.80), F.blob(0.826, 0.036, 0.008, 0.026) * 0.6)
    mul((0.97, 0.82, 0.80), (F.line([(0.8335, 0.022), (0.829, 0.037), (0.8335, 0.053)], 0.0022)
                            + F.line([(0.840, 0.022), (0.8425, 0.037), (0.839, 0.053)], 0.0016)) * 0.8)  # lid rims

    # lips: drier and duller than the doll's, with cracks
    lips = F.blob(0.909, 0.0, 0.0085, 0.028, False)
    tint((0.46, 0.265, 0.24) if light else (0.27, 0.15, 0.14), lips * 0.62)
    cracks = np.exp(-((tex.noise3(P * np.array([1.0, 0.35, 0.18]), 900, seed + 4) - 0.5) / 0.05) ** 2) * lips
    mul((0.78, 0.72, 0.72), cracks)
    h -= cracks * 0.00018
    mouth_line = F.line([(0.9085, -0.030), (0.9095, 0.0), (0.9085, 0.030)], 0.0019, mirror=False)
    mul((0.55, 0.42, 0.42), mouth_line * 0.8)
    tint((0.16, 0.08, 0.07), F.blob(0.9092, 0.0, 0.0019, 0.016, False) * 1.5)        # the shut lips' shadow
    mul((0.84, 0.78, 0.78), F.blob(0.9045, 0.0, 0.0035, 0.022, False))          # upper lip turns under
    mul((1.12, 1.07, 1.06), F.blob(0.9140, 0.0, 0.0028, 0.014, False))          # light on the lower
    mul((0.66, 0.54, 0.52), F.blob(0.9092, 0.029, 0.0028, 0.0034))              # corners
    rough = rough + lips * (-0.12 + 0.2 * (n2 - 0.5))

    # creases of a man who has squinted into weather for twenty years
    wob = (tex.noise3(P, 160, seed + 5) - 0.5) * 0.0016

    def crease(points, width, depth, dark=0.35, mirror=True):
        saved = F.u
        F.u = saved + wob
        m = F.line(points, width, mirror)
        F.u = saved
        h[...] -= m * depth
        mul((0.80, 0.72, 0.68), m * dark * 0.6)

    crease([(0.869, 0.020), (0.889, 0.033), (0.906, 0.039), (0.921, 0.040)], 0.0032, 0.0010, 0.55)   # nose to mouth
    crease([(0.915, 0.033), (0.928, 0.037), (0.938, 0.036)], 0.0022, 0.0004, 0.25)                   # mouth corners
    crease([(0.806, 0.006), (0.795, 0.009), (0.784, 0.008)], 0.0016, 0.0006, 0.35)                   # frown
    for du, dv, depth in ((0.797, 0.075, 0.00045), (0.781, 0.085, 0.00055), (0.765, 0.070, 0.0004)):
        crease([(du + 0.004, -dv), (du - 0.002, -dv / 2), (du + 0.001, 0.0), (du - 0.003, dv / 2), (du + 0.003, dv)],
               0.0017, depth, 0.3, False)
    for a, b in ((-0.010, -0.015), (0.0, 0.001), (0.009, 0.016)):
        crease([(0.836 + a * 0.3, 0.064), (0.836 + (a + b) * 0.5, 0.076), (0.836 + b, 0.087)], 0.0013, 0.0003, 0.2)
    crease([(0.846, 0.019), (0.853, 0.036), (0.849, 0.056), (0.843, 0.066)], 0.0018, 0.0004, 0.2)    # under eyes
    crease([(0.822, 0.022), (0.8195, 0.040), (0.824, 0.060)], 0.0014, 0.0005, 0.3)                   # upper lid fold
    crease([(0.884, 0.0), (0.899, 0.0)], 0.003, -0.0002, 0.0, False)
    crease([(0.884, 0.008), (0.899, 0.009)], 0.0022, -0.00035, 0.0)                                  # philtrum ridges
    crease([(0.933, 0.0), (0.952, 0.0)], 0.0025, 0.0005, 0.2, False)                                 # chin cleft

    # moles, sun spots and an old scar through the left brow
    d, r = cells(P, 110, seed + 6)
    spots = tex.smooth(0.30, 0.12, d) * (r > 0.90) * (r - 0.90) * 9
    mul((0.66, 0.52, 0.45), spots * 0.8)
    for mu, mx, rad in ((0.780, -0.040, 0.0014),):
        m = F.blob(mu, mx, rad, rad, False)
        tint((0.34, 0.21, 0.15), m * 0.5)
        h += m * 0.00018
    scar = F.line([(0.7975, 0.045), (0.812, 0.052), (0.826, 0.0545)], 0.0017, mirror=False)
    tint((0.66, 0.52, 0.48) if light else (0.36, 0.22, 0.19), scar * 0.3)
    h += scar * 0.00035
    nick = F.line([(0.873, -0.064), (0.879, -0.071), (0.888, -0.084)], 0.0011, mirror=False)
    nick = nick * tex.smooth(0.30, 0.65, n2)
    tint((0.45, 0.23, 0.19), nick * 0.35)
    h -= nick * 0.0001

    # pores: deep and open on nose and cheeks, fine elsewhere
    d, r = cells(P, 850, seed + 7)
    pore = tex.smooth(0.55, 0.10, d) * (0.35 + 0.65 * r)
    nose = F.blob(0.862, 0.0, 0.022, 0.024, False)
    where = 0.45 + nose * 1.3 + F.blob(0.875, 0.055, 0.03, 0.035) * 0.8
    h -= pore * where * 0.00016
    mul((0.84, 0.76, 0.73), pore * where * 0.45)
    h += (tex.noise3(P, 420, seed + 8) - 0.5) * 0.00018 + (n2 - 0.5) * 0.00035 + (n1 - 0.5) * 0.0005
    lum = detail @ np.array([0.3, 0.59, 0.11], np.float32)
    h += np.clip(lum - blur(lum + 0.5, 4) + 0.5, -0.12, 0.12) * 0.004

    ear_at = np.clip(F.blob(0.853, 0.150, 0.044, 0.028) * 1.8, 0, 1)

    # stubble: a blue-grey shadow with every hair a dot
    edge = u + (tex.noise3(P, 140, seed + 17) - 0.5) * 0.014 + (n2 - 0.5) * 0.01
    jaw = tex.smooth(0.878, 0.906, edge) * F.on * (1 - tex.smooth(0.120, 0.150, np.abs(F.x)))
    side = tex.smooth(0.845, 0.862, u) * tex.smooth(0.098, 0.122, np.abs(F.x)) * (np.abs(F.x) < 0.15) * F.on
    tash = F.blob(0.8925, 0.0, 0.0085, 0.033, False)
    beard = np.clip(jaw + side + tash, 0, 1) * (1 - lips) * (1 - F.blob(0.916, 0.0, 0.006, 0.014, False) * 0.3)
    beard = beard * (0.8 + 0.5 * (n3 - 0.5)) * (1 - ear_at)
    mul((0.76, 0.76, 0.80) if light else (0.80, 0.78, 0.78), beard * 0.75)
    d, r = cells(P, 720, seed + 9)
    hair = tex.smooth(0.52, 0.22, d) * beard * (r > 0.18)
    stubble_colour = np.where((r > 1 - f['grey'])[..., None], (0.50, 0.47, 0.43), np.array(f['hair']) * 1.2).astype(np.float32)
    col = col * (1 - (hair * 0.80)[..., None]) + stubble_colour * (hair * 0.80)[..., None]
    h += hair * 0.00022
    rough += beard * 0.10

    # the cropped scalp and sideburns, under and below the helmet
    hairline = np.interp(np.abs(F.x), [0, 0.05, 0.085, 0.105, 0.128, 0.140], [0.752, 0.756, 0.775, 0.815, 0.868, 0.868])
    behind = np.interp(u, [0.63, 0.80, 0.90, 1.0], [0.19, 0.185, 0.20, 0.22])
    scalp = np.maximum((1 - tex.smooth(-0.006, 0.006, u - hairline + (n2 - 0.5) * 0.012)) * (np.abs(F.x) < 0.15),
                       tex.smooth(-0.008, 0.008, np.abs(F.x) - behind)) * F.on * (1 - ear_at)
    d, r = cells(P, 620, seed + 10)
    crop = scalp * (0.55 + 0.45 * tex.smooth(0.65, 0.15, d))
    tint(np.array(f['hair']) * 1.1, crop * 0.85)
    h += crop * (r - 0.3) * 0.0004
    rough += scalp * 0.18
    brow = (F.line([(0.8215, 0.014), (0.8120, 0.030), (0.8105, 0.052), (0.8175, 0.072)], 0.0052))
    brow = brow * tex.smooth(0.25, 0.75, tex.noise3(P * np.array([1.0, 1.0, 0.45]), 900, seed + 12) + brow * 0.35)
    tint(np.array(f['hair']) * 1.7, brow * 0.46)

    # ears and nostrils
    ear = F.blob(0.855, 0.150, 0.035, 0.022)
    mul((1.07, 1.02, 1.02), ear)
    mul((0.45, 0.32, 0.30), F.blob(0.8815, 0.0145, 0.0032, 0.0062))
    mul((0.62, 0.50, 0.48), F.blob(0.852, 0.146, 0.007, 0.006) * 0.8)

    # dirt: smeared across cheek and forehead, packed into creases, speckled
    smear_at = (F.blob(0.877, -0.085, 0.022, 0.045, False) * 0.8 + F.blob(0.772, 0.055, 0.020, 0.055, False)
                + F.blob(0.90, 0.11, 0.05, 0.03) * 0.6 + F.blob(0.862, 0.008, 0.012, 0.012, False) * 0.6)
    streak = tex.fbm(P * np.array([0.22, 1.0, 1.0]), 170, 4, seed + 13)
    grime = tex.smooth(0.47, 0.68, streak) * np.clip(smear_at, 0, 1) + tex.smooth(0.60, 0.82, tex.fbm(P, 30, 5, seed + 14)) * 0.22
    neck = tex.smooth(0.945, 0.99, u) * F.on + (u < 0.62)
    grime = np.clip(grime + neck * tex.smooth(0.40, 0.70, n3) * 0.6, 0, 1) * (1 - 0.8 * ear_at)
    d, r = cells(P, 240, seed + 15)
    speck = tex.smooth(0.36, 0.18, d) * (r > 0.88) * np.clip(smear_at + tex.smooth(0.5, 0.7, n3), 0, 1)
    tint((0.24, 0.18, 0.12), np.clip(grime * 0.34 + speck * 0.5, 0, 0.6))
    rough += grime * 0.22 + speck * 0.2

    # sweat: a sheen on forehead, nose and cheekbones, beaded in places
    oily = np.clip(F.blob(0.778, 0.0, 0.032, 0.07, False) + nose + F.blob(0.860, 0.060, 0.012, 0.025)
                   + F.blob(0.896, 0.0, 0.006, 0.02, False) + F.blob(0.945, 0.0, 0.012, 0.022, False) * 0.6, 0, 1)
    rough -= oily * (0.16 + 0.12 * (n2 - 0.4)) * (1 - grime)
    rough += (n3 - 0.5) * 0.16 + (n1 - 0.5) * 0.10 + pore * 0.08
    d, r = cells(P, 300, seed + 16)
    keen = np.clip(F.blob(0.778, 0.0, 0.035, 0.085, False) + F.blob(0.80, 0.10, 0.03, 0.02) + nose * 0.5
                   + F.blob(0.897, 0.0, 0.007, 0.022, False), 0, 1)
    bead = tex.smooth(0.34, 0.16, d) * (r > 0.72) * (keen > 0.35)
    h += bead * 0.00055
    rough = rough * (1 - bead) + 0.06 * bead
    mul((1.10, 1.08, 1.08), bead * tex.smooth(0.3, 0.05, d))

    # a little of the shadow that lives in folds, so flat light cannot smooth the face away
    ao = (F.line([(0.824, 0.020), (0.819, 0.040), (0.825, 0.062)], 0.006) * 0.5
          + F.blob(0.882, 0.026, 0.006, 0.006) * 0.6 + F.blob(0.919, 0.0, 0.004, 0.022, False) * 0.5)
    mul((0.72, 0.64, 0.62), ao)
    cavity = np.clip((h - blur_f(h, 5)) * 1100, -0.16, 0.12)
    col = col * (1 + cavity)[..., None]

    inner = (u > 0.62) & (v >= 0.853)
    col[inner] = col[inner] * (0.6, 0.45, 0.45)

    col = np.clip(col, 0, 1)
    d_path, n_path, r_path = TMP / f'{name}_skin.jpg', TMP / f'{name}_skin_n.jpg', TMP / f'{name}_skin_r.jpg'
    tex.save(d_path, col, 93)
    tex.save(n_path, normals(h, P, mask), 93)
    tex.save(r_path, np.dstack([np.clip(rough, 0.06, 0.92)] * 3), 90)
    return d_path, n_path, r_path


def blur_f(a, r):
    lo, hi = a.min(), a.max()
    return blur((a - lo) / (hi - lo + 1e-9), r) * (hi - lo) + lo


def normals(h, P, mask):
    """Tangent normals from a height in metres, using how far apart neighbouring texels really are."""
    h = blur_f(h, 0.8)

    def step(axis):
        d = np.linalg.norm(np.roll(P, -1, axis) - np.roll(P, 1, axis), axis=-1) * 0.5
        d = np.where((d > 2e-5) & (d < 1e-3), d, 2e-4)
        return np.maximum(blur_f(d.astype(np.float32), 4), 5e-5)

    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 / step(1)
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 / step(0)
    n = np.stack([-np.clip(dx, -1.2, 1.2), np.clip(dy, -1.2, 1.2), np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    n[~mask] = (0, 0, 1)
    return n * 0.5 + 0.5
