"""Soldier kit, built by script and fitted to the body by ray casting.

Everything is authored on the rest pose and skinned, so it follows the rig.
`finish_kit` then joins the kit into one mesh with one baked atlas (weave,
stitching, contact shade, edge wear, dust, mud) and puts folds in the uniform.
All of it is our own work: no outside images.
"""
import math
import numpy as np
from PIL import Image
from mathutils import Vector, Matrix, noise as mnoise
import bmesh, bpy
import tex, bl, camo

FRONT, BACK = -1, 1


# ---------------------------------------------------------------- boots and gloves
def boot_texture(tmp, pos, uv, tris, src):
    size = 1024
    img = tex.load(src, size)
    P, mask = tex.raster_uv(pos, uv, tris, size)
    lum = img[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
    col = np.array([0.34, 0.26, 0.17]) * np.clip(lum / (np.median(lum[mask]) + 1e-3), 0.45, 1.7)[..., None] ** 0.7
    col = col * (0.8 + 0.4 * tex.fbm(P, 60, 4, 4))[..., None]
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    h = z - float(z[mask].min())
    # rubber sole with tread, stitched welt above it
    sole = tex.smooth(0.030, 0.026, h)
    tread = (np.sin((y + np.abs(x) * 0.6) * 260) > 0.3) & (h < 0.014)
    col = tex.mix(col, [0.075, 0.068, 0.058], sole)
    col[tread] *= 0.6
    welt = (np.abs(h - 0.034) < 0.0016) & (np.sin((x + y) * 1400) > -0.3)
    col[welt] = (0.50, 0.43, 0.30)
    # laces up the front of the ankle
    for side in (x > 0, x < 0):
        sel = side & mask
        if not sel.any():
            continue
        cx = float(np.median(x[sel]))
        front = sel & (np.abs(x - cx) < 0.024) & (h > 0.055) & (h < 0.19) & (y < np.percentile(y[sel], 55))
        col[front] *= 0.72
        lace = front & ((np.abs(np.sin((h + (x - cx) * 0.55) * 190)) > 0.82) | (np.abs(np.sin((h - (x - cx) * 0.55) * 190)) > 0.82))
        col[lace] = (0.17, 0.13, 0.085)
    scuff = tex.smooth(0.6, 0.75, tex.fbm(P, 110, 3, 8)) * tex.smooth(0.09, 0.03, h) * (1 - sole)
    col = tex.mix(col, [0.52, 0.44, 0.32], scuff * 0.6)
    mud = tex.smooth(0.075, 0.015, h) * tex.smooth(0.35, 0.6, tex.fbm(P, 38, 4, 5)) + tex.smooth(0.58, 0.82, tex.fbm(P, 25, 4, 6)) * 0.5
    col = tex.mix(col, [0.27, 0.21, 0.135], np.clip(mud, 0, 0.88))
    out = tmp / 'boots.jpg'
    tex.save(out, col)
    return out


def glove_maps(tmp, pos, uv, tris, person):
    size = 1024
    P, mask = tex.raster_uv(pos, uv, tris, size)
    col = np.broadcast_to(np.array([0.30, 0.255, 0.165], np.float32), (size, size, 3)).copy()
    height = tex.fbm(P, 420, 3, 6) * 0.9
    J = person.joints
    tips = [J['mixamorig:' + s + 'Hand' + f + '3'][1] for s in ('Left', 'Right') for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky')]
    dtip = np.min([np.linalg.norm(P - t, axis=-1) for t in tips], axis=0)
    leather = tex.smooth(0.030, 0.027, dtip)
    palm = np.zeros(mask.shape, np.float32)   # leather on the side facing away from the back of the hand
    seam = np.full(mask.shape, 1.0, np.float32)
    for S in ('Left', 'Right'):
        h = J[f'mixamorig:{S}Hand'][0]
        bases = [J[f'mixamorig:{S}Hand{f}1'][0] for f in ('Index', 'Middle', 'Ring', 'Pinky')]
        fwd = bases[1] - h
        fwd = fwd / np.linalg.norm(fwd)
        n = np.cross(bases[0] - bases[3], fwd)
        n /= np.linalg.norm(n)
        if n[2] < 0:
            n = -n
        mid = (h + bases[1]) / 2
        near = np.linalg.norm(P - mid, axis=-1) < 0.075
        side = (P - mid) @ n
        palm = np.maximum(palm, tex.smooth(-0.004, -0.009, side) * near)
        seam = np.where(near, np.minimum(seam, np.abs(side + 0.0015)), seam)
        for b in bases:  # a seam round each finger root
            seam = np.minimum(seam, np.abs(np.linalg.norm(P - b, axis=-1) - 0.015))
        for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky'):
            a, b = np.asarray(J[f'mixamorig:{S}Hand{f}2'][0]), np.asarray(J[f'mixamorig:{S}Hand{f}2'][1])
            ax = (b - a) / np.linalg.norm(b - a)
            near_f = np.linalg.norm(P - a, axis=-1) < 0.02
            seam = np.where(near_f, np.minimum(seam, np.abs((P - a) @ ax)), seam)
    leather = np.maximum(leather, palm)
    col = tex.mix(col, [0.19, 0.135, 0.078], leather)
    groove = tex.smooth(0.0016, 0.0004, seam)
    stitch = (np.abs(seam - 0.0024) < 0.0006) & (np.sin((P[..., 0] + P[..., 1] + P[..., 2]) * 2000) > -0.2)
    col *= (1 - 0.45 * groove)[..., None]
    col[stitch] = (0.46, 0.40, 0.28)
    height = height * (1 - leather * 0.5) - groove * 1.6 - stitch * 0.6
    wear = tex.smooth(0.55, 0.78, tex.fbm(P, 70, 4, 13))
    col = tex.mix(col, [0.44, 0.37, 0.26], wear * 0.45)
    grime = tex.smooth(0.052, 0.018, dtip) * 0.45 + tex.smooth(0.55, 0.8, tex.fbm(P, 24, 4, 15)) * 0.3
    col = tex.mix(col, [0.16, 0.12, 0.08], grime)
    col *= (0.85 + 0.3 * tex.noise3(P, 300, 14))[..., None]
    if person.name == 'arms':  # seen at arm's length: each finger needs its own panels to read as a finger
        col, height = _finger_panels(J, P, col, height)
    d, n, r = tmp / 'glove.jpg', tmp / 'glove_n.jpg', tmp / 'glove_r.jpg'
    tex.save(d, col)
    tex.save(n, tex.normal_map(height.astype(np.float32), 1.5))
    tex.save(r, np.dstack([0.85 - leather * 0.28 - wear * 0.1] * 3))
    return d, n, r


def _finger_panels(J, P, col, height):
    """Dark side gussets with pale stitched edges, coyote backs, and flex creases at every knuckle."""
    P = P.astype(np.float32)
    best = np.full(P.shape[:2], 1.0, np.float32)
    side, joint = best.copy(), best.copy()
    for S in ('Left', 'Right'):
        h = J[f'mixamorig:{S}Hand'][0]
        bases = [J[f'mixamorig:{S}Hand{f}1'][0] for f in ('Index', 'Middle', 'Ring', 'Pinky')]
        n = np.cross(bases[0] - bases[3], bases[1] - h)
        n /= np.linalg.norm(n)
        if n[2] < 0:
            n = -n
        for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky'):
            for k in (1, 2, 3):
                a, b = (np.asarray(x, np.float32) for x in J[f'mixamorig:{S}Hand{f}{k}'][:2])
                ab = b - a
                t = np.clip((P - a) @ ab / (ab @ ab), 0, 1)
                radial = P - a - t[..., None] * ab
                d = np.linalg.norm(radial, axis=-1)
                near = (d < best) & (d < 0.017)
                lift = (radial @ n.astype(np.float32)) / (d + 1e-6)
                best = np.where(near, d, best)
                side = np.where(near, np.abs(lift + 0.05), side)
                joint = np.where(near & (k > 1), np.abs((P - a) @ (ab / np.linalg.norm(ab))), joint)
    finger = best < 0.017
    back = finger & (col[..., 0] > 0.22)
    col = np.where(back[..., None], col * 1.18, col)
    gusset = tex.smooth(0.50, 0.36, side) * finger
    col = tex.mix(col, [0.075, 0.062, 0.045], gusset * 0.85)
    piping = finger * np.exp(-((side - 0.52) / 0.055) ** 2)
    col = tex.mix(col, [0.52, 0.45, 0.31], piping * 0.75)
    crease = finger * np.exp(-((joint - 0.0012) / 0.0014) ** 2)
    col *= (1 - 0.4 * crease)[..., None]
    return col, height + piping * 0.9 - gusset * 0.5 - crease * 1.2


# ---------------------------------------------------------------- fitting
# base colour, roughness, metalness of each material in the kit atlas
KINDS = {
    'carrier': ((0.335, 0.262, 0.175), 0.90, 0.0),
    'pouch':   ((0.395, 0.310, 0.205), 0.90, 0.0),
    'web':     ((0.280, 0.220, 0.145), 0.90, 0.0),
    'pack':    ((0.270, 0.235, 0.165), 0.90, 0.0),
    'cover':   ((0.0, 0.0, 0.0), 0.93, 0.0),
    'velcro':  ((0.230, 0.190, 0.130), 0.97, 0.0),
    'pad':     ((0.150, 0.128, 0.092), 0.72, 0.0),
    'polymer': ((0.095, 0.092, 0.078), 0.56, 0.0),
    'tan':     ((0.300, 0.235, 0.150), 0.45, 0.0),
    'metal':   ((0.230, 0.222, 0.205), 0.38, 0.85),
    'cord':    ((0.085, 0.080, 0.060), 0.62, 0.0),
    'glass':   ((0.015, 0.030, 0.024), 0.05, 0.0),
}
FABRIC = ('carrier', 'pouch', 'web', 'pack', 'cover', 'velcro')


class Ctx:
    def __init__(self, tmp, person, shell, jacket, eye, body, bj, bw):
        self.tmp, self.person, self.eye = tmp, person, eye
        self.shell = bl.bvh(*shell)
        self.shell_geo = shell
        self.jacket = jacket
        self.body = (body, bj, bw)
        self.mats = {k: bl.material(f'kit_{k}', c if k != 'cover' else (0.1, 0.1, 0.07), rough=r, metal=m)
                     for k, (c, r, m) in KINDS.items()}
        self.kit = []    # (object, projection frame)
        self.lines = {}  # object name -> stitch polylines, in rest space

    def __getattr__(self, k):
        if k in KINDS:
            return self.__dict__['mats'][k]
        raise AttributeError(k)

    def stitch(self, o, *lines):
        self.lines.setdefault(o.name, []).extend(np.asarray(l, float) for l in lines)

    def hit(self, origin, direction, far=2.0):
        loc, normal, _, _ = self.shell.ray_cast(Vector(tuple(map(float, origin))), Vector(tuple(map(float, direction))).normalized(), far)
        return (None, None) if loc is None else (np.array(loc), np.array(normal))

    def front_y(self, x, z, side):
        p, _ = self.hit((x, side * 1.0, z), (0, -side, 0))
        return None if p is None else p[1]


def box(name, size, loc=(0, 0, 0), mat=None, bev=0.0, seg=1, rot=None):
    return bl.box(name, size, loc, mat, bev, 1, rot)


def slab(name, grid_in, grid_out, mat, bev=0.0, seg=1, back=True):
    """A closed shell between two vertex grids (rows, cols, 3)."""
    r, c, _ = grid_in.shape
    verts = np.vstack([grid_in.reshape(-1, 3), grid_out.reshape(-1, 3)])
    n = r * c
    faces = []
    for i in range(r - 1):
        for j in range(c - 1):
            a = i * c + j
            faces.append((a, a + 1, a + c + 1, a + c))
            if back:  # a face that lies against something is never seen, so it is not built
                faces.append((n + a + c, n + a + c + 1, n + a + 1, n + a))
    rim = [j for j in range(c)] + [i * c + c - 1 for i in range(1, r)] + [(r - 1) * c + j for j in range(c - 2, -1, -1)] + [i * c for i in range(r - 2, 0, -1)]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        faces.append((a, b, n + b, n + a)[::-1])
    o = bl.mesh(name, verts, faces, mat, smooth=True)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    if bev:
        bl.bevel(o, bev, seg, angle=40)
    else:
        o.data.set_sharp_from_angle(angle=math.radians(50))
    return o


def inset_lines(grid, inset):
    """The outline of a (rows, cols, 3) grid moved `inset` metres inwards: where its seams are sewn."""
    out = []
    for axis in (0, 1):
        d = np.diff(grid, axis=axis)
        d = d / (np.linalg.norm(d, axis=-1, keepdims=True) + 1e-9)
        out.append(np.take(grid, 0, axis) + np.take(d, 0, axis) * inset)
        out.append(np.take(grid, -1, axis) - np.take(d, -1, axis) * inset)
    return out  # [first row, last row, first column, last column]


def resample(path, n):
    path = np.asarray(path, float)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, path[:, k]) for k in range(3)], 1)


