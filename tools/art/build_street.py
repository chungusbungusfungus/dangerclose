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
from mathutils import Vector, Matrix, noise as mnoise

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


class Part:
    """Raw geometry waiting to be merged. Blender operators per brick would take hours."""

    def __init__(self, verts, faces, uv, smooth=False):
        self.v = [Vector(p) for p in verts]
        self.f, self.uv, self.smooth = faces, uv, smooth  # uv: one (u, v) per face corner, v up

    def turn(self, matrix):
        self.v = [matrix @ p for p in self.v]


def add(o, mat):
    buckets.setdefault(mat, []).append(o)
    return o


def mesh_part(verts, faces, uv, mat, smooth=False):
    """uv per vertex, glTF convention (v = 0 at the top)."""
    loops = [(uv[i][0], 1 - uv[i][1]) for f in faces for i in f]
    return add(Part(verts, faces, loops, smooth), mat)


def box_uv(verts, faces, offset=0.0):
    """Box projection, one repeat per metre."""
    out = []
    for f in faces:
        n = (verts[f[1]] - verts[f[0]]).cross(verts[f[2]] - verts[f[0]])
        ax = max(range(3), key=lambda i: abs(n[i]))
        u, v = [(1, 2), (0, 2), (0, 1)][ax]
        out += [(verts[i][u] + offset, verts[i][v] + offset) for i in f]
    return out


