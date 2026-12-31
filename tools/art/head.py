"""The soldier's head: face shape, skin maps, eyes, brows, lashes and cropped hair.

Called from build_characters.py:  P = head.shape(PKG, name)  and  head.build(PKG, person, ...).
All source art is CC0 MakeHuman (see ASSETS.md); everything painted on top is our own.
"""
import numpy as np
from PIL import Image, ImageFilter

import mh, tex, bl
import head_skin, head_hair

# ---------------------------------------------------------------- the men
FACES = {
    'soldier': dict(
        macro=dict(gender=1, age_years=39, muscle=0.68, weight=0.50, race=(0.08, 0.04, 0.88)),
        detail={
            'head/head-square': 0.45, 'head/head-fat-decr': 0.35, 'chin/chin-width-incr': 0.45,
            'chin/chin-prominent-incr': 0.25, 'chin/chin-bones-incr': 0.5, 'chin/chin-height-incr': 0.15,
            'chin/chin-cleft-incr': 0.25, 'neck/neck-scale-horiz-incr': 0.55, 'neck/neck-scale-depth': 0,
            'nose/nose-hump-incr': 0.45, 'nose/nose-width1-incr': 0.2, 'nose/nose-scale-depth-incr': 0.15,
            'nose/nose-point-width-incr': 0.2, 'mouth/mouth-scale-horiz-incr': 0.2,
            'mouth/mouth-upperlip-volume-decr': 0.15, 'mouth/mouth-cupidsbow-incr': 0.45,
            'mouth/mouth-scale-depth-incr': 0.15, 'forehead/forehead-trans-forward': 0.2,
            'eyebrows/eyebrows-trans-down': 0.35, 'eyebrows/eyebrows-trans-forward': 0.4,
            'ears/l-ear-scale-incr': 0.1, 'ears/r-ear-scale-incr': 0.1,
        },
        pairs={'cheek/{}-cheek-bones-incr': 0.5, 'cheek/{}-cheek-volume-decr': 0.45, 'eyes/{}-eye-bag-incr': 0.35,
               'eyes/{}-eye-scale-incr': 0.2},
        expr={'expr/eyebrows-left-down': 0.3, 'expr/eyebrows-right-down': 0.2,
              'expr/eyebrows-left-inner-up': 0.15, 'expr/eyebrows-right-inner-up': 0.15,
              'expr/eye-left-opened-up': 0.35, 'expr/eye-right-opened-up': 0.35,
              'expr/mouth-compression': 0.18, 'expr/mouth-corner-puller': 0.1, 'expr/neck-platysma': 0.15,
              'expr/nose-left-dilatation': 0.15, 'expr/nose-right-dilatation': 0.15},
        skin='weathered_light', iris=(1.05, 1.22, 1.12), eyes='brown', hair=(0.11, 0.08, 0.055), grey=0.12, seed=3),
    'soldier_b': dict(
        macro=dict(gender=1, age_years=42, muscle=0.62, weight=0.57, race=(0.85, 0.05, 0.1)),
        detail={
            'head/head-square': 0.2, 'chin/chin-width-incr': 0.2, 'chin/chin-bones-incr': 0.3,
            'neck/neck-scale-horiz-incr': 0.45, 'mouth/mouth-upperlip-volume-decr': 0.15,
            'eyebrows/eyebrows-trans-forward': 0.3, 'forehead/forehead-scale-vert-incr': 0.2,
        },
        pairs={'cheek/{}-cheek-bones-incr': 0.3, 'cheek/{}-cheek-volume-decr': 0.2, 'eyes/{}-eye-bag-incr': 0.4},
        expr={'expr/eyebrows-left-down': 0.2, 'expr/eyebrows-right-down': 0.25,
              'expr/eye-left-opened-up': 0.2, 'expr/eye-right-opened-up': 0.2, 'expr/mouth-corner-puller': 0.08},
        skin='weathered_dark', iris=(0.95, 1.0, 0.92), eyes='brown', hair=(0.025, 0.02, 0.018), grey=0.07, seed=11),
}


def spec(name):
    return FACES.get(name, FACES['soldier'])


def shape(PKG, name):
    f = spec(name)
    detail = {k: v for k, v in f['detail'].items() if v}
    for key, w in f['pairs'].items():
        for side in 'lr':
            detail[key.format(side)] = w
    return PKG.shape(**f['macro'], detail=detail, expressions=f['expr'])