def tube(name, path, radius, mat, sides=8):
    """A round cord or antenna along `path`; `radius` may taper (one value per point)."""
    path = np.asarray(path, float)
    rad = np.broadcast_to(radius, len(path))
    tang = np.gradient(path, axis=0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True) + 1e-9
    ref = np.array((0.31, 0.52, 0.79))
    verts = []
    for p, t, r in zip(path, tang, rad):
        u = np.cross(t, ref)
        u /= np.linalg.norm(u)
        v = np.cross(t, u)
        verts += [p + (u * math.cos(a) + v * math.sin(a)) * r for a in np.linspace(0, 2 * math.pi, sides, endpoint=False)]
    n = len(path)
    faces = [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j)
             for i in range(n - 1) for j in range(sides)]
    faces.append(tuple(range(sides))[::-1])
    faces.append(tuple(range((n - 1) * sides, n * sides)))
    o = bl.mesh(name, verts, faces, mat)
    o.data.set_sharp_from_angle(angle=math.radians(60))
    return o


def panel(ctx, name, side, zs, half_widths, offset, thick, mat, cx=0.0, cols=15, flat=0.7, bev=0.006, sew=None):
    """A plate that follows the torso but stays stiff (`flat` pulls it toward a smooth curve)."""
    rows = len(zs)
    y = np.full((rows, cols), np.nan)
    xs = np.zeros((rows, cols))
    for i, (z, hw) in enumerate(zip(zs, half_widths)):
        xs[i] = cx + np.linspace(-hw, hw, cols)
        for j in range(cols):
            v = ctx.front_y(xs[i, j], z, side)
            if v is not None:
                y[i, j] = v * side   # larger = further out
    y = np.where(np.isnan(y), np.nanmin(y), y)
    out = y.copy()
    for _ in range(14):
        pad = np.pad(out, 1, mode='edge')
        avg = (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:] + pad[1:-1, 1:-1] * 2) / 6
        out = np.maximum(avg, y * flat + avg * (1 - flat))
    inner = np.stack([xs, side * (out + offset), np.repeat(np.array(zs)[:, None], cols, 1)], -1)
    outer = inner + np.array([0, side * thick, 0])
    o = slab(name, inner, outer, mat, bev, 1, back=False)
    for inset in sew or ():
        ctx.stitch(o, *inset_lines(outer, inset))
    return o, lambda x, z: side * (float(np.interp(z, zs, [np.interp(x, xs[i], out[i]) for i in range(rows)])) + offset + thick)


def band(ctx, name, z0, z1, a0, a1, offset, thick, mat, centre=(0.0, 0.015), steps=48, rows=2, max_r=0.24, sew=0.005):
    """A strip wrapped around the trunk between two angles (0 = front, +90 = the person's left)."""
    ang = np.radians(np.linspace(a0, a1, steps))
    zs = np.linspace(z0, z1, rows)
    rad = np.zeros((rows, steps))
    for i, z in enumerate(zs):
        for j, a in enumerate(ang):
            d = np.array([math.sin(a), -math.cos(a), 0])
            origin = np.array([centre[0], centre[1], z]) + d * max_r   # inside the arms' reach
            p, _ = ctx.hit(origin, -d, max_r)
            rad[i, j] = np.linalg.norm(p[:2] - np.array(centre)) if p is not None else 0.13
    for _ in range(3):
        pad = np.pad(rad, 1, mode='edge')
        rad = np.maximum(rad, (pad[1:-1, :-2] + pad[1:-1, 2:] + pad[:-2, 1:-1] + pad[2:, 1:-1]) / 4)

    def ring(extra):
        r = rad + extra
        return np.stack([centre[0] + np.sin(ang)[None] * r, centre[1] - np.cos(ang)[None] * r, np.repeat(zs[:, None], steps, 1)], -1)
    o = slab(name, ring(offset), ring(offset + thick), mat, back=False)
    if sew:
        ctx.stitch(o, *inset_lines(ring(offset + thick), min(sew, (z1 - z0) * 0.2))[:2])
    return o


def ribbon(ctx, name, path, side, width, thick, mat, bev=0.0, sew=True, back=True):
    """A flat strap along `path`; `side` is the width direction."""
    path = np.asarray(path, float)
    s = np.asarray(side, float)
    s = s / np.linalg.norm(s)
    tang = np.gradient(path, axis=0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True) + 1e-9
    up = np.cross(tang, s)
    up /= np.linalg.norm(up, axis=1, keepdims=True) + 1e-9
    out_sign = np.sign(((path - path.mean(0)) * up).sum(1).mean()) or 1
    up *= out_sign
    inner = np.stack([path - s * width / 2, path + s * width / 2], 1)
    outer = inner + up[:, None, :] * thick
    o = slab(name, inner, outer, mat, bev, back=back)
    if sew and width > 0.012:
        k = min(0.0032, width * 0.2) / width
        ctx.stitch(o, outer[:, 0] * (1 - k) + outer[:, 1] * k, outer[:, 1] * (1 - k) + outer[:, 0] * k)
    return o


