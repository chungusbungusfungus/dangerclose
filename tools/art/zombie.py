"""The zombie: a townsperson first, then decayed, torn and bloodied."""
import math
import numpy as np
import mh, tex, bl
from pose import Pose, rot, B

BLOOD = np.array([0.125, 0.020, 0.013], np.float32)
DRIED = np.array([0.075, 0.033, 0.022], np.float32)


def norm(v):
    v = np.asarray(v, np.float32)
    return v / np.float32(np.linalg.norm(v) + 1e-9)


def rivulet(P, start, length, width, seed, down=(0, 0, -1), side=(1, 0, 0), depth=0.03):
    """One run of blood: thin, wandering, narrowing, with a bead where it stopped."""
    down = norm(down)
    side = norm(np.asarray(side, np.float32) - down * float(np.dot(side, down)))
    out = np.cross(down, side).astype(np.float32)
    d = P - np.asarray(start, np.float32)
    s, l, w = d @ down, d @ side, d @ out
    t = np.clip(s / length, 0, 1)
    q = np.stack([s, s * 0, s * 0 + seed * 3.7], -1)
    l = l - (tex.fbm(q, 22, 3, seed) - 0.5) * 0.016 * tex.smooth(0, 0.04, s)
    wid = width * (1.0 - 0.55 * t) * (0.7 + 0.6 * tex.noise3(q, 90, seed + 1))
    wid = wid + width * 0.7 * np.exp(-((s - length) / 0.008) ** 2)
    m = tex.smooth(wid * 1.25, wid * 0.55, np.abs(l))
    return (m * tex.smooth(-0.012, 0.004, s) * tex.smooth(length + 0.012, length, s) * tex.smooth(depth * 1.3, depth, np.abs(w))).astype(np.float32)


def soak(P, centre, rx, up, down, seed, depth=0.16):
    """A wet patch in cloth: one shape, hanging lower than it rose, with a wandering edge.

    Returns (how soaked, the darker tide line where it dried at the edge)."""
    d = P - np.asarray(centre, np.float32)
    dz = np.where(d[..., 2] > 0, d[..., 2] / up, d[..., 2] / down)
    r = np.sqrt((d[..., 0] / rx) ** 2 + dz ** 2 + (d[..., 1] / depth) ** 2)
    r = r + (tex.fbm(P * np.array([1.6, 1.6, 0.7], np.float32), 16, 4, seed) - 0.5) * 1.7
    r = r + (tex.fbm(P, 130, 2, seed + 1) - 0.5) * 0.35
    fill = tex.smooth(1.12, 0.55, r)
    tide = np.exp(-((r - 0.98) / 0.07) ** 2)
    return fill.astype(np.float32), tide.astype(np.float32)


def stain(col, amount, tide, strength=1.0):
    """Blood soaked into whatever is there: the weave and the print still show through."""
    a = np.clip(amount * strength, 0, 1)[..., None]
    wet = col * np.array([0.34, 0.085, 0.065], np.float32) + np.array([0.030, 0.006, 0.004], np.float32)
    col = col * (1 - a) + wet * a
    return tex.mix(col, [0.11, 0.035, 0.018], np.clip(tide * strength, 0, 1) * 0.55)


def wound(pos, normals, target, toward, axis, a, b, depth, kind, seed):
    """A wound sat on the skin: the surface point nearest `target` that faces `toward`."""
    d = np.linalg.norm(pos - np.asarray(target), axis=1)
    d = d + 0.05 * (1 - np.clip(normals @ norm(toward), 0, 1))
    i = int(np.argmin(d))
    n = norm(normals[i])
    t = norm(np.asarray(axis, np.float32) - n * float(np.dot(axis, n)))
    return dict(c=pos[i].astype(np.float32), n=n, t=t, s=np.cross(n, t).astype(np.float32),
                a=a, b=b, depth=depth, kind=kind, seed=seed)


def wound_coords(P, w):
    """(distance in wound radii with a ragged edge, along, across, near enough in depth)."""
    d = P - w['c']
    u, v, h = d @ w['t'], d @ w['s'], d @ w['n']
    r = np.sqrt((u / w['a']) ** 2 + (v / w['b']) ** 2)
    if w['kind'] == 'claw':  # three gashes side by side
        r = np.full(u.shape, 9.0, np.float32)
        for k, (off, long_) in enumerate(((-1.0, 0.8), (0.0, 1.0), (1.05, 0.65))):
            vv = v - off * w['b'] * 1.05 - u * 0.12 * (k - 1)
            r = np.minimum(r, np.sqrt((u / (w['a'] * long_)) ** 2 + (vv / (w['b'] * 0.42)) ** 2))
    rag = 0.55 if w['kind'] == 'gash' else 1.0  # a split stays long; a bite is torn every way
    r = r + rag * ((tex.fbm(P, 75, 3, w['seed']) - 0.5) * 1.1 + (tex.noise3(P, 320, w['seed'] + 2) - 0.5) * 0.45)
    near = np.abs(h) < max(w['a'], 0.03)
    return np.where(near, r, 9.0).astype(np.float32), u, v


def wound_height(P, wounds):
    """Metres along the normal: torn out in the middle, the edge standing proud."""
    h = np.zeros(P.shape[:-1], np.float32)
    for w in wounds:
        r, u, v = wound_coords(P, w)
        hole = tex.smooth(1.05, 0.35, r)
        lumps = (tex.fbm(P, 170, 3, w['seed'] + 4) - 0.5) * 0.007 * hole
        lip = np.exp(-((r - 1.18) / 0.17) ** 2) * 0.0028
        h += -w['depth'] * hole + lumps + lip
    return h.astype(np.float32)


def wound_paint(col, rough, P, wounds):
    for w in wounds:
        r, u, v = wound_coords(P, w)
        s_ = w['seed']
        bruise = tex.smooth(2.5, 1.1, r + (tex.fbm(P, 40, 3, s_ + 5) - 0.5) * 1.2)
        col = tex.mix(col, col * np.array([0.72, 0.48, 0.55], np.float32), bruise * 0.85)
        lip = np.exp(-((r - 1.17) / 0.13) ** 2)
        col = tex.mix(col, col * np.array([1.45, 1.22, 1.12], np.float32), lip * 0.75)  # skin peeled back and drained, its own colour
        flesh = tex.smooth(1.10, 1.0, r)
        q = np.stack([u * 0.12, v, v * 0], -1)
        fibre = tex.fbm(q, 340, 3, s_ + 6)
        meat = tex.mix([0.13, 0.012, 0.010], [0.40, 0.10, 0.075], tex.smooth(0.35, 0.72, fibre))
        meat = tex.mix(meat, [0.60, 0.45, 0.26], tex.smooth(0.70, 0.80, tex.noise3(P, 260, s_ + 7)) * tex.smooth(0.55, 0.85, r) * 0.8)
        meat = tex.mix(meat, [0.035, 0.004, 0.003], tex.smooth(0.85, 0.25, r + (tex.fbm(P, 130, 3, s_ + 8) - 0.5) * 0.9))
        col = col * (1 - flesh[..., None]) + meat * flesh[..., None]
        col = tex.mix(col, [0.09, 0.004, 0.003], np.exp(-((r - 1.02) / 0.055) ** 2) * 0.85)  # clotted cut edge
        rough = rough * (1 - flesh) + (0.16 + 0.25 * fibre) * flesh
        if w['kind'] == 'bite':  # the two arcs of teeth that did it
            d = P - w['c']
            ang = np.arctan2(v / w['b'], u / w['a'])
            rr = np.hypot(u / (w['a'] * 1.55), v / (w['b'] * 1.65))
            teeth = np.exp(-((rr - 1.0) / 0.09) ** 2) * tex.smooth(0.2, 0.75, np.cos(ang * 13)) * tex.smooth(0.25, 0.6, np.abs(np.sin(ang)))
            teeth = teeth * (np.abs(d @ w['n']) < 0.03)
            col = tex.mix(col, [0.085, 0.006, 0.004], np.clip(teeth * 1.3, 0, 1))
    return col, rough


def tear_shape(Pt, centre, angle, long_, wide, seed):
    """A rip: a jagged slit, not a round hole. Returns (metres outside the torn edge, along -1..1, across)."""
    d = Pt - np.asarray(centre, np.float32)
    ca, sa = math.cos(angle), math.sin(angle)
    u = d[..., 0] * ca + d[..., 2] * sa
    v = d[..., 2] * ca - d[..., 0] * sa
    q = np.stack([u, u * 0, u * 0 + seed], -1)
    v = v + (tex.fbm(q, 45, 3, seed) - 0.5) * wide * 1.3 + (tex.noise3(Pt, 190, seed + 1) - 0.5) * 0.008
    s = u / long_
    half = wide * np.clip(1 - s * s, 0, 1) * (0.75 + 0.5 * tex.noise3(q, 38, seed + 2))
    out = np.where(np.abs(s) < 1, np.abs(v) - half, np.hypot((np.abs(s) - 1) * long_, v))
    out = np.where(np.abs(d[..., 1]) < 0.09, out, 1.0)
    return out.astype(np.float32), s.astype(np.float32), v.astype(np.float32)


