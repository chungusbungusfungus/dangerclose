"""The zombie: a townsperson first, then decayed, torn and bloodied."""
import math
import numpy as np
import mh, tex, bl
from pose import Pose, rot, B

BLOOD = np.array([0.125, 0.020, 0.013], np.float32)
DRIED = np.array([0.075, 0.033, 0.022], np.float32)


def ball(P, centre, radius, warp_scale=40, warp=0.6, seed=0):
    """Soft ragged blob, 1 inside."""
    d = np.linalg.norm(P - np.asarray(centre, np.float32), axis=-1) / radius
    d = d + (tex.fbm(P, warp_scale, 4, seed) - 0.5) * 2 * warp
    return tex.smooth(1.05, 0.8, d)


def streaks(P, centre, width, length, seed):
    """Blood that has run downward from a point."""
    q = P * np.array([1, 1, 0.12], np.float32)
    lines = tex.smooth(0.55, 0.68, tex.fbm(q, 85, 3, seed))
    dx = np.abs(P[..., 0] - centre[0]) / width
    dz = (centre[2] - P[..., 2]) / length
    fall = tex.smooth(1.1, 0.5, dx + (tex.fbm(P, 20, 3, seed + 1) - 0.5)) * tex.smooth(-0.02, 0.05, dz) * tex.smooth(1.0, 0.35, dz)
    front = tex.smooth(0.02, -0.03, P[..., 1])
    return lines * fall * front