def soft_box(ctx, name, dims, mat, puff=0.006, side=FRONT, round_=0.28, wrinkle=0.0016, seed=0.0, cuts=4, sag=0.0, sew=True):
    """A stuffed fabric box: rounded corners, a bulging face, slack creases."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=dims, verts=bm.verts)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=cuts, use_grid_fill=True)
    half = np.array(dims) / 2
    r = float(min(half) * 2 * round_)
    for v in bm.verts:
        p = np.array(v.co)
        core = np.clip(p, -(half - r), half - r)
        d = p - core
        if np.linalg.norm(d) > 1e-9:
            p = core + d / np.linalg.norm(d) * r
        fx, fz = p[0] / half[0], p[2] / half[2]
        if p[1] * side > 0:
            p[1] += side * puff * max(0, 1 - abs(fx) ** 3) * max(0, 1 - abs(fz) ** 3) * (p[1] * side / half[1])
            p[1] += side * sag * max(0, -fz) * (1 - fx * fx)
        v.co = p
    o = bl.from_bm(name, bm, mat)
    if wrinkle:
        bl.displace_noise(o, wrinkle, 42, seed)
        bl.displace_noise(o, wrinkle * 0.6, 120, seed + 5)
    if sew:  # piping round the front face
        y = side * (half[1] + 0.001)
        w, h = half[0] - r * 0.55, half[2] - r * 0.55
        ctx.stitch(o, [(-w, y, -h), (w, y, -h)], [(w, y, -h), (w, y, h)], [(w, y, h), (-w, y, h)], [(-w, y, h), (-w, y, -h)])
    return o


def place(ctx, objs, centre, yaw=0.0):
    """Move parts built round the origin to their spot, stitches too."""
    R = Matrix.Rotation(yaw, 3, 'Z')
    M = Matrix.Translation(Vector(tuple(map(float, centre)))) @ R.to_4x4()
    Mn = np.array(M)
    for o in objs:
        o.data.transform(o.matrix_basis.copy())
        o.location, o.rotation_euler = (0, 0, 0), (0, 0, 0)
        o.data.transform(M)
        o['frame'] = [float(v) for row in R for v in row]
        if o.name in ctx.lines:
            ctx.lines[o.name] = [l @ Mn[:3, :3].T + Mn[:3, 3] for l in ctx.lines[o.name]]
    bpy.context.view_layer.update()
    return objs


def buckle(ctx, name, w, h, t, at, mat=None):
    """A side-release buckle: socket, tongue with two sprung prongs, strap bar."""
    m = mat or ctx.polymer
    a = np.array(at, float)
    parts = [box(name, (w, t, h * 0.52), tuple(a + (0, 0, h * 0.20)), m, t * 0.34, 2),
             box(name + '_tongue', (w * 0.56, t * 0.8, h * 0.34), tuple(a + (0, 0, -h * 0.20)), m, t * 0.24, 1),
             box(name + '_bar', (w * 0.92, t * 0.75, h * 0.14), tuple(a + (0, 0, -h * 0.43)), m, t * 0.2, 1)]
    for sx in (-1, 1):
        parts.append(box(name + '_prong', (w * 0.15, t * 0.9, h * 0.30), tuple(a + (sx * w * 0.38, 0, -h * 0.17)), m, t * 0.2, 1))
    return parts


def flap_piece(ctx, name, w, d, h, side, mat, drop, seed):
    """A lid that starts at the back, folds over the top and hangs down the face, corners rounded."""
    y0, y1 = -side * d * 0.30, side * (d * 0.5 + 0.0055)
    top = h * 0.5 + 0.004
    path = [(y0, top - 0.002), ((y0 + y1) / 2, top + 0.004), (y1 - side * 0.008, top + 0.002), (y1, top - 0.008),
            (y1 + side * 0.001, top - drop * 0.5), (y1, top - drop + 0.008), (y1 - side * 0.0005, top - drop)]
    full = w * 0.53
    widths = [full * 0.92, full, full, full, full * 0.99, full * 0.93, full * 0.80]
    cols = 9
    inner = np.zeros((len(path), cols, 3))
    for i, ((y, z), hw) in enumerate(zip(path, widths)):
        for j, u in enumerate(np.linspace(-1, 1, cols)):
            bow = (1 - u * u) * 0.004
            droop = -0.004 * (u * u) if i < 3 else 0
            wr = mnoise.noise(Vector((u * 2.3 + seed, i * 0.9, seed))) * 0.0012
            inner[i, j] = (u * hw, y + side * (bow * (i >= 3) + wr), z + droop + (wr if i < 3 else 0))
    nrm = np.array([(0, 0, 1), (0, 0, 1), (0, side * 0.5, 0.87), (0, side * 0.9, 0.44), (0, side, 0), (0, side, 0), (0, side, 0)], float)
    outer = inner + nrm[:, None, :] * 0.0045
    o = slab(name, inner, outer, mat, 0.0014)
    hang = inset_lines(outer[2:], 0.0045)
    ctx.stitch(o, *hang[1:])
    ctx.stitch(o, inset_lines(outer, 0.009)[1])
    return o


def pouch(ctx, name, centre, size, mat, side=FRONT, puff=0.006, flap=True, seed=0.0, yaw=0.0, clip=True):
    """A soft stitched pouch with a folded flap, buckle and binding."""
    w, d, h = size
    parts = [soft_box(ctx, name, size, mat, puff=puff, side=side, seed=seed, sag=0.003)]
    y = side * (d * 0.5 + 0.001)
    if flap:
        drop = min(h * 0.46, 0.06)
        parts.append(flap_piece(ctx, name + '_flap', w, d, h, side, mat, drop, seed))
        if clip:
            zc = h * 0.5 - drop + 0.006
            parts += buckle(ctx, name + '_buckle', min(0.022, w * 0.36), 0.030, 0.007, (0, y + side * 0.0115, zc - 0.006))
            tail = [(0, y + side * 0.010, zc + 0.020), (0, y + side * 0.011, zc + 0.006)]
            parts.append(ribbon(ctx, name + '_tab', tail, (1, 0, 0), 0.013, 0.0022, ctx.web, sew=False))
            low = [(0, y + side * 0.010, zc - 0.018), (0, y + side * 0.007, zc - 0.034), (0, y + side * 0.002, -h * 0.34)]
            parts.append(ribbon(ctx, name + '_tail', low, (1, 0, 0), 0.015, 0.0022, ctx.web, sew=False))
    hem = soft_box(ctx, name + '_hem', (w * 0.92, d * 1.05, 0.013), ctx.web, puff=0.001, side=side, wrinkle=0.0006, seed=seed, cuts=2, round_=0.3, sew=False)
    hem.location = (0, 0, -h * 0.38)
    parts.append(hem)
    ctx.stitch(hem, [(-w * 0.44, side * d * 0.53, -h * 0.38), (w * 0.44, side * d * 0.53, -h * 0.38)])
    for sx in (-1, 1):  # side pleats
        parts.append(ribbon(ctx, name + '_pleat', [(sx * (w * 0.5 + 0.0005), 0, -h * 0.36), (sx * (w * 0.5 + 0.001), 0, h * 0.34)],
                            (0, 1, 0), 0.013, 0.0025, ctx.web))
    return place(ctx, parts, centre, yaw)


def rigid_all(ctx, objs, bone):
    for o in objs:
        R = o.rotation_euler.to_matrix()
        frame = list(o['frame']) if 'frame' in o else [float(v) for row in R for v in row]
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ctx.person.rigid(o, bone)
        ctx.kit.append((o, np.array(frame).reshape(3, 3)))


# ---------------------------------------------------------------- kit
def webbing_row(ctx, f, side, z, w, x0=0.0, height=0.024):
    """One row of load webbing: loops that stand proud between bar tacks every 38 mm."""
    n = max(2, int(round(2 * w / 0.038)))
    xs = np.linspace(-w, w, n * 4 + 1)
    lift = [0.0003, 0.0036, 0.0050, 0.0036]
    pts = [np.array((x0 + x, f(x0 + x, z) + side * lift[i % 4], z)) for i, x in enumerate(xs)]
    o = ribbon(ctx, 'molle', pts, (0, 0, 1), height, 0.0026, ctx.web, back=False)
    for x in xs[::4]:
        yy = f(x0 + x, z) + side * 0.0030
        for dx in (-0.0024, 0.0024):
            ctx.stitch(o, [(x0 + x + dx, yy, z - height * 0.42), (x0 + x + dx, yy, z + height * 0.42)])
    return o


def patch(ctx, x, z, y, w, h, mat, lift):
    """A sewn-on field or blank tape on a front surface."""
    o = box('patch', (w, 0.0035, h), (x, y - lift, z), mat, 0.0012, 1)
    a, b, yy = w / 2 - 0.003, h / 2 - 0.003, y - lift - 0.002
    ctx.stitch(o, [(x - a, yy, z - b), (x + a, yy, z - b)], [(x + a, yy, z - b), (x + a, yy, z + b)],
               [(x + a, yy, z + b), (x - a, yy, z + b)], [(x - a, yy, z + b), (x - a, yy, z - b)])
    return o


def plate_carrier(ctx):
    J = ctx.person.joints
    neck = J['mixamorig:Neck'][0][2]
    top, bottom = neck - 0.095, neck - 0.40
    zs = np.linspace(bottom, top, 17)
    hw = np.interp(zs, [bottom, bottom + 0.05, top - 0.11, top - 0.04, top], [0.128, 0.142, 0.136, 0.098, 0.082])
    parts = []
    front, fy = panel(ctx, 'plate_front', FRONT, zs, hw, 0.010, 0.026, ctx.carrier, sew=(0.012, 0.020))
    back, by = panel(ctx, 'plate_back', BACK, zs + 0.02, hw, 0.008, 0.026, ctx.carrier, sew=(0.012, 0.020))
    parts += [front, back]
    for side in (-1, 1):
        a0, a1 = sorted((side * 42, side * 140))
        parts.append(band(ctx, 'cummerbund', bottom + 0.015, bottom + 0.135, a0, a1, 0.012, 0.012, ctx.carrier, steps=24, rows=4, sew=0.008))
        for k in range(3):
            z = bottom + 0.028 + k * 0.038
            parts.append(band(ctx, 'cummerbund_web', z, z + 0.025, a0, a1, 0.0250, 0.0032, ctx.web, steps=20, sew=0.0035))
    # shoulder straps over the trapezius, with a webbing run and buckles
    for sx in (-1, 1):
        x = sx * 0.083
        pts = [np.array((x, fy(x, top - 0.02) + 0.012, top - 0.02))]
        pivot = np.array((x, 0.02, neck - 0.14))
        for a in np.linspace(-52, 62, 17):
            d = np.array((0, math.sin(math.radians(a)), math.cos(math.radians(a))))
            p, _ = ctx.hit(pivot + d * 0.32, -d, 0.32)
            if p is not None:
                pts.append(p + d * 0.012)
        pts.append(np.array((x, by(x, top) - 0.012, top)))
        parts.append(ribbon(ctx, 'shoulder_strap', pts, (1, 0, 0), 0.064, 0.011, ctx.carrier, 0.0035))
        out = []
        for p in pts:
            radial = p - pivot
            radial[0] = 0
            out.append(p + radial / np.linalg.norm(radial) * 0.0118)
        strip = ribbon(ctx, 'shoulder_web', out, (1, 0, 0), 0.030, 0.0030, ctx.web)
        for p in resample(out, 11)[1:-1]:  # bar tacks across the strap, where things clip on
            radial = p - pivot
            radial[0] = 0
            q = p + radial / np.linalg.norm(radial) * 0.0031
            ctx.stitch(strip, [q - (0.0135, 0, 0), q + (0.0135, 0, 0)])
        parts.append(strip)
        parts += buckle(ctx, 'strap_buckle', 0.040, 0.046, 0.010, (x, fy(x, top - 0.02) - 0.021, top - 0.028))
    # rows of webbing
    for side, f, z0, rows in ((FRONT, fy, bottom + 0.022, 3), (BACK, by, bottom + 0.05, 6)):
        for k in range(rows):
            z = z0 + k * 0.038
            parts.append(webbing_row(ctx, f, side, z, float(np.interp(z, zs, hw)) - 0.014))
    # magazine pouches, open topped, with the loaded magazines showing
    z = bottom + 0.082
    for i, x in enumerate((-0.085, 0.0, 0.085)):
        y = fy(x, z) - 0.028
        parts += pouch(ctx, f'mag{i}', (x, y, z), (0.077, 0.048, 0.135), ctx.pouch, flap=False, seed=i * 3.1, yaw=-x * 1.2)
        tilt = (-0.05, 0.03, 0.06)[i]
        mz = z + 0.078 + (0.004, -0.003, 0.001)[i]
        parts.append(box(f'magtop{i}', (0.064, 0.027, 0.046), (x, y, mz), ctx.tan if i == 1 else ctx.polymer, 0.006, rot=(0, tilt, 0)))
        parts.append(box(f'magrib{i}', (0.067, 0.031, 0.007), (x, y, mz + 0.006), ctx.polymer, 0.002, 1, rot=(0, tilt, 0)))
        parts.append(box(f'maglip{i}', (0.056, 0.022, 0.008), (x, y, mz + 0.026), ctx.metal, 0.0022, 1, rot=(0, tilt, 0)))
        for dx in (-0.018, 0.0, 0.018):
            parts.append(box(f'maggroove{i}', (0.006, 0.0285, 0.026), (x + dx, y, mz + 0.001), ctx.polymer, 0.0012, 1, rot=(0, tilt, 0)))
        loop = [(x, y + 0.026, mz + 0.012), (x, y + 0.008, mz + 0.031), (x, y - 0.012, mz + 0.033), (x, y - 0.030, mz + 0.012), (x, y - 0.033, mz - 0.038)]
        parts.append(tube(f'bungee{i}', resample(loop, 12), 0.0028, ctx.cord, 6))
        parts.append(ribbon(ctx, f'pull{i}', [(x, y - 0.037, mz - 0.020), (x, y - 0.040, mz - 0.052)], (1, 0, 0), 0.015, 0.0035, ctx.web))
        parts.append(ribbon(ctx, f'lip{i}', [(x - 0.036, y - 0.0285, z + 0.058), (x, y - 0.033, z + 0.056), (x + 0.036, y - 0.0285, z + 0.058)],
                            (0, 0, 1), 0.017, 0.003, ctx.web))
    parts += pouch(ctx, 'admin', (0.052, fy(0.05, top - 0.085) - 0.016, top - 0.092), (0.112, 0.028, 0.082), ctx.pouch, puff=0.004, seed=9, clip=False)
    # radio
    rx, rz = -0.080, top - 0.078
    ry = fy(rx, rz) - 0.024
    parts += pouch(ctx, 'radio_pouch', (rx, ry, rz - 0.010), (0.064, 0.038, 0.100), ctx.pouch, flap=False, seed=11)
    parts.append(box('radio', (0.054, 0.028, 0.066), (rx, ry, rz + 0.066), ctx.polymer, 0.0055, 2))
    parts.append(box('radio_face', (0.042, 0.004, 0.040), (rx, ry - 0.015, rz + 0.070), ctx.pad, 0.0015, 1))
    parts.append(box('radio_screen', (0.030, 0.003, 0.015), (rx, ry - 0.0175, rz + 0.080), ctx.glass, 0.001, 1))
    for k in range(3):
        parts.append(box('radio_key', (0.007, 0.003, 0.006), (rx - 0.010 + k * 0.010, ry - 0.0175, rz + 0.062), ctx.metal, 0.001, 1))
    parts.append(box('radio_side', (0.005, 0.016, 0.028), (rx - 0.029, ry, rz + 0.066), ctx.pad, 0.0018, 1))
    parts.append(ribbon(ctx, 'radio_strap', [(rx, ry - 0.018, rz + 0.008), (rx, ry - 0.019, rz + 0.044), (rx, ry - 0.0185, rz + 0.052)], (1, 0, 0), 0.015, 0.0025, ctx.web))
    for dx, rad, hgt in ((0.015, 0.0075, 0.016), (-0.001, 0.0045, 0.010)):
        parts.append(bl.cylinder('knob', rad, hgt, (rx + dx, ry, rz + 0.099 + hgt / 2), 'Z', ctx.polymer, 14, 0.0012))
        for t in np.linspace(0, 2 * math.pi, 9, endpoint=False):
            parts.append(box('knurl', (0.0017, 0.0017, hgt * 0.7), (rx + dx + rad * math.cos(t), ry + rad * math.sin(t), rz + 0.099 + hgt / 2), ctx.polymer, rot=(0, 0, t)))
    ax = rx - 0.016
    parts.append(bl.cylinder('antenna_base', 0.0075, 0.030, (ax, ry, rz + 0.112), 'Z', ctx.metal, 12, 0.0012))
    ant = [np.array((ax - 0.10 * t ** 2, ry + 0.045 * t, rz + 0.127 + 0.29 * t)) for t in np.linspace(0, 1, 16)]
    parts.append(tube('antenna', ant, np.r_[np.full(3, 0.0055), np.linspace(0.0034, 0.0022, 13)], ctx.cord, 6))
    parts.append(tube('antenna_tip', [ant[-1], ant[-1] + (ant[-1] - ant[-2]) * 0.4], 0.0036, ctx.polymer, 8))
    # edge binding round both plates, one run per side
    for side, f, zz in ((FRONT, fy, zs), (BACK, by, zs + 0.02)):
        left = [(-w, z_) for z_, w in zip(zz, hw)]
        right = [(w, z_) for z_, w in zip(zz, hw)]
        upper = [(x, zz[-1]) for x in np.linspace(-hw[-1], hw[-1], 7)]
        lower = [(x, zz[0]) for x in np.linspace(-hw[0], hw[0], 9)]
        for run, across in ((left, (1, 0, 0.12)), (right, (1, 0, -0.12)), (upper, (0, 0, 1)), (lower, (0, 0, 1))):
            pts = [np.array((x * 0.99, f(x * 0.96, z_) + side * 0.0012, z_)) for x, z_ in run]
            parts.append(ribbon(ctx, 'binding', pts, across, 0.013, 0.0045, ctx.web, back=False))
    # hook-and-loop fields with blank tapes
    zz = top - 0.022
    parts.append(patch(ctx, -0.030, zz, fy(-0.030, zz), 0.100, 0.030, ctx.velcro, 0.002))
    parts.append(patch(ctx, -0.030, zz, fy(-0.030, zz), 0.088, 0.020, ctx.web, 0.0045))
    zz = top - 0.030
    parts.append(patch(ctx, 0.048, zz, fy(0.048, zz), 0.052, 0.036, ctx.velcro, 0.0035))
    # radio lead running up the left strap to the headset
    lead = [(rx - 0.012, ry - 0.008, rz + 0.098), (-0.112, fy(-0.09, top - 0.02) - 0.030, top + 0.020),
            (-0.096, -0.060, top + 0.092), (-0.090, -0.008, top + 0.138), (-0.090, 0.025, top + 0.175)]
    lead = resample(lead, 22)
    parts.append(tube('radio_lead', lead, 0.0032, ctx.cord, 6))
    for i in (9, 14):
        parts.append(box('lead_clip', (0.012, 0.012, 0.016), tuple(lead[i]), ctx.polymer, 0.003, 1))
    # first aid kit, tourniquet, drag handle
    parts += pouch(ctx, 'ifak', (0.160, -0.052, bottom + 0.072), (0.056, 0.076, 0.100), ctx.pouch, seed=5, yaw=math.radians(52), clip=False)
    tz = top - 0.142
    ty = fy(0.055, tz) - 0.012
    for k, (w, mat) in enumerate(((0.094, ctx.cord), (0.020, ctx.web))):
        o = soft_box(ctx, f'tourniquet{k}', (w, 0.024 + k * 0.004, 0.030 + k * 0.004), mat, puff=0.003, seed=60 + k, cuts=3, round_=0.45, sew=False)
        parts += place(ctx, [o], (0.052 + k * 0.014, ty, tz))
    hz = top + 0.018
    hb = [(x, by(x * 0.5, top) + 0.008 + 0.022 * math.cos(x * 30), hz + 0.020 * math.cos(x * 30)) for x in np.linspace(-0.052, 0.052, 11)]
    parts.append(ribbon(ctx, 'drag_handle', hb, (0, 0.3, 1), 0.024, 0.006, ctx.web, 0.002))
    for k, (deg, sz) in enumerate(((72, (0.070, 0.046, 0.105)), (108, (0.066, 0.044, 0.095)))):
        d = np.array((math.sin(math.radians(deg)), -math.cos(math.radians(deg)), 0))
        cz = bottom + 0.078
        p, _ = ctx.hit(np.array((0, 0.015, cz)) + d * 0.24, -d, 0.24)
        r = np.linalg.norm(p[:2] - np.array((0, 0.015))) if p is not None else 0.14
        parts += pouch(ctx, f'side_util{k}', np.array((0, 0.015, cz)) + d * (r + 0.046), sz, ctx.pouch, seed=30 + k, yaw=math.radians(deg))
    for o in parts:
        rigid_all(ctx, [o], 'Spine2' if 'cummerbund' not in o.name else 'Spine1')
    return fy, by


def belt(ctx):
    z = ctx.person.joints['mixamorig:Spine'][0][2] - 0.045
    parts = [band(ctx, 'belt', z - 0.028, z + 0.028, -180, 180, 0.004, 0.012, ctx.web, steps=60, max_r=0.21, sew=0.006),
             band(ctx, 'belt_core', z - 0.012, z + 0.012, -180, 180, 0.016, 0.0035, ctx.web, steps=60, max_r=0.21, sew=0.003)]
    by = (ctx.front_y(0, z, FRONT) or -0.11) - 0.024
    parts.append(box('buckle', (0.060, 0.012, 0.046), (0, by, z), ctx.metal, 0.004))
    parts.append(box('buckle_tongue', (0.030, 0.008, 0.026), (0, by - 0.008, z), ctx.polymer, 0.0025))
    for i, a in enumerate((-128, -88, 92, 132)):
        d = np.array((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))
        p, _ = ctx.hit(np.array((0, 0.015, z)) + d * 0.21, -d, 0.21)
        r = np.linalg.norm(p[:2] - np.array((0, 0.015))) if p is not None else 0.15
        c = np.array((0, 0.015, z - 0.045)) + d * (r + 0.040)
        parts += pouch(ctx, f'belt_pouch{i}', c, (0.085, 0.048, 0.11), ctx.pouch, seed=20 + i, yaw=math.radians(a))
    rigid_all(ctx, parts, 'Hips')


def pack(ctx):
    J = ctx.person.joints
    neck = J['mixamorig:Neck'][0][2]
    mid = neck - 0.26
    y = (ctx.front_y(0.0, mid + 0.08, BACK) or 0.12) + 0.118

    def bag(name, dims, at, mat, puff, seed, round_=0.34, taper=0.0, cuts=8):
        o = soft_box(ctx, name, dims, mat, puff=puff, side=BACK, round_=round_, wrinkle=0.004, seed=seed, cuts=cuts, sag=0.008)
        for v in o.data.vertices:  # narrower at the top
            v.co.x *= 1 - taper * max(0.0, v.co.z / (dims[2] / 2))
        place(ctx, [o], at)
        return o

    parts = [bag('pack', (0.27, 0.125, 0.35), (0, y, mid), ctx.pack, 0.028, 40, taper=0.16, cuts=10)]
    parts.append(bag('pack_lower', (0.215, 0.055, 0.165), (0, y + 0.082, mid - 0.075), ctx.pack, 0.014, 41))
    parts.append(bag('pack_lid', (0.225, 0.140, 0.075), (0, y + 0.004, mid + 0.150), ctx.pack, 0.010, 43, round_=0.45))
    for sx in (-1, 1):
        parts.append(bag(f'pack_side{sx}', (0.055, 0.090, 0.175), (sx * 0.148, y - 0.006, mid - 0.055), ctx.pouch, 0.008, 42 + sx, cuts=5))
        # shoulder straps, then compression straps with their buckles
        pts = [np.array((sx * 0.085, y - 0.01 - 0.075 * t, mid + 0.170 + 0.070 * math.sin(t * math.pi * 0.75))) for t in np.linspace(0, 1, 9)]
        parts.append(ribbon(ctx, 'pack_strap', pts, (1, 0, 0), 0.048, 0.011, ctx.pack, 0.003))
        cs = [(sx * 0.072, y + 0.045, mid + 0.180), (sx * 0.074, y + 0.082, mid + 0.155), (sx * 0.070, y + 0.090, mid + 0.06),
              (sx * 0.068, y + 0.098, mid - 0.01), (sx * 0.066, y + 0.118, mid - 0.04)]
        parts.append(ribbon(ctx, 'compression', resample(cs, 14), (1, 0, 0), 0.022, 0.0032, ctx.web))
        parts += buckle(ctx, 'pack_buckle', 0.030, 0.038, 0.009, (sx * 0.071, y + 0.096, mid + 0.075))
        for k in range(2):
            z = mid - 0.02 - k * 0.07
            parts.append(ribbon(ctx, 'side_strap', [(sx * 0.130, y - 0.058, z), (sx * 0.179, y - 0.03, z), (sx * 0.182, y + 0.02, z), (sx * 0.13, y + 0.05, z)],
                                (0, 0, 1), 0.020, 0.003, ctx.web))
    for sx in (-1, 1):
        parts.append(tube('side_zip', [(sx * 0.1765, y - 0.038, mid + 0.028), (sx * 0.178, y - 0.008, mid + 0.034), (sx * 0.1765, y + 0.026, mid + 0.028)], 0.0028, ctx.polymer, 6))
        parts.append(box('side_pull', (0.006, 0.010, 0.026), (sx * 0.180, y + 0.028, mid + 0.014), ctx.polymer, 0.002))
    for sx in (-1, 1):
        for k, z in enumerate((mid + 0.052, mid + 0.092)):
            pts = [(sx * (0.129 - 0.010 * k), y - 0.050, z), (sx * (0.140 - 0.012 * k), y - 0.020, z), (sx * (0.141 - 0.012 * k), y + 0.015, z), (sx * (0.128 - 0.012 * k), y + 0.050, z)]
            parts.append(ribbon(ctx, 'flank_web', resample(pts, 9), (0, 0, 1), 0.024, 0.0035, ctx.web))
        cinch = [(sx * 0.100, y - 0.055, mid + 0.135), (sx * 0.137, y - 0.012, mid + 0.108), (sx * 0.128, y + 0.040, mid + 0.070), (sx * 0.090, y + 0.078, mid + 0.050)]
        parts.append(ribbon(ctx, 'cinch', resample(cinch, 10), (0, 0.4, 1), 0.018, 0.004, ctx.web))
        parts += buckle(ctx, 'cinch_buckle', 0.022, 0.030, 0.008, (sx * 0.146, y - 0.006, mid + 0.108))
    for k in range(3):
        parts.append(webbing_row(ctx, lambda x, z: y + 0.110 + 0.014 * (1 - (x / 0.11) ** 2), BACK, mid - 0.04 - k * 0.038, 0.085))
    # zip round the main compartment, its pulls, and a carry handle
    zipper = [(-0.118, y + 0.052, mid - 0.05), (-0.112, y + 0.064, mid + 0.07), (-0.080, y + 0.068, mid + 0.108), (0, y + 0.074, mid + 0.118),
              (0.080, y + 0.068, mid + 0.108), (0.112, y + 0.064, mid + 0.07), (0.118, y + 0.052, mid - 0.05)]
    zipper = resample(zipper, 30)
    parts.append(tube('zip', zipper, 0.0042, ctx.polymer, 6))
    for i in (2, 27):
        p = zipper[i]
        parts.append(tube('zip_cord', [p + (0, 0.006, 0), p + (0.004, 0.012, -0.022), p + (0.002, 0.012, -0.045)], 0.0024, ctx.cord, 6))
        parts.append(box('zip_tag', (0.010, 0.006, 0.022), tuple(p + (0.002, 0.012, -0.052)), ctx.polymer, 0.002, 1))
    handle = [(x, y - 0.02, mid + 0.178 + 0.040 * max(0, 1 - (x / 0.055) ** 2)) for x in np.linspace(-0.055, 0.055, 13)]
    parts.append(ribbon(ctx, 'pack_handle', handle, (0, 1, 0), 0.022, 0.007, ctx.web, 0.0025))
    rigid_all(ctx, parts, 'Spine2')


def knee_pads(ctx):
    for S, sx in (('Left', 1), ('Right', -1)):
        knee = ctx.person.joints[f'mixamorig:{S}Leg'][0]
        zs = np.linspace(knee[2] - 0.078, knee[2] + 0.078, 9)
        hw = [0.038, 0.054, 0.060, 0.062, 0.062, 0.062, 0.058, 0.050, 0.034]
        cap, f = panel(ctx, f'kneecap{S}', FRONT, zs, hw, 0.010, 0.018, ctx.carrier, cx=knee[0], cols=11, flat=0.3, bev=0.008, sew=(0.006, 0.013))
        inner, f2 = panel(ctx, f'kneeface{S}', FRONT, zs[1:-1], [h * 0.70 for h in hw[1:-1]], 0.028, 0.012, ctx.pad, cx=knee[0], cols=9, flat=0.3, bev=0.008)
        parts = [cap, inner]
        for k in range(-2, 3):
            z = knee[2] + k * 0.022
            ridge = [(knee[0] + x, f2(knee[0] + x, z) - 0.002, z) for x in np.linspace(-0.030, 0.030, 7)]
            parts.append(tube('kneeridge', ridge, [0.0015, 0.0038, 0.0045, 0.0045, 0.0045, 0.0038, 0.0015], ctx.pad, 6))
        for dz in (-0.052, 0.057):
            parts.append(band(ctx, f'kneestrap{S}', knee[2] + dz - 0.015, knee[2] + dz + 0.015, -180, 180, 0.006, 0.0045, ctx.web,
                              centre=(knee[0], knee[1]), steps=28, max_r=0.14, sew=0.004))
        rigid_all(ctx, parts, f'{S}Leg')


def cuffs(ctx):
    """Sleeve cuffs with a hook-and-loop tab, hiding the glove join. Also the arm pockets."""
    if ctx.person.name != 'arms':
        arm_pockets(ctx)
    J = ctx.person.joints
    for S in ('Left', 'Right'):
        a, b = J[f'mixamorig:{S}ForeArm'][0], J[f'mixamorig:{S}Hand'][0]
        axis = (b - a) / np.linalg.norm(b - a)
        u = np.cross(axis, (0, 0, 1.0))
        u /= np.linalg.norm(u)
        v = np.cross(axis, u)

        def ring(back, w, extra, name, mat, a0=0, a1=360):
            c = b - axis * back
            ang = np.radians(np.linspace(a0, a1, 33))
            grid_i, grid_o = [], []
            for dz in (-w / 2, 0, w / 2):
                row_i, row_o = [], []
                for t in ang:
                    d = u * math.cos(t) + v * math.sin(t)
                    start = c + axis * dz + d * 0.08
                    p, _ = ctx.hit(start, -d, 0.08)
                    r = np.linalg.norm(p - (c + axis * dz)) if p is not None else 0.033
                    r = min(max(r, 0.026), 0.05) + extra
                    row_i.append(c + axis * dz + d * r)
                    row_o.append(c + axis * dz + d * (r + 0.0035 + 0.001 * (dz == 0)))
                grid_i.append(row_i)
                grid_o.append(row_o)
            go = np.array(grid_o)
            o = slab(name, np.array(grid_i), go, mat, 0.0016)
            ctx.stitch(o, *inset_lines(go, 0.0035)[:2])
            return o
        if ctx.person.name == 'arms':  # up close: one broad hemmed cuff with its closing tab, not a pair of cords
            parts = [ring(0.050, 0.062, 0.0048, f'cuff{S}', ctx.cover), ring(0.050, 0.034, 0.0085, f'cufftab{S}', ctx.velcro, 40, 150),
                     ring(0.006, 0.030, 0.0015, f'glovecuff{S}', ctx.web), ring(0.008, 0.016, 0.0050, f'glovestrap{S}', ctx.pad, 30, 190)]
        else:
            parts = [ring(0.050, 0.036, -0.001, f'cuff{S}', ctx.cover), ring(0.050, 0.018, 0.0035, f'cufftab{S}', ctx.velcro, 45, 135),
                     ring(0.008, 0.022, -0.0015, f'glovecuff{S}', ctx.web), ring(0.008, 0.010, 0.003, f'glovestrap{S}', ctx.pad, 30, 190)]
        rigid_all(ctx, parts, f'{S}ForeArm')


def arm_pockets(ctx):
    """A flapped pocket with a loop field on each upper sleeve."""
    J = ctx.person.joints
    for S, sx in (('Left', 1), ('Right', -1)):
        a, b = J[f'mixamorig:{S}Arm'][0], J[f'mixamorig:{S}ForeArm'][0]
        length = np.linalg.norm(b - a)
        axis = (b - a) / length
        u = np.array((sx * 0.7, -0.35, 0.6))
        u -= axis * (u @ axis)
        u /= np.linalg.norm(u)
        v = np.cross(axis, u)

        def sheet(name, s0, s1, half, lift, thick, mat, sew=None, rows=8, cols=9):
            gi, go = [], []
            for f in np.linspace(s0, s1, rows):
                c = a + axis * f * length
                ri, ro = [], []
                for t in np.radians(np.linspace(-half, half, cols)):
                    d = u * math.cos(t) + v * math.sin(t)
                    p, _ = ctx.hit(c + d * 0.11, -d, 0.11)
                    r = np.linalg.norm(p - c) if p is not None else 0.05
                    r = min(max(r, 0.03), 0.085)
                    ri.append(c + d * (r + lift))
                    ro.append(c + d * (r + lift + thick))
                gi.append(ri)
                go.append(ro)
            go = np.array(go)
            o = slab(name, np.array(gi), go, mat, 0.0018, back=False)
            for inset in sew or ():
                ctx.stitch(o, *inset_lines(go, inset))
            return o
        parts = [sheet(f'armpocket{S}', 0.34, 0.76, 46, -0.0015, 0.0045, ctx.cover, (0.005,)),
                 sheet(f'armflap{S}', 0.30, 0.44, 48, 0.0022, 0.0032, ctx.cover, (0.004,), rows=4),
                 sheet(f'armloop{S}', 0.48, 0.69, 27, 0.0028, 0.0018, ctx.velcro, (0.0035,), rows=5, cols=7),
                 sheet(f'armtape{S}', 0.54, 0.63, 19, 0.0044, 0.0018, ctx.web, (0.003,), rows=3, cols=5)]
        rigid_all(ctx, parts, f'{S}Arm')


def glove_details(ctx, gp, gj, gw):
    """Moulded knuckle guard and finger pads."""
    J = ctx.person.joints
    for S in ('Left', 'Right'):
        bases = [J[f'mixamorig:{S}Hand{f}1'][0] for f in ('Index', 'Middle', 'Ring', 'Pinky')]
        h = J[f'mixamorig:{S}Hand'][0]
        fwd = bases[1] - h
        fwd /= np.linalg.norm(fwd)
        across = bases[0] - bases[3]
        n = np.cross(across, fwd)
        n /= np.linalg.norm(n)
        if n[2] < 0:
            n = -n  # back of the hand
        for i, base in enumerate(bases):
            f = 'Index Middle Ring Pinky'.split()[i]
            for k, back, size in ((1, -0.002, (0.017, 0.022, 0.0085)), (2, -0.014, (0.012, 0.020, 0.0045)), (3, -0.008, (0.010, 0.012, 0.0032))):
                a = J[f'mixamorig:{S}Hand{f}{k}'][0]
                d = J[f'mixamorig:{S}Hand{f}{k}'][1] - a
                d /= np.linalg.norm(d)
                c = a - d * back
                p, _ = ctx.hit(c + n * 0.05, -n, 0.07)
                c = (p if p is not None else c + n * 0.01) + n * size[2] * 0.42
                o = box(f'guard{S}{i}{k}', size, mat=ctx.pad if k == 1 else ctx.web, bev=min(size) * 0.47, seg=2)
                x = np.cross(d, n)
                o.rotation_euler = _euler(np.column_stack([x, d, n]))
                o.location = c
                rigid_all(ctx, [o], f'{S}Hand{f}{k}' if k > 1 else f'{S}Hand')


def _euler(m):
    return Matrix([list(map(float, r)) for r in m]).to_euler()


def watch(ctx):
    a, b = ctx.person.joints['mixamorig:LeftForeArm'][0], ctx.person.joints['mixamorig:LeftHand'][0]
    axis = (b - a) / np.linalg.norm(b - a)
    n = np.array((0, 0, 1.0)) - axis * axis[2]
    n /= np.linalg.norm(n)
    c = b - axis * 0.085
    p, _ = ctx.hit(c + n * 0.1, -n, 0.12)
    c = (p if p is not None else c + n * 0.035) + n * 0.006
    x = np.cross(axis, n)
    body = box('watch', (0.040, 0.046, 0.014), mat=ctx.polymer, bev=0.005, seg=3)
    ring = bl.cylinder('watch_bezel', 0.0185, 0.004, (0, 0, 0), 'Z', ctx.metal, 32, 0.001)
    face = bl.cylinder('watch_face', 0.0155, 0.0015, (0, 0, 0), 'Z', ctx.glass, 32)
    body.rotation_euler = ring.rotation_euler = face.rotation_euler = _euler(np.column_stack([x, axis, n]))
    body.location, ring.location, face.location = c, c + n * 0.0075, c + n * 0.0098
    buttons = []
    for t in (-0.012, 0.0, 0.012):
        o = box('watch_button', (0.005, 0.006, 0.005), mat=ctx.metal, bev=0.0015)
        o.location = c + x * 0.022 + axis * t
        buttons.append(o)
    strap = band_axis(ctx, 'watch_strap', c - n * 0.006, axis, 0.022, ctx.web)
    rigid_all(ctx, [body, ring, face, strap, *buttons], 'LeftForeArm')


def band_axis(ctx, name, at, axis, width, mat):
    n = np.array((0, 0, 1.0)) - axis * axis[2]
    n /= np.linalg.norm(n)
    x = np.cross(axis, n)
    centre = at - n * 0.036
    ang = np.linspace(0, 2 * math.pi, 37)
    gi, go = [], []
    for dz in (-width / 2, width / 2):
        ri, ro = [], []
        for t in ang:
            d = n * math.cos(t) + x * math.sin(t)
            p, _ = ctx.hit(centre + axis * dz + d * 0.08, -d, 0.08)
            r = np.linalg.norm(p - (centre + axis * dz)) if p is not None else 0.035
            r = min(max(r, 0.026), 0.05) + 0.002
            ri.append(centre + axis * dz + d * r)
            ro.append(centre + axis * dz + d * (r + 0.004))
        gi.append(ri)
        go.append(ro)
    o = slab(name, np.array(gi), np.array(go), mat, 0.001)
    ctx.stitch(o, *inset_lines(np.array(go), 0.003)[:2])
    return o


def helmet(ctx, head):
    eye = ctx.eye
    skull = head[head[:, 2] > eye[2] + 0.02]
    lo, hi = skull.min(0), skull.max(0)
    c = np.array((0, (lo[1] + hi[1]) / 2, eye[2] + 0.02))
    rx, ry, rz = (hi[0] - lo[0]) / 2 + 0.019, (hi[1] - lo[1]) / 2 + 0.019, hi[2] - c[2] + 0.022
    n_a, n_t = 56, 18
    az = np.linspace(-math.pi, math.pi, n_a + 1)

    def rim(a):
        """Height of the lower edge relative to the eyes: brow, high over the ears, lower behind."""
        return float(np.interp(abs(a), [0, 0.6, 1.15, 1.55, 2.0, 2.45, math.pi], [0.040, 0.036, 0.016, 0.024, -0.006, -0.040, -0.048]))

    def point(a, t, scale=1.0):
        z0 = eye[2] + rim(a) - c[2]
        phi0 = math.asin(max(-0.9, min(0.9, z0 / rz)))
        phi = phi0 + (math.pi / 2 - phi0) * t
        # a little fuller than an ellipsoid, like a real shell
        cp, sp = math.cos(phi), math.sin(phi)
        k = (abs(cp) ** 2.4 + abs(sp) ** 2.4) ** (-1 / 2.4)
        return c + np.array((math.sin(a) * cp * rx * k, -math.cos(a) * cp * ry * k, sp * rz * k)) * scale

    def off(a, t, extra):
        p = point(a, t)
        return c + (p - c) * (1 + extra / np.linalg.norm(p - c))

    def follow(name, angs, ts, inner, thick, mat, bev=0.0015, sew=None):
        g_i = np.array([[off(a, t, inner) for a in angs] for t in ts])
        g_o = np.array([[off(a, t, inner + thick) for a in angs] for t in ts])
        o = slab(name, g_i, g_o, mat, bev)
        if sew:
            ctx.stitch(o, *inset_lines(g_o, sew))
        return o

    def bumps(a, t):
        """The slack in a fabric cover."""
        p = point(a, t)
        return (mnoise.noise(Vector(tuple(p * 34))) * 0.0022 + mnoise.noise(Vector(tuple(p * 95))) * 0.0009) * min(1.0, (1 - t) * 4)

    g_in = np.array([[off(a, t, -0.008) for a in az] for t in np.linspace(0, 0.985, n_t)])
    g_out = np.array([[off(a, t, 0.001 + bumps(a, t)) for a in az] for t in np.linspace(0, 0.985, n_t)])
    shell = slab('helmet', g_in, g_out, ctx.cover, 0.002)
    cap = g_out[-1]
    top = c + np.array((0, 0, rz + 0.002))
    cap_o = bl.mesh('helmet_top', np.vstack([cap[:-1], top]), [(i, (i + 1) % n_a, n_a) for i in range(n_a)], ctx.cover)
    parts = [shell, cap_o]
    # panel seams of the cover
    for sx in (-1, 1):
        ctx.stitch(shell, [off(sx * a, t, 0.0025) for a, t in zip([0.35, 0.5, 0.75, 1.1, 1.55, 2.0, 2.4, 2.65, 2.8], [0.95, 0.82, 0.72, 0.66, 0.64, 0.66, 0.70, 0.80, 0.94])])
    ctx.stitch(shell, [off(a, 0.11, 0.0022) for a in az])
    ctx.stitch(cap_o, [off(0, t, 0.003) for t in (0.86, 0.985)], [off(math.pi, t, 0.003) for t in (0.86, 0.985)])
    # rubber trim round the edge
    parts.append(tube('helmet_rim', [off(a, 0.004, -0.001) for a in az], 0.0058, ctx.pad, 8))
    for sx in (-1, 1):
        # side rail: a plate with a raised spine and teeth, screwed to the shell at both ends
        parts.append(follow('rail', np.linspace(0.80, 2.22, 16) * sx, (0.14, 0.31), 0.001, 0.0065, ctx.polymer, 0.0022))
        parts.append(follow('rail_spine', np.linspace(0.92, 2.10, 12) * sx, (0.20, 0.25), 0.0075, 0.0035, ctx.pad, 0.0012))
        for a in np.linspace(1.02, 2.00, 6):
            parts.append(box('rail_lug', (0.012, 0.007, 0.007), tuple(off(a * sx, 0.306, 0.007)), ctx.polymer, 0.0014, 1, rot=(0, 0, a * sx + math.pi / 2)))
        for a in (0.86, 2.15):
            p = off(a * sx, 0.225, 0.0085)
            o = bl.cylinder('rail_screw', 0.0055, 0.004, (0, 0, 0), 'Z', ctx.metal, 14, 0.001)
            o.rotation_euler = Vector(tuple(map(float, p - c))).to_track_quat('Z', 'Y').to_euler()
            o.location = p
            parts.append(o)
        # loop fields on the sides and the elastic cords that run over the top
        parts.append(follow('velcro_side', np.linspace(1.15, 1.95, 9) * sx, (0.43, 0.52, 0.61), 0.0012, 0.0028, ctx.velcro, 0.001, 0.004))
        cord = [off(sx * a, t, 0.0062) for a, t in ((0.22, 0.38), (0.55, 0.52), (1.0, 0.66), (1.55, 0.74), (2.2, 0.68), (2.7, 0.52), (2.95, 0.38))]
        parts.append(tube('helmet_bungee', resample(cord, 22), 0.0026, ctx.cord, 6))
        for a, t in ((1.0, 0.66), (2.2, 0.68)):
            parts.append(box('cord_keeper', (0.013, 0.017, 0.006), tuple(off(sx * a, t, 0.005)), ctx.web, 0.002, 1))
    parts.append(follow('velcro_top', np.linspace(-0.6, 0.6, 7), (0.80, 0.88, 0.95), 0.0015, 0.003, ctx.velcro, 0.001, 0.004))
    parts.append(follow('velcro_back', np.linspace(math.pi - 0.40, math.pi + 0.40, 7), (0.45, 0.55, 0.65), 0.0015, 0.003, ctx.velcro, 0.001, 0.004))
    parts.append(follow('counterweight', np.linspace(math.pi - 0.55, math.pi + 0.55, 9), (0.07, 0.16, 0.26, 0.34), 0.001, 0.022, ctx.pouch, 0.007, 0.005))
    # front mount: plate, shoe rails, latch and screws
    f = off(0, 0.22, 0.005)
    tilt = (math.radians(-18), 0, 0)
    R = np.array(Matrix.Rotation(tilt[0], 3, 'X'))

    def at(x, y, z):
        return tuple(f + R @ np.array((x, y, z)))
    parts.append(box('shroud', (0.052, 0.009, 0.050), at(0, -0.001, 0), ctx.polymer, 0.004, 2, rot=tilt))
    for sx in (-1, 1):
        parts.append(box('shroud_rail', (0.008, 0.009, 0.036), at(sx * 0.0135, -0.008, 0.002), ctx.polymer, 0.0022, rot=tilt))
        for k in (0.017, -0.017):
            parts.append(bl.cylinder('screw', 0.0036, 0.004, at(sx * 0.021, -0.006, k), 'Y', ctx.metal, 12, 0.0008))
    parts.append(box('shroud_latch', (0.018, 0.007, 0.012), at(0, -0.008, -0.010), ctx.tan, 0.002, rot=tilt))
    parts.append(box('shroud_stop', (0.035, 0.010, 0.006), at(0, -0.006, 0.022), ctx.polymer, 0.0018, rot=tilt))
    parts.append(tube('nvg_cord', resample([at(0, -0.006, 0.024), tuple(off(0, 0.45, 0.009)), tuple(off(0.12, 0.62, 0.008))], 10), 0.0024, ctx.cord, 6))
    # chin strap: two legs down each cheek meeting at a cup
    chin_z = eye[2] - 0.118
    chin, _ = ctx.hit((0, -0.5, chin_z), (0, 1, 0))
    chin = chin if chin is not None else np.array((0, -0.09, chin_z))
    under = chin + np.array((0, 0.014, -0.008))

    def on_face(p):
        axis = np.array((0, c[1] + 0.005, p[2]))
        d = p - axis
        d /= np.linalg.norm(d)
        h, _ = ctx.hit(axis + d * 0.2, -d, 0.2)
        return p if h is None else h + d * 0.0045

    for sx in (-1, 1):
        joint = np.array((sx * 0.066, c[1] - 0.005, eye[2] - 0.058))
        for a_top in (1.02, 2.05):
            start = c + (point(a_top * sx, 0.03) - c) * 0.99
            pts = [start + (joint - start) * t for t in np.linspace(0, 1, 9)]
            pts = [pts[0]] + [on_face(p) for p in pts[1:]]
            parts.append(ribbon(ctx, 'chinstrap', pts, (0, 1, 0), 0.017, 0.0028, ctx.web))
        end = under + np.array((sx * 0.022, 0.008, 0))
        pts = [on_face(joint + (end - joint) * t) for t in np.linspace(0, 1, 11)]
        parts.append(ribbon(ctx, 'chinstrap', pts, (0, 0.35, 1), 0.018, 0.003, ctx.web))
        j = on_face(joint)
        parts.append(box('strap_clip', (0.009, 0.024, 0.026), tuple(j), ctx.polymer, 0.003))
        parts.append(box('strap_clip_bar', (0.012, 0.006, 0.020), tuple(j + (sx * 0.002, 0, 0)), ctx.tan, 0.0015, 1))
    p = on_face(np.array((0.058, c[1] - 0.030, eye[2] - 0.088)))
    parts += buckle(ctx, 'chin_buckle', 0.018, 0.028, 0.007, p + (0.002, -0.001, 0), ctx.tan)
    cup = [on_face(under + np.array((x, 0.008 * abs(x) / 0.025, 0))) for x in np.linspace(-0.026, 0.026, 9)]
    parts.append(ribbon(ctx, 'chincup', cup, (0, 0.5, 1), 0.028, 0.004, ctx.pad, 0.0012))
    rigid_all(ctx, parts, 'Head')


# ---------------------------------------------------------------- baking
def _soup(ctx):
    """Every kit triangle with its own corners, plus the atlas island each belongs to."""
    pos, nrm, plane, convex, part, island, where = [], [], [], [], [], [], []
    for pid, (o, R) in enumerate(ctx.kit):
        me = o.data
        me.calc_loop_triangles()
        co = np.array([v.co for v in me.vertices])
        vn = np.array([v.normal for v in me.vertices])
        # how sharply the surface turns outwards at each vertex: where paint and nap rub off
        curve, cnt = np.zeros(len(co)), np.zeros(len(co))
        ed = np.array([e.vertices for e in me.edges])
        d = co[ed[:, 0]] - co[ed[:, 1]]
        length = np.linalg.norm(d, axis=1) + 1e-6
        k = ((vn[ed[:, 0]] * d).sum(1)) / length, -((vn[ed[:, 1]] * d).sum(1)) / length
        for side in (0, 1):
            np.add.at(curve, ed[:, side], k[side])
            np.add.at(cnt, ed[:, side], 1)
        curve /= np.maximum(cnt, 1)
        cn = np.array([c.vector for c in me.corner_normals])
        for t in me.loop_triangles:
            vi, li = list(t.vertices), list(t.loops)
            n = np.array(me.polygons[t.polygon_index].normal)
            local = n @ R
            ax = int(np.argmax(np.abs(local)))
            other = [(1, 2), (0, 2), (0, 1)][ax]
            pos.append(co[vi])
            nrm.append(cn[li])
            plane.append((co[vi] @ R)[:, other])
            convex.append(curve[vi])
            part.append(pid)
            island.append((pid, ax * 2 + int(local[ax] > 0)))
            where.append((pid, li))
    return (np.array(pos), np.array(nrm), np.array(plane), np.array(convex), np.array(part), island, where)


def _visibility(bvh, pos, island):
    """How much atlas each island deserves: faces pressed against something need almost none."""
    keys = {}
    for i, k in enumerate(island):
        keys.setdefault(k, []).append(i)
    weight = np.ones(len(island))
    for ids in keys.values():
        picks = ids[::max(1, len(ids) // 24)]
        open_ = 0
        for i in picks:
            a, b, c = pos[i]
            n = np.cross(b - a, c - a)
            n /= np.linalg.norm(n) + 1e-12
            mid = (a + b + c) / 3 + n * 0.001
            open_ += bvh.ray_cast(Vector(tuple(map(float, mid))), Vector(tuple(map(float, n))), 0.012)[3] is None
        weight[ids] = 0.22 + 0.78 * min(1.0, open_ / len(picks) * 1.6)
    return weight


def _pack(plane, island, size, weight, pad=4, cap=4200.0):
    """Shelf-pack the islands at one texel density. Returns uv (tris, 3, 2) and texels per metre."""
    keys = {}
    for i, k in enumerate(island):
        keys.setdefault(k, []).append(i)
    boxes = []
    for k, ids in keys.items():
        p = plane[ids].reshape(-1, 2) * weight[ids[0]]
        lo, ext = p.min(0), p.max(0) - p.min(0)
        turn = ext[1] > ext[0]
        boxes.append((ids, lo, turn, ext[::-1] if turn else ext))
    boxes.sort(key=lambda b: -b[3][1])

    def shelves(s):
        x = y = row = 0
        spots = []
        for ids, lo, turn, ext in boxes:
            w, h = int(math.ceil(ext[0] * s)) + pad * 2, int(math.ceil(ext[1] * s)) + pad * 2
            if x + w > size:
                x, y, row = 0, y + row, 0
            if w > size:
                return None, size * 2
            spots.append((x, y))
            x, row = x + w, max(row, h)
        return spots, y + row

    lo_s, hi_s = 50.0, cap
    for _ in range(30):
        mid = (lo_s + hi_s) / 2
        if shelves(mid)[1] <= size:
            lo_s = mid
        else:
            hi_s = mid
    spots, _ = shelves(lo_s)
    uv = np.zeros((len(island), 3, 2))
    for (ids, lo, turn, ext), (x, y) in zip(boxes, spots):
        p = plane[ids] * weight[ids[0]] - lo
        if turn:
            p = p[..., ::-1]
        uv[ids] = (p * lo_s + (x + pad, y + pad)) / size
    return uv, lo_s


def _raster(uv, size):
    """Which triangle and barycentric weights each texel gets (-1 where empty)."""
    tid = np.full((size, size), -1, np.int64)
    bary = np.zeros((size, size, 3), np.float32)
    P = uv * size - 0.5
    for i, (a, b, c) in enumerate(P):
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            continue
        x0, x1 = max(int(min(a[0], b[0], c[0])) - 1, 0), min(int(max(a[0], b[0], c[0])) + 2, size - 1)
        y0, y1 = max(int(min(a[1], b[1], c[1])) - 1, 0), min(int(max(a[1], b[1], c[1])) + 2, size - 1)
        x = np.arange(x0, x1 + 1)
        y = np.arange(y0, y1 + 1)[:, None]
        w0 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
        w1 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
        w2 = 1 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not inside.any():
            continue
        yy, xx = np.nonzero(inside)
        tid[yy + y0, xx + x0] = i
        bary[yy + y0, xx + x0] = np.stack([w0[inside], w1[inside], w2[inside]], 1)
    for _ in range(5):  # bleed into the gutters so mip levels stay clean
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            grow = (np.roll(tid, s, ax) >= 0) & (tid < 0)
            tid[grow] = np.roll(tid, s, ax)[grow]
            bary[grow] = np.roll(bary, s, ax)[grow]
    return tid, bary


def _occlusion(bvh, P, N, mask, far, rays=12):
    """Contact shade: the share of a hemisphere blocked within `far` metres."""
    out = np.ones(mask.shape, np.float32)
    dirs = []
    for i in range(rays):
        z = 0.25 + 0.75 * (i + 0.5) / rays
        a = i * 2.39996
        dirs.append((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))
    for y, x in zip(*np.nonzero(mask)):
        n = Vector(tuple(map(float, N[y, x])))
        t = n.orthogonal().normalized()
        b = n.cross(t)
        o = Vector(tuple(map(float, P[y, x]))) + n * 0.0016
        hit = 0.0
        for dx, dy, dz in dirs:
            d = bvh.ray_cast(o, t * dx + b * dy + n * dz, far)[3]
            if d is not None:
                hit += 1 - 0.6 * d / far
        out[y, x] = 1 - hit / rays
    return out


def _resize(a, size):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((size, size), Image.BILINEAR), np.float32)


def _seg_distance(P, lines, reach=0.006):
    """Distance from points to the nearest polyline, and how far along it that is."""
    best = np.full(len(P), 1.0, np.float32)
    along = np.zeros(len(P), np.float32)
    for line in lines:
        start = 0.0
        for a, b in zip(line[:-1], line[1:]):
            ab = b - a
            L = float(np.linalg.norm(ab))
            if L < 1e-6:
                continue
            near = np.nonzero(((P >= np.minimum(a, b) - reach) & (P <= np.maximum(a, b) + reach)).all(1))[0]
            if len(near):
                q = P[near] - a
                t = np.clip(q @ ab / (L * L), 0, 1)
                d = np.linalg.norm(q - t[:, None] * ab, axis=1)
                better = d < best[near]
                best[near[better]] = d[better]
                along[near[better]] = start + t[better] * L
            start += L
    return best, along


def _noise2(u, v, scale, seed):
    return tex.noise3(np.stack([u, v, np.zeros_like(u)], -1), scale, seed)


def bake_kit(ctx, size):
    pos, nrm, plane, convex, part, island, where = _soup(ctx)
    bverts = list(ctx.shell_geo[0]) + list(pos.reshape(-1, 3))
    faces = [tuple(f) for f in ctx.shell_geo[1]]
    base = len(ctx.shell_geo[0])
    faces += [(base + i * 3, base + i * 3 + 1, base + i * 3 + 2) for i in range(len(pos))]
    bvh = bl.bvh(bverts, faces)
    uv, density = _pack(plane, island, size, _visibility(bvh, pos, island))
    tid, bary = _raster(uv, size)
    mask = tid >= 0
    t, w = tid[mask], bary[mask]
    w = w / w.sum(1, keepdims=True)
    interp = lambda a: (a[t] * w[..., None]).sum(1) if a.ndim == 3 else (a[t] * w).sum(1)
    P = interp(pos).astype(np.float32)
    N = interp(nrm).astype(np.float32)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
    UV = interp(plane).astype(np.float32)   # metres in the plane each island was projected on
    bump = interp(convex).astype(np.float32)
    pid = part[t]
    names = list(KINDS)
    kind_of = np.array([names.index(o.data.materials[0].name.split('_', 1)[1].split('.')[0]) for o, _ in ctx.kit])
    kind = kind_of[pid]

    # contact shade, at a quarter of the resolution
    full_p = np.zeros((size, size, 3), np.float32)
    full_n = np.zeros((size, size, 3), np.float32)
    full_p[mask], full_n[mask] = P, N
    step = max(1, size // 512)
    ao = _occlusion(bvh, full_p[::step, ::step], full_n[::step, ::step], mask[::step, ::step], 0.045)
    ao = _resize(ao, size)[mask]

    u, v = UV[:, 0], UV[:, 1]
    col = np.zeros((len(t), 3), np.float32)
    rough = np.zeros(len(t), np.float32)
    metal = np.zeros(len(t), np.float32)
    height = np.zeros(len(t), np.float32)   # millimetres
    for i, k in enumerate(names):
        c, r, m = KINDS[k]
        col[kind == i], rough[kind == i], metal[kind == i] = c, r, m
    is_ = lambda *k: np.isin(kind, [names.index(n) for n in k])

    fabric = is_(*FABRIC)
    cover = is_('cover')
    if cover.any():
        col[cover] = camo.colour(P[cover]) * 1.16
    # weave: a basket of 2.4 mm tows, ripstop on the cover, tight ribs on webbing, fuzz on loop fields
    cell = 0.0026
    basket = np.where((np.floor(u / cell) + np.floor(v / cell)) % 2 == 0, np.abs(np.sin(u / cell * math.pi)), np.abs(np.sin(v / cell * math.pi)))
    grain = _noise2(u, v, 900, 41)
    woven = is_('carrier', 'pouch', 'pack')
    height[woven] += (basket * 0.28 + grain * 0.22)[woven]
    col[woven] *= (0.86 + 0.20 * basket + 0.14 * (grain - 0.5))[woven, None]
    web = is_('web')
    rib = np.abs(np.sin(v * math.pi / 0.0030))
    height[web] += (rib * 0.35 + grain * 0.12)[web]
    col[web] *= (0.84 + 0.24 * rib)[web, None]
    if cover.any():
        rip = np.maximum(tex.smooth(0.8, 1.0, np.abs(np.cos(u * math.pi / 0.007))), tex.smooth(0.8, 1.0, np.abs(np.cos(v * math.pi / 0.007))))
        height[cover] += (rip * 0.20 + grain * 0.28 + basket * 0.12)[cover]
        col[cover] *= (0.93 + 0.08 * rip + 0.16 * (grain - 0.5))[cover, None]
    fuzz = is_('velcro')
    f1 = _noise2(u, v, 700, 43)
    height[fuzz] += f1[fuzz] * 0.8
    col[fuzz] *= (0.7 + 0.6 * f1)[fuzz, None]
    # slack and creases in anything soft
    crease = 1 - np.abs(2 * tex.fbm(P * np.array((1.0, 1.0, 2.4), np.float32), 34, 3, 44) - 1)
    soft = is_('carrier', 'pouch', 'pack', 'cover')
    height[soft] += (crease ** 3 * 1.7 + tex.fbm(P, 75, 3, 45) * 0.8)[soft]
    col[soft] *= (0.95 + 0.10 * crease ** 3)[soft, None]
    # sun fading in broad patches, and each part its own dye lot
    fade = tex.fbm(P, 11, 4, 46)
    col[fabric] *= (0.80 + 0.40 * fade)[fabric, None]
    lot = np.random.RandomState(5).uniform(0.90, 1.10, len(ctx.kit)).astype(np.float32)
    col[~cover] *= lot[pid[~cover], None]

    # stitching
    dist = np.full(len(t), 1.0, np.float32)
    run = np.zeros(len(t), np.float32)
    order = np.argsort(pid, kind='stable')
    ends = np.searchsorted(pid[order], np.arange(len(ctx.kit) + 1))
    for n, (o, _) in enumerate(ctx.kit):
        lines = ctx.lines.get(o.name)
        ids = order[ends[n]:ends[n + 1]]
        if lines and len(ids):
            dist[ids], run[ids] = _seg_distance(P[ids], lines)
    px = 1.0 / density
    groove = np.exp(-(dist / 0.0022) ** 2)
    dash = (run % 0.0048) < 0.0036
    thread = tex.smooth(max(0.0009, px) + px * 0.4, max(0.0009, px) - px * 0.4, dist) * dash
    col *= (1 - 0.34 * groove)[:, None]
    lum = col.mean(1, keepdims=True)
    col = tex.mix(col, np.clip(col * 1.9 + 0.055, 0, 0.62), thread)
    height += -0.9 * groove + 0.75 * thread
    # puckering between stitches
    height += np.exp(-((dist - 0.0038) / 0.0016) ** 2) * 0.35 * np.sin(run * 1300)

    # wear on edges that stick out: paler nap on cloth, bright scuffs on hard parts
    edge = tex.smooth(0.10, 0.42, bump) * tex.smooth(0.34, 0.62, tex.fbm(P, 130, 3, 47))
    col[fabric] = tex.mix(col[fabric], np.clip(col[fabric] * 1.55 + 0.045, 0, 1), edge[fabric] * 0.8)
    hard = is_('polymer', 'metal', 'pad', 'tan')
    edge[hard] *= 0.7
    scr = tex.smooth(0.70, 0.78, tex.noise3(P * np.array((1.0, 1.0, 6.0), np.float32), 190, 48))
    wear = np.clip(edge + scr * 0.5, 0, 1)
    col[hard] = tex.mix(col[hard], np.clip(col[hard] * 1.8 + 0.05, 0, 1), wear[hard] * 0.6)
    rough[hard] = rough[hard] - wear[hard] * 0.14 + (tex.fbm(P, 90, 3, 49)[hard] - 0.5) * 0.25
    pebble = tex.noise3(P, 700, 50)
    height[hard] += pebble[hard] * 0.12 - scr[hard] * 0.15

    # dirt packed into corners, dust settled on top, mud from the ground up
    glass = is_('glass')
    crevice = tex.smooth(0.92, 0.55, ao)
    col = tex.mix(col, np.array((0.13, 0.10, 0.065), np.float32), crevice * 0.35 * ~glass)
    speck = tex.fbm(P, 48, 4, 51)
    dust = tex.smooth(0.15, 0.85, N[:, 2]) * tex.smooth(0.30, 0.68, tex.fbm(P, 17, 4, 52)) * 0.55
    dust += tex.smooth(0.66, 0.82, speck) * 0.35
    low = tex.smooth(1.02, 0.45, P[:, 2])
    mud = np.clip(low * tex.smooth(0.42, 0.66, tex.fbm(P, 26, 4, 53)) + tex.smooth(0.64, 0.76, tex.fbm(P, 9, 5, 54)) * 0.45, 0, 0.85)
    dust = np.clip(dust, 0, 0.75) * ~glass
    mud = mud * ~glass
    col = tex.mix(col, np.array((0.50, 0.43, 0.31), np.float32), dust * 0.65)
    col = tex.mix(col, np.array((0.25, 0.18, 0.105), np.float32), mud * 0.8)
    rough = rough + dust * 0.3 + mud * 0.1
    metal = metal * (1 - mud)
    col *= (0.42 + 0.58 * ao)[:, None]
    col *= (0.95 + 0.10 * tex.noise3(P, 520, 55))[:, None]

    def atlas(values, fill):
        out = np.zeros((size, size) + values.shape[1:], np.float32)
        out[:] = fill
        out[mask] = values
        return out
    stem = ctx.person.name
    d, n, r = ctx.tmp / f'{stem}_kit.jpg', ctx.tmp / f'{stem}_kit_n.jpg', ctx.tmp / f'{stem}_kit_orm.jpg'
    tex.save(d, atlas(np.clip(col, 0, 1), 0.2), 91)
    tex.save(n, tex.normal_map(atlas(height.astype(np.float32), 0.0), density / 1000 * 0.9), 92)
    tex.save(r, np.dstack([atlas(ao, 1.0), atlas(np.clip(rough, 0.04, 1), 0.8), atlas(metal, 0.0)]), 88)
    return uv, where, (d, n, r), bvh, density


def _kit_material(name, maps):
    d, n, r = maps
    m = bl.material(name, tex=d, nrm=n, double=True)
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bl.image(r, False)
    s = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(t.outputs['Color'], s.inputs['Color'])
    nt.links.new(s.outputs['Green'], b.inputs['Roughness'])
    nt.links.new(s.outputs['Blue'], b.inputs['Metallic'])
    return m


def finish_kit(ctx):
    """Join the kit, bake its atlas, then crease the uniform under and around it."""
    name = ctx.person.name
    arms = name == 'arms'
    uv, where, maps, bvh, density = bake_kit(ctx, 2048)
    layers = {}
    for o, _ in ctx.kit:
        me = o.data
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        layers[o.name] = np.zeros((len(me.loops), 2), np.float32)
    for tri, (pid, loops) in enumerate(where):
        layers[ctx.kit[pid][0].name][loops] = uv[tri]
    mat = _kit_material(f'{name}_kit', maps)
    objs = []
    for o, _ in ctx.kit:
        data = layers[o.name].copy()
        data[:, 1] = 1 - data[:, 1]
        o.data.uv_layers.new(name='UVMap').data.foreach_set('uv', data.ravel())
        o.data.materials.clear()
        o.data.materials.append(mat)
        objs.append(o)
    kit = bl.join(objs, f'{name}_kit')
    tris = sum(len(p.vertices) - 2 for p in kit.data.polygons)
    print(f'{name}: kit {tris} triangles, atlas at {density:.0f} texels per metre')
    cloth = bpy.data.objects.get(f'{name}_uniform')
    if cloth:
        crease_uniform(ctx, cloth, bvh, subdivide=not arms)
    counts = sorted(((sum(len(p.vertices) - 2 for p in o.data.polygons), o.name) for o in bpy.data.objects if o.type == 'MESH'), reverse=True)
    print(counts)
    print(f'{name}: total {sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)} triangles')


# ---------------------------------------------------------------- cloth folds
def _folds(ctx, P):
    """Height of the folds in the uniform at rest-space points (n, 3), in metres."""
    J = ctx.person.joints
    P = np.asarray(P, np.float32)
    h = np.zeros(len(P), np.float32)
    wob = tex.fbm(P, 14, 3, 61) - 0.5
    spots = []
    for S in ('Left', 'Right'):
        for bone, child, reach, step, amp in (('ForeArm', 'Hand', 0.085, 0.034, 0.0050), ('Leg', 'Foot', 0.095, 0.042, 0.0050),
                                              ('Arm', 'ForeArm', 0.090, 0.045, 0.0032), ('Foot', 'Leg', 0.11, 0.036, 0.0058),
                                              ('UpLeg', 'Leg', 0.12, 0.052, 0.0036), ('Hand', 'ForeArm', 0.075, 0.026, 0.0026)):
            a = np.asarray(J[f'mixamorig:{S}{bone}'][0], np.float32)
            b = np.asarray(J[f'mixamorig:{S}{child}'][0], np.float32)
            spots.append((a, (b - a) / np.linalg.norm(b - a), reach, step, amp))
    a = np.asarray(J['mixamorig:Spine'][0], np.float32)
    spots.append((a, np.array((0, 0, 1), np.float32), 0.14, 0.050, 0.0042))
    for i, (a, axis, reach, step, amp) in enumerate(spots):
        q = P - a
        w = np.exp(-(np.linalg.norm(q, axis=1) / reach) ** 2)
        if w.max() < 0.01:
            continue
        side = np.cross(axis, (0.3, 1.0, 0.1))
        side /= np.linalg.norm(side)
        phase = (q @ axis + (q @ side) * 0.35 + wob * 0.055) / step * 2 * math.pi + i * 1.7
        ridge = (0.5 + 0.5 * np.sin(phase)) ** 2.5 - 0.3   # narrow ridges, broad troughs
        h += w * ridge * amp * 1.45 * (0.55 + 0.9 * tex.noise3(P, 22, 70 + i))
    if ctx.person.name == 'arms':
        h = h * 0.5 + _sleeve_folds(ctx, P)
    return h


def _sleeve(J, S, P):
    """Metres down the forearm from the elbow, angle round it, and how much a point belongs to this arm."""
    a, b = (np.asarray(J[f'mixamorig:{S}{k}'][0], np.float32) for k in ('ForeArm', 'Hand'))
    length = np.linalg.norm(b - a)
    axis = (b - a) / length
    q = P - a
    s = q @ axis
    radial = q - s[:, None] * axis
    u = np.cross(axis, (0, 0, 1.0))
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    own = tex.smooth(0.13, 0.08, np.linalg.norm(radial, axis=1))
    return s, np.arctan2(radial @ v, radial @ u), length, own


def _sleeve_folds(ctx, P):
    """The folds a soldier's sleeve really has: bunched at the elbow, stacked above the cuff, twisting between."""
    h = np.zeros(len(P), np.float32)
    wob = (tex.fbm(P, 18, 3, 81) - 0.5).astype(np.float32)
    slow = tex.noise3(P, 13, 82)
    ridge = lambda phase: (0.5 + 0.5 * np.cos(phase)) ** 3 - 0.31
    for i, S in enumerate(('Left', 'Right')):
        s, th, length, own = _sleeve(ctx.person.joints, S, P)
        own = own * tex.smooth(length - 0.055, length - 0.095, s)
        elbow = np.exp(-(s / 0.13) ** 2)
        h += own * elbow * ridge((s + 0.016 * np.sin(th * 2 + i) + wob * 0.05) / 0.048 * 2 * math.pi) * 0.015
        stack = np.exp(-((s - (length - 0.105)) / 0.045) ** 2)
        h += own * stack * ridge((s + 0.010 * np.sin(th + 2 * i) + wob * 0.035) / 0.036 * 2 * math.pi) * 0.012
        mid = tex.smooth(0.0, 0.08, s) * tex.smooth(length - 0.07, length - 0.13, s)
        h += own * mid * ridge(th * 2 + s * 18 + wob * 6 + i) * 0.004 * (0.4 + 1.2 * slow)
        upper = np.exp(-((s + 0.14) / 0.09) ** 2)
        own = own * tex.smooth(length - 0.06, length - 0.10, s)
        h += own * upper * ridge((s + 0.022 * np.sin(th + i) + wob * 0.06) / 0.055 * 2 * math.pi) * 0.008
    return h.astype(np.float32)