# The townspeople they were. Each has a body, a face, a trade you can read from across the street,
# a stage of decay (1 fresh, 3 far gone) and `flip`, which mirrors the wounds so no two are hurt alike.
# garments: (MakeHuman proxy, paint style, colour, second colour)
KINDS = {
    'zombie': dict(  # garage mechanic, fifties
        shape=dict(gender=1, age_years=54, muscle=0.58, weight=0.55, race=(0.05, 0.05, 0.9)),
        garments=[('clothes-male_worksuit01', 'overalls', (0.24, 0.36, 0.44), (0.62, 0.57, 0.46))],
        shoes=('clothes-shoes04', (0.23, 0.15, 0.09)), skin='old_caucasian_male', hair='short01', hair_tint=(0.95, 0.90, 0.82), grey=True,
        brows='eyebrow006', decay=2, flip=1),
    'zombie_b': dict(  # ward nurse
        shape=dict(gender=0, age_years=34, muscle=0.40, weight=0.50, race=(0.15, 0.25, 0.6)),
        garments=[('clothes-female_casualsuit01', 'scrubs', (0.27, 0.47, 0.48), (0.80, 0.80, 0.76))],
        shoes=('clothes-shoes02', (0.75, 0.74, 0.70)), skin='middleage_caucasian_female', hair='ponytail01',
        hair_tint=(0.22, 0.13, 0.08), brows='eyebrow001', decay=1, flip=-1),
    'zombie_c': dict(  # road crew, heavy build
        shape=dict(gender=1, age_years=41, muscle=0.66, weight=0.74, race=(0.85, 0.05, 0.1)),
        garments=[('clothes-cortu_cargo_pants', 'trousers', (0.40, 0.33, 0.21), None),
                  ('clothes-male_casualsuit04', 'hivis', (0.95, 0.42, 0.04), (0.44, 0.44, 0.42))],
        shoes=('clothes-shoes05', None), skin='middleage_african_male', hair='short04', hair_tint=(0.07, 0.06, 0.05),
        brows='eyebrow004', beard='wdg_scruffy_beard', beard_tint=(0.8, 0.75, 0.7), decay=2, flip=-1),
    'zombie_d': dict(  # morning jogger
        shape=dict(gender=1, age_years=26, muscle=0.55, weight=0.34, race=(0.05, 0.85, 0.1)),
        garments=[('clothes-cortu_jeans_shorts', 'shorts', (0.09, 0.10, 0.14), (0.75, 0.75, 0.72)),
                  ('clothes-toigo_basic_tucked_t-shirt', 'runshirt', (0.74, 0.16, 0.10), (0.85, 0.83, 0.78))],
        shoes=('clothes-shoes06', (0.70, 0.72, 0.74)), skin='young_asian_male', hair='short03', hair_tint=(0.06, 0.05, 0.04),
        brows='eyebrow003', decay=1, flip=1),
    'zombie_e': dict(  # office worker
        shape=dict(gender=0, age_years=45, muscle=0.35, weight=0.60, race=(0.8, 0.05, 0.15)),
        garments=[('clothes-female_elegantsuit01', 'office', (0.76, 0.74, 0.68), (0.25, 0.24, 0.25))],
        shoes=('clothes-shoes01', None), skin='middleage_african_female', hair='bob02', hair_tint=(0.08, 0.06, 0.05),
        brows='eyebrow008', decay=2, flip=1),
    'zombie_f': dict(  # shop manager
        shape=dict(gender=1, age_years=38, muscle=0.40, weight=0.66, race=(0.05, 0.15, 0.8)),
        garments=[('clothes-male_elegantsuit01', 'suit', (0.36, 0.36, 0.38), (0.80, 0.78, 0.72))],
        shoes=('clothes-shoes03', None), skin='young_caucasian_male', hair='short01', hair_tint=(0.30, 0.16, 0.07),
        brows='eyebrow002', decay=3, flip=-1),
    'zombie_g': dict(  # pensioner
        shape=dict(gender=0, age_years=76, muscle=0.25, weight=0.40, race=(0.05, 0.1, 0.85)),
        garments=[('clothes-toigo_wool_pants', 'trousers', (0.40, 0.33, 0.27), None),
                  ('clothes-toigo_fisherman_sweater', 'knit', (0.60, 0.45, 0.46), None)],
        shoes=('clothes-shoes02', None), skin='old_caucasian_female', hair='short04', hair_tint=(1.5, 1.5, 1.45), grey=True,
        brows='eyebrow007', decay=3, flip=1),
    'zombie_h': dict(  # beat officer
        shape=dict(gender=1, age_years=31, muscle=0.62, weight=0.55, race=(0.25, 0.1, 0.65)),
        garments=[('clothes-male_casualsuit04', 'police', (0.09, 0.115, 0.21), (0.75, 0.62, 0.24))],
        shoes=('clothes-shoes04', None), skin='middleage_caucasian_male', hair='short02', hair_tint=(0.09, 0.07, 0.05),
        brows='eyebrow005', decay=1, flip=-1),
}


def subdivide(pos, uv, tris, J, W):
    """Split every triangle in four, so cloth has enough points to fold."""
    edges = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1)
    uniq, inv = np.unique(edges, axis=0, return_inverse=True)
    a, b = uniq[:, 0], uniq[:, 1]
    n, m = len(pos), len(tris)
    ab, bc, ca = (inv.ravel()[i * m:(i + 1) * m] + n for i in range(3))
    t0, t1, t2 = tris.T
    faces = np.concatenate([np.stack(f, 1) for f in ((t0, ab, ca), (ab, t1, bc), (ca, bc, t2), (ab, bc, ca))])
    mid = lambda x: np.concatenate([x, (x[a] + x[b]) / 2])
    J2 = np.concatenate([np.concatenate([J, J], 1), np.concatenate([J[a], J[b]], 1)])
    W2 = np.concatenate([np.concatenate([W, W * 0], 1), np.concatenate([W[a] / 2, W[b] / 2], 1)])
    return mid(pos), mid(uv), faces, J2, W2


def folds(P, joints, seed):
    """Height in metres of the creases cloth makes where a body bends, and how deep in a crease each point is."""
    h = (tex.fbm(P * np.array([1, 1, 1.7], np.float32), 14, 3, seed) - 0.3) * 0.012
    shade = np.zeros(P.shape[:-1], np.float32)
    wob = tex.fbm(P, 13, 3, seed + 5) * 15
    spots = []
    for s in ('Left', 'Right'):
        j = lambda n: np.asarray(joints[B + s + n][0], np.float32)
        hip, knee, foot, sh, elbow, wrist = (j(n) for n in ('UpLeg', 'Leg', 'Foot', 'Arm', 'ForeArm', 'Hand'))
        spots += [(knee, knee - hip, 0.12, 0.011, 0.052), (foot + (0, 0, 0.07), (0, 0, 1), 0.11, 0.013, 0.044),
                  (hip + (0, -0.06, -0.07), (0.6 if s == 'Left' else -0.6, 0, 1), 0.13, 0.010, 0.056),
                  (elbow, wrist - sh, 0.10, 0.009, 0.042), (sh + (0, 0, -0.09), (0.4, 0, 1), 0.09, 0.008, 0.055)]
    waist = np.asarray(joints[B + 'Spine'][0], np.float32)
    spots += [(waist + (x, -0.08, 0), (0.15, 0, 1), 0.14, 0.009, 0.060) for x in (-0.09, 0.09)]
    for i, (centre, axis, reach, height, wave) in enumerate(spots):
        d = P - np.asarray(centre, np.float32)
        env = np.exp(-(np.linalg.norm(d, axis=-1) / reach) ** 2)
        axis = np.asarray(axis, np.float32) / np.float32(np.linalg.norm(axis))
        ridge = (0.5 + 0.5 * np.sin((d @ axis) / wave * 2 * math.pi + wob + i)) ** 2
        here = env * tex.smooth(0.30, 0.62, tex.fbm(P, 19, 2, seed + 9 + i)).astype(np.float32)
        h = h + here * ridge * height
        shade = np.maximum(shade, here * (1 - ridge))
    return h.astype(np.float32), shade


def texel_size(pos, uv, tris, size):
    a = np.linalg.norm(np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]]), axis=1).sum()
    e1, e2 = uv[tris[:, 1]] - uv[tris[:, 0]], uv[tris[:, 2]] - uv[tris[:, 0]]
    b = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() * size * size
    return math.sqrt(a / max(b, 1e-9))


