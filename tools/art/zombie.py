"""The zombie: a townsperson first, then decayed, torn and bloodied."""
import math
import numpy as np
import mh, tex, bl
from pose import Pose, rot, B

BLOOD = np.array([0.20, 0.028, 0.018], np.float32)
DRIED = np.array([0.11, 0.035, 0.022], np.float32)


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


def build(c):
    bl.reset()
    name = 'zombie'
    P = c.PKG.shape(gender=1, age_years=52, muscle=0.36, weight=0.40, race=(0.05, 0.1, 0.85), detail={
        'cheek/l-cheek-volume-decr': 0.9, 'cheek/r-cheek-volume-decr': 0.9, 'cheek/l-cheek-bones-incr': 0.5,
        'cheek/r-cheek-bones-incr': 0.5, 'head/head-fat-decr': 0.8, 'eyes/l-eye-bag-incr': 0.7, 'eyes/r-eye-bag-incr': 0.7,
        'nose/nose-hump-incr': 0.4, 'neck/neck-scale-horiz-decr': 0.4, 'mouth/mouth-upperlip-volume-decr': 0.5,
        'mouth/mouth-angles-down': 0.6,
    }, expressions={'expr/mouth-open': 0.62, 'expr/eye-left-opened-up': 0.5, 'expr/eye-right-opened-up': 0.1,
                    'expr/eye-right-closure': 0.25, 'expr/eyebrows-left-inner-up': 0.6, 'expr/eyebrows-right-down': 0.7,
                    'expr/nose-left-elevation': 0.5, 'expr/mouth-depression': 0.4, 'expr/mouth-elevation': 0.3,
                    'expr/neck-platysma': 0.7})
    person = c.Person(name, P)
    worn = ['clothes-male_casualsuit03', 'clothes-shoes04']
    pos, uv, tris, J, W, mhi = c.PKG.body(P)          # whole body, so tears show skin
    pos = mh.to_blender(pos)
    normals = c.normals_of(pos, tris)
    covered = np.zeros(c.PKG.N, bool)
    for full in worn:
        meta = next(p for p in c.PKG.man['proxies'] if f"{p['kind']}-{p['id']}" == full)
        for lo, hi in meta.get('deleteVerts', []):
            covered[lo:hi + 1] = True
    eyes = mh.to_blender(c.PKG.proxy('eyes-high-poly', P)[0])
    eyeL, eyeR = eyes[eyes[:, 0] > 0].mean(0), eyes[eyes[:, 0] < 0].mean(0)
    teeth = mh.to_blender(c.PKG.proxy('teeth-teeth_base', P)[0])
    mouth = teeth.mean(0) + (0, -0.018, -0.006)
    J_ = person.joints
    hands = [J_[B + s + 'Hand'][0] for s in ('Left', 'Right')]
    z_neck = J_[B + 'Neck'][0][2]

    # tears: centre, radius
    cloth_tears = [((0.15, -0.02, z_neck - 0.07), 0.075), ((-0.05, -0.12, z_neck - 0.33), 0.062),
                   ((-0.155, -0.06, J_[B + 'RightLeg'][0][2] + 0.01), 0.075), ((0.20, 0.0, z_neck - 0.42), 0.035),
                   ((0.11, 0.13, z_neck - 0.2), 0.06)]

    def skin_dress(img, Pt):
        lum = img @ np.array([0.3, 0.59, 0.11], np.float32)
        col = tex.mix(img, np.repeat(lum[..., None], 3, -1), 0.72)
        col = (col - lum.mean()) * 1.25 + lum.mean()
        col = col * np.array([0.68, 0.70, 0.57], np.float32)
        rough = np.full(lum.shape, 0.55, np.float32)
        # lividity and rot
        a = tex.smooth(0.50, 0.70, tex.fbm(Pt, 18, 5, 101))
        col = tex.mix(col, [0.30, 0.22, 0.27], a * 0.6)
        g = tex.smooth(0.55, 0.75, tex.fbm(Pt, 27, 4, 102))
        col = tex.mix(col, [0.30, 0.33, 0.20], g * 0.45)
        fine = tex.smooth(0.62, 0.8, tex.fbm(Pt, 120, 3, 103))
        col = tex.mix(col, [0.22, 0.14, 0.12], fine * 0.5)
        # dark branching veins
        warp = np.stack([tex.fbm(Pt, 35, 3, s) for s in (110, 111, 112)], -1) * 0.035
        v = np.abs(tex.noise3(Pt + warp, 42, 113) - 0.5)
        v2 = np.abs(tex.noise3(Pt + warp * 2, 90, 114) - 0.5)
        veins = np.maximum(tex.smooth(0.028, 0.004, v), tex.smooth(0.035, 0.006, v2) * 0.55)
        veins *= tex.smooth(0.35, 0.6, tex.fbm(Pt, 11, 3, 115))
        col = tex.mix(col, [0.17, 0.15, 0.20], veins * 0.42)
        for centre, radius in cloth_tears:
            col = tex.mix(col, [0.16, 0.07, 0.05], ball(Pt, centre, radius * 1.15, 40, 0.7, 118) * 0.6)
        # sunken eyes and grey lips
        for e in (eyeL, eyeR):
            ring = tex.smooth(0.040, 0.013, np.linalg.norm(Pt - e, axis=-1))
            col = tex.mix(col, [0.20, 0.09, 0.10], ring * 0.75)
        lips = tex.smooth(0.030, 0.014, np.linalg.norm((Pt - mouth) * np.array([0.8, 1, 1.6]), axis=-1))
        col = tex.mix(col, [0.22, 0.13, 0.14], lips * 0.8)
        # wounds: torn cheek, neck bite, forearm
        fore = J_[B + 'LeftForeArm'][0] * 0.45 + J_[B + 'LeftHand'][0] * 0.55
        for centre, radius, seed in (((-0.047, eyeR[1] + 0.012, mouth[2] + 0.022), 0.022, 121),
                                     ((0.045, -0.035, z_neck + 0.028), 0.030, 122), (fore, 0.04, 123)):
            rim = ball(Pt, centre, radius * 1.55, 55, 0.55, seed)
            core = ball(Pt, centre, radius * 0.85, 80, 0.5, seed + 3)
            col = tex.mix(col, [0.26, 0.09, 0.09], rim * 0.85)
            col = tex.mix(col, [0.16, 0.018, 0.012], core)
            col = tex.mix(col, [0.42, 0.10, 0.07], core * tex.smooth(0.55, 0.75, tex.fbm(Pt, 210, 3, seed + 6)))
            rough = rough * (1 - core) + 0.2 * core
        # blood: mouth, chin, hands
        m = ball(Pt, mouth + (0, 0.006, -0.018), 0.036, 70, 0.9, 130)
        m = np.maximum(m, streaks(Pt, mouth + (0, 0, -0.008), 0.035, 0.20, 131))
        for h in hands:
            m = np.maximum(m, ball(Pt, h + (0, -0.02, -0.04), 0.085, 45, 1.0, 132) * 0.92)
        m = np.maximum(m, ball(Pt, (0.045, -0.03, z_neck - 0.01), 0.045, 60, 1.0, 133))
        spat = tex.smooth(0.72, 0.78, tex.noise3(Pt, 230, 134)) * tex.smooth(0.45, 0.65, tex.fbm(Pt, 9, 3, 135))
        m = np.maximum(m, spat * 0.8)
        dry = tex.smooth(0.4, 0.65, tex.fbm(Pt, 45, 4, 136))
        col = col * (1 - m[..., None]) + tex.mix(BLOOD, DRIED, dry) * m[..., None]
        rough = rough * (1 - m) + (0.22 + dry * 0.45) * m
        grime = tex.smooth(0.52, 0.8, tex.fbm(Pt, 14, 5, 137))
        col = tex.mix(col, [0.17, 0.13, 0.09], grime * 0.45)
        return col * (0.9 + 0.2 * tex.noise3(Pt, 320, 138))[..., None], np.clip(rough, 0.15, 0.95)

    d, n, r = c.skin_textures(pos, uv, tris, 'old_caucasian_male', name, skin_dress)
    skin_mat = bl.material(f'{name}_skin', tex=d, nrm=n, rtex=r, nstrength=1.1)
    cov = covered[mhi]
    shrunk = pos - normals * np.where(cov, 0.009, 0.0)[:, None]
    near_tear = np.zeros(len(pos), bool)
    for centre, radius in cloth_tears:
        near_tear |= np.linalg.norm(pos - np.array(centre), axis=1) < radius * 1.7
    keep = tris[(~cov[tris]).any(1) | near_tear[tris].any(1)]
    p2, u2, t2, j2, w2 = c.compact(shrunk, uv, keep, J, W)
    person.skin(bl.mesh(f'{name}_body', p2, t2, skin_mat, u2), j2, w2)

    # clothes: faded, filthy, torn
    for full, label in (('clothes-male_casualsuit03', 'clothes'), ('clothes-shoes04', 'shoes')):
        cp, cu, ct, cj, cw, meta = c.PKG.proxy(full, P)
        cp = mh.to_blender(cp)
        size = 2048 if label == 'clothes' else 1024
        img = tex.load(c.texture_of(f'{full}.webp'), size)
        Pt, mask = tex.raster_uv(cp, cu, ct, size)
        col = img[..., :3].copy()
        lum = col @ np.array([0.3, 0.59, 0.11], np.float32)
        col = tex.mix(col, np.repeat(lum[..., None], 3, -1), 0.62) * np.array([0.86, 0.80, 0.68], np.float32)
        sweat = tex.smooth(0.45, 0.75, tex.fbm(Pt, 6, 4, 201))
        col = col * (1 - sweat * 0.3)[..., None]
        dirt = tex.smooth(0.48, 0.74, tex.fbm(Pt, 13, 5, 202))
        col = tex.mix(col, [0.22, 0.17, 0.11], dirt * 0.8)
        # road mud on cuffs and knees, old stains in layers
        mud = (1 - tex.smooth(0.10, 0.55, Pt[..., 2])) * tex.smooth(0.3, 0.6, tex.fbm(Pt, 19, 5, 211))
        mud = np.maximum(mud, np.exp(-((Pt[..., 2] - 0.50) / 0.10) ** 2) * (Pt[..., 1] < -0.02) * tex.smooth(0.35, 0.65, tex.fbm(Pt, 24, 4, 212)))
        col = tex.mix(col, [0.20, 0.15, 0.09], mud * 0.9)
        old = tex.smooth(0.56, 0.62, tex.fbm(Pt, 8, 5, 213))
        col = tex.mix(col, [0.12, 0.06, 0.04], old * 0.6)
        chest = streaks(Pt, (mouth[0], 0, z_neck + 0.02), 0.10, 0.48, 203)
        chest = np.maximum(chest, ball(Pt, (0.02, -0.11, z_neck - 0.09), 0.085, 35, 0.9, 204))
        chest = np.maximum(chest, ball(Pt, (-0.17, -0.02, J_[B + 'RightUpLeg'][0][2] - 0.25), 0.09, 30, 1.0, 205))
        chest = np.maximum(chest, ball(Pt, (0.12, -0.08, J_[B + 'LeftUpLeg'][0][2] - 0.10), 0.13, 26, 1.0, 214) * 0.9)
        chest = np.maximum(chest, streaks(Pt, (0.11, 0, J_[B + 'LeftUpLeg'][0][2] - 0.08), 0.09, 0.55, 215))
        spat = tex.smooth(0.70, 0.76, tex.noise3(Pt, 120, 216)) * tex.smooth(0.42, 0.62, tex.fbm(Pt, 7, 3, 217))
        chest = np.maximum(chest, spat * 0.85)
        alpha = np.ones(mask.shape, np.float32)
        for centre, radius in cloth_tears if label == 'clothes' else []:
            q = Pt * np.array([1, 1, 0.65], np.float32)
            cc = np.array(centre) * (1, 1, 0.65)
            d_ = np.linalg.norm(q - cc, axis=-1) / radius + (tex.fbm(Pt, 26, 3, 206) - 0.5) * 1.1
            hole = d_ < 0.78
            edge = tex.smooth(1.5, 0.8, d_)
            col = tex.mix(col, [0.085, 0.05, 0.035], edge * 0.8)
            frays = (d_ < 0.96) & (tex.noise3(Pt * np.array([1, 1, 0.16]), 260, 207) < 0.40)
            alpha[(hole | frays) & mask] = 0
            chest = np.maximum(chest, edge * tex.smooth(0.5, 0.65, tex.fbm(Pt, 25, 3, 208)))
        dry = tex.smooth(0.35, 0.6, tex.fbm(Pt, 30, 4, 209))
        col = col * (1 - chest[..., None] * 0.94) + tex.mix(BLOOD, DRIED, dry) * (chest * 0.94)[..., None]
        col *= (0.9 + 0.2 * tex.noise3(Pt, 380, 210))[..., None]
        path = c.TMP / f'{name}_{label}.png' if label == 'clothes' else c.TMP / f'{name}_{label}.jpg'
        tex.save(path, np.dstack([col, alpha]) if label == 'clothes' else col)
        nrm = c.fabric_normal(c.texture_of(f'{full}_n.webp'), f'{name}_{label}', size, 0.8 if label == 'clothes' else 0.2)
        mat = bl.material(f'{name}_{label}', tex=path, nrm=nrm, rough=0.86, double=True,
                          alpha='clip' if label == 'clothes' else None)
        person.skin(bl.mesh(f'{name}_{label}', cp, ct, mat, cu), cj, cw)

    # cloudy eyes: a milky film over a pale iris
    img = tex.load(c.SRC / 'eyes' / 'ice.webp')
    lum = img[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
    milk = tex.mix(img[..., :3], np.repeat((lum * 0.4 + 0.48)[..., None], 3, -1) * np.array([1.0, 0.98, 0.86]), 0.72)
    veins = tex.smooth(0.56, 0.7, tex.tile_fbm(img.shape[0], 40, 3, 220))
    milk = tex.mix(milk, [0.45, 0.12, 0.09], veins * 0.55)
    tex.save(c.TMP / 'zombie_eye_src.png', np.dstack([milk, img[..., 3]]))
    src_dir = c.SRC
    parts = head_parts(c, person, c.TMP / 'zombie_eye_src.png')

    c.bl.export(c.OUT / 'characters' / 'zombie.glb', export_rest_position_armature=True)
    poses(c, person)


def head_parts(c, person, eye_src):
    """Like the soldier's, with the milky eye texture swapped in."""
    original = c.png_of

    def swapped(src, out_name, size=None, tint=None, alpha_gain=1.0):
        if out_name.endswith('_eyes'):
            src = eye_src
        if out_name.endswith('_hair'):
            # patchy: clumps have come out
            a = tex.load(src, size)
            a[..., :3] *= np.asarray(tint, np.float32)
            a[..., 3] *= tex.smooth(0.34, 0.5, tex.tile_fbm(a.shape[0], 11, 4, 230))
            out = c.TMP / f'{out_name}.png'
            tex.save(out, a)
            return out
        return original(src, out_name, size, tint, alpha_gain)

    c.png_of = swapped
    try:
        return c.head_parts(person, hair='short01', hair_tint=(0.24, 0.21, 0.17), eyes='ice', teeth_tint=(0.62, 0.50, 0.30), brows='eyebrow006')
    finally:
        c.png_of = original


def poses(c, person):
    import json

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
    (c.OUT / 'characters' / 'zombie.poses.json').write_text(json.dumps(data))