def from_bmesh(bm, mat, smooth=False):
    bm.verts.index_update()
    verts = [v.co.copy() for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return add(Part(verts, faces, box_uv(verts, faces), smooth), mat)


def block(mat, x0, x1, y0, y1, z0, z1, bev=0.0, jitter=0.0):
    """An axis-aligned box with UVs in metres."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    size = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=bm.verts)
    if bev:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bev, min(size) * 0.4), segments=1, affect='EDGES', profile=0.5, clamp_overlap=True)
    return from_bmesh(bm, mat)


def quad(mat, pts, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    return mesh_part(pts, [(0, 1, 2, 3)], uv, mat)


def rod(mat, a, b, r, seg=8):
    a, b = Vector(a), Vector(b)
    d = b - a
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length)
    bmesh.ops.rotate(bm, matrix=d.to_track_quat('Z', 'Y').to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(a + b) / 2, verts=bm.verts)
    return from_bmesh(bm, mat, smooth=True)


def make_object(name, parts, mat):
    verts, faces, uv, smooth = [], [], [], []
    for part in parts:
        base = len(verts)
        verts += [tuple(v) for v in part.v]
        faces += [tuple(i + base for i in f) for f in part.f]
        uv += part.uv
        # flat caps on rods, smooth sides
        smooth += [part.smooth and len(f) <= 4 for f in part.f]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, np.float32).ravel())
    me.polygons.foreach_set('use_smooth', smooth)
    me.materials.append(M(mat))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def flush():
    for mat, parts in buckets.items():
        make_object(mat, parts, mat)
    buckets.clear()


# ---------------------------------------------------------------- facade
class Face:
    """One wall. Local coords: u along the wall, d depth into the building, z up."""

    def __init__(self, kind, W, wall='brick', corner=False):
        self.kind, self.W, self.wall, self.corner = kind, W, wall, corner

    def p(self, u, d, z):
        if self.kind == 'front':
            return (u, d, z)
        if self.kind == 'left':   # faces -X, runs back from the front-left corner
            return (d, u, z)
        return (self.W - d, u, z)  # 'right': faces +X

    def box(self, mat, u0, u1, d0, d1, z0, z1, bev=0.0):
        a, b = self.p(u0, d0, z0), self.p(u1, d1, z1)
        return block(mat, min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]), z0, z1, bev)

    def panel(self, mat, u0, u1, d, z0, z1, uv=None, wob=0.0, rng=None):
        """A flat sheet facing out of the wall."""
        pts = [self.p(u0, d, z0), self.p(u1, d, z0), self.p(u1, d, z1), self.p(u0, d, z1)]
        if wob:  # panes never sit perfectly flat: each one catches the sky differently
            pts = [self.p(u, d + rng.uniform(-wob, wob), z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]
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
    cell = rng.randrange(4)
    cu, cv = (cell % 2) / 2, (cell // 2) / 2
    face.panel(m, a, b, d1, c, e, uv=((cu, cv + .5), (cu + .5, cv + .5), (cu + .5, cv), (cu, cv)))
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
    mesh_part(verts, faces, uv, mat, smooth=True)


def turn(face, o, u, z, angle, lift=0.0):
    """Tilt a part in the plane of the wall about (u, z)."""
    c = Vector(face.p(u, 0, z))
    axis = 'Y' if face.kind == 'front' else 'X'
    o.turn(Matrix.Translation(c + Vector((0, 0, lift))) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-c))


def window(face, u, z, w, h, rng, boarded=False, broken=False, lit=False, head='stone'):
    u0, u1, z1 = u - w / 2, u + w / 2, z + h
    # stone sill and lintel
    face.box('stone', u0 - 0.09, u1 + 0.09, -0.075, 0.17, z - 0.085, z, 0.012)
    face.box('stone', u0 - 0.06, u1 + 0.06, -0.035, 0.10, z - 0.125, z - 0.085, 0.008)
    if head == 'stone':
        face.box('stone', u0 - 0.11, u1 + 0.11, -0.028, 0.12, z1, z1 + 0.19, 0.012)
        face.box('stone', u - 0.075, u + 0.075, -0.055, 0.05, z1 - 0.005, z1 + 0.215, 0.012)
    elif head == 'arch':  # a shallow arch of bricks on end
        n = int(w / 0.085) + 2
        for i in range(n):
            t = (i + 0.5) / n * 2 - 1
            x = u + t * (w / 2 + 0.07)
            o = face.box(face.wall, x - 0.036, x + 0.036, -0.022, 0.02, z1 + 0.0, z1 + 0.23, 0.006)
            turn(face, o, x, z1 + 0.11 + 0.07 * (1 - t * t), t * 0.30, 0.07 * (1 - t * t))
    else:  # hood mould on two brackets
        face.box('stone', u0 - 0.13, u1 + 0.13, -0.05, 0.1, z1 + 0.02, z1 + 0.12, 0.012)
        face.box('stone', u0 - 0.18, u1 + 0.18, -0.13, 0.1, z1 + 0.12, z1 + 0.17, 0.012)
        for x in (u0 - 0.09, u1 + 0.09):
            face.box('stone', x - 0.04, x + 0.04, -0.075, 0.02, z1 - 0.16, z1 + 0.03, 0.02)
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
            face.panel('glass', u0 + fr + s, u1 - fr - s, dd + 0.018, zz0 + s, zz1 - s, wob=0.007, rng=rng)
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
                        mesh_part([face.p(A[0], dd + 0.018, A[1]), face.p(B_[0], dd + 0.018, B_[1]), face.p(tip[0], dd + 0.018, tip[1])], [(0, 1, 2)], ((0, 0), (1, 0), (0, 1)), 'glass')
    # what hangs behind
    kind = rng.random()
    if kind < 0.34:
        for a, b in ((u0, u0 + w * rng.uniform(0.2, 0.42)), (u1 - w * rng.uniform(0.2, 0.42), u1)):
            curtain(face, rng.choice(('curtain_a', 'curtain_b', 'curtain_c')) + ('_lit' if lit else ''), a, b, z + 0.02, z1 - 0.02, d + 0.16, 3, 0.028)
    elif kind < 0.68:
        bottom = z1 - h * rng.uniform(0.2, 0.85)
        zz = z1 - 0.04
        while zz > bottom:
            face.box('blind', u0 + 0.05, u1 - 0.05, d + 0.130, d + 0.150, zz - 0.026, zz - 0.004)
            zz -= 0.040
    elif kind < 0.78:
        curtain(face, 'curtain_b_lit' if lit else 'curtain_b', u0, u1, z + h * 0.45, z1 - 0.03, d + 0.15, 5, 0.022)
    if boarded and rng.random() < 0.35:  # one ply sheet, nailed crooked
        o = face.box('plywood', u0 - 0.06, u1 + 0.05, -0.03, -0.008, z + rng.uniform(0, 0.1), z1 - rng.uniform(0, 0.35), 0.004)
        turn(face, o, u, z + h / 2, rng.uniform(-0.035, 0.035))
    elif boarded:
        for k in range(rng.randint(4, 6)):
            zz = z + 0.08 + k * (h - 0.2) / 4.6 + rng.uniform(-0.04, 0.04)
            tilt = rng.uniform(-0.08, 0.08)
            o = face.box('wood', u0 - rng.uniform(0.02, 0.2), u1 + rng.uniform(0.02, 0.2), -0.015 - 0.008 * (k % 2), 0.012, zz, zz + rng.uniform(0.1, 0.2), 0.006)
            turn(face, o, u, zz + 0.08, tilt * 1.5)
            for x in (u0 - 0.02, u1 + 0.02):
                face.box('iron', x - 0.008, x + 0.008, -0.034, -0.014, zz + 0.06, zz + 0.076)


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


DEPTH = 2.1  # how far a shop goes back
SHOP = 'dim'  # which interior materials are being built: the lit shops glow at night


def goods(face, u0, u1, d, z, rng, deep=0.2, fill=0.8):
    """A shelf's worth of packets, tins and bottles, labels from the atlas."""
    x = u0
    while x < u1 - 0.08:
        cell = rng.randrange(16)
        cu, cv = (cell % 4) / 4, (cell // 4) / 4
        kind = rng.random()
        if rng.random() > fill:
            x += rng.uniform(0.1, 0.45)
            continue
        if kind < 0.45:  # tins and bottles, in a small family
            r = rng.uniform(0.028, 0.055)
            h = rng.uniform(0.09, 0.2) if kind < 0.28 else rng.uniform(0.2, 0.3)
            for i in range(rng.randint(1, 4)):
                if x + 2 * r > u1:
                    break
                dd = d + rng.uniform(0, deep * 0.4)
                o = rod(f'room_goods_{SHOP}', face.p(x + r, dd, z), face.p(x + r, dd, z + h * (0.72 if kind >= 0.28 else 1)), r, 8)
                o.uv = [(cu + 0.03 + (a * 1.7 + b * 1.7) % 0.19, cv + 0.03 + ((b - z) / h * 0.19) % 0.19) for a, b in o.uv]
                if kind >= 0.28:
                    rod(f'room_goods_{SHOP}', face.p(x + r, dd, z + h * 0.72), face.p(x + r, dd, z + h), r * 0.4, 6)
                x += 2 * r + 0.008
        else:
            w, h = rng.uniform(0.08, 0.24), rng.uniform(0.07, 0.3)
            w = min(w, u1 - x)
            dd = d + rng.uniform(0, 0.05)
            face.box(f'room_shelf_{SHOP}', x, x + w, dd + 0.004, dd + deep, z, z + h)
            face.panel(f'room_goods_{SHOP}', x, x + w, dd, z, z + h, uv=((cu, 1 - cv), (cu + 0.25, 1 - cv), (cu + 0.25, 0.75 - cv), (cu, 0.75 - cv)))
            x += w + rng.uniform(0.004, 0.03)


def shop_inside(face, s0, s1, sign, rng, edge0, edge1):
    """A real room behind the window: floor, ceiling, shelving, counter, lamps, a mess."""
    global SHOP
    SHOP = lit = 'lit' if sign in ('sign_drug', 'sign_laundry') else 'dim'
    front, back = 0.23, DEPTH
    a = s0 if not (face.corner and face.kind != 'front') else max(s0, DEPTH + 0.1)
    b = s1
    if b - a < 0.6:
        return
    face.panel(f'room_wall_{lit}', a, b, back, 0.05, 2.92)
    quad(f'room_floor_{lit}', [face.p(a, front, 0.1), face.p(b, front, 0.1), face.p(b, back, 0.1), face.p(a, back, 0.1)],
         ((a, 0), (b, 0), (b, back), (a, back)))
    quad(f'room_wall_{lit}', [face.p(a, front, 2.92), face.p(b, front, 2.92), face.p(b, back, 2.92), face.p(a, back, 2.92)])
    for x, on in ((a, edge0), (b, edge1)):
        if on:
            quad(f'room_wall_{lit}', [face.p(x, front, 0.05), face.p(x, back, 0.05), face.p(x, back, 2.92), face.p(x, front, 2.92)])
    # tall shelving along the back
    for z in (0.32, 0.78, 1.24, 1.70, 2.16):
        face.box(f'room_shelf_{SHOP}', a + 0.04, b - 0.04, back - 0.3, back - 0.01, z - 0.025, z)
        goods(face, a + 0.08, b - 0.08, back - 0.28, z, rng, 0.2, 0.82)
    x = a + 0.04
    while x < b:
        face.box(f'room_shelf_{SHOP}', x, x + 0.04, back - 0.31, back - 0.27, 0.1, 2.5)
        x += 1.1
    # a low run of shelving out in the room
    if b - a > 1.6:
        g0, g1 = a + 0.35, b - 0.35
        face.box(f'room_shelf_{SHOP}', g0, g1, 1.12, 1.16, 0.1, 1.32)
        for z in (0.18, 0.58, 0.98):
            face.box(f'room_shelf_{SHOP}', g0, g1, 0.92, 1.12, z - 0.025, z)
            goods(face, g0 + 0.02, g1 - 0.02, 0.93, z, rng, 0.16, 0.62)
    # the window display, half looted
    face.box(f'room_shelf_{SHOP}', a, b, front, 0.55, 0.56, 0.68, 0.01)
    goods(face, a + 0.12, b - 0.12, 0.34, 0.68, rng, 0.14, 0.38)
    # strip lamps
    x = a + 0.45
    while x < b - 0.7:
        face.box(f'room_shelf_{SHOP}', x - 0.02, x + 0.62, 0.78, 0.9, 2.84, 2.92)
        face.box(f'room_tube_{lit}', x, x + 0.6, 0.805, 0.875, 2.815, 2.84)
        x += 1.3
    # things knocked over
    for _ in range(int((b - a) * 6)):
        x, d, cell = rng.uniform(a + 0.1, b - 0.2), rng.uniform(0.6, 1.7), rng.randrange(16)
        cu, cv = (cell % 4) / 4, (cell // 4) / 4
        w, h = rng.uniform(0.08, 0.2), rng.uniform(0.05, 0.12)
        an = rng.uniform(0, 3.1)
        ex, ed = math.cos(an) * w, math.sin(an) * w
        quad(f'room_goods_{SHOP}', [face.p(x, d, 0.108), face.p(x + ex, d + ed, 0.108), face.p(x + ex - ed * h / w, d + ed + ex * h / w, 0.14), face.p(x - ed * h / w, d + ex * h / w, 0.11)],
             ((cu, 1 - cv), (cu + 0.25, 1 - cv), (cu + 0.25, 0.75 - cv), (cu, 0.75 - cv)))


def shutter(face, s0, s1, rng, drop):
    """A steel roller shutter, down or jammed part way."""
    bottom = 2.74 - 2.06 * drop
    mat = rng.choice(('shutter', 'shutter_rust'))
    z = 2.74
    while z > bottom:  # real slats, so the low sun rakes across them
        lo = max(bottom, z - 0.085)
        face.box(mat, s0 + 0.05, s1 - 0.05, 0.05, 0.085, lo + 0.008, z, 0.012)
        face.box(mat, s0 + 0.05, s1 - 0.05, 0.07, 0.085, lo, lo + 0.01)
        z -= 0.085
    face.box('metal', s0 + 0.03, s1 - 0.03, 0.03, 0.11, bottom - 0.07, bottom, 0.008)
    face.box('metal', s0, s1, -0.03, 0.16, 2.70, 2.82, 0.015)
    for x0, x1 in ((s0, s0 + 0.08), (s1 - 0.08, s1)):
        face.box('metal', x0, x1, 0.02, 0.12, 0.62, 2.72, 0.008)


def graffiti(face, u, z, w, cell, d=-0.012):
    h = w * 0.5
    cu, cv = (cell % 2) / 2, (cell // 2) / 4
    face.panel('graffiti', u, u + w, d, z, z + h, uv=((cu, 1 - cv), (cu + 0.5, 1 - cv), (cu + 0.5, 0.75 - cv), (cu, 0.75 - cv)))


def blade_sign(face, u, z, sign, rng):
    """A sign hung out over the pavement on an iron arm."""
    d0, d1 = -0.98, -0.16
    face.box('iron', u - 0.022, u + 0.022, d0 - 0.02, 0, z + 0.34, z + 0.37)
    rod('iron', face.p(u, -0.01, z + 0.78), face.p(u, d0 + 0.1, z + 0.37), 0.012)
    face.box('trim', u - 0.03, u + 0.03, d0, d1, z - 0.24, z + 0.24, 0.012)
    for x, flip in ((u - 0.034, False), (u + 0.034, True)):
        pts = [face.p(x, d0 + 0.04, z - 0.14), face.p(x, d1 - 0.04, z - 0.14), face.p(x, d1 - 0.04, z + 0.14), face.p(x, d0 + 0.04, z + 0.14)]
        uv = ((0, 1), (1, 1), (1, 0), (0, 0))
        if not flip:
            pts = [pts[1], pts[0], pts[3], pts[2]]
        quad(sign, pts, uv)
    for dd in (d0 + 0.14, d1 - 0.1):
        rod('iron', face.p(u, dd, z + 0.24), face.p(u, dd, z + 0.35), 0.008)


def shopfront(face, u0, u1, door_at, sign, rng, awning=True, closed=0.0):
    """Ground floor: bulkhead, deep display windows, recessed door, sign band."""
    GH = 3.55
    piers = [(u0, u0 + 0.42), (u1 - 0.42, u1)]
    for a, b in piers:
        face.box(face.wall, a, b, 0, WALL, 0, GH)
        face.box('stone', a - 0.03, b + 0.03, -0.05, 0.05, 0, 0.42, 0.02)
        face.box('stone', a - 0.03, b + 0.03, -0.045, 0.05, 2.78, 2.94, 0.018)
    face.box(face.wall, u0 + 0.42, u1 - 0.42, 0, WALL, 3.34, GH)
    a, b = u0 + 0.42, u1 - 0.42
    dw = 1.15
    da, db = door_at - dw / 2, door_at + dw / 2
    # sign board with a moulded frame, lamps reaching over it
    face.box('trim', a, b, -0.07, 0.12, 2.80, 3.34, 0.014)
    sw = min(b - a - 0.2, 3.4)
    c = (a + b) / 2
    face.panel(sign, c - sw / 2, c + sw / 2, -0.074, 2.86, 3.28)
    for x0, x1, z0, z1 in ((c - sw / 2 - .05, c + sw / 2 + .05, 2.83, 2.86), (c - sw / 2 - .05, c + sw / 2 + .05, 3.28, 3.31),
                           (c - sw / 2 - .05, c - sw / 2, 2.86, 3.28), (c + sw / 2, c + sw / 2 + .05, 2.86, 3.28)):
        face.box('trim', x0, x1, -0.095, -0.07, z0, z1, 0.008)
    for x in (c - sw * 0.3, c + sw * 0.3):
        rod('iron', face.p(x, -0.02, 3.47), face.p(x, -0.42, 3.55), 0.011)
        rod('iron', face.p(x, -0.42, 3.55), face.p(x, -0.48, 3.46), 0.011)
        rod('metal', face.p(x, -0.47, 3.47), face.p(x, -0.51, 3.40), 0.06, 10)
    face.box('stone', a - 0.02, b + 0.02, -0.11, 0.05, 3.33, 3.40, 0.014)
    for i, (s0, s1) in enumerate(((a, da), (db, b))):
        if s1 - s0 < 0.3:
            continue
        down = rng.random() < closed
        face.box('trim', s0, s1, 0.03, 0.22, 0.10, 0.62, 0.012)     # bulkhead
        k = s0 + 0.1
        while k < s1 - 0.5:
            pw = min(0.7, s1 - k - 0.1)
            face.box('trim', k, k + pw, 0.005, 0.04, 0.18, 0.54, 0.012)
            face.box('trim', k + 0.06, k + pw - 0.06, -0.008, 0.02, 0.24, 0.48, 0.008)
            k += pw + 0.1
        face.box('stone', s0, s1, -0.01, 0.24, 0.62, 0.68, 0.01)
        face.box('concrete', s0, s1, -0.02, 0.26, 0.0, 0.10, 0.008)
        d = 0.16
        for x0, x1 in ((s0, s0 + 0.07), (s1 - 0.07, s1)):
            face.box('metal', x0, x1, d, d + 0.07, 0.68, 2.80, 0.008)
        n = max(1, round((s1 - s0) / 1.35))
        xs = [s0 + (s1 - s0) * j / n for j in range(n + 1)]
        for x in xs[1:-1]:
            face.box('metal', x - 0.025, x + 0.025, d, d + 0.06, 0.68, 2.80, 0.006)
        for z in (0.68, 2.34, 2.74):
            face.box('metal', s0, s1, d, d + 0.07, z, z + 0.06, 0.008)
        smashed = rng.randrange(n) if rng.random() < 0.45 else -1
        for j, (x0, x1) in enumerate(zip(xs, xs[1:])):
            face.panel('glass_shop', x0 + 0.04, x1 - 0.04, d + 0.035, 2.40, 2.74, wob=0.006, rng=rng)
            if j != smashed or down:
                face.panel('glass_shop', x0 + 0.04, x1 - 0.04, d + 0.035, 0.74, 2.34, wob=0.006, rng=rng)
            else:  # shards standing in the frame
                L, R, B, T = x0 + 0.04, x1 - 0.04, 0.74, 2.34
                ring = [(L, B), (R, B), (R, T), (L, T)]
                for (pu, pz), (qu, qz) in zip(ring, ring[1:] + ring[:1]):
                    for m in range(4):
                        P = (pu + (qu - pu) * m / 4, pz + (qz - pz) * m / 4)
                        Q = (pu + (qu - pu) * (m + 1) / 4, pz + (qz - pz) * (m + 1) / 4)
                        t = rng.uniform(0.05, 0.42)
                        tip = ((P[0] + Q[0]) / 2 * (1 - t) + (L + R) / 2 * t, (P[1] + Q[1]) / 2 * (1 - t) + (B + T) / 2 * t)
                        mesh_part([face.p(P[0], d + 0.035, P[1]), face.p(Q[0], d + 0.035, Q[1]), face.p(tip[0], d + 0.035, tip[1])], [(0, 1, 2)], ((0, 0), (1, 0), (0, 1)), 'glass_shop')
        if down:
            drop = rng.choice((1.0, 1.0, 0.72, 0.55))
            shutter(face, s0, s1, rng, drop)
            if drop > 0.7:
                graffiti(face, s0 + 0.1, 1.05, min(1.6, s1 - s0 - 0.2), rng.randrange(8), 0.03)
        else:
            face.panel('posters', s0 + 0.18, s0 + 0.62, d + 0.028, 1.45, 2.03, uv=((0, 1), (0.5, 1), (0.5, 0), (0, 0)))
        shop_inside(face, s0, s1, sign, rng, i == 0 and not (face.corner and face.kind != 'front'), i == 1)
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
    face.panel('room_dark', da, db, DEPTH - 0.05, 0, 2.3)
    face.panel('posters', da + 0.3, db - 0.3, r + 0.02, 1.4, 2.0, uv=((0.5, 1), (1, 1), (1, 0), (0.5, 0)))
    face.box('door', da + 0.18, db - 0.18, r + 0.01, r + 0.045, 0.46, 0.96, 0.02)
    rod('brass', face.p(db - 0.19, r - 0.055, 0.95), face.p(db - 0.19, r - 0.055, 1.35), 0.014)
    for z in (0.97, 1.33):
        rod('brass', face.p(db - 0.19, r - 0.055, z), face.p(db - 0.19, r, z), 0.009)
    if awning:
        stripe = 0.28
        for s0, s1 in ((a, da - 0.1), (db + 0.1, b)):
            if s1 - s0 < 0.5:
                continue
            u = s0
            i = 0
            torn = rng.uniform(s0, s1) if rng.random() < 0.5 else -9
            droop = rng.uniform(0, 0.12)
            while u < s1 - 0.05:
                v = min(u + stripe, s1)
                m = 'awning_a' if i % 2 == 0 else 'awning_b'
                prof = [(-0.08, 2.78), (-0.24, 2.735), (-0.40, 2.68), (-0.54, 2.625), (-0.68, 2.56), (-0.78, 2.495), (-0.86, 2.42)]
                if abs((u + v) / 2 - torn) < 0.3:
                    prof = prof[:3 + rng.randrange(3)]

                def at(x, d, z):
                    t = (-d - 0.08) / 0.78
                    sag = math.sin((x - s0) / (s1 - s0) * math.pi) * droop * t + math.sin((x - s0) * 2 * math.pi / 0.84) ** 2 * 0.025 * math.sin(t * math.pi)
                    return face.p(x, d, z - sag)

                for (d0, z0), (d1, z1) in zip(prof, prof[1:]):
                    for x0, x1 in ((u, (u + v) / 2), ((u + v) / 2, v)):
                        mesh_part([at(x0, d0, z0), at(x1, d0, z0), at(x1, d1, z1), at(x0, d1, z1)], [(0, 1, 2, 3)],
                                  ((x0, d0), (x1, d0), (x1, d1), (x0, d1)), m, smooth=True)
                if len(prof) == 7:
                    mid = (u + v) / 2
                    lo = rng.uniform(-0.02, 0.02)
                    mesh_part([at(u, -0.86, 2.42), at(v, -0.86, 2.42), at(v, -0.875, 2.30), at(mid, -0.875, 2.25 + lo), at(u, -0.875, 2.30)],
                              [(0, 1, 2, 3, 4)], ((u, 0), (v, 0), (v, .12), (mid, .16), (u, .12)), m)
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


def cable(pts, r=0.008, mat='iron'):
    for a, b in zip(pts, pts[1:]):
        rod(mat, a, b, r, 5)


def wall_clutter(face, u, rng):
    """Meters, conduit and junction boxes that real walls collect."""
    for i in range(rng.randint(2, 3)):
        x = u + i * 0.24
        face.box('metal_light', x, x + 0.18, -0.09, 0, 1.25, 1.55, 0.02)
        rod('metal', face.p(x + 0.09, -0.11, 1.4), face.p(x + 0.09, -0.085, 1.4), 0.055, 12)
        rod('metal', face.p(x + 0.09, -0.035, 0.12), face.p(x + 0.09, -0.035, 1.25), 0.016, 6)
        rod('metal', face.p(x + 0.09, -0.025, 1.55), face.p(x + 0.09, -0.025, 3.3 - i * 0.1), 0.011, 6)
    face.box('metal', u - 0.05, u + 0.8, -0.07, 0, 3.2, 3.34, 0.01)


def water_tower(x, y, z, rng):
    r, h, leg = 1.05, 1.9, 1.5
    for i in range(18):  # staves
        a0, a1 = i / 18 * 2 * math.pi, (i + 0.9) / 18 * 2 * math.pi
        pts = [(x + math.cos(a) * r, y + math.sin(a) * r, zz) for zz in (z + leg, z + leg + h) for a in (a0, a1)]
        quad('wood', [pts[0], pts[1], pts[3], pts[2]], ((i * .2, 1), (i * .2 + .19, 1), (i * .2 + .19, 0), (i * .2, 0)))
    for zz in (0.12, 0.62, 1.2, 1.75):
        for i in range(18):
            a0, a1 = i / 18 * 2 * math.pi, (i + 1) / 18 * 2 * math.pi
            rod('iron', (x + math.cos(a0) * r, y + math.sin(a0) * r, z + leg + zz), (x + math.cos(a1) * r, y + math.sin(a1) * r, z + leg + zz), 0.022, 5)
    for i in range(18):
        a0, a1 = i / 18 * 2 * math.pi, (i + 1) / 18 * 2 * math.pi
        mesh_part([(x + math.cos(a0) * r * 1.08, y + math.sin(a0) * r * 1.08, z + leg + h), (x + math.cos(a1) * r * 1.08, y + math.sin(a1) * r * 1.08, z + leg + h), (x, y, z + leg + h + 0.6)],
                  [(0, 1, 2)], ((0, 1), (1, 1), (0.5, 0)), 'tar')
    for sx in (-0.7, 0.7):
        for sy in (-0.7, 0.7):
            rod('iron', (x + sx * 1.1, y + sy * 1.1, z), (x + sx, y + sy, z + leg), 0.05, 6)
            rod('iron', (x + sx * 1.1, y + sy * 1.1, z + 0.1), (x - sx, y + sy, z + leg), 0.016, 5)
            rod('iron', (x + sx * 1.1, y + sy * 1.1, z + 0.1), (x + sx, y - sy, z + leg), 0.016, 5)


def chimney(x, y, z, rng, wall):
    h = rng.uniform(0.9, 1.7)
    block(wall, x, x + 0.55, y, y + 0.9, z, z + h)
    block('stone', x - 0.06, x + 0.61, y - 0.06, y + 0.96, z + h, z + h + 0.09, 0.015)
    for k in range(rng.randint(1, 3)):
        rod('terracotta', (x + 0.27, y + 0.18 + k * 0.27, z + h), (x + 0.27, y + 0.18 + k * 0.27, z + h + rng.uniform(0.28, 0.45)), 0.09, 10)


def antenna(x, y, z, rng):
    h = rng.uniform(1.4, 2.6)
    rod('metal', (x, y, z), (x, y, z + h), 0.018, 6)
    for i in range(5):
        L = 0.45 - i * 0.05
        rod('metal', (x - L, y, z + h - i * 0.14), (x + L, y, z + h - i * 0.14), 0.007, 4)


def breach(face, u0, u1, z0, z1, rng):
    """A shell hole through the wall: stepped broken brickwork, the floor hanging out, a burnt room."""
    uc, zc = (u0 + u1) / 2, (z0 + z1) / 2 - 0.1
    course, brick = 0.078, 0.112
    z = z0
    row = 0
    while z < z1 - 0.001:
        top = min(z1, z + course)
        t = (z + course / 2 - zc) / ((z1 - z0) / 2)
        half = max(0.0, 1 - abs(t) ** 2.2) ** 0.5 * (u1 - u0) / 2 * (0.80 + 0.18 * mnoise.noise(Vector((z * 2.3, uc, 0))))
        half += rng.uniform(-0.12, 0.1)
        cuts = [(u0, u1)] if half < 0.15 else [(u0, uc - half), (uc + half, u1)]
        for a, b in cuts:
            a, b = round((a - row % 2 * brick / 2) / brick) * brick + row % 2 * brick / 2, round((b - row % 2 * brick / 2) / brick) * brick + row % 2 * brick / 2
            a, b = max(a, u0), min(b, u1)
            if b - a > 0.05:
                face.box(face.wall, a, b, 0, WALL, z, top)
                # single bricks left sticking out into the gap
                for edge, sign in ((b, 1), (a, -1)):
                    if u0 < edge < u1 and rng.random() < 0.3:
                        x = edge + sign * 0.06
                        o = face.box(face.wall, x - 0.1, x + 0.1, rng.uniform(0, 0.12), rng.uniform(0.2, 0.34), z, top - 0.008, 0.004)
                        turn(face, o, x, z, rng.uniform(-0.12, 0.12))
        z = top
        row += 1
    a, b, d1 = u0 - 0.2, u1 + 0.2, 2.6
    face.panel('room_burnt', a, b, d1, z0 - 0.3, z1 + 0.2)
    for x in (a, b):
        quad('room_burnt', [face.p(x, WALL, z0 - 0.3), face.p(x, d1, z0 - 0.3), face.p(x, d1, z1 + 0.2), face.p(x, WALL, z1 + 0.2)])
    quad('room_burnt', [face.p(a, WALL, z1 + 0.2), face.p(b, WALL, z1 + 0.2), face.p(b, d1, z1 + 0.2), face.p(a, d1, z1 + 0.2)])
    # broken floor: boards of uneven length, joists hanging, bent bars
    x = u0 - 0.1
    while x < u1:
        face.box('wood', x, x + 0.14, rng.uniform(-0.12, 0.5), d1, z0 - 0.06, z0 - 0.02)
        x += 0.16
    for x in np.arange(u0 + 0.25, u1 - 0.1, 0.55):
        for zz, hang in ((z0 - 0.2, rng.uniform(0.1, 0.55)), (z1 + 0.02, rng.uniform(0.2, 0.9))):
            o = face.box('wood', x, x + 0.09, -rng.uniform(0.05, 0.5), 1.4, zz, zz + 0.14, 0.008)
            o.turn(Matrix.Translation(Vector((0, 0, -0.0))))
            pivot = Vector(face.p(x, 0.9, zz))
            axis = 'X' if face.kind == 'front' else 'Y'
            o.turn(Matrix.Translation(pivot) @ Matrix.Rotation(hang * 0.45 * (1 if face.kind != 'right' else -1), 4, axis) @ Matrix.Translation(-pivot))
    for _ in range(9):
        x, zz = rng.uniform(u0 + 0.1, u1 - 0.1), rng.choice((z0 - 0.05, z1 - 0.1, z1 - 0.5))
        p0 = face.p(x, 0.12, zz)
        p1 = face.p(x + rng.uniform(-.25, .25), -0.15, zz + rng.uniform(-.3, .1))
        p2 = face.p(x + rng.uniform(-.35, .35), -0.2, zz + rng.uniform(-.7, -.1))
        rod('iron', p0, p1, 0.008, 5)
        rod('iron', p1, p2, 0.008, 5)
    for _ in range(12):  # what was in the room
        x, d = rng.uniform(u0, u1 - 0.3), rng.uniform(0.7, 2.2)
        o = face.box('furniture', x, x + rng.uniform(0.15, 0.7), d, d + 0.3, z0, z0 + rng.uniform(0.08, 0.6), 0.01)
        turn(face, o, x, z0, rng.uniform(-0.4, 0.4))
    # what is left of the floor tips out over the street, with its ceiling boards below
    for x0, x1, out, fall in ((uc - 0.95, uc - 0.2, 0.55, 0.75), (uc + 0.15, uc + 0.7, 0.35, 0.35)):
        o = face.box('concrete', x0, x1, -out, 0.45, z0 - 0.1, z0 - 0.02, 0.02)
        pivot = Vector(face.p(x0, 0.3, z0 - 0.06))
        turn(face, o, (x0 + x1) / 2, z0 - 0.06, rng.uniform(-0.12, 0.12))
        o.turn(Matrix.Translation(pivot) @ Matrix.Rotation(fall * 0.55, 4, 'X' if face.kind == 'front' else 'Y') @ Matrix.Translation(-pivot))
    for _ in range(46):  # bricks caught on the sill course and cornice below
        x = rng.gauss(uc, (u1 - u0) * 0.22)
        o = face.box(face.wall, x, x + 0.2, rng.uniform(-0.16, 0.02), 0.06, z0 - 0.29, z0 - 0.29 + rng.uniform(0.04, 0.09), 0.006)
        turn(face, o, x, z0 - 0.26, rng.uniform(-0.6, 0.6), rng.uniform(0, 0.08))
    scorch(face, uc, z1 - 0.35, (u1 - u0) * 1.15, 2.4)  # soot above the hole, not across it


def scorch(face, u, z, w, h, d=-0.0065):
    face.panel('scorch', u - w / 2, u + w / 2, d, z, z + h)


def banner(face, u, z, w, rng):
    """A bedsheet hung out of the windows with a message on it."""
    n, m = 14, 5
    h = w * 0.42
    verts, uv, faces = [], [], []
    for j in range(m + 1):
        for i in range(n + 1):
            s, t = i / n, j / m
            sag = math.sin(s * math.pi) * 0.12 * (1 - t * 0.6)
            fold = math.sin(s * 17 + t * 2) * 0.022 * (0.4 + t)
            verts.append(face.p(u + s * w, -0.12 - fold, z + h * (1 - t) - sag))
            uv.append((s, t))
    for j in range(m):
        for i in range(n):
            a = j * (n + 1) + i
            f = (a, a + n + 1, a + n + 2, a + 1)
            faces.append(f if face.kind != 'left' else f[::-1])
    mesh_part(verts, faces, uv, 'banner', smooth=True)
    for x in (u, u + w):
        rod('iron', face.p(x, -0.12, z + h), face.p(x, 0.0, z + h + 0.35), 0.005, 4)


def building(name, W, D, floors, faces, seed, shop_sign='sign_drug', escape=None, wall='brick', head='stone',
             closed=0.0, awning=True, parapet='flat', tower=False, ghost=None, corner=False, wide=False, hole=None, sheet=None):
    """faces: which walls get windows. Others are blank brick."""
    reset()
    rng = random.Random(seed)
    GH, FH = 3.55, 3.15
    H = GH + floors * FH
    for kind in ('front', 'left', 'right'):
        L = W if kind == 'front' else D
        f = Face(kind, W, wall, corner)
        f.W_ = L
        if kind not in faces:
            f.box(wall, 0, L, 0, WALL, 0, H + 0.6)
            f.box('stone', -0.05, L + 0.05, -0.05, 0.36, H + 0.6, H + 0.7, 0.02)
            if ghost and kind == ghost:  # an old painted advertisement
                f.panel('ghostsign', 1.0, min(L - 0.5, 6.2), -0.006, H - 3.4, H - 0.5)
            continue
        # ground floor
        if kind == 'front':
            shopfront(f, 0, L, L * 0.72, shop_sign, rng, awning=awning, closed=closed)
            blade_sign(f, 0.22, 3.95, shop_sign, rng)
        else:
            if L > 7:
                split = min(L, 5.6)
                shopfront(f, 0, split, split * 0.7, shop_sign, rng, awning=seed % 2 == 0, closed=closed)
                cur = split
                ops = []
                u = split + 1.1
                while u < L - 0.8:
                    ops.append((u - 0.5, u + 0.5, 1.05, 2.75))
                    u += 2.0
                wall_with_openings(f, wall, cur, L, 0, GH, ops)
                for a, b, c, d in ops:
                    window(f, (a + b) / 2, c, b - a, d - c, rng, boarded=True, head=head)
                wall_clutter(f, split + 1.9, rng)
                graffiti(f, split + 0.15, 0.5, 1.9, rng.randrange(8))
            else:
                shopfront(f, 0, L, L * 0.5, shop_sign, rng, closed=closed)
        cornice(f, GH - 0.06, 0.24)
        f.box('stone', -0.02, L + 0.02, -0.06, 0.02, 0, 0.3, 0.015)
        ww = 1.55 if wide else 1.10
        n = max(2, int((L - 0.5) / (2.3 if wide else 1.75)))
        step = (L - 0.3) / n
        for k in range(floors):
            z = GH + k * FH
            us = [0.15 + step * (i + 0.5) for i in range(n)]
            top = 2.65 if k < floors - 1 or floors < 3 else 2.45
            ops = [(u - ww / 2, u + ww / 2, z + 0.90, z + top) for u in us]
            gone = []
            if hole and hole[0] == kind and hole[1] == k:  # (wall, floor, first bay)
                gone = us[hole[2]:hole[2] + 2]
                big = (gone[0] - 0.8, gone[-1] + 0.8, z + 0.25, z + 2.95)
                ops = [o for u, o in zip(us, ops) if u not in gone] + [big]
                breach(f, *big, rng)
            wall_with_openings(f, wall, 0, L, z, z + FH, ops)
            for u in us:
                if u in gone:
                    continue
                if rng.random() < 0.09:  # burnt out
                    scorch(f, u, z + 1.9, ww * 1.9, 2.6, -0.039)
                window(f, u, z + 0.90, ww, top - 0.90, rng, boarded=rng.random() < 0.12, broken=rng.random() < 0.14, lit=rng.random() < 0.18,
                       head=head if k < floors - 1 or head != 'stone' else 'hood')
                if rng.random() < 0.10:
                    ac_unit(f, u, z + 0.93)
            if k < floors - 1:
                f.box('stone', -0.03, L + 0.03, -0.03, 0.02, z + FH - 0.02, z + FH + 0.07, 0.012)
        if sheet and sheet[0] == kind:  # (wall, floor, along)
            banner(f, sheet[2], GH + sheet[1] * FH - 0.45, 2.7, rng)
        # pilasters break up the flat run of brick
        for x in (0.0, L - 0.36) if not wide else [i * step for i in range(n + 1)]:
            f.box(wall, x, x + 0.3, -0.07, 0.01, GH + 0.29, H - 0.2, 0.008)
        cornice(f, H - 0.12, 0.38)
        for u in np.arange(0.35, L - 0.2, 0.7):  # corbels under the top cornice
            f.box('stone', u, u + 0.1, -0.2, 0.0, H - 0.42, H - 0.18, 0.02)
        # parapet with coping
        f.box(wall, 0, L, 0, 0.3, H + 0.29, H + 0.85)
        f.box('stone', -0.08, L + 0.08, -0.08, 0.38, H + 0.85, H + 0.96, 0.02)
        if parapet == 'step' and kind == 'front':
            for half, z0, z1 in ((L * 0.30, 0.96, 1.42), (L * 0.16, 1.52, 1.95)):
                f.box(wall, L / 2 - half, L / 2 + half, 0, 0.3, H + z0, H + z1)
                f.box('stone', L / 2 - half - 0.07, L / 2 + half + 0.07, -0.08, 0.38, H + z1, H + z1 + 0.1, 0.02)
            f.box('stone', L / 2 - 0.55, L / 2 + 0.55, -0.035, 0.05, H + 1.05, H + 1.38, 0.02)
        elif parapet == 'posts':
            for u in np.linspace(0.05, L - 0.45, 4):
                f.box(wall, u, u + 0.4, -0.05, 0.34, H + 0.29, H + 1.25)
                f.box('stone', u - 0.06, u + 0.46, -0.11, 0.4, H + 1.25, H + 1.36, 0.02)
        # posters and street grime
        if kind != 'front' and L > 7:
            for i, (u, z) in enumerate(((L - 2.3, 1.25), (L - 1.6, 1.05))):
                f.panel('posters', u, u + 0.52, -0.006 - 0.001 * i, z, z + 0.72, uv=((0.5 * i, 1), (0.5 * i + 0.5, 1), (0.5 * i + 0.5, 0), (0.5 * i, 0)))
        f.panel('grime', 0, L, -0.0035, 0.0, 1.5, uv=((0, 1), (L / 3.0, 1), (L / 3.0, 0), (0, 0)))
        if escape == kind:
            fire_escape(f, step * 0.55, step * 2.05 + 0.2, GH + 0.55, floors, FH)
        downpipe(f, L - 0.21 if kind != 'left' else L - 0.3, H)
        # a loose cable strung along the wall
        z = GH + rng.uniform(0.35, 0.6)
        for u in np.arange(0.2, L - 1.6, 1.5):
            cable([f.p(u + t * 1.5, -0.05, z - 0.14 * math.sin(t * math.pi)) for t in np.linspace(0, 1, 7)], 0.007)
    # back wall and roof
    block(wall, 0, W, D - WALL, D, 0, H)
    block('tar', WALL, W - WALL, WALL, D - WALL, H + 0.05, H + 0.15)
    for i in range(3):
        x, y = rng.uniform(1, W - 1.6), rng.uniform(1.5, D - 1.6)
        block('metal_light', x, x + 0.8, y, y + 0.6, H + 0.15, H + 0.75, 0.04)
    for i in range(rng.randint(1, 3)):
        chimney(rng.uniform(0.5, W - 1.1), rng.choice((0.5, D - 1.5)), H + 0.1, rng, wall)
    for i in range(rng.randint(1, 2)):
        antenna(rng.uniform(1, W - 1), rng.uniform(0.6, 2.5), H + 0.1, rng)
    for i in range(4):
        x, y = rng.uniform(0.8, W - 0.8), rng.uniform(0.8, D - 0.8)
        rod('metal', (x, y, H + 0.1), (x, y, H + rng.uniform(0.5, 1.2)), rng.uniform(0.06, 0.14), 8)
    if tower:
        water_tower(W * 0.42, min(D - 1.4, 2.6), H + 0.15, rng)
    flush()
    bl.export(OUT / f'{name}.glb', export_normals=True)


# ---------------------------------------------------------------- sandbags
def sandbags():
    reset()
    for v in range(4):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=27, use_grid_fill=True)
        L, Wd, H = 0.56, 0.31, 0.155
        rng = random.Random(100 + v)
        lumps = [(rng.uniform(-0.8, 0.6), rng.uniform(-0.7, 0.7), rng.uniform(-0.3, 0.22)) for _ in range(5)]
        for vert in bm.verts:
            x, y, z = vert.co * 2  # -1..1
            end = abs(x) ** 5
            sy = math.copysign(abs(y) ** 0.85, y)
            sz = math.copysign(abs(z) ** 0.85, z)
            r = max(1e-6, (abs(sy) ** 3.0 + abs(sz) ** 3.0) ** (1 / 3.0)) / max(abs(sy), abs(sz), 1e-6)
            sy, sz = sy / r, sz / r
            thick = 1 - 0.66 * end
            wide = 1 - 0.14 * end + 0.10 * abs(x) ** 14
            fill = 1 + 0.10 * math.sin((x + v * 0.7) * 2.6) * (1 - end)
            neck = math.exp(-((x - 0.80) / 0.075) ** 2)  # tied off with twine
            flare = max(0.0, x - 0.84) / 0.16
            wide *= (1 - 0.46 * neck) * (1 + 0.16 * flare)
            thick *= (1 - 0.40 * neck) * (1 + 0.5 * flare)
            P = Vector((x * L / 2 * (1 - 0.05 * (sy * sy)), sy * Wd / 2 * wide * fill, sz * H / 2 * thick * fill))
            for lx, ly, amt in lumps:  # sand settles unevenly
                k = math.exp(-((x - lx) ** 2 / 0.09 + (y - ly) ** 2 / 0.25))
                P.z += amt * 0.055 * k * max(0.0, sz)
            if P.z < 0:
                P.z *= 0.68  # settled: flatter underneath
            P.z -= 0.016 * (1 - x * x) * (1 if z > 0 else 0.3) * (v % 2)
            n = Vector((0, sy, sz)).normalized()
            wr = mnoise.fractal(P * 11 + Vector((v * 7, 0, 0)), 1.0, 2.0, 4) * 0.010
            fold = 1 - abs(mnoise.noise(Vector((P.x * 9 + P.y * 16 + v * 5, P.y * 3, P.z * 7))))
            wr -= fold ** 5 * 0.009
            wr += math.sin(math.atan2(sz, sy) * 9 + v) * 0.006 * (neck + flare * 0.8 + max(0.0, -x - 0.7))  # gathers
            seam = math.exp(-((abs(y) - 0.93) / 0.09) ** 2) * math.exp(-(z / 0.16) ** 2)
            welt = math.exp(-(z / 0.045) ** 2) * (abs(y) > 0.9)
            P += n * (wr - 0.006 * seam + 0.006 * welt)
            if x > 0.93:
                P.z += mnoise.noise(P * 55) * 0.010
                P.x += mnoise.noise(P * 40) * 0.008
            vert.co = P
        bm.normal_update()
        buckets.clear()
        from_bmesh(bm, 'burlap', smooth=True)
        buckets['burlap'][0].uv = box_uv(buckets['burlap'][0].v, buckets['burlap'][0].f, v * 0.31)
        for i in range(2):  # the twine
            pts = [(0.80 * L / 2 * 0.985 + i * 0.008, math.cos(t) * Wd / 2 * 0.53, math.sin(t) * H / 2 * 0.56 * (0.68 if math.sin(t) < 0 else 1) - 0.006 * (v % 2)) for t in np.linspace(0, 2 * math.pi, 15)]
            for p, q in zip(pts, pts[1:]):
                rod('burlap', p, q, 0.0045, 5)
        make_object(f'bag{v}', buckets.pop('burlap'), 'burlap')
    bl.export(OUT / 'sandbags.glb')


if 'textures' in WHAT:
    street_textures.build(OUT)
    print('textures done')
if 'models' in WHAT:
    building('corner_drug', 9.0, 12.0, 3, ('front', 'right'), 4, 'sign_drug', escape='right', wall='brick', corner=True, parapet='posts', tower=True, sheet=('front', 1, 1.2))
    building('corner_tap', 9.0, 12.0, 3, ('front', 'left'), 9, 'sign_tap', wall='brick_mixed', head='arch', corner=True, closed=0.2, parapet='step', ghost='right', hole=('front', 0, 1))
    building('row_diner', 8.0, 7.0, 2, ('front',), 15, 'sign_diner', wall='brick_white', head='hood', parapet='step')
    building('row_hardware', 10.0, 7.0, 3, ('front',), 22, 'sign_hardware', escape='front', wall='brick_brown', head='arch', closed=0.6, ghost='left', hole=('front', 2, 2))
    building('row_flats', 9.0, 7.0, 4, ('front',), 37, 'sign_laundry', escape='front', wall='brick_painted', awning=False, closed=0.35, parapet='posts', ghost='right')
    building('row_loft', 11.0, 7.0, 2, ('front',), 41, 'sign_market', wall='brick_old', head='arch', wide=True, closed=0.5, parapet='step', tower=True, ghost='left')
    sandbags()
    print('models done')