def paint(style, main, second, src, Pt, joints):
    """The garment as it was bought. Flat-dyed pieces ignore the source picture, which carries a logo."""
    main = np.array(main, np.float32)
    second = None if second is None else np.array(second, np.float32)
    lum = src @ np.array([0.3, 0.59, 0.11], np.float32)
    x, y, z = Pt[..., 0], Pt[..., 1], Pt[..., 2]
    zj = lambda n: joints[B + n][0][2]
    waist, chest, neck = zj('Spine') - 0.02, zj('Spine2'), zj('Neck')
    front = y < -0.02
    grain = 0.90 + 0.14 * tex.noise3(Pt, 240, 301) + 0.05 * (tex.fbm(Pt, 40, 3, 302) - 0.5)
    col = main * grain[..., None]

    def put(mask, colour, strength=1.0):
        return tex.mix(col, np.asarray(colour, np.float32) * grain[..., None], mask * np.float32(strength))

    def box(cx, cz, w, h):
        return front & (np.abs(x - cx) < w) & (np.abs(z - cz) < h)

    if style == 'overalls':
        tee = (lum > 0.62) & (z > waist - 0.05) & (np.abs(src[..., 0] - src[..., 2]) < 0.12)
        cloth = lum[(~tee) & (lum > 0.15)]
        detail = np.clip(lum / (float(np.median(cloth)) if cloth.size else 0.5), 0.35, 1.45)
        detail = np.clip(lum / (float(np.median(cloth)) if cloth.size else 0.5), 0.72, 1.18)
        twill = 0.93 + 0.14 * tex.noise3(Pt * np.array([1, 1, 3.0], np.float32) + x[..., None] * 2, 300, 304)
        col = main * (grain * detail * twill)[..., None]
        # an old flannel work shirt under the bib: a faded check
        warp_ = x + y * 0.6
        a_ = tex.smooth(0.30, 0.55, np.abs((warp_ / 0.052) % 1 - 0.5) * 2)
        b_ = tex.smooth(0.30, 0.55, np.abs((z / 0.052) % 1 - 0.5) * 2)
        flannel = tex.mix([0.42, 0.40, 0.33], [0.24, 0.27, 0.24], (a_ + b_) * 0.5)
        line = np.maximum(np.abs((warp_ / 0.052) % 1 - 0.5) < 0.035, np.abs((z / 0.052) % 1 - 0.5) < 0.035)
        flannel = tex.mix(flannel, [0.30, 0.17, 0.11], line * 0.6)
        col = np.where(tee[..., None], flannel * (grain * np.clip(0.55 + lum * 0.6, 0.7, 1.1))[..., None], col)
        col = put(box(0.065, chest + 0.01, 0.042, 0.019), (0.62, 0.58, 0.46))  # name patch
        col = put(box(0.065, chest + 0.01, 0.028, 0.005), (0.45, 0.08, 0.06))
        grease = tex.smooth(0.52, 0.70, tex.fbm(Pt, 11, 5, 303)) * (~tee)
        col = tex.mix(col, [0.07, 0.06, 0.05], grease * 0.3)
    elif style == 'scrubs':
        col = put((z < waist) & (z > waist - 0.035), main * 0.6)
        col = put(front & (np.abs(x) < 0.085) & (np.abs(z - (neck - 0.14) - np.abs(x) * 1.1) < 0.012) & (z < neck - 0.02), main * 0.5)  # V neck
        col = put(box(0.075, chest - 0.04, 0.048, 0.004), main * 0.45)
        col = put(box(-0.075, chest - 0.01, 0.030, 0.042), second)  # identity badge
        col = put(box(-0.075, chest + 0.005, 0.012, 0.014), (0.30, 0.22, 0.18))
        col = put(box(-0.075, chest - 0.03, 0.022, 0.004), (0.10, 0.10, 0.12))
    elif style == 'hivis':
        col = np.array((0.26, 0.30, 0.34), np.float32) * grain[..., None]
        vest = (np.abs(x) < 0.19) & (z > waist - 0.03) & (z < neck - 0.01)
        vest &= ~(front & (np.abs(x) < 0.012 + np.maximum(z - chest, 0) * 0.45))
        col = put(z < waist - 0.03, (0.10, 0.13, 0.19))
        col = put(vest, main)
        band = vest & ((np.abs(z - (waist + 0.07)) < 0.028) | ((np.abs(np.abs(x) - 0.095) < 0.022) & (z > waist + 0.07)))
        col = put(band, second * 1.6)
    elif style == 'police':
        col = put(z < waist - 0.02, main * 0.7)
        col = put(np.abs(z - waist) < 0.025, (0.025, 0.022, 0.02))  # belt
        col = put(box(0.0, waist, 0.022, 0.018), second)
        col = put(front & (np.hypot(x - 0.08, (z - chest - 0.03) * 0.85) < 0.030), second)  # badge
        col = put(box(-0.08, chest + 0.03, 0.035, 0.008), (0.75, 0.75, 0.72))
        col = put(front & (np.abs(x) < 0.004) & (z > waist), main * 0.4)
        col = put((np.abs(x) > 0.20) & (np.abs(z - (neck - 0.11)) < 0.030), (0.45, 0.38, 0.15), 0.8)  # shoulder flash
    elif style == 'office':
        blouse = z > waist
        stripe = np.clip((src[..., 0] - src[..., 1]) * 5, 0, 1)
        col = main * (grain * (1 - 0.22 * stripe))[..., None]
        col = put(~blouse, second)
        col = put(front & (np.abs(x) < 0.008) & blouse, main * 0.6)
    elif style == 'suit':
        light = tex.smooth(0.30, 0.55, lum)
        col = main * (grain * np.clip(0.75 + lum * 1.6, 0.6, 1.3))[..., None]
        col = put(light, second)
        tie = front & (np.abs(x) < 0.024 - np.clip(z - chest, 0, 1) * 0.04) & (z < neck - 0.035) & (z > waist + 0.02)
        col = put(tie, (0.42, 0.05, 0.05))
    elif style == 'runshirt':
        col = put((np.abs(x) < 0.21) & (np.abs(z - chest + 0.01) < 0.022), second)
        col = put((np.abs(x) < 0.21) & (np.abs(z - chest + 0.05) < 0.007), second)
    elif style == 'shorts':
        col = put((np.abs(x) > 0.165) & (np.abs(y) < 0.018), second)
    elif style == 'knit':
        rib = 0.5 + 0.5 * np.sin(x * 2 * math.pi / 0.018 + np.sin(z * 2 * math.pi / 0.05) * 1.3)
        col = col * (0.82 + 0.28 * rib)[..., None]
        col = put(front & (np.abs(x) < 0.016) & (z < neck - 0.06), main * 0.6)
        col = put(front & (np.abs(x) < 0.008) & (np.abs((z % 0.085) - 0.04) < 0.008), (0.16, 0.11, 0.08))
    else:  # plain trousers
        col = put((z > waist - 0.06) & (z < waist - 0.02), (0.07, 0.055, 0.04))
        col = put((np.abs(y) < 0.006) & (np.abs(x) > 0.12), main * 0.55)
    return col


def snarl(c, P, seed):
    """The upper lip drawn back off the teeth, more on one side; the lower one slack. MakeHuman space (y up)."""
    P = P.copy()
    lips = []
    for m_ in ('mouth/mouth-upperlip-volume-decr', 'mouth/mouth-lowerlip-volume-decr'):
        idx, delta = c.PKG.morphs[m_]
        mag = np.linalg.norm(delta, axis=1)
        lips.append(P[idx[(mag > 0.5 * mag.max()) & (idx < 13380)]])
    up, low = lips
    body = np.zeros(len(P), bool)
    body[np.unique(c.PKG.body_attrs['_MH'].ravel())] = True
    for part, dy, sign in ((up, 0.0062, 1), (low, -0.0035, -1)):
        mid = part.mean(0)
        d = P - mid
        lean = 1 + (0.45 if seed % 2 else -0.45) * np.clip(d[:, 0] / 0.02, -1, 1)
        w = np.exp(-(d[:, 0] / 0.021) ** 2 - ((d[:, 1] - sign * 0.002) / 0.0085) ** 2 - (d[:, 2] / 0.022) ** 2)
        # keep the other lip where it is
        w = w * body * (np.clip((d[:, 1] * sign + 0.009) / 0.006, 0, 1))
        P[:, 1] += dy * w * (lean if sign > 0 else 1)
        P[:, 2] -= 0.0015 * w
    return P