# The townspeople they were. Each has a body, a face, a trade you can read from across the street,
# a stage of decay (1 fresh, 3 far gone) and `flip`, which mirrors the wounds so no two are hurt alike.
# garments: (MakeHuman proxy, paint style, colour, second colour)
KINDS = {
    'zombie': dict(  # garage mechanic, fifties
        shape=dict(gender=1, age_years=54, muscle=0.58, weight=0.55, race=(0.05, 0.05, 0.9)),
        garments=[('clothes-male_worksuit01', 'overalls', (0.24, 0.36, 0.44), (0.62, 0.57, 0.46))],
        shoes=('clothes-shoes04', (0.20, 0.12, 0.07)), skin='old_caucasian_male', hair='short01', hair_tint=(0.95, 0.90, 0.82), grey=True,
        brows='eyebrow006', beard='rehmanpolanski_moustache_viking', beard_tint=(1.5, 1.4, 1.25), decay=2, flip=1),
    'zombie_b': dict(  # ward nurse
        shape=dict(gender=0, age_years=34, muscle=0.40, weight=0.50, race=(0.15, 0.25, 0.6)),
        garments=[('clothes-female_casualsuit01', 'scrubs', (0.30, 0.60, 0.60), (0.80, 0.80, 0.76))],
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
    grain = 0.90 + 0.14 * tex.noise3(Pt, 240, 301) + 0.10 * (tex.fbm(Pt, 40, 3, 302) - 0.5)
    col = main * grain[..., None]

    def put(mask, colour, strength=1.0):
        return tex.mix(col, np.asarray(colour, np.float32) * grain[..., None], mask * np.float32(strength))

    def box(cx, cz, w, h):
        return front & (np.abs(x - cx) < w) & (np.abs(z - cz) < h)

    if style == 'overalls':
        tee = (lum > 0.62) & (z > waist - 0.05) & (np.abs(src[..., 0] - src[..., 2]) < 0.12)
        cloth = lum[(~tee) & (lum > 0.15)]
        detail = np.clip(lum / (float(np.median(cloth)) if cloth.size else 0.5), 0.35, 1.45)
        col = main * (grain * detail)[..., None]
        col = put(tee, second)
        col = put(box(0.065, chest + 0.01, 0.042, 0.019), (0.72, 0.68, 0.56))  # name patch
        col = put(box(0.065, chest + 0.01, 0.028, 0.005), (0.45, 0.08, 0.06))
        grease = tex.smooth(0.52, 0.70, tex.fbm(Pt, 11, 5, 303)) * (~tee)
        col = tex.mix(col, [0.07, 0.06, 0.05], grease * 0.6)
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
    }, expressions={'expr/mouth-open': (0.62, 0.35, 0.5, 0.75, 0.45, 0.3, 0.55, 0.4)[seed], 'expr/eye-left-opened-up': 0.5,
                    'expr/eye-right-opened-up': 0.1, 'expr/eye-right-closure': 0.25 * (seed % 3 == 0),
                    'expr/eyebrows-left-inner-up': 0.6, 'expr/eyebrows-right-down': 0.7, 'expr/nose-left-elevation': 0.5,
                    'expr/mouth-depression': 0.4, 'expr/mouth-elevation': 0.3, 'expr/neck-platysma': 0.7})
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

    # tears: centre, radius
    cloth_tears = [((0.15, -0.02, z_neck - 0.07), 0.070), ((-0.06, -0.12, z_neck - 0.33), 0.055),
                   ((-0.14, -0.06, z_knee + 0.01), 0.075), ((0.20, 0.0, z_neck - 0.42), 0.035),
                   ((0.11, 0.13, z_neck - 0.2), 0.06), ((0.13, -0.07, z_knee - 0.16), 0.05)]
    cloth_tears = [((x * F, y, z), r) for (x, y, z), r in cloth_tears[:(2, 4, 6)[decay - 1]]]

    def skin_dress(img, Pt):
        Pn = Pt + off
        lum = img @ np.array([0.3, 0.59, 0.11], np.float32)
        col = tex.mix(img, np.repeat(lum[..., None], 3, -1), 0.45 + 0.1 * decay)
        col = (col - lum.mean()) * 1.2 + lum.mean()
        # ashen and waxy: never blue
        col = tex.mix(col, np.repeat((col @ np.array([0.3, 0.59, 0.11], np.float32))[..., None], 3, -1), 0.25)
        col = col * np.array([(0.74, 0.66, 0.58)[decay - 1], (0.71, 0.67, 0.60)[decay - 1], (0.62, 0.59, 0.54)[decay - 1]], np.float32)
        rough = np.full(lum.shape, 0.52, np.float32)
        k_ = 0.30 + 0.17 * decay
        # mottling big enough to read across a street: greenish, bruised and waxy pale patches
        g = tex.smooth(0.46, 0.72, tex.fbm(Pn, 15, 5, 102))
        col = tex.mix(col, col * np.array([0.82, 0.88, 0.70], np.float32), g * min(k_, 1))
        a = tex.smooth(0.54, 0.70, tex.fbm(Pn, 25, 5, 101))
        col = tex.mix(col, [0.36, 0.22, 0.19], a * 0.45 * k_)
        w = tex.smooth(0.56, 0.72, tex.fbm(Pn, 34, 4, 104))
        col = tex.mix(col, [0.66, 0.62, 0.47], w * 0.35)
        fine = tex.smooth(0.60, 0.78, tex.fbm(Pn, 110, 3, 103))
        col = tex.mix(col, [0.27, 0.17, 0.12], fine * 0.4)
        # dark branching veins
        warp = np.stack([tex.fbm(Pn, 35, 3, s) for s in (110, 111, 112)], -1) * 0.035
        v = np.abs(tex.noise3(Pn + warp, 40, 113) - 0.5)
        v2 = np.abs(tex.noise3(Pn + warp * 2, 85, 114) - 0.5)
        veins = np.maximum(tex.smooth(0.036, 0.008, v), tex.smooth(0.040, 0.008, v2) * 0.6)
        veins *= tex.smooth(0.34, 0.56, tex.fbm(Pn, 11, 3, 115))
        col = tex.mix(col, [0.13, 0.17, 0.15], veins * min(0.35 + 0.15 * decay, 0.75))
        if decay > 1:  # skin slipping: dark wet patches with raw edges
            d_ = tex.fbm(Pn, 21, 5, 140)
            t = 0.775 - 0.030 * decay
            col = tex.mix(col, [0.42, 0.17, 0.12], tex.smooth(t - 0.035, t, d_) * 0.85)
            rot_ = tex.smooth(t, t + 0.02, d_)
            col = tex.mix(col, [0.11, 0.07, 0.045], rot_ * 0.9)
            rough = rough * (1 - rot_) + 0.28 * rot_
        for centre, radius in cloth_tears:
            col = tex.mix(col, [0.20, 0.08, 0.05], ball(Pt, centre, radius * 1.15, 40, 0.7, 118) * 0.55)
        # a dirty scalp, so bald patches in the hair do not shine
        top = tex.smooth(eyeL[2] + 0.05, eyeL[2] + 0.075, Pt[..., 2])
        back = tex.smooth(eyeL[1] + 0.07, eyeL[1] + 0.10, Pt[..., 1]) * tex.smooth(eyeL[2] - 0.05, eyeL[2], Pt[..., 2])
        col = tex.mix(col, col * np.array([0.34, 0.29, 0.25], np.float32), np.maximum(top, back))
        # hollow sockets, dark lips
        for e in (eyeL, eyeR):
            d_ = np.linalg.norm((Pt - e.astype(np.float32)) * np.array([1.0, 1.0, 1.15], np.float32), axis=-1)
            col = tex.mix(col, [0.17, 0.11, 0.07], tex.smooth(0.045, 0.016, d_) * 0.7)
            col = tex.mix(col, [0.30, 0.06, 0.04], tex.smooth(0.020, 0.012, d_) * 0.7)
        lips = tex.smooth(0.030, 0.014, np.linalg.norm((Pt - mouth) * np.array([0.8, 1, 1.6]), axis=-1))
        col = tex.mix(col, [0.20, 0.10, 0.09], lips * 0.8)
        # wounds: torn cheek, neck bite, forearm, brow
        side = 'Left' if F > 0 else 'Right'
        fore = J_[B + side + 'ForeArm'][0] * 0.45 + J_[B + side + 'Hand'][0] * 0.55
        wounds = [((0.045 * F, -0.035, z_neck + 0.028), 0.030, 122), (fore, 0.030, 123)]
        if decay > 1:
            wounds.append(((-0.047 * F, eyeR[1] + 0.012, mouth[2] + 0.022), 0.022, 121))
        if decay > 2:
            wounds.append(((0.035 * F, eyeL[1] - 0.005, eyeL[2] + 0.055), 0.022, 125))
        for centre, radius, s_ in wounds:
            rim = ball(Pt, centre, radius * 1.55, 55, 0.55, s_ + seed)
            core = ball(Pt, centre, radius * 0.85, 80, 0.5, s_ + 3 + seed)
            col = tex.mix(col, [0.34, 0.11, 0.09], rim * 0.85)
            col = tex.mix(col, [0.15, 0.016, 0.010], core)
            col = tex.mix(col, [0.46, 0.09, 0.06], core * tex.smooth(0.55, 0.75, tex.fbm(Pt, 210, 3, s_ + 6)))
            rough = rough * (1 - core) + 0.2 * core
        # blood: mouth, chin, hands
        m = ball(Pt, mouth + (0, 0.006, -0.018), 0.030 + 0.004 * (seed % 3), 70, 0.9, 130 + seed)
        m = np.maximum(m, streaks(Pt, mouth + (0, 0, -0.008), 0.035, 0.20, 131 + seed))
        for i, h in enumerate(hands):
            if i == 0 or seed % 2 == 0:
                m = np.maximum(m, ball(Pt, h + (0, -0.02, -0.04), 0.068, 60, 1.2, 132 + seed + i) * 0.85)
        spat = tex.smooth(0.77, 0.83, tex.noise3(Pn, 230, 134)) * tex.smooth(0.45, 0.65, tex.fbm(Pn, 9, 3, 135))
        m = np.maximum(m, spat * 0.8)
        dry = tex.smooth(0.4, 0.65, tex.fbm(Pt, 45, 4, 136))
        col = col * (1 - m[..., None]) + tex.mix(BLOOD, DRIED, dry) * m[..., None]
        rough = rough * (1 - m) + (0.22 + dry * 0.45) * m
        grime = tex.smooth(0.52, 0.8, tex.fbm(Pn, 14, 5, 137))
        col = tex.mix(col, [0.30, 0.22, 0.14], grime * 0.35)
        return col * (0.88 + 0.24 * tex.noise3(Pt, 320, 138))[..., None], np.clip(rough, 0.15, 0.95)

    d, n, r = c.skin_textures(pos, uv, tris, k['skin'], name, skin_dress)
    skin_mat = bl.material(f'{name}_skin', tex=d, nrm=n, rtex=r, nstrength=1.3)
    cov = covered[mhi]
    shrunk = pos - normals * np.where(cov, 0.009, 0.0)[:, None]
    near_tear = np.zeros(len(pos), bool)
    for centre, radius in cloth_tears:
        near_tear |= np.linalg.norm(pos - np.array(centre), axis=1) < radius * 1.7
    keep = tris[(~cov[tris]).any(1) | near_tear[tris].any(1)]
    p2, u2, t2, j2, w2 = c.compact(shrunk, uv, keep, J, W)
    person.skin(bl.mesh(f'{name}_body', p2, t2, skin_mat, u2), j2, w2)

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
        col *= (1 - crease * 0.45)[..., None]
        col *= (1 + np.clip(h * 14, 0, 0.14))[..., None]  # worn pale on the ridges
        sweat = tex.smooth(0.50, 0.75, tex.fbm(Pn, 6, 4, 201))
        col = col * (1 - sweat * 0.25)[..., None]
        dirt = tex.smooth(0.50, 0.76, tex.fbm(Pn, 13, 5, 202))
        col = tex.mix(col, [0.24, 0.19, 0.12], dirt * (0.2 + 0.12 * decay))
        # road mud on cuffs and knees, old stains in layers
        mud = (1 - tex.smooth(0.10, 0.55, Pt[..., 2])) * tex.smooth(0.3, 0.6, tex.fbm(Pn, 19, 5, 211))
        mud = np.maximum(mud, np.exp(-((Pt[..., 2] - 0.50) / 0.10) ** 2) * (Pt[..., 1] < -0.02) * tex.smooth(0.35, 0.65, tex.fbm(Pn, 24, 4, 212)))
        col = tex.mix(col, [0.20, 0.15, 0.09], mud * 0.75)
        old = tex.smooth(0.58, 0.63, tex.fbm(Pn, 8, 5, 213))
        col = tex.mix(col, [0.14, 0.07, 0.04], old * 0.55)
        # blood down the front from the mouth and the bites
        chest = streaks(Pt, (mouth[0], 0, z_neck + 0.02), 0.07 + 0.015 * (seed % 3), 0.42, 203 + seed)
        chest = np.maximum(chest, ball(Pt, (0.03 * F, -0.11, z_neck - 0.09), 0.055, 45, 1.3, 204 + seed))
        chest = np.maximum(chest, ball(Pt, (-0.14 * F, -0.04, z_knee + 0.22), 0.08, 30, 1.0, 205 + seed)
                           * tex.smooth(0.34, 0.66, tex.fbm(Pt, 31, 4, 218)))
        chest = np.maximum(chest, streaks(Pt, (0.11 * F, 0, z_knee + 0.30), 0.07, 0.50, 215 + seed))
        spat = tex.smooth(0.76, 0.82, tex.noise3(Pn, 120, 216)) * tex.smooth(0.42, 0.62, tex.fbm(Pn, 7, 3, 217))
        chest = np.maximum(chest, spat * 0.85)
        alpha = np.ones(mask.shape, np.float32)
        torn = False
        for centre, radius in cloth_tears:
            q = Pt * np.array([1, 1, 0.65], np.float32)
            cc = np.array(centre, np.float32) * np.array((1, 1, 0.65), np.float32)
            d_ = np.linalg.norm(q - cc, axis=-1) / radius + (tex.fbm(Pt, 26, 3, 206) - 0.5) * 1.3
            edge = tex.smooth(1.4, 0.8, d_)
            col = tex.mix(col, [0.085, 0.05, 0.035], edge * 0.75)
            frays = (d_ < 0.98) & (tex.noise3(Pt * np.array([1, 1, 0.16], np.float32), 260, 207) < 0.40)
            gone = ((d_ < 0.78) | frays) & mask
            torn |= bool(gone.any())
            alpha[gone] = 0
            chest = np.maximum(chest, edge * tex.smooth(0.5, 0.65, tex.fbm(Pt, 25, 3, 208)))
        dry = tex.smooth(0.35, 0.6, tex.fbm(Pt, 30, 4, 209))
        soak = chest * (0.62 + 0.34 * tex.smooth(0.3, 0.7, tex.fbm(Pt, 52, 4, 219)))  # cloth shows through
        col = col * (1 - soak[..., None]) + tex.mix(BLOOD, DRIED, dry) * soak[..., None]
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
        moved = cp + cnorm * np.maximum(folds(cp.astype(np.float32), J_, 250 + seed)[0], -0.001)[:, None]
        mat = bl.material(f'{name}_{label}', tex=path, nrm=nrm, rough=0.86, double=True, alpha='clip' if torn else None)
        person.skin(bl.mesh(f'{name}_{label}', moved, ct, mat, cu), cj, cw)

    extra(c, person, P, k['shoes'][0], f'{name}_shoes', k['shoes'][1], off)
    if k.get('beard'):
        extra(c, person, P, f'clothes-{k["beard"]}', f'{name}_hair_beard', k['beard_tint'], None)

    # cloudy eyes: a milky film over a pale iris
    img = tex.load(c.eye_of('ice'))
    lum = img[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
    milk = tex.mix(img[..., :3], np.repeat((lum * 0.4 + 0.46)[..., None], 3, -1) * np.array([1.0, 0.97, 0.82], np.float32), 0.72)
    veins = tex.smooth(0.63, 0.76, tex.tile_fbm(img.shape[0], 40, 3, 220))
    milk = tex.mix(milk, [0.45, 0.14, 0.10], veins * 0.45)
    tex.save(c.TMP / 'zombie_eye_src.png', np.dstack([milk, img[..., 3]]))
    head_parts(c, person, c.TMP / 'zombie_eye_src.png', k)

    c.bl.export(c.OUT / 'characters' / f'{name}.glb', export_rest_position_armature=True)
    poses(c, person, name)


def extra(c, person, P, full, label, tint, off):
    """Shoes and beards: the maker's texture, tinted; shoes are scuffed and muddied."""
    pos, uv, tris, J, W, meta = c.PKG.proxy(full, P)
    pos = mh.to_blender(pos)
    img = tex.load(c.texture_of(f'{full}.webp'), 1024)
    hair = off is None
    if tint is not None:
        if hair:
            img[..., :3] *= np.asarray(tint, np.float32)
        else:  # re-dye, keeping the stitching
            lum = img[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
            img[..., :3] = np.asarray(tint, np.float32) * np.clip(0.55 + lum, 0.5, 1.2)[..., None]
    if not hair:
        Pt, _ = tex.raster_uv(pos, uv, tris, 1024)
        dirt = tex.smooth(0.38, 0.68, tex.fbm(Pt + off, 17, 5, 231))
        img[..., :3] = tex.mix(img[..., :3], [0.19, 0.14, 0.09], dirt * 0.75)
    path = c.TMP / f'{label}.{"png" if hair else "jpg"}'
    tex.save(path, img if hair else img[..., :3])
    mat = bl.material(label, tex=path, rough=0.7, double=True, alpha='clip' if hair else None)
    person.skin(bl.mesh(label, pos, tris, mat, uv), J, W)


def head_parts(c, person, eye_src, k):
    """Like the soldier's, with the milky eye texture swapped in."""
    original = c.png_of

    def swapped(src, out_name, size=None, tint=None, alpha_gain=1.0):
        if out_name.endswith('_tongue'):
            tint = (0.34, 0.24, 0.26)  # grey and dry
        if out_name.endswith('_eyes'):
            src = eye_src
        if out_name.endswith('_hair'):
            # patchy: clumps have come out
            a = tex.load(src, size)
            if k.get('grey'):  # the pack's hair is near black: lift it before tinting
                a[..., :3] = 0.22 + a[..., :3] * 1.6
            a[..., :3] *= np.asarray(tint, np.float32)
            a[..., 3] *= tex.smooth(0.27, 0.42, tex.tile_fbm(a.shape[0], 11, 4, 230))
            out = c.TMP / f'{out_name}.png'
            tex.save(out, a)
            return out
        return original(src, out_name, size, tint, alpha_gain)

    c.png_of = swapped
    try:
        return c.head_parts(person, hair=k['hair'], hair_tint=k['hair_tint'], eyes='ice', teeth_tint=(0.62, 0.50, 0.30), brows=k['brows'])
    finally:
        c.png_of = original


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