# ---------------------------------------------------------------- build
def build(PKG, person, pos, uv, tris, J, W, name, TMP):
    """Head and neck skin, eyes, brows, lashes and hair, all skinned to `person`.

    The lips are shut, so teeth and tongue are left out: they cost 7,500 triangles nobody sees."""
    f = spec(name)
    pos = np.array(pos, np.float64)
    used = np.unique(tris)
    remap = np.full(len(pos), -1)
    remap[used] = np.arange(len(used))
    pos, uv, J, W, tris = pos[used], np.array(uv, np.float64)[used], J[used], W[used], remap[tris]

    eyes = mh.to_blender(PKG.proxy('eyes-high-poly', person.P)[0])
    eye_l, eye_r = eyes[eyes[:, 0] > 0].mean(0), eyes[eyes[:, 0] < 0].mean(0)
    pos = adams_apple(pos, tris, eye_l, eye_r)

    atlas = head_skin.atlas_uv(uv, tris)
    maps = head_skin.paint(PKG, f, pos, uv, atlas, tris, TMP, name)
    mat = bl.material(f'{name}_skin', tex=maps[0], nrm=maps[1], rtex=maps[2], nstrength=1.0)
    body = bl.mesh(f'{name}_body', pos, tris, mat, atlas)
    person.skin(body, J, W)

    eyeballs(PKG, person, f, name, TMP)
    head_hair.build(PKG, person, f, name, TMP, pos, uv, tris, J, W, eye_l, eye_r)
    return body


def vertex_normals(pos, tris):
    """Smooth normals, welded across UV seams."""
    _, weld = np.unique(np.round(pos, 5), axis=0, return_inverse=True)
    weld = weld.ravel()
    n = np.zeros((weld.max() + 1, 3))
    face = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    for k in range(3):
        np.add.at(n, weld[tris[:, k]], face)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return n[weld]


def adams_apple(pos, tris, eye_l, eye_r):
    """A man's throat: the larynx pushed out a few millimetres, with a hollow above."""
    n = vertex_normals(pos, tris)
    z0 = eye_l[2] - 0.158
    front = pos[(np.abs(pos[:, 0]) < 0.02) & (np.abs(pos[:, 2] - z0) < 0.012)]
    if not len(front):
        return pos
    y0 = front[:, 1].min()
    d = ((pos[:, 0] / 0.011) ** 2 + ((pos[:, 1] - y0) / 0.025) ** 2 + ((pos[:, 2] - z0) / 0.013) ** 2)
    return pos + n * (0.0045 * np.exp(-d))[:, None]


def proxy(PKG, person, full):
    pos, uv, tris, J, W, meta = PKG.proxy(full, person.P)
    return mh.to_blender(pos), uv, tris, J, W, meta