def build(c, name='zombie'):
    bl.reset()
    k = KINDS[name]
    F, decay = k['flip'], k['decay']
    seed = list(KINDS).index(name)
    off = np.array([seed * 1.37, seed * 0.71, seed * 2.11], np.float32)  # no two rot in the same places
    thin = 0.5 + 0.2 * decay
    P = c.PKG.shape(**k['shape'], detail={
        'cheek/l-cheek-volume-decr': min(thin, 1), 'cheek/r-cheek-volume-decr': min(thin, 1), 'cheek/l-cheek-bones-incr': 0.5,
        'cheek/r-cheek-bones-incr': 0.5, 'head/head-fat-decr': thin * 0.8, 'eyes/l-eye-bag-incr': 0.7, 'eyes/r-eye-bag-incr': 0.7,
        'nose/nose-hump-incr': 0.4 * (seed % 2), 'neck/neck-scale-horiz-decr': 0.4, 'mouth/mouth-upperlip-volume-decr': 0.5,
        'mouth/mouth-angles-down': 0.6,
        **({'chin/chin-width-incr': 0.6, 'head/head-square': 0.4} if seed in (2, 7) else {}),
        **({'head/head-square': 0.3, 'chin/chin-prominent-incr': 0.5} if seed == 5 else {}),
    }, expressions={'expr/mouth-open': (0.78, 0.55, 0.68, 0.85, 0.65, 0.55, 0.75, 0.6)[seed], 'expr/eye-left-opened-up': 0.5,
                    'expr/eye-right-opened-up': 0.1, 'expr/eye-right-closure': 0.25 * (seed % 3 == 0),
                    'expr/eyebrows-left-inner-up': 0.6, 'expr/eyebrows-right-down': 0.7, 'expr/nose-left-elevation': 0.5,
                    'expr/mouth-depression': 0.5, 'expr/mouth-elevation': 0.55, 'expr/mouth-upward-retraction': 0.6, 'expr/neck-platysma': 0.7})
    P = snarl(c, P, seed)
    person = c.Person(name, P)
    worn = [g[0] for g in k['garments']] + [k['shoes'][0]]
    pos, uv, tris, J, W, mhi = c.PKG.body(P)          # whole body, so tears show skin
    pos = mh.to_blender(pos)
    normals = c.normals_of(pos, tris)
    covered = np.zeros(c.PKG.N, bool)
    for full in worn:
        for lo, hi in c.PKG.meta(full).get('deleteVerts', []):
            covered[lo:hi + 1] = True
    eyes = mh.to_blender(c.PKG.proxy('eyes-high-poly', P)[0])
    eyeL, eyeR = eyes[eyes[:, 0] > 0].mean(0), eyes[eyes[:, 0] < 0].mean(0)
    teeth = mh.to_blender(c.PKG.proxy('teeth-teeth_base', P)[0])
    mouth = teeth.mean(0) + (0, -0.018, -0.006)
    J_ = person.joints
    hands = [J_[B + s + 'Hand'][0] for s in ('Left', 'Right')]
    z_neck = J_[B + 'Neck'][0][2]
    z_knee = J_[B + 'RightLeg'][0][2]

    # rips: centre, slant, half length, half width
    rips = [((0.14, -0.04, z_neck - 0.09), -0.9, 0.075, 0.022), ((-0.11, -0.06, z_knee + 0.015), 0.12, 0.085, 0.030),
            ((-0.06, -0.12, z_neck - 0.33), 1.15, 0.075, 0.020), ((0.19, 0.0, z_neck - 0.42), -0.3, 0.050, 0.014),
            ((0.10, 0.13, z_neck - 0.2), 0.7, 0.085, 0.022), ((0.12, -0.07, z_knee - 0.17), -1.35, 0.080, 0.018)]
    rips = [((x * F, y, z), a * F, l, w_) for (x, y, z), a, l, w_ in rips[:(2, 4, 6)[decay - 1]]]

    body_n = c.normals_of(pos, tris)
    side = 'Left' if F > 0 else 'Right'
    elbow, wrist = J_[B + side + 'ForeArm'][0], J_[B + side + 'Hand'][0]
    wounds = [wound(pos, body_n, (0.05 * F, -0.04, z_neck + 0.03), (F, -0.8, 0), (0.5 * F, 0, -1), 0.036, 0.022, 0.011, 'bite', 122 + seed),
              wound(pos, body_n, elbow * 0.5 + wrist * 0.5, (0.5 * F, -0.6, 0.6), wrist - elbow, 0.052, 0.017, 0.0065, 'claw', 123 + seed)]
    if decay > 1:
        wounds.append(wound(pos, body_n, (-0.045 * F, eyeR[1], mouth[2] + 0.018), (-F, -1, 0), (-F, 0, -0.7), 0.030, 0.0075, 0.005, 'gash', 121 + seed))
    if decay > 2:
        wounds.append(wound(pos, body_n, (0.035 * F, eyeL[1] - 0.01, eyeL[2] + 0.055), (0, -1, 0.3), (F, 0, 0.35), 0.028, 0.006, 0.0035, 'gash', 125 + seed))

    # where the lips are: the vertices the lip-volume shapes move
    lipw = np.zeros(c.PKG.N, np.float32)
    for m_ in ('mouth/mouth-upperlip-volume-decr', 'mouth/mouth-lowerlip-volume-decr'):
        idx, delta = c.PKG.morphs[m_]
        mag = np.linalg.norm(delta, axis=1)
        lipw[idx] = np.maximum(lipw[idx], np.clip(mag / mag.max() * 1.8, 0, 1))
    lip_attr = np.repeat(lipw[mhi][:, None], 3, 1)
    lip_tex = tex.raster_uv(lip_attr, uv, tris, 2048)
    lip_texels = lip_tex[0][lip_tex[1]][:, 0]
    lipv = pos[lipw[mhi] > 0.5]
    lip_lo, lip_hi = lipv[:, 2].min(), lipv[:, 2].max()
    lip_front = lipv[:, 1].min()

    def skin_dress(img, Pt):
        Pn = Pt + off
        lum = img @ np.array([0.3, 0.59, 0.11], np.float32)
        col = tex.mix(img, np.repeat(lum[..., None], 3, -1), 0.45 + 0.1 * decay)
        col = (col - lum.mean()) * 1.15 + lum.mean()
        # ashen and waxy: never blue
        col = tex.mix(col, np.repeat((col @ np.array([0.3, 0.59, 0.11], np.float32))[..., None], 3, -1), 0.25)
        col = col * np.array([(0.74, 0.66, 0.58)[decay - 1], (0.71, 0.67, 0.60)[decay - 1], (0.62, 0.59, 0.54)[decay - 1]], np.float32)
        rough = np.full(lum.shape, 0.52, np.float32)
        k_ = 0.30 + 0.17 * decay
        # broad, soft mottling: greenish, bruised and waxy pale patches that run into each other
        g = tex.smooth(0.40, 0.75, tex.fbm(Pn, 13, 5, 102))
        col = tex.mix(col, col * np.array([0.82, 0.88, 0.70], np.float32), g * min(k_, 1))
        a = tex.smooth(0.45, 0.75, tex.fbm(Pn, 20, 5, 101))
        col = tex.mix(col, [0.36, 0.22, 0.20], a * 0.38 * k_)
        w = tex.smooth(0.48, 0.78, tex.fbm(Pn, 30, 4, 104))
        col = tex.mix(col, [0.66, 0.62, 0.47], w * 0.28)
        fine = tex.smooth(0.45, 0.85, tex.fbm(Pn, 150, 3, 103))
        col = tex.mix(col, [0.27, 0.17, 0.12], fine * 0.16)
        # veins, faint, showing through in places
        warp = np.stack([tex.fbm(Pn, 35, 3, s) for s in (110, 111, 112)], -1) * 0.035
        v = np.abs(tex.noise3(Pn + warp, 40, 113) - 0.5)
        v2 = np.abs(tex.noise3(Pn + warp * 2, 85, 114) - 0.5)
        veins = np.maximum(tex.smooth(0.040, 0.004, v), tex.smooth(0.044, 0.004, v2) * 0.55)
        veins *= tex.smooth(0.48, 0.68, tex.fbm(Pn, 11, 3, 115))
        col = tex.mix(col, [0.17, 0.20, 0.18], veins * min(0.22 + 0.08 * decay, 0.45))
        if decay > 1:  # skin going: soft dark bruises of settled blood
            d_ = tex.smooth(0.56, 0.78, tex.fbm(Pn, 12, 5, 140))
            col = tex.mix(col, col * np.array([0.62, 0.45, 0.50], np.float32), d_ * 0.25 * decay)
        for centre, angle, long_, wide in rips:
            out_ = tear_shape(Pt, centre, angle, long_, wide, 118)[0]
            col = tex.mix(col, [0.20, 0.09, 0.06], tex.smooth(0.03, 0.0, out_) * 0.5)
            raw = tex.smooth(0.015, 0.0, out_) * tex.smooth(0.46, 0.62, tex.fbm(Pt, 60, 4, 119))
            col = tex.mix(col, [0.17, 0.025, 0.018], raw * 0.85)
        # a dirty scalp with the roots showing, thinning out at the hairline
        sc = scalp(Pt, eyeL, seed)
        roots = tex.smooth(0.35, 0.7, tex.noise3(Pt, 620, 150))
        under = (0.40, 0.38, 0.35) if k.get('grey') else (0.07, 0.055, 0.045)
        col = tex.mix(col, col * np.array([0.55, 0.50, 0.45], np.float32), sc * 0.7)
        col = tex.mix(col, under, sc * roots * 0.55)
        # hollow sockets and bruised lids
        for e in (eyeL, eyeR):
            d_ = np.linalg.norm((Pt - e.astype(np.float32)) * np.array([1.0, 1.0, 1.15], np.float32), axis=-1)
            col = tex.mix(col, [0.19, 0.12, 0.11], tex.smooth(0.042, 0.014, d_) * 0.72)
            col = tex.mix(col, [0.12, 0.075, 0.07], tex.smooth(0.022, 0.013, d_) * 0.6)
        # dark, split lips and a black mouth behind them
        lips = tex.smooth(0.12, 0.6, lip_texels)
        cracks = tex.smooth(0.05, 0.0, np.abs(tex.noise3(Pt * np.array([1, 1, 0.25], np.float32), 520, 151) - 0.5))
        lip_col = tex.mix([0.14, 0.065, 0.075], [0.23, 0.11, 0.10], tex.fbm(Pt, 190, 3, 152))
        lip_col = tex.mix(lip_col, [0.05, 0.01, 0.012], cracks * 0.8)
        col = col * (1 - lips[..., None] * 0.95) + lip_col * lips[..., None] * 0.95
        around = tex.smooth(0.042, 0.014, np.linalg.norm((Pt - mouth) * np.array([0.8, 1, 1.3]), axis=-1))
        col = tex.mix(col, col * np.array([0.55, 0.42, 0.45], np.float32), around * (1 - lips) * 0.7)
        inside = (tex.smooth(0.030, 0.024, np.abs(Pt[..., 0])) * tex.smooth(lip_front + 0.014, lip_front + 0.024, Pt[..., 1])
                  * tex.smooth(lip_lo - 0.006, lip_lo + 0.002, Pt[..., 2]) * tex.smooth(lip_hi + 0.008, lip_hi, Pt[..., 2])
                  * tex.smooth(lip_front + 0.10, lip_front + 0.07, Pt[..., 1]))
        col = tex.mix(col, [0.055, 0.012, 0.012], inside * 0.95)
        rough = rough * (1 - lips) + 0.3 * lips
        col, rough = wound_paint(col, rough, Pt, wounds)
        # blood: it pooled, ran and dried. A smear round the mouth, runs off the chin and out of the wounds
        rng = np.random.default_rng(900 + seed)
        m = np.zeros(lum.shape, np.float32)
        smear = soak(Pt, mouth + (0.008 * F, -0.004, -0.022), 0.026, 0.016, 0.028, 130 + seed, depth=0.04)[0]
        halo = smear * 0.75
        for i in range(2 + seed % 2):
            x = (-0.020, 0.017, 0.004, -0.009)[i] * F
            m = np.maximum(m, rivulet(Pt, (x, mouth[1], lip_lo - 0.002), rng.uniform(0.03, 0.11), rng.uniform(0.002, 0.0055),
                                      160 + seed + i, depth=0.075))
        for j, w_ in enumerate(wounds):
            arm = w_['kind'] == 'claw'
            down = norm(wrist - elbow) if arm else np.array((0, 0, -1), np.float32)
            for i in range(2 if arm else 3):
                along = rng.uniform(-0.7, 0.7)
                start = w_['c'] + (w_['t'] * along * w_['a'] if arm else np.array((along * w_['b'], 0, -w_['b'] * 0.9), np.float32))
                run = rivulet(Pt, start, rng.uniform(0.045, 0.13), rng.uniform(0.0025, 0.005), 170 + seed + j * 5 + i,
                              down=down, side=w_['s'] if arm else (1, 0, 0), depth=0.04)
                m = np.maximum(m, run)
        for i, h_ in enumerate(hands):  # fingers that have been in it, darkest at the tips
            S = ('Left', 'Right')[i]
            along = norm(h_ - J_[B + S + 'ForeArm'][0])
            d = Pt - h_.astype(np.float32)
            t_ = d @ along
            near_ = tex.smooth(0.12, 0.09, np.linalg.norm(d - t_[..., None] * along, axis=-1)) * (t_ < 0.24)
            wob = (tex.fbm(Pt, 24, 4, 132 + seed + i) - 0.5) * 0.16
            amt = tex.smooth(0.035, 0.135, t_ + wob) * near_ * (1.0 if (i == 0 or seed % 2 == 0) else 0.6)
            broken = tex.smooth(0.30, 0.68, tex.fbm(Pt * np.array([1.0, 1.0, 1.0], np.float32), 55, 4, 141 + seed + i))
            amt = amt * (0.30 + 0.70 * broken)
            m = np.maximum(m, amt * tex.smooth(0.56, 0.72, tex.fbm(Pt, 80, 3, 143 + seed)) * 0.85)  # crusted in the creases
            halo = np.maximum(halo, amt)
        dry = tex.smooth(0.35, 0.65, tex.fbm(Pt, 40, 4, 136))
        col = stain(col, halo * (0.65 + 0.35 * tex.fbm(Pt, 90, 3, 139)), np.zeros_like(m), 0.9)
        rough = rough * (1 - halo * 0.6) + 0.3 * halo * 0.6
        col = col * (1 - m[..., None] * 0.93) + tex.mix([0.17, 0.012, 0.008], [0.085, 0.022, 0.014], dry) * m[..., None] * 0.93
        rough = rough * (1 - m) + (0.18 + dry * 0.35) * m
        grime = tex.smooth(0.45, 0.85, tex.fbm(Pn, 14, 5, 137))
        col = tex.mix(col, [0.27, 0.20, 0.13], grime * 0.25)
        return col * (0.90 + 0.20 * tex.noise3(Pt, 320, 138))[..., None], np.clip(rough, 0.15, 0.95)

    d, n, r = c.skin_textures(pos, uv, tris, k['skin'], name, skin_dress)
    Pw, pmask = tex.raster_uv(pos, uv, tris, 2048)
    height = np.zeros(pmask.shape, np.float32)
    height[pmask] = wound_height(Pw[pmask], wounds)
    base = tex.load(n)[..., :3] * 2 - 1
    bump = tex.normal_map(height, 1.0 / texel_size(pos, uv, tris, 2048)) * 2 - 1
    both = np.dstack([base[..., 0] + bump[..., 0], base[..., 1] + bump[..., 1], base[..., 2] * bump[..., 2]])
    both /= np.linalg.norm(both, axis=-1, keepdims=True)
    tex.save(n, both * 0.5 + 0.5, 92)
    skin_mat = bl.material(f'{name}_skin', tex=d, nrm=n, rtex=r, nstrength=1.3)
    cov = covered[mhi]
    near_tear = np.zeros(len(pos), bool)
    for centre, angle, long_, wide in rips:
        near_tear |= np.linalg.norm(pos - np.array(centre), axis=1) < long_ + 0.035
    keep = tris[(~cov[tris]).any(1) | near_tear[tris].any(1)]
    # finer triangles round each wound, so the hole and its torn edge have real shape
    fine_pos, fine_uv, fJ, fW = pos, uv, J, W
    fine_cov = cov.astype(np.float32)
    faces = keep
    for _ in range(2):
        near = np.zeros(len(fine_pos), bool)
        for w_ in wounds:
            near |= np.linalg.norm(fine_pos - w_['c'], axis=1) < w_['a'] * 1.8 + 0.01
        pick = near[faces].any(1)
        rest = faces[~pick]
        edges = np.sort(np.concatenate([faces[pick][:, [0, 1]], faces[pick][:, [1, 2]], faces[pick][:, [2, 0]]]), 1)
        uniq = np.unique(edges, axis=0)
        fine_cov = np.concatenate([fine_cov, (fine_cov[uniq[:, 0]] + fine_cov[uniq[:, 1]]) / 2])
        fine_pos, fine_uv, sub, fJ, fW = subdivide(fine_pos, fine_uv, faces[pick], fJ, fW)
        faces = np.concatenate([rest, sub])
    p2, u2, t2, j2, w2 = c.compact(fine_pos, fine_uv, faces, fJ, fW)
    cov2 = c.compact(fine_pos, fine_cov, faces, fJ, fW)[1]
    normals = c.normals_of(p2, t2)
    move = wound_height(p2.astype(np.float32), wounds) - 0.009 * (cov2 > 0.5)
    person.skin(bl.mesh(f'{name}_body', p2 + normals * move[:, None], t2, skin_mat, u2), j2, w2)

    # clothes: dyed, creased, torn, filthy
    for i, (full, style, main, second) in enumerate(k['garments']):
        label = f'clothes{i or ""}'
        cp, cu, ct, cj, cw, meta = c.PKG.proxy(full, P)
        cp, cu, ct, cj, cw = subdivide(mh.to_blender(cp), np.asarray(cu, np.float32), ct, np.asarray(cj), np.asarray(cw, np.float32))
        size = 2048
        src = tex.load(c.texture_of(f'{full}.webp'), size)[..., :3]
        Pt, mask = tex.raster_uv(cp, cu, ct, size)
        Pn = Pt + off
        h, crease = folds(Pt, J_, 250 + seed)
        col = src.copy()
        col[mask] = paint(style, main, second, src[mask], Pt[mask], J_)
        col *= (1 - crease * 0.20)[..., None]
        col *= (1 + np.clip(h * 8, 0, 0.07))[..., None]  # worn pale on the ridges
        sweat = tex.smooth(0.45, 0.85, tex.fbm(Pn, 6, 4, 201))
        col = col * (1 - sweat * 0.10)[..., None]
        # dirt where dirt gathers: hems, knees, seat, and a thin dust over the rest
        z = Pt[..., 2]
        gather = np.maximum((1 - tex.smooth(0.08, 0.48, z)), np.exp(-((z - z_knee) / 0.09) ** 2) * (Pt[..., 1] < -0.02) * 0.8)
        gather = np.maximum(gather, np.exp(-((z - 0.93) / 0.10) ** 2) * (Pt[..., 1] > 0.04) * 0.6)
        grit = 0.55 + 0.45 * tex.fbm(Pn, 85, 3, 212)
        dirt = tex.smooth(0.30, 0.80, tex.fbm(Pn, 17, 5, 211))
        col = tex.mix(col, [0.21, 0.165, 0.11], np.clip(gather * (0.35 + 0.65 * dirt) * grit, 0, 1) * 0.85)
        col = tex.mix(col, [0.23, 0.19, 0.13], tex.smooth(0.48, 0.85, tex.fbm(Pn, 11, 5, 202)) * grit * (0.18 + 0.09 * decay))
        # blood: soaked down the front from mouth and bite, running on below it
        rng = np.random.default_rng(700 + seed)
        amount, tide = soak(Pt, (mouth[0] - 0.012 * F, -0.12, z_neck - 0.095), 0.070 + 0.008 * (seed % 3), 0.065, 0.15, 203 + seed)
        for centre, rx, up, down, s_ in (((0.085 * F, -0.04, z_neck - 0.015), 0.060, 0.045, 0.10, 204),
                                         ((-0.11 * F, -0.08, z_knee + 0.24), 0.045, 0.05, 0.10, 205)):
            a2, t2_ = soak(Pt, centre, rx, up, down, s_ + seed)
            if s_ == 205:  # the thigh: a wiped, older smear
                a2 = a2 * (0.35 + 0.55 * tex.smooth(0.35, 0.65, tex.fbm(Pt * np.array([1, 1, 0.3], np.float32), 70, 3, 225)))
            amount, tide = np.maximum(amount, a2), np.maximum(tide * (1 - a2), t2_ * (1 - amount))
        run = np.zeros(mask.shape, np.float32)
        for i in range(6):
            start = (mouth[0] + rng.uniform(-0.085, 0.07), -0.11, z_neck - rng.uniform(0.10, 0.26))
            run = np.maximum(run, rivulet(Pt, start, rng.uniform(0.09, 0.30), rng.uniform(0.0025, 0.006), 220 + seed + i, depth=0.09))
        for i in range(3):  # a few drops, each with its little tail
            start = (rng.uniform(-0.13, 0.13), -0.09, rng.uniform(z_knee - 0.1, z_neck - 0.45))
            run = np.maximum(run, rivulet(Pt, start, rng.uniform(0.02, 0.07), rng.uniform(0.003, 0.005), 240 + seed + i, depth=0.12))
        alpha = np.ones(mask.shape, np.float32)
        torn = False
        for i, (centre, angle, long_, wide) in enumerate(rips):
            out_, s_, v_ = tear_shape(Pt, centre, angle, long_, wide, 206 + i)
            # loose threads still bridging the gap
            strand = tex.noise3(np.stack([s_ * long_ + v_ * 0.25, s_ * 0, s_ * 0 + i], -1), 330, 207) > 0.80
            gone = (out_ < 0) & ~(strand & (tex.noise3(Pt, 75, 208) > 0.47)) & mask
            near = tex.smooth(0.016, 0.004, out_)
            fray = tex.smooth(0.0065, 0.001, out_)
            col = tex.mix(col, col * 0.55, tex.smooth(0.026, 0.008, out_) * (v_ < 0) * 0.8)  # the flap's shadow
            col = tex.mix(col, np.clip(col * 1.35 + 0.10, 0, 1), fray * tex.smooth(0.3, 0.6, tex.noise3(Pt, 420, 209)))
            if i % 2 == 0:  # the skin under it was opened too
                amount = np.maximum(amount, near * tex.smooth(0.35, 0.65, tex.fbm(Pt, 28, 3, 213)))
            torn |= bool(gone.any())
            alpha[gone] = 0
        if style == 'hivis':
            alpha[mask & (Pt[..., 2] < J_[B + 'Spine'][0][2] - 0.09)] = 0
            torn = True
        dry = tex.smooth(0.35, 0.65, tex.fbm(Pt, 30, 4, 214))
        col = stain(col, amount * (0.58 + 0.42 * tex.smooth(0.25, 0.75, tex.fbm(Pt, 24, 5, 219))), tide, 0.98)
        col = col * (1 - run[..., None] * 0.9) + tex.mix([0.15, 0.012, 0.008], [0.075, 0.022, 0.014], dry) * run[..., None] * 0.9
        col *= (0.9 + 0.2 * tex.noise3(Pt, 380, 210))[..., None]
        path = c.TMP / f'{name}_{label}.{"png" if torn else "jpg"}'
        tex.save(path, np.dstack([col, alpha]) if torn else col)
        # the creases go into the normal map as well as the shape
        nrm = c.fabric_normal(c.texture_of(f'{full}_n.webp'), f'{name}_{label}', size, 0.9)
        base = tex.load(nrm)[..., :3] * 2 - 1
        fine = h + (tex.fbm(Pt, 70, 2, 260) - 0.5) * 0.0025
        bump = tex.normal_map(fine.astype(np.float32), 1.25 / texel_size(cp, cu, ct, size)) * 2 - 1
        both = np.dstack([base[..., 0] + bump[..., 0], base[..., 1] + bump[..., 1], base[..., 2] * bump[..., 2]])
        both /= np.linalg.norm(both, axis=-1, keepdims=True)
        tex.save(nrm, both * 0.5 + 0.5, 92)
        cnorm = c.normals_of(cp, ct)
        lift = np.maximum(folds(cp.astype(np.float32), J_, 250 + seed)[0], -0.001)
        for j, (centre, angle, long_, wide) in enumerate(rips):  # the loose side of each rip hangs out
            out_, s_, v_ = tear_shape(cp.astype(np.float32), centre, angle, long_, wide, 206 + j)
            lift = lift + 0.016 * tex.smooth(0.03, 0.0, np.abs(out_)) * (v_ < 0) * np.clip(1 - s_ * s_, 0, 1)
        moved = cp + cnorm * lift[:, None]
        mat = bl.material(f'{name}_{label}', tex=path, nrm=nrm, rough=0.86, double=True, alpha='clip' if torn else None)
        person.skin(bl.mesh(f'{name}_{label}', moved, ct, mat, cu), cj, cw)

    shoes(c, person, P, k['shoes'][0], f'{name}_shoes', k['shoes'][1], off)
    if k.get('beard'):
        beard(c, person, P, f'clothes-{k["beard"]}', f'{name}_hair_beard', k['beard_tint'])

    head_parts(c, person, eyes_texture(c, P, F), k)
    hairs(c, person, k, name, pos, body_n, tris, J, W, eyeL, seed)
    c.bpy.data.materials[f'{name}_eye'].name = f'{name}_deadball'

    c.bl.export(c.OUT / 'characters' / f'{name}.glb', export_rest_position_armature=True)
    poses(c, person, name)


