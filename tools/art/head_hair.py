"""Brows and cropped hair as individual strands, plus the pack's lashes."""
import numpy as np

import mh, tex, bl
from head_skin import MID


def strands(rng, pos, uv, normals, tris, weight_of, count, direction, length, width, lift):
    """Scatter thin tapered blades over triangles, picked where `weight_of(uv)` is high.

    Returns (verts, faces, nearest source vertex per vert).
    """
    a, b, c = (pos[tris[:, k]] for k in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    verts, faces, src = [], [], []
    if not len(tris):
        return verts, faces, src
    chance = area * np.clip(weight_of(uv[tris].mean(1)) * 3, 0, 1)
    if chance.sum() <= 0:
        return verts, faces, src
    pick = rng.choice(len(tris), size=count * 3, p=chance / chance.sum())
    made = 0
    for t in pick:
        if made >= count:
            break
        w = rng.dirichlet((1, 1, 1))
        idx = tris[t]
        at_uv = w @ uv[idx]
        if weight_of(at_uv[None])[0] < rng.random():
            continue
        p, n = w @ pos[idx], w @ normals[idx]
        n /= np.linalg.norm(n)
        d = np.array(direction(p, at_uv), np.float64)
        d += rng.normal(0, 0.18, 3)
        d -= n * (d @ n)
        d /= max(np.linalg.norm(d), 1e-9)
        side = np.cross(n, d) * width * rng.uniform(0.7, 1.2) * 0.5
        ln = length * rng.uniform(0.6, 1.3)
        root = p + n * 0.0001
        tip = root + d * ln + n * lift * ln
        k = len(verts)
        verts += [root - side, root + side, tip]
        faces.append((k, k + 1, k + 2))
        src += [idx[w.argmax()]] * 3
        made += 1
    return verts, faces, src


def build(PKG, person, f, name, TMP, pos, uv, tris, J, W, eye_l, eye_r):
    from head import vertex_normals, proxy
    rng = np.random.default_rng(f['seed'])
    normals = vertex_normals(pos, tris)
    head = (uv[tris[:, 0], 0] > 0.62) & (uv[tris[:, 0], 1] < 0.853)
    htris = tris[head]
    colour = tuple(float(c) ** 2.2 for c in f['hair'])
    mats = {
        'eyebrows': bl.material(f'{name}_eyebrows', tuple(c * 2.4 for c in colour), rough=0.55, double=True),
        'hair': bl.material(f'{name}_hair', tuple(c * 1.3 for c in colour), rough=0.5, double=True),
    }

    def add(label, verts, faces, src):
        if not len(faces):
            return
        o = bl.mesh(f'{name}_{label}', np.array(verts), np.array(faces), mats[label], smooth=True)
        person.skin(o, J[np.array(src)], W[np.array(src)])

    # brows: a tapering arc, hairs running outward and up at the inner end, flat at the tail
    arc_v = np.array([0.012, 0.030, 0.052, 0.074])
    arc_u = np.array([0.8215, 0.8125, 0.8110, 0.8180])
    thick = np.array([0.0052, 0.0056, 0.0042, 0.0022])

    def brow_weight(sign):
        def w(q):
            x = (q[:, 1] - MID) * sign
            d = (q[:, 0] - np.interp(x, arc_v, arc_u)) / np.interp(x, arc_v, thick)
            return np.exp(-d ** 4) * ((x > 0.009) & (x < 0.077))
        return w

    out = [], [], []
    for sign in (1, -1):
        eye = eye_l if eye_l[0] * sign * (1 if eye_l[0] > 0 else -1) > 0 else eye_r
        # +x is his left; in the UV layout v above the centre line is one side, find which by looking
        side_v = uv[htris].mean(1)[:, 1] - MID
        side_x = pos[htris].mean(1)[:, 0]
        x_sign = np.sign((side_v * sign * side_x).sum()) or 1.0

        def flow(p, q, x_sign=x_sign, sign=sign):
            inner = np.clip(1 - ((q[1] - MID) * sign - 0.012) / 0.03, 0, 1)
            return (x_sign * (1 - 0.75 * inner), 0.0, 0.15 + inner * 0.9 - 0.3 * (1 - inner))

        v, fc, s = strands(rng, pos, uv, normals, htris, brow_weight(sign), 390, flow, 0.0082, 0.00045, 0.10)
        base = len(out[0])
        out[0].extend(v)
        out[1].extend(tuple(i + base for i in t) for t in fc)
        out[2].extend(s)
    add('eyebrows', *out)

    # cropped hair where the helmet does not cover: temples, sideburns, above the ears and the nape
    z_eye = (eye_l[2] + eye_r[2]) / 2

    def hair_weight(q):
        u, x = q[:, 0], np.abs(q[:, 1] - MID)
        sideburn = (x > 0.108) & (x < 0.134) & (u > 0.79) & (u < 0.862)
        temple = (x > 0.092) & (x < 0.16) & (u > 0.73) & (u < 0.815)
        back = (x > 0.188) & (u > 0.70) & (u < 0.985)
        return np.clip(sideburn * 0.9 + temple * 0.8 + back * 1.0, 0, 1)

    def down_back(p, q):
        return (0.0, 0.35, -1.0)

    zs = pos[htris].mean(1)[:, 2]
    low = htris[(zs < z_eye + 0.05) & (zs > z_eye - 0.09)]
    add('hair', *strands(rng, pos, uv, normals, low, hair_weight, 1800, down_back, 0.0080, 0.0006, 0.18))

    # lashes
    lp, lu, lt, lj, lw, meta = proxy(PKG, person, 'eyelashes-eyelashes01')
    a = tex.load(meta['texture'], 512).copy()
    a[..., :3] *= np.array((0.12, 0.09, 0.08), np.float32)
    a[..., 3] = np.clip(a[..., 3] * 1.25, 0, 1)
    out_path = TMP / f'{name}_eyelashes.png'
    tex.save(out_path, a)
    o = bl.mesh(f'{name}_eyelashes', lp, lt,
                bl.material(f'{name}_eyelashes', tex=out_path, rough=0.5, alpha='blend', double=True), lu)
    person.skin(o, lj, lw)