def crease_uniform(ctx, cloth, kit_bvh, subdivide=True):
    me = cloth.data
    arms = ctx.person.name == 'arms'
    if arms:  # fine enough to hold a fold; and shade it by the gear only, not by the cloth's own old surface
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.017], cuts=1, use_grid_fill=True)
        bm.to_mesh(me)
        bm.free()
        kit = bpy.data.objects.get('arms_kit') or bpy.data.objects[f'{ctx.person.name}_kit']
        kit.data.calc_loop_triangles()
        kit_bvh = bl.bvh([v.co for v in kit.data.vertices], [list(t.vertices) for t in kit.data.loop_triangles])
    if subdivide:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.028], cuts=1, use_grid_fill=True)
        bm.to_mesh(me)
        bm.free()
    co = np.array([v.co for v in me.vertices])
    vn = np.array([v.normal for v in me.vertices])
    _, inv = np.unique(np.round(co * 1e5).astype(np.int64), axis=0, return_inverse=True)
    acc = np.zeros((inv.max() + 1, 3))
    np.add.at(acc, inv.ravel(), vn)
    vn = acc[inv.ravel()]
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-9
    push = _folds(ctx, co) + (tex.fbm(co.astype(np.float32), 26, 3, 62) - 0.5) * 0.009
    for i, c in enumerate(co):  # never push the cloth out through the gear lying on it
        near = kit_bvh.find_nearest(Vector(tuple(c)), 0.03)
        if near[0] is not None:
            hit = kit_bvh.ray_cast(Vector(tuple(c + vn[i] * 0.0008)), Vector(tuple(vn[i])), 0.02)
            if hit[0] is not None:
                push[i] = min(max(push[i], -0.0012), 0.0)
    me.vertices.foreach_set('co', (co + vn * push[:, None]).astype(np.float32).ravel())
    me.update()

    mat = me.materials[0]
    nt = mat.node_tree
    nodes = [n for n in nt.nodes if n.type == 'TEX_IMAGE']
    col_node = next(n for n in nodes if n.image.colorspace_settings.name == 'sRGB')
    nrm_node = next(n for n in nodes if n.image.colorspace_settings.name != 'sRGB')
    col = tex.load(bpy.path.abspath(col_node.image.filepath))[..., :3]
    size = col.shape[0]
    nrm = tex.load(bpy.path.abspath(nrm_node.image.filepath), size)[..., :3] * 2 - 1

    me.calc_loop_triangles()
    co = np.array([v.co for v in me.vertices])
    vn = np.array([v.normal for v in me.vertices])
    layer = me.uv_layers[0].data
    pos = np.array([co[list(t.vertices)] for t in me.loop_triangles])
    nor = np.array([vn[list(t.vertices)] for t in me.loop_triangles])
    uv = np.array([[layer[i].uv for i in t.loops] for t in me.loop_triangles], float)
    uv[..., 1] = 1 - uv[..., 1]
    tid, bary = _raster(uv, size)
    mask = tid >= 0
    t, w = tid[mask], bary[mask]
    w = w / w.sum(1, keepdims=True)
    P = (pos[t] * w[..., None]).sum(1).astype(np.float32)
    N = (nor[t] * w[..., None]).sum(1).astype(np.float32)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
    area3 = np.linalg.norm(np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0]), axis=1).sum()
    e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    areauv = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() * size * size
    density = math.sqrt(areauv / area3)

    full_p, full_n = np.zeros((size, size, 3), np.float32), np.zeros((size, size, 3), np.float32)
    full_p[mask], full_n[mask] = P, N
    step = size // 512
    ao = _occlusion(kit_bvh, full_p[::step, ::step], full_n[::step, ::step], mask[::step, ::step], 0.040, 10)
    ao = _resize(ao, size)[mask]

    # fine folds and seams for the normal map
    fold = _folds(ctx, P)
    fine = 1 - np.abs(2 * tex.fbm(P * np.array((1.0, 1.0, 2.6), np.float32), 26, 3, 63) - 1)
    fine2 = 1 - np.abs(2 * tex.fbm(P[:, [2, 0, 1]] * np.array((1.0, 2.2, 1.0), np.float32), 40, 3, 64) - 1)
    height = fold * 1000 * 0.9 + fine ** 3 * 3.6 + fine2 ** 4 * 1.8
    q = P * np.float32(math.pi / 0.0075)
    rip = np.max(tex.smooth(0.82, 1.0, np.abs(np.cos(q))) * (1 - np.abs(N)) ** 0.5, axis=1)
    height += rip * 0.18
    if arms:  # felled seams down the sleeve, and the stitched hem of a reinforced elbow
        for S in ('Left', 'Right'):
            s, th, length, own = _sleeve(ctx.person.joints, S, P)
            for at in (1.25, -2.0):
                off = np.abs(np.angle(np.exp(1j * (th - at)))) * 0.045
                seam = own * tex.smooth(-0.22, -0.18, s) * tex.smooth(length - 0.03, length - 0.06, s)
                height += seam * (np.exp(-((off - 0.004) / 0.002) ** 2) * 1.6 - np.exp(-(off / 0.0017) ** 2) * 1.4)
                stitch = seam * np.exp(-((off - 0.0085) / 0.0011) ** 2) * ((s % 0.0075) < 0.0055)
                height -= stitch * 0.9
                col[mask] *= (1 - 0.3 * stitch - 0.25 * seam * np.exp(-(off / 0.002) ** 2))[:, None]
            patch = own * tex.smooth(0.085, 0.08, s) * tex.smooth(-0.075, -0.07, s) * tex.smooth(1.15, 1.05, np.abs(th + 1.0))
            edge = own * np.exp(-((s - 0.077) / 0.0016) ** 2) * (np.abs(th + 1.0) < 1.1)
            height += patch * 1.2 - edge * 1.0
            col[mask] *= (1 - 0.14 * patch - 0.3 * edge)[:, None]
    full_h = np.zeros((size, size), np.float32)
    full_h[mask] = height
    dn = tex.normal_map(full_h, density / 1000 * 0.75)[..., :3] * 2 - 1
    n = np.dstack([nrm[..., 0] + dn[..., 0], nrm[..., 1] + dn[..., 1], nrm[..., 2] * dn[..., 2]])
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9

    c = col[mask]
    c *= (1 + np.clip(fold * (24 if arms else 45), -0.24, 0.16) + (fine ** 3 - 0.3) * 0.14 + rip * 0.05)[:, None]
    J = ctx.person.joints
    sweat = np.zeros(len(P), np.float32)
    for key, reach in (('Neck', 0.11), ('LeftArm', 0.09), ('RightArm', 0.09), ('Spine1', 0.13)):
        a = np.asarray(J[f'mixamorig:{key}'][0], np.float32)
        sweat = np.maximum(sweat, np.exp(-(np.linalg.norm(P - a, axis=1) / reach) ** 4))
    sweat *= tex.smooth(0.34, 0.62, tex.fbm(P, 24, 4, 65))
    c *= (1 - 0.24 * sweat)[:, None]
    dust = tex.smooth(0.2, 0.9, N[:, 2]) * tex.smooth(0.34, 0.7, tex.fbm(P, 19, 4, 66)) * 0.5
    dust += tex.smooth(0.63, 0.80, tex.fbm(P, 55, 4, 67)) * 0.3
    c = tex.mix(c, np.array((0.47, 0.41, 0.30), np.float32), np.clip(dust, 0, 0.6))
    c *= (0.45 + 0.55 * ao)[:, None]
    col[mask] = np.clip(c, 0, 1)

    d, nm = ctx.tmp / f'{cloth.name}_folds.jpg', ctx.tmp / f'{cloth.name}_folds_n.jpg'
    tex.save(d, col, 91)
    tex.save(nm, n * 0.5 + 0.5, 92)
    col_node.image = bl.image(d)
    nrm_node.image = bl.image(nm, False)