def beard(c, person, P, full, label, tint):
    pos, uv, tris, J, W, meta = c.PKG.proxy(full, P)
    img = tex.load(c.texture_of(f'{full}.webp'), 1024)
    img[..., :3] *= np.asarray(tint, np.float32)
    path = c.TMP / f'{label}.png'
    tex.save(path, img)
    mat = bl.material(label, tex=path, rough=0.7, double=True, alpha='clip')
    person.skin(bl.mesh(label, mh.to_blender(pos), tris, mat, uv), J, W)


def shoes(c, person, P, full, label, tint, off):
    """The maker's shape and stitching, made into worn leather: grain, toe creases, a stitched welt,
    a matte rubber sole, scuffed toes and road mud dried on the lower half."""
    pos, uv, tris, J, W, meta = c.PKG.proxy(full, P)
    pos = mh.to_blender(pos)
    pos, uv, tris, J, W = subdivide(pos, np.asarray(uv, np.float32), tris, np.asarray(J), np.asarray(W, np.float32))
    size = 1024
    img = tex.load(c.texture_of(f'{full}.webp'), size)[..., :3]
    lum = img @ np.array([0.3, 0.59, 0.11], np.float32)
    if tint is not None:  # re-dye, keeping the stitching
        img = np.asarray(tint, np.float32) * np.clip(0.55 + lum, 0.5, 1.2)[..., None]
    Pt, mask = tex.raster_uv(pos, uv, tris, size)
    x, y, z = Pt[..., 0], Pt[..., 1], Pt[..., 2]
    Pn = Pt + off
    low = float(pos[:, 2].min())
    zz = z - low
    cx = [float(pos[pos[:, 0] * s > 0, 0].mean()) for s in (1, -1)]
    ax = np.abs(x - np.where(x > 0, cx[0], cx[1]))
    toe = y - float(pos[:, 1].min())  # metres back from the tip of the toe
    grain = tex.noise3(Pt, 520, 270)
    col = img * (0.80 + 0.30 * grain + 0.25 * (tex.fbm(Pt, 60, 3, 271) - 0.5))[..., None]
    rough = 0.55 + 0.25 * tex.fbm(Pt, 90, 3, 272)
    height = (grain - 0.5) * 0.0007
    # creases across the vamp where the foot bends
    band = np.exp(-((toe - 0.085) / 0.028) ** 2) * (zz > 0.035)
    wave = np.sin((toe + (tex.fbm(Pt, 40, 3, 273) - 0.5) * 0.030) * 2 * math.pi / 0.013)
    crease = tex.smooth(0.55, 1.0, wave) * band
    col *= (1 - crease * 0.45)[..., None]
    height -= crease * 0.0018
    # laces
    lace_zone = (ax < 0.022) & (toe > 0.085) & (toe < 0.175) & (zz > 0.055)
    xx = x - np.where(x > 0, cx[0], cx[1])
    cross = np.minimum(np.abs(((toe + xx * 0.55) / 0.022) % 1 - 0.5), np.abs(((toe - xx * 0.55) / 0.022) % 1 - 0.5))
    lace = lace_zone * tex.smooth(0.16, 0.09, cross)
    col = tex.mix(col, col * 0.35, lace_zone * 0.55)
    col = tex.mix(col, [0.13, 0.11, 0.085], lace * 0.9)
    height += lace * 0.0022
    # sole, welt and stitching
    sole = tex.smooth(0.026, 0.021, zz)
    col = col * (1 - sole[..., None]) + np.array([0.055, 0.048, 0.042], np.float32) * (0.7 + 0.6 * tex.noise3(Pt, 240, 274))[..., None] * sole[..., None]
    rough = rough * (1 - sole) + 0.92 * sole
    groove = np.exp(-((zz - 0.027) / 0.0022) ** 2)
    col *= (1 - groove * 0.65)[..., None]
    height += sole * 0.0016 - groove * 0.0022
    stitch = np.exp(-((zz - 0.034) / 0.0016) ** 2) * tex.smooth(0.3, 0.6, np.abs(((toe + ax) / 0.007) % 1 - 0.5) * 2)
    col = tex.mix(col, [0.45, 0.37, 0.24], stitch * 0.7)
    # scuffs to bare leather at toe and heel
    ends = np.maximum(tex.smooth(0.07, 0.01, toe), tex.smooth(0.22, 0.27, toe))
    scuff = tex.smooth(0.50, 0.66, tex.fbm(Pn * np.array([1, 2.5, 1], np.float32), 55, 4, 275)) * ends * (1 - sole)
    col = tex.mix(col, col * 1.5 + 0.10, scuff * 0.75)
    rough = rough + scuff * 0.25
    # mud: caked round the bottom, splashed above
    edge = tex.fbm(Pn, 34, 4, 231)
    mud = tex.smooth(0.0, 0.014, 0.045 + (edge - 0.5) * 0.09 - zz)
    mud = np.maximum(mud, tex.smooth(0.62, 0.70, tex.noise3(Pn, 130, 276)) * tex.smooth(0.12, 0.05, zz) * 0.8)
    crumbs = tex.fbm(Pt, 210, 3, 277)
    col = tex.mix(col, tex.mix([0.17, 0.13, 0.085], [0.34, 0.28, 0.19], crumbs), mud * 0.92)
    col = tex.mix(col, [0.27, 0.23, 0.17], tex.smooth(0.35, 0.8, tex.fbm(Pn, 17, 5, 278)) * 0.35)  # road dust
    rough = np.clip(rough * (1 - mud) + 0.95 * mud, 0.35, 0.97)
    height += mud * (crumbs - 0.35) * 0.0045
    path, rpath, npath = c.TMP / f'{label}.jpg', c.TMP / f'{label}_r.jpg', c.TMP / f'{label}_n.jpg'
    tex.save(path, np.where(mask[..., None], col, 0.1))
    tex.save(rpath, np.dstack([rough] * 3))
    tex.save(npath, tex.normal_map(height.astype(np.float32), 1.0 / texel_size(pos, uv, tris, size)), 92)
    mat = bl.material(label, tex=path, nrm=npath, rtex=rpath, double=True)
    # a welt that stands out from the upper
    flat = c.normals_of(pos, tris) * np.array([1, 1, 0])
    pos = pos + flat * (0.0045 * tex.smooth(0.030, 0.018, pos[:, 2] - low))[:, None]
    person.skin(bl.mesh(label, pos, tris, mat, uv), J, W)