def eye_texture(PKG, f, TMP, name, uv, tris, pos, centres):
    """The pack's iris, sharpened, with a dark limbal ring, a moist off-white sclera and fine veins."""
    size = 1024
    src = PKG.official.eyes[f['eyes']]
    img = tex.load(src, size).copy()
    P, mask = tex.raster_uv(pos, uv, tris, size)
    left = P[..., 0] > 0
    d = P - np.where(left[..., None], centres[0], centres[1])
    # measure from the pupil as the picture has it: texels out to the iris rim is about 27 degrees of the ball
    dark = (img[..., :3].max(-1) < 0.09) & mask
    y, x = np.mgrid[0:size, 0:size]
    ang, axes = np.full(mask.shape, 90.0), []
    for sel in (left & mask, ~left & mask):
        core = dark & sel
        cy, cx = np.median(y[core]), np.median(x[core])
        near = core & (np.hypot(x - cx, y - cy) < 60)
        cy, cx = y[near].mean(), x[near].mean()
        ang[sel] = np.hypot(x - cx, y - cy)[sel] * 27.0 / 116.0
        at = d[int(round(cy)), int(round(cx))]
        axes.append(at / np.linalg.norm(at))
    col = img[..., :3]
    lum = col @ np.array([0.3, 0.59, 0.11], np.float32)
    sharp = col + (col - np.asarray(Image.fromarray((col * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(3)), np.float32) / 255) * 1.2
    iris_edge = 27.0
    col = np.clip(sharp, 0, 1)
    iris = (1 - tex.smooth(iris_edge - 3, iris_edge + 1, ang)) * mask
    col = tex.mix(col, lum[..., None] * np.ones(3, np.float32), iris * 0.45)  # the pack's brown reads as red
    col = tex.mix(col, col * np.array(f['iris'], np.float32) * 0.9, iris)
    col = tex.mix(col, col * 0.35, np.exp(-((ang - iris_edge) / 2.6) ** 2) * mask)  # limbal ring
    col = tex.mix(col, [0.012, 0.01, 0.01], (1 - tex.smooth(8.0, 10.5, ang)) * mask)  # pupil
    sclera = tex.smooth(iris_edge + 1, iris_edge + 6, ang) * mask
    white = np.array([0.76, 0.73, 0.70], np.float32) * (0.9 + 0.2 * tex.noise3(P, 700, 61))[..., None]
    col = tex.mix(col, white * (0.55 + 0.55 * lum)[..., None], sclera * 0.75)
    warp = P + (tex.noise3(P, 500, 62)[..., None] - 0.5) * 0.004
    vein = np.exp(-((tex.noise3(warp, 620, 63) - 0.5) / 0.022) ** 2) * sclera * tex.smooth(34, 70, ang)
    col = tex.mix(col, [0.45, 0.16, 0.13], vein * 0.14)
    col = tex.mix(col, [0.52, 0.32, 0.28], tex.smooth(45, 85, ang) * 0.3 * mask)  # pink at the corners
    # the lid casts a shadow over the top of the ball
    col = col * (1 - 0.32 * tex.smooth(-0.001, 0.006, d[..., 2]))[..., None]
    out = TMP / f'{name}_eyes.png'
    tex.save(out, np.dstack([col, np.ones(mask.shape)]))
    return out, axes


def eyeballs(PKG, person, f, name, TMP):
    pos, uv, tris, J, W, meta = proxy(PKG, person, 'eyes-high-poly')
    img = tex.load(PKG.official.eyes[f['eyes']])
    h, w = img.shape[:2]
    c = uv[tris].mean(1)
    alpha = img[np.clip((c[:, 1] * h).astype(int), 0, h - 1), np.clip((c[:, 0] * w).astype(int), 0, w - 1), 3]
    shell = tris[alpha <= 0.5]
    tris = tris[alpha > 0.5]  # the eyeball; the clear shell over it is made below
    spos, suv, sJ, sW = pos, uv, J, W
    used = np.unique(tris)
    remap = np.full(len(pos), -1)
    remap[used] = np.arange(len(used))
    pos, uv, J, W, tris = pos[used].copy(), uv[used], J[used], W[used], remap[tris]
    centres = []
    for side in (1, -1):
        v = pos[:, 0] * side > 0
        lo, hi = pos[v].min(0), pos[v].max(0)
        centres.append((lo + hi) / 2)
    path, axes = eye_texture(PKG, f, TMP, name, uv, tris, pos, centres)
    # both eyes on one thing: a point a few metres ahead, a little to his left and down
    target = np.array([0.35, centres[0][1] - 4.0, centres[0][2] - 0.12])

    def gaze(points):
        points = points.copy()
        for side, c, fwd in zip((1, -1), centres, axes):
            v = points[:, 0] * side > 0
            d = points[v] - c
            aim = (target - c) / np.linalg.norm(target - c)
            k = np.cross(fwd, aim)
            s, cs = np.linalg.norm(k), fwd @ aim
            k /= max(s, 1e-9)
            points[v] = c + d * cs + np.cross(k, d) * s + np.outer(d @ k, k) * (1 - cs)
        return points

    o = bl.mesh(f'{name}_eyeball', gaze(pos), tris, bl.material(f'{name}_eye', tex=path, rough=0.2), uv)
    person.skin(o, J, W)
    # the clear dome: the game shows only what it reflects (characters/materials.ts)
    used = np.unique(shell)
    remap = np.full(len(spos), -1)
    remap[used] = np.arange(len(used))
    mat = bl.material(f'{name}_cornea', (0.02, 0.02, 0.02), rough=0.03)
    mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 0.08
    mat.surface_render_method = 'BLENDED'
    o = bl.mesh(f'{name}_cornea', gaze(spos[used]), remap[shell], mat, suv[used])
    person.skin(o, sJ[used], sW[used])
