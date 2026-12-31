"""Modular brick buildings, street and sandbags.

    python tools/art/build_street.py public/assets [textures|models]

Models carry geometry, box-projected UVs (in metres) and material *names*; the game
supplies the shared textures by name (buildings/materials.ts), so nothing is duplicated.
Blender axes: the front of a building faces -Y, its left end is at x=0.
"""
import sys, math, random
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import street_textures, bl
import bpy, bmesh
from mathutils import Vector, noise as mnoise

OUT = Path(sys.argv[1]) / 'buildings'
OUT.mkdir(parents=True, exist_ok=True)
WHAT = sys.argv[2:] or ['textures', 'models']

MATS = {}


def M(name):
    if name not in MATS or MATS[name].name not in bpy.data.materials:
        MATS[name] = bpy.data.materials.new(name)
        MATS[name].use_nodes = True
    return MATS[name]


def reset():
    bl.reset()
    MATS.clear()


buckets = {}


def add(o, mat):
    buckets.setdefault(mat, []).append(o)
    return o


def block(mat, x0, x1, y0, y1, z0, z1, bev=0.0, jitter=0.0):
    """An axis-aligned box with UVs in metres."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), verts=bm.verts)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=bm.verts)
    o = bl.from_bm('b', bm, M(mat), smooth=False)
    if bev:
        bl.bevel(o, bev, 1, angle=40)
    bl.cubic_uv(o, 1.0)
    return add(o, mat)


def quad(mat, pts, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    o = bl.mesh('q', pts, [(0, 1, 2, 3)], M(mat), uv=uv, smooth=False)
    return add(o, mat)


def rod(mat, a, b, r, seg=8):
    a, b = Vector(a), Vector(b)
    d = b - a
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length)
    bmesh.ops.rotate(bm, matrix=d.to_track_quat('Z', 'Y').to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(a + b) / 2, verts=bm.verts)
    o = bl.from_bm('rod', bm, M(mat))
    bl.cubic_uv(o, 1.0)
    return add(o, mat)


def flush():
    for mat, objs in buckets.items():
        bl.join(objs, mat)
    buckets.clear()


# ---------------------------------------------------------------- facade
class Face:
    """One wall. Local coords: u along the wall, d depth into the building, z up."""

    def __init__(self, kind, W):
        self.kind, self.W = kind, W

    def p(self, u, d, z):
        if self.kind == 'front':
            return (u, d, z)
        if self.kind == 'left':   # faces -X, runs back from the front-left corner
            return (d, u, z)
        return (self.W - d, u, z)  # 'right': faces +X

    def box(self, mat, u0, u1, d0, d1, z0, z1, bev=0.0):
        a, b = self.p(u0, d0, z0), self.p(u1, d1, z1)
        return block(mat, min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]), z0, z1, bev)

    def panel(self, mat, u0, u1, d, z0, z1, uv=None):
        """A flat sheet facing out of the wall."""
        pts = [self.p(u0, d, z0), self.p(u1, d, z0), self.p(u1, d, z1), self.p(u0, d, z1)]
        uv = uv or ((0, 1), (1, 1), (1, 0), (0, 0))
        if self.kind == 'left':
            pts = [pts[1], pts[0], pts[3], pts[2]]
        return quad(mat, pts, uv)


WALL = 0.34


def wall_with_openings(face, mat, u0, u1, z0, z1, openings):
    """Solid brickwork minus rectangles (ou0, ou1, oz0, oz1) sharing one row."""
    cur = u0
    for a, b, c, d in sorted(openings):
        if a > cur:
            face.box(mat, cur, a, 0, WALL, z0, z1)
        face.box(mat, a, b, 0, WALL, z0, c)
        face.box(mat, a, b, 0, WALL, d, z1)
        cur = b
    if u1 > cur:
        face.box(mat, cur, u1, 0, WALL, z0, z1)


def room(face, u0, u1, z0, z1, lit, rng):
    """A real space behind the glass, so windows have depth from any angle."""
    d0, d1 = WALL, WALL + 1.4
    m = 'room_lit' if lit else 'room_dark'
    a, b, c, e = u0 - 0.35, u1 + 0.35, z0 - 0.45, z1 + 0.25
    face.panel(m, a, b, d1, c, e)
    for z in (c, e):
        quad(m + '_shell', [face.p(a, d0, z), face.p(b, d0, z), face.p(b, d1, z), face.p(a, d1, z)])
    for u in (a, b):
        quad(m + '_shell', [face.p(u, d0, c), face.p(u, d1, c), face.p(u, d1, e), face.p(u, d0, e)])
    # a shelf, a cabinet, a picture
    cu = rng.uniform(a + 0.2, b - 0.8)
    face.box('furniture', cu, cu + rng.uniform(0.4, 0.8), d1 - 0.35, d1 - 0.02, c, c + rng.uniform(0.6, 1.3), 0.01)
    if rng.random() < 0.6:
        pu = rng.uniform(a + 0.2, b - 0.6)
        face.box('furniture', pu, pu + 0.35, d1 - 0.04, d1 - 0.01, z0 + 0.7, z0 + 1.15, 0.008)


def curtain(face, mat, u0, u1, z0, z1, d, folds, amp):
    n = max(6, int((u1 - u0) / 0.025))
    verts, faces, uv = [], [], []
    for i in range(n + 1):
        t = i / n
        u = u0 + (u1 - u0) * t
        off = math.sin(t * folds * 2 * math.pi) * amp + math.sin(t * folds * 5.3 + 1) * amp * 0.35
        verts += [face.p(u, d + off, z0), face.p(u, d + off * 0.4, z1)]
        uv += [(u, 1 - z0), (u, 1 - z1)]
    for i in range(n):
        a = i * 2
        faces.append((a, a + 2, a + 3, a + 1))
    add(bl.mesh('curtain', verts, faces, M(mat), uv=uv), mat)


def window(face, u, z, w, h, rng, boarded=False, broken=False, lit=False):
    u0, u1, z1 = u - w / 2, u + w / 2, z + h
    # stone sill and lintel
    face.box('stone', u0 - 0.09, u1 + 0.09, -0.075, 0.17, z - 0.085, z, 0.012)
    face.box('stone', u0 - 0.06, u1 + 0.06, -0.035, 0.10, z - 0.125, z - 0.085, 0.008)
    face.box('stone', u0 - 0.11, u1 + 0.11, -0.028, 0.12, z1, z1 + 0.19, 0.012)
    face.box('stone', u - 0.075, u + 0.075, -0.055, 0.05, z1 - 0.005, z1 + 0.215, 0.012)
    # rain streaks under the sill, rust or soot now and then
    face.panel('streaks', u0 - 0.12, u1 + 0.12, -0.004, z - 0.125 - rng.uniform(0.7, 1.5), z - 0.125, uv=((0, 1), (1, 1), (1, 0), (0, 0)))
    room(face, u0, u1, z, z1, lit, rng)
    d = 0.19  # frames sit well back from the brick face
    fr = 0.055
    face.box('frame', u0, u1, d, d + 0.09, z1 - fr, z1, 0.006)
    face.box('frame', u0, u1, d, d + 0.09, z, z + fr, 0.006)
    face.box('frame', u0, u0 + fr, d, d + 0.09, z + fr, z1 - fr, 0.006)
    face.box('frame', u1 - fr, u1, d, d + 0.09, z + fr, z1 - fr, 0.006)
    mid = z + h * 0.50
    lift = rng.choice((0, 0, 0, 0.12, 0.22))
    for zz0, zz1, dd in ((mid - 0.02, z1 - fr, d + 0.015), (z + fr + lift, mid + 0.02 + lift, d + 0.050)):
        s = 0.04
        face.box('frame', u0 + fr, u1 - fr, dd, dd + 0.032, zz1 - s, zz1, 0.004)
        face.box('frame', u0 + fr, u1 - fr, dd, dd + 0.032, zz0, zz0 + s, 0.004)
        for a in (u0 + fr, u - 0.014, u1 - fr - s):
            face.box('frame', a, a + (s if a != u - 0.014 else 0.028), dd + 0.002, dd + 0.028, zz0 + s, zz1 - s, 0.004)
        if not broken:
            face.panel('glass', u0 + fr + s, u1 - fr - s, dd + 0.018, zz0 + s, zz1 - s)
        else:
            # jagged shards left in the frame
            a, b, c_, e = u0 + fr + s, u1 - fr - s, zz0 + s, zz1 - s
            pts = [(a, c_), (b, c_), (b, e), (a, e)]
            for (pu, pz), (qu, qz) in zip(pts, pts[1:] + pts[:1]):
                for k in range(3):
                    t0, t1 = k / 3, (k + 1) / 3
                    A = (pu + (qu - pu) * t0, pz + (qz - pz) * t0)
                    B_ = (pu + (qu - pu) * t1, pz + (qz - pz) * t1)
                    tip = ((A[0] + B_[0]) / 2 * 0.72 + u * 0.28 + rng.uniform(-.05, .05), (A[1] + B_[1]) / 2 * 0.72 + (c_ + e) / 2 * 0.28)
                    if rng.random() < 0.7:
                        o = bl.mesh('shard', [face.p(A[0], dd + 0.018, A[1]), face.p(B_[0], dd + 0.018, B_[1]), face.p(tip[0], dd + 0.018, tip[1])], [(0, 1, 2)], M('glass'), smooth=False)
                        add(o, 'glass')
    # what hangs behind
    kind = rng.random()
    if kind < 0.34:
        for a, b in ((u0, u0 + w * rng.uniform(0.2, 0.42)), (u1 - w * rng.uniform(0.2, 0.42), u1)):
            curtain(face, rng.choice(('curtain_a', 'curtain_b', 'curtain_c')), a, b, z + 0.02, z1 - 0.02, d + 0.16, 3, 0.028)
    elif kind < 0.68:
        bottom = z1 - h * rng.uniform(0.2, 0.85)
        zz = z1 - 0.04
        while zz > bottom:
            face.box('blind', u0 + 0.05, u1 - 0.05, d + 0.130, d + 0.150, zz - 0.026, zz - 0.004)
            zz -= 0.040
    elif kind < 0.78:
        curtain(face, 'curtain_b', u0, u1, z + h * 0.45, z1 - 0.03, d + 0.15, 5, 0.022)
    if boarded:
        for k in range(rng.randint(4, 6)):
            zz = z + 0.08 + k * (h - 0.2) / 4.6 + rng.uniform(-0.04, 0.04)
            tilt = rng.uniform(-0.08, 0.08)
            o = face.box('wood', u0 - 0.10, u1 + 0.10, -0.015 - 0.006 * (k % 2), 0.012, zz, zz + rng.uniform(0.14, 0.2), 0.006)
            c_ = Vector(face.p(u, 0, zz + 0.08))
            axis = 'Y' if face.kind == 'front' else 'X'
            from mathutils import Matrix
            o.data.transform(Matrix.Translation(c_) @ Matrix.Rotation(tilt, 4, axis) @ Matrix.Translation(-c_))


def cornice(face, z, deep=0.22, dentils=True):
    face.box('stone', -deep, face.W_ + deep, -deep, 0.10, z + 0.20, z + 0.29, 0.015)
    face.box('stone', -deep * 0.66, face.W_ + deep * 0.66, -deep * 0.66, 0.10, z + 0.12, z + 0.20, 0.022)
    face.box('stone', -deep * 0.3, face.W_ + deep * 0.3, -deep * 0.3, 0.10, z - 0.06, z + 0.02, 0.012)
    face.box('trim', 0, face.W_, -0.02, 0.10, z + 0.02, z + 0.12)
    if dentils:
        u = 0.06
        while u < face.W_ - 0.08:
            face.box('stone', u, u + 0.075, -deep * 0.55, 0.0, z + 0.035, z + 0.118, 0.008)
            u += 0.17


def shopfront(face, u0, u1, door_at, sign, rng, awning=True):
    """Ground floor: bulkhead, deep display windows, recessed door, sign band."""
    GH = 3.55
    piers = [(u0, u0 + 0.42), (u1 - 0.42, u1)]
    for a, b in piers:
        face.box('brick', a, b, 0, WALL, 0, GH)
        face.box('stone', a - 0.03, b + 0.03, -0.05, 0.05, 0, 0.42, 0.02)
        face.box('stone', a - 0.03, b + 0.03, -0.045, 0.05, 2.78, 2.94, 0.018)
    face.box('brick', u0 + 0.42, u1 - 0.42, 0, WALL, 3.34, GH)
    a, b = u0 + 0.42, u1 - 0.42
    dw = 1.15
    da, db = door_at - dw / 2, door_at + dw / 2
    # sign board
    face.box('trim', a, b, -0.07, 0.12, 2.80, 3.34, 0.014)
    sw = min(b - a - 0.2, 3.4)
    c = (a + b) / 2
    face.panel(sign, c - sw / 2, c + sw / 2, -0.074, 2.86, 3.28)
    face.box('stone', a - 0.02, b + 0.02, -0.11, 0.05, 3.33, 3.40, 0.014)
    for s0, s1 in ((a, da), (db, b)):
        if s1 - s0 < 0.3:
            continue
        face.box('trim', s0, s1, 0.03, 0.22, 0.10, 0.62, 0.012)     # bulkhead
        k = s0 + 0.1
        while k < s1 - 0.5:
            pw = min(0.7, s1 - k - 0.1)
            face.box('trim', k, k + pw, 0.005, 0.04, 0.18, 0.54, 0.012)
            k += pw + 0.1
        face.box('stone', s0, s1, -0.01, 0.24, 0.62, 0.68, 0.01)
        face.box('concrete', s0, s1, -0.02, 0.26, 0.0, 0.10, 0.008)
        d = 0.16
        for x0, x1 in ((s0, s0 + 0.07), (s1 - 0.07, s1)):
            face.box('metal', x0, x1, d, d + 0.07, 0.68, 2.80, 0.008)
        n = max(1, round((s1 - s0) / 1.35))
        for i in range(1, n):
            x = s0 + (s1 - s0) * i / n
            face.box('metal', x - 0.025, x + 0.025, d, d + 0.06, 0.68, 2.80, 0.006)
        for z in (0.68, 2.34, 2.74):
            face.box('metal', s0, s1, d, d + 0.07, z, z + 0.06, 0.008)
        face.panel('glass_shop', s0 + 0.07, s1 - 0.07, d + 0.035, 0.74, 2.74)
        # stocked shelves behind the glass
        inside = 'room_lit' if sign == 'sign_drug' else 'room_dark'
        face.panel(inside, s0, s1, 1.7, 0.1, 2.8)
        for x in (s0, s1):
            quad('room_dark_shell', [face.p(x, d + 0.07, 0.1), face.p(x, 1.7, 0.1), face.p(x, 1.7, 2.8), face.p(x, d + 0.07, 2.8)])
        quad('wood', [face.p(s0, d + 0.07, 0.6), face.p(s1, d + 0.07, 0.6), face.p(s1, 0.75, 0.6), face.p(s0, 0.75, 0.6)])
        for z in (0.62, 1.15, 1.68):
            face.box('wood', s0 + 0.15, s1 - 0.15, 0.9, 1.25, z - 0.035, z, 0.004)
            x = s0 + 0.2
            while x < s1 - 0.3:
                bw, bh = rng.uniform(0.07, 0.2), rng.uniform(0.09, 0.32)
                if rng.random() < 0.72:
                    face.box(rng.choice(('goods_a', 'goods_b', 'goods_c')), x, x + bw, 0.95 + rng.uniform(0, .1), 1.18, z, z + bh, 0.012)
                x += bw + rng.uniform(0.02, 0.09)
        face.panel('posters', s0 + 0.18, s0 + 0.62, d + 0.028, 1.45, 2.03, uv=((0, 1), (0.5, 1), (0.5, 0), (0, 0)))
    # recessed door
    r = 0.55
    for x0, x1 in ((da - 0.06, da), (db, db + 0.06)):
        face.box('trim', x0, x1, 0.0, r + 0.1, 0, 2.80, 0.01)
    face.box('concrete', da, db, -0.02, r, 0.0, 0.09, 0.01)
    face.box('trim', da, db, r - 0.04, r + 0.04, 2.30, 2.40, 0.008)
    face.panel('glass', da + 0.06, db - 0.06, r, 2.42, 2.76)
    face.box('trim', da, db, r - 0.3, r + 0.1, 2.78, 2.82)
    for x0, x1 in ((da, da + 0.13), (db - 0.13, db)):
        face.box('door', x0, x1, r, r + 0.06, 0.09, 2.30, 0.008)
    for z0, z1 in ((0.09, 0.42), (1.0, 1.12), (2.17, 2.30)):
        face.box('door', da + 0.13, db - 0.13, r, r + 0.06, z0, z1, 0.008)
    face.panel('glass', da + 0.13, db - 0.13, r + 0.03, 1.12, 2.17)
    face.panel('room_dark', da, db, 1.6, 0, 2.3)
    face.box('door', da + 0.18, db - 0.18, r + 0.01, r + 0.045, 0.46, 0.96, 0.02)
    rod('brass', face.p(db - 0.19, r - 0.055, 0.95), face.p(db - 0.19, r - 0.055, 1.35), 0.014)
    for z in (0.97, 1.33):
        rod('brass', face.p(db - 0.19, r - 0.055, z), face.p(db - 0.19, r, z), 0.009)
    if awning:
        stripe = 0.28
        for s0, s1 in ((a, da - 0.1), (db + 0.1, b)):
            u = s0
            i = 0
            while u < s1 - 0.05:
                v = min(u + stripe, s1)
                m = 'awning_a' if i % 2 == 0 else 'awning_b'
                prof = [(-0.08, 2.78), (-0.40, 2.70), (-0.68, 2.58), (-0.86, 2.42)]
                for (d0, z0), (d1, z1) in zip(prof, prof[1:]):
                    o = bl.mesh('aw', [face.p(u, d0, z0), face.p(v, d0, z0), face.p(v, d1, z1), face.p(u, d1, z1)], [(0, 1, 2, 3)], M(m),
                                uv=[(u, d0), (v, d0), (v, d1), (u, d1)])
                    add(o, m)
                mid = (u + v) / 2
                o = bl.mesh('valance', [face.p(u, -0.86, 2.42), face.p(v, -0.86, 2.42), face.p(v, -0.875, 2.30), face.p(mid, -0.875, 2.255), face.p(u, -0.875, 2.30)],
                            [(0, 1, 2, 3, 4)], M(m), uv=[(u, 0), (v, 0), (v, .12), (mid, .16), (u, .12)])
                add(o, m)
                u, i = v, i + 1
            for x in (s0 + 0.02, s1 - 0.02):
                rod('metal', face.p(x, -0.01, 2.20), face.p(x, -0.86, 2.42), 0.011)
                rod('metal', face.p(x, -0.01, 2.78), face.p(x, -0.86, 2.42), 0.009)
            rod('metal', face.p(s0, -0.86, 2.42), face.p(s1, -0.86, 2.42), 0.013)


def fire_escape(face, u0, u1, z, floors, FH):
    for k in range(floors):
        zz = z + k * FH
        d0, d1 = -0.95, -0.02
        u = u0
        while u <= u1:
            face.box('iron', u, u + 0.035, d0, d1, zz - 0.02, zz + 0.01)
            u += 0.09
        for d in (d0, d1 - 0.05):
            face.box('iron', u0, u1, d, d + 0.05, zz - 0.07, zz - 0.02, 0.004)
        for x in (u0, u1):
            face.box('iron', x - 0.025, x + 0.025, d0, d1, zz - 0.07, zz - 0.02, 0.004)
            rod('iron', face.p(x, d0 + 0.05, zz - 0.06), face.p(x, -0.01, zz - 0.75), 0.018)
        for h in (0.52, 1.02):
            rod('iron', face.p(u0, d0, zz + h), face.p(u1, d0, zz + h), 0.017)
            for x in (u0, u1):
                rod('iron', face.p(x, d0, zz + h), face.p(x, 0, zz + h), 0.014)
        u = u0
        while u <= u1 + 0.001:
            rod('iron', face.p(u, d0, zz), face.p(u, d0, zz + 1.02), 0.009, 6)
            u += (u1 - u0) / round((u1 - u0) / 0.14)
        if k < floors - 1:
            a, b = (u0 + 0.25, u1 - 0.35) if k % 2 == 0 else (u1 - 0.25, u0 + 0.35)
            for d in (-0.80, -0.35):
                rod('iron', face.p(a, d, zz), face.p(b, d, zz + FH - 0.05), 0.022, 6)
            for i in range(1, 12):
                t = i / 12
                x = a + (b - a) * t
                face.box('iron', x - 0.09, x + 0.09, -0.80, -0.35, zz + (FH - 0.05) * t - 0.008, zz + (FH - 0.05) * t + 0.008)
    # drop ladder
    for x in (u0 + 0.15, u0 + 0.55):
        rod('iron', face.p(x, -0.97, z - 1.4), face.p(x, -0.97, z + 0.05), 0.016, 6)
    for i in range(5):
        rod('iron', face.p(u0 + 0.15, -0.97, z - 1.25 + i * 0.28), face.p(u0 + 0.55, -0.97, z - 1.25 + i * 0.28), 0.012, 6)


def ac_unit(face, u, z):
    face.box('metal_light', u - 0.33, u + 0.33, -0.28, 0.2, z, z + 0.36, 0.025)
    for i in range(7):
        face.box('iron', u - 0.27, u + 0.27, -0.289, -0.279, z + 0.05 + i * 0.038, z + 0.066 + i * 0.038, 0.002)
    face.panel('streaks', u - 0.2, u + 0.2, -0.005, z - 0.9, z)


def downpipe(face, u, H):
    rod('metal', face.p(u, -0.09, 0.25), face.p(u, -0.09, H - 0.35), 0.055, 14)
    rod('metal', face.p(u, -0.09, 0.25), face.p(u, -0.28, 0.08), 0.055, 14)
    face.box('metal', u - 0.12, u + 0.12, -0.20, 0.0, H - 0.40, H - 0.18, 0.02)
    for z in np.arange(0.7, H - 0.5, 1.5):
        face.box('iron', u - 0.075, u + 0.075, -0.155, 0.0, z, z + 0.045, 0.006)
    face.panel('streaks', u - 0.22, u + 0.22, -0.006, 0.3, 2.4)


def building(name, W, D, floors, faces, seed, shop_sign='sign_drug', escape=None, detail_faces=True):
    """faces: which walls get windows. Others are blank brick."""
    reset()
    rng = random.Random(seed)
    GH, FH = 3.55, 3.15
    H = GH + floors * FH
    for kind in ('front', 'left', 'right'):
        L = W if kind == 'front' else D
        f = Face(kind, W)
        f.W_ = L
        if kind not in faces:
            f.box('brick', 0 if kind != 'front' else 0, L, 0, WALL, 0, H)
            continue
        # ground floor
        if kind == 'front':
            shopfront(f, 0, L, L * 0.72, shop_sign, rng)
        else:
            if L > 7:
                split = min(L, 5.6)
                shopfront(f, 0, split, split * 0.7, shop_sign, rng, awning=seed % 2 == 0)
                cur = split
                ops = []
                u = split + 1.1
                while u < L - 0.8:
                    ops.append((u - 0.5, u + 0.5, 1.05, 2.75))
                    u += 2.0
                wall_with_openings(f, 'brick', cur, L, 0, GH, ops)
                for a, b, c, d in ops:
                    window(f, (a + b) / 2, c, b - a, d - c, rng, boarded=True)
            else:
                shopfront(f, 0, L, L * 0.5, shop_sign, rng)
        cornice(f, GH - 0.06, 0.24)
        f.box('stone', -0.02, L + 0.02, -0.06, 0.02, 0, 0.3, 0.015)
        n = max(2, int((L - 0.5) / 1.75))
        step = (L - 0.3) / n
        for k in range(floors):
            z = GH + k * FH
            us = [0.15 + step * (i + 0.5) for i in range(n)]
            ops = [(u - 0.55, u + 0.55, z + 0.90, z + 2.65) for u in us]
            wall_with_openings(f, 'brick', 0, L, z, z + FH, ops)
            for u in us:
                window(f, u, z + 0.90, 1.10, 1.75, rng, boarded=rng.random() < 0.10, broken=rng.random() < 0.12, lit=rng.random() < 0.20)
                if rng.random() < 0.13:
                    ac_unit(f, u, z + 0.93)
            if k < floors - 1:
                f.box('stone', -0.03, L + 0.03, -0.03, 0.02, z + FH - 0.02, z + FH + 0.07, 0.012)
        cornice(f, H - 0.12, 0.38)
        # parapet with coping
        f.box('brick', 0, L, 0, 0.3, H + 0.29, H + 0.85)
        f.box('stone', -0.08, L + 0.08, -0.08, 0.38, H + 0.85, H + 0.96, 0.02)
        # posters and street grime
        if kind != 'front':
            for i, (u, z) in enumerate(((0.9, 1.25), (L - 1.6, 1.05))):
                if L > 7 and u > 5.7:
                    f.panel('posters', u, u + 0.52, -0.006, z, z + 0.72, uv=((0.5 * i, 1), (0.5 * i + 0.5, 1), (0.5 * i + 0.5, 0), (0.5 * i, 0)))
        f.panel('grime', 0, L, -0.0035, 0.0, 1.5, uv=((0, 1), (L / 3.0, 1), (L / 3.0, 0), (0, 0)))
        if escape == kind:
            fire_escape(f, step * 0.55, step * 2.05 + 0.2, GH + 0.55, floors, FH)
        downpipe(f, L - 0.21 if kind != 'left' else L - 0.3, H)
    # back wall and roof
    block('brick', 0, W, D - WALL, D, 0, H)
    block('tar', WALL, W - WALL, WALL, D - WALL, H + 0.05, H + 0.15)
    for i in range(3):
        x, y = rng.uniform(1, W - 1.6), rng.uniform(1.5, D - 1.6)
        block('metal_light', x, x + 0.8, y, y + 0.6, H + 0.15, H + 0.75, 0.04)
    flush()
    bl.export(OUT / f'{name}.glb', export_normals=True)


# ---------------------------------------------------------------- sandbags
def sandbags():
    reset()
    for v in range(4):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=23, use_grid_fill=True)
        L, Wd, H = 0.56, 0.30, 0.15
        uvs = []
        for vert in bm.verts:
            x, y, z = vert.co * 2  # -1..1
            # a stuffed sack: rounded in section, pinched and flat at the sewn ends
            end = abs(x) ** 5
            sy = math.copysign(abs(y) ** 0.85, y)
            sz = math.copysign(abs(z) ** 0.85, z)
            r = max(1e-6, (abs(sy) ** 3.2 + abs(sz) ** 3.2) ** (1 / 3.2)) / max(abs(sy), abs(sz), 1e-6)
            sy, sz = sy / r, sz / r
            thick = 1 - 0.72 * end
            wide = 1 - 0.16 * end + 0.10 * abs(x) ** 14
            fill = 1 + 0.10 * math.sin((x + v * 0.7) * 2.6) * (1 - end)
            P = Vector((x * L / 2 * (1 - 0.04 * (sy * sy)), sy * Wd / 2 * wide * fill, sz * H / 2 * thick * fill))
            if P.z < 0:
                P.z *= 0.72  # settled: flatter underneath
            P.z -= 0.012 * (1 - x * x) * (1 if z > 0 else 0.2) * (v % 2)
            n = Vector((0, sy, sz)).normalized()
            wr = mnoise.fractal(P * 13 + Vector((v * 7, 0, 0)), 1.0, 2.0, 4) * 0.0075
            wr += math.sin((x * 9 + y * 3 + v) * 2.2) * 0.0035 * abs(x) ** 3   # creases toward the tied ends
            seam = math.exp(-((abs(y) - 0.97) / 0.05) ** 2) * math.exp(-(z / 0.12) ** 2)
            P += n * (wr - 0.004 * seam)
            if abs(x) > 0.93:
                P.z += mnoise.noise(P * 45) * 0.006
            vert.co = P
        o = bl.from_bm(f'bag{v}', bm, M('burlap'))
        bl.cubic_uv(o, 1.0, v * 0.31)
    bl.export(OUT / 'sandbags.glb')


if 'textures' in WHAT:
    street_textures.build(OUT)
    print('textures done')
if 'models' in WHAT:
    building('corner_drug', 9.0, 12.0, 3, ('front', 'right'), 4, 'sign_drug', escape='right')
    building('corner_tap', 9.0, 12.0, 3, ('front', 'left'), 9, 'sign_tap', escape=None)
    building('row_diner', 8.0, 7.0, 2, ('front',), 15, 'sign_diner')
    building('row_hardware', 10.0, 7.0, 3, ('front',), 22, 'sign_hardware', escape='front')
    sandbags()
    print('models done')