def eyes_texture(c, P, flip):
    """Dead eyes: a yellowed, veined white, a clouded iris you can still find and a grey pupil behind the film."""
    pos, uv, tris, J, W, meta = c.PKG.proxy('eyes-high-poly', P)
    pos = mh.to_blender(pos)
    src = tex.load(c.eye_of('ice'))
    size = 1024
    Pt, mask = tex.raster_uv(pos, uv, tris, size)
    left = Pt[..., 0] > 0
    centres = [(pos[pos[:, 0] * s > 0].min(0) + pos[pos[:, 0] * s > 0].max(0)) / 2 for s in (1, -1)]
    d = Pt - np.where(left[..., None], centres[0], centres[1]).astype(np.float32)
    d /= np.linalg.norm(d, axis=-1, keepdims=True) + 1e-9
    # one eye drifts: the two no longer agree on where to look
    ax = np.where(left[..., None], norm((0.02, -1, -0.04)), norm((-0.02 - 0.17 * flip, -1, 0.03)))
    ang = np.degrees(np.arccos(np.clip((d * ax).sum(-1), -1, 1)))
    col = tex.mix([0.44, 0.40, 0.27], [0.25, 0.14, 0.11], tex.smooth(32, 75, ang))
    col = col * (0.85 + 0.3 * tex.fbm(Pt, 260, 3, 221))[..., None]
    vein = tex.smooth(0.045, 0.0, np.abs(tex.fbm(Pt, 300, 3, 220) - 0.5)) * tex.smooth(33, 60, ang)
    col = tex.mix(col, [0.30, 0.07, 0.05], vein * 0.65)
    iris = tex.smooth(29, 26, ang)
    fibres = tex.fbm(Pt, 900, 3, 222)
    col = col * (1 - iris[..., None]) + tex.mix([0.17, 0.21, 0.19], [0.36, 0.40, 0.34], fibres) * iris[..., None]
    col = tex.mix(col, [0.03, 0.035, 0.025], np.exp(-((ang - 27) / 2.8) ** 2) * 0.95)
    col = tex.mix(col, [0.07, 0.08, 0.075], tex.smooth(12, 9, ang))
    film = (0.40 + 0.40 * tex.smooth(0.3, 0.7, tex.fbm(Pt, 170, 4, 223))) * tex.smooth(40, 24, ang)
    col = tex.mix(col, [0.52, 0.52, 0.45], film)
    # shadow of the upper lid
    col = col * (1 - 0.45 * tex.smooth(-0.001, 0.007, Pt[..., 2] - np.where(left, centres[0][2], centres[1][2])))[..., None]
    h, w = src.shape[:2]
    alpha = tex.load(c.eye_of('ice'), size)[..., 3]
    out = c.TMP / 'zombie_eye_src.png'
    tex.save(out, np.dstack([col, alpha]))
    return out


def head_parts(c, person, eye_src, k):
    """Like the soldier's, with the dead eyes swapped in and stained teeth."""
    original = c.png_of

    def swapped(src, out_name, size=None, tint=None, alpha_gain=1.0):
        if out_name.endswith('_tongue'):
            tint = (0.30, 0.17, 0.20)  # grey and dry
        if out_name.endswith('_eyes'):
            src = eye_src
        if out_name.endswith('_teeth'):
            a = tex.load(src, 512)
            a[..., :3] *= np.asarray(tint, np.float32)
            rot_ = tex.smooth(0.42, 0.72, tex.tile_fbm(512, 22, 4, 232))
            a[..., :3] = tex.mix(a[..., :3], [0.20, 0.07, 0.04], rot_ * 0.65)
            out = c.TMP / f'{out_name}.png'
            tex.save(out, a)
            return out
        if out_name.endswith('_hair'):
            # patchy, the edges broken into locks rather than one outline
            a = tex.load(src, size)
            a[..., :3] *= np.asarray(tint, np.float32)
            a[..., 3] *= tex.smooth(0.17, 0.30, tex.tile_fbm(a.shape[0], 11, 4, 230))
            a[..., 3] *= 0.45 + 0.9 * tex.tile_fbm(a.shape[0], 160, 3, 233, cells_y=14)
            out = c.TMP / f'{out_name}.png'
            tex.save(out, a)
            return out
        return original(src, out_name, size, tint, alpha_gain)

    c.png_of = swapped
    try:
        return c.head_parts(person, hair=None if k.get('grey') else k['hair'], hair_tint=k['hair_tint'], eyes='ice',
                            teeth_tint=(0.86, 0.76, 0.52), brows=k['brows'])
    finally:
        c.png_of = original


def scalp(P, eye, seed, soft=0.022):
    """How much hair grows at each point of a head: 1 on the crown, fading out raggedly at the hairline."""
    x, y, z = P[..., 0], P[..., 1] - eye[1], P[..., 2] - eye[2]
    ax = np.abs(x)
    # the line, as height above the eyes, against distance back from them: forehead, temple, ear, nape
    line = np.interp(y, [0.0, 0.03, 0.055, 0.085, 0.11, 0.135, 0.17], [0.074, 0.066, 0.040, 0.030, 0.022, -0.035, -0.055])
    line = line + 0.016 * np.exp(-((ax - 0.045) / 0.016) ** 2) * (y < 0.05)  # receding corners
    line = line + (tex.fbm(P, 55, 3, 280 + seed) - 0.5) * 0.022
    return (tex.smooth(-0.004, soft, z - line) * (ax < 0.11) * (z < 0.2)).astype(np.float32)


def hairs(c, person, k, name, pos, normals, tris, J, W, eye, seed):
    """Loose strands. Grey heads are made of nothing else, so there is no cap and no drawn hairline;
    the others get wisps that break the edge of their hair up."""
    grey = bool(k.get('grey'))
    rng = np.random.default_rng(500 + seed)
    a, b, cc = (pos[tris[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, cc - a), axis=1)
    mid = (a + b + cc) / 3
    w = scalp(mid.astype(np.float32), eye, seed)
    if grey:
        chance, count = area * w, 7000
    else:
        chance, count = area * w * (1 - w * 0.8), 1100
    if chance.sum() <= 0:
        return
    long_ = {'zombie_g': 0.085}.get(name, 0.042 if grey else 0.030)
    fall = {'zombie_g': 0.8}.get(name, 0.45)
    picks = rng.choice(len(tris), size=count, p=chance / chance.sum())
    verts, faces, uvs, src = [], [], [], []
    clump = tex.noise3(mid.astype(np.float32), 55, 281 + seed)
    for t in picks:
        r = rng.random((2,))
        if r.sum() > 1:
            r = 1 - r
        idx = tris[t]
        bary = np.array((1 - r.sum(), r[0], r[1]))
        root, n = bary @ pos[idx], norm(bary @ normals[idx])
        # combed back and down from the crown, each clump its own way
        away = np.array((root[0] * 4 + (clump[t] - 0.5) * 3.0, 0.8, -0.35 - (root[1] - eye[1]) * 4))
        d = norm(away + rng.normal(0, 0.28, 3))
        d = norm(d - n * float(d @ n) * 0.9 + n * rng.uniform(0.0, 0.22 if grey else 0.04))
        ln = long_ * rng.uniform(0.45, 1.25) * (1.0 if grey else 0.7)
        p = root + n * 0.0005
        wid = (0.00058 if grey else 0.0006) * rng.uniform(0.7, 1.3)
        u = rng.random()
        base = len(verts)
        for s in range(5):
            f = s / 4
            side = norm(np.cross(d, n)) * wid * (1 - f * 0.92)
            verts += [p - side, p + side]
            uvs += [(u, f * 0.98 + 0.01), (u, f * 0.98 + 0.01)]
            src += [idx[bary.argmax()]] * 2
            p = p + d * ln / 4
            d = norm(d + np.array((0, 0, -fall * 0.6)) + rng.normal(0, 0.10, 3) - n * 0.14)
            out_ = p - (eye + np.array((-eye[0], 0.085, 0.015)))  # keep it off the skull
            rad = np.linalg.norm(out_ / np.array((0.079, 0.102, 0.108)))
            if grey and rad < 1.02:
                p = p + out_ * (1.02 / max(rad, 0.3) - 1)
        for s in range(4):
            q = base + s * 2
            faces += [(q, q + 1, q + 3), (q, q + 3, q + 2)]
    yy, xx = np.mgrid[0:64, 0:256]
    shade = tex.noise3(np.stack([xx / 3.0, xx * 0, xx * 0], -1).astype(np.float32), 1.0, 282 + seed)
    if grey:
        col = tex.mix([0.15, 0.14, 0.13], [0.60, 0.58, 0.54], shade)
        col = tex.mix(col, [0.45, 0.36, 0.24], tex.smooth(0.3, 0.0, yy / 64) * 0.35)  # yellowed, dirty roots
    else:
        base_ = np.clip(np.asarray(k['hair_tint'], np.float32) * 0.45, 0.02, 0.4)
        col = base_ * (0.6 + 0.9 * shade)[..., None]
    path = c.TMP / f'{name}_strands.png'
    tex.save(path, col)
    src = np.array(src)
    mat = bl.material(f'{name}_hair_strands', tex=path, rough=0.7, double=True)
    person.skin(bl.mesh(f'{name}_strands', np.array(verts), faces, mat, np.array(uvs)), J[src], W[src])


def poses(c, person, name):
    import json, pose
    path = c.OUT / 'characters' / f'{name}.poses.json'
    if hasattr(pose, 'zombie_poses'):  # a gait of their own each
        path.write_text(json.dumps(pose.zombie_poses(name, person.joints)))
        return

    def arm(p, side, target, pole, fwd, palm, curl, thumb=(10, 20, 20)):
        p.limb(side + 'Arm', side + 'ForeArm', side + 'Hand', target, np.array(pole, float))
        p.hand(side, np.array(fwd, float), np.array(palm, float), curl=curl, thumb=thumb)

    def legs(p, left, right, drop):
        p.root = np.array((0, 0, -drop))
        for S, sx, (dx, dy, dz), turn in (('Left', 1, *left), ('Right', -1, *right)):
            foot = p.rest(S + 'Foot')
            p.limb(S + 'UpLeg', S + 'Leg', S + 'Foot', foot + np.array((dx, dy, dz)), np.array((sx * 0.1 + turn * 0.02, -1, 0)))
            p.fixed[B + S + 'Foot'] = rot((0, 0, 1), math.radians(turn))
            p.fixed[B + S + 'ToeBase'] = p.fixed[B + S + 'Foot']

    out = {}
    # lurching toward the viewer, one arm reaching
    p = Pose(person.joints)
    p.turn('Hips', (1, 0, 0), 7)
    p.turn('Hips', (0, 1, 0), 4)
    p.turn('Spine', (1, 0, 0), 9)
    p.turn('Spine1', (1, 0, 0), 8)
    p.turn('Spine1', (0, 0, 1), -12)
    p.turn('Spine2', (1, 0, 0), 6)
    p.turn('LeftShoulder', (0, 0, 1), -18)
    p.turn('RightShoulder', (0, 1, 0), 10)
    p.turn('Neck', (1, 0, 0), -4)
    p.turn('Head', (0, 1, 0), 19)
    p.turn('Head', (1, 0, 0), -13)
    p.turn('Head', (0, 0, 1), 9)
    legs(p, ((-0.03, -0.27, 0.0), -4), ((-0.02, 0.17, 0.035), -38), 0.075)
    _, H = p.solve()
    sl, sr = H[B + 'LeftArm'], H[B + 'RightArm']
    arm(p, 'Left', sl + (-0.04, -0.47, -0.06), (0.6, 0.1, -0.7), (-0.15, -1, -0.12), (-0.1, 0.1, -1), (18, 34, 30), (5, 25, 20))
    arm(p, 'Right', sr + (-0.04, -0.24, -0.36), (-0.8, 0.5, -0.2), (0.05, -0.55, -0.83), (1, 0.1, 0), (35, 48, 35))
    out['lurch'] = p
    # both hands up and reaching
    p = Pose(person.joints)
    p.turn('Spine', (1, 0, 0), 12)
    p.turn('Spine2', (1, 0, 0), 12)
    p.turn('Head', (0, 1, 0), -14)
    p.turn('Head', (1, 0, 0), -18)
    legs(p, ((0.01, -0.18, 0.0), 6), ((-0.03, 0.2, 0.02), -22), 0.07)
    _, H = p.solve()
    arm(p, 'Left', H[B + 'LeftArm'] + (-0.07, -0.46, 0.02), (0.7, 0, -0.6), (-0.1, -1, 0.15), (0, 0, -1), (22, 40, 35))
    arm(p, 'Right', H[B + 'RightArm'] + (0.05, -0.43, -0.10), (-0.7, 0, -0.6), (0.1, -1, 0.0), (0, 0, -1), (30, 45, 35))
    out['reach'] = p
    data = {k: v.to_game() for k, v in out.items()}
    for v in data.values():
        v['rifle'] = {'position': [0, -5, 0], 'quaternion': [0, 0, 0, 1]}
    (c.OUT / 'characters' / f'{name}.poses.json').write_text(json.dumps(data))
