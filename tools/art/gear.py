"""Soldier kit, built by script and fitted to the body by ray casting.

Everything is authored on the rest pose and skinned, so it follows the rig.
"""
import math
import numpy as np
from mathutils import Vector
import bmesh, bpy
import tex, bl, camo

FRONT, BACK = -1, 1


# ---------------------------------------------------------------- textures
def fabric_set(tmp, name, colour, rough=0.85, wear=0.25, weave=6.0, pattern=False, seed=1, size=512):
    """A tiling woven-nylon material: albedo, normal, roughness."""
    y, x = np.mgrid[0:size, 0:size]
    u, v = x / weave * math.pi, y / weave * math.pi
    basket = np.where((np.floor(x / weave) + np.floor(y / weave)) % 2 == 0, np.abs(np.sin(u)), np.abs(np.sin(v)))
    h = basket * 0.6 + tex.tile_fbm(size, 160, 2, seed) * 0.7 + tex.tile_fbm(size, 6, 4, seed + 1) * 1.6
    mott = tex.tile_fbm(size, 5, 5, seed + 2)
    if pattern:
        col = np.broadcast_to(camo.BASE, (size, size, 3)).copy()
        for c, scale, th, s in camo.TONES:
            cells = max(2, int(scale * 0.5))
            col = tex.mix(col, c, tex.smooth(th - 0.015, th + 0.015, tex.tile_fbm(size, cells, 3, s)))
        col = col * np.asarray(colour)
    else:
        col = np.broadcast_to(np.asarray(colour, np.float32), (size, size, 3)).copy()
    col = col * (0.82 + 0.36 * mott)[..., None] * (0.88 + 0.22 * basket)[..., None]
    dust = tex.smooth(0.52, 0.8, tex.tile_fbm(size, 9, 5, seed + 3)) * wear
    col = tex.mix(col, [0.45, 0.39, 0.29], dust)
    d, n, r = tmp / f'{name}.jpg', tmp / f'{name}_n.jpg', tmp / f'{name}_r.jpg'
    tex.save(d, col, 90)
    tex.save(n, tex.normal_map(h.astype(np.float32), 1.3), 90)
    tex.save(r, np.dstack([np.clip(rough + dust * 0.3 - (mott - 0.5) * 0.2, 0, 1)] * 3), 85)
    return bl.material(name, tex=d, nrm=n, rtex=r, double=True)


def boot_texture(tmp, pos, uv, tris, src):
    img = tex.load(src, 1024)
    P, mask = tex.raster_uv(pos, uv, tris, 1024)
    lum = img[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
    col = np.array([0.36, 0.28, 0.18]) * np.clip(lum / (np.median(lum[mask]) + 1e-3), 0.45, 1.7)[..., None] ** 0.7
    col = col * (0.8 + 0.4 * tex.fbm(P, 60, 4, 4))[..., None]
    mud = tex.smooth(0.09, 0.02, P[..., 2]) * 0.6 + tex.smooth(0.55, 0.8, tex.fbm(P, 25, 4, 5)) * 0.6
    col = tex.mix(col, [0.23, 0.18, 0.12], np.clip(mud, 0, 0.85))
    out = tmp / 'boots.jpg'
    tex.save(out, col)
    return out


def glove_maps(tmp, pos, uv, tris, person):
    size = 1024
    P, mask = tex.raster_uv(pos, uv, tris, size)
    col = np.broadcast_to(np.array([0.17, 0.15, 0.11], np.float32), (size, size, 3)).copy()
    height = tex.fbm(P, 420, 3, 6) * 0.9
    # leather palm and fingertips, stitched panels
    wrist = [person.joints['mixamorig:' + s + 'Hand'][0] for s in ('Left', 'Right')]
    tips = [person.joints['mixamorig:' + s + 'Hand' + f + '3'][1] for s in ('Left', 'Right') for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky')]
    dtip = np.min([np.linalg.norm(P - t, axis=-1) for t in tips], axis=0)
    leather = tex.smooth(0.030, 0.026, dtip)
    patch = tex.smooth(0.50, 0.53, tex.fbm(P, 28, 2, 12))
    leather = np.maximum(leather, patch)
    col = tex.mix(col, [0.21, 0.15, 0.09], leather)
    stitch = np.abs(tex.fbm(P, 28, 2, 12) - 0.515) < 0.006
    col[stitch] = (0.34, 0.30, 0.22)
    height = height * (1 - leather * 0.6) - stitch * 0.8
    wear = tex.smooth(0.55, 0.78, tex.fbm(P, 70, 4, 13))
    col = tex.mix(col, [0.36, 0.30, 0.21], wear * 0.45)
    col *= (0.85 + 0.3 * tex.noise3(P, 300, 14))[..., None]
    d, n, r = tmp / 'glove.jpg', tmp / 'glove_n.jpg', tmp / 'glove_r.jpg'
    tex.save(d, col)
    tex.save(n, tex.normal_map(height.astype(np.float32), 1.5))
    tex.save(r, np.dstack([0.85 - leather * 0.25 - wear * 0.1] * 3))
    return d, n, r


# ---------------------------------------------------------------- fitting
class Ctx:
    def __init__(self, tmp, person, shell, jacket, eye, body, bj, bw):
        self.tmp, self.person, self.eye = tmp, person, eye
        self.shell = bl.bvh(*shell)
        self.jacket = jacket
        self.body = (body, bj, bw)
        self.carrier = fabric_set(tmp, 'cordura', (0.29, 0.27, 0.17), seed=3)
        self.pouch = fabric_set(tmp, 'pouch', (0.33, 0.30, 0.19), seed=13)
        self.web = fabric_set(tmp, 'webbing', (0.24, 0.22, 0.14), weave=3.5, seed=23, wear=0.15)
        self.cover = fabric_set(tmp, 'helmet_cover', (1.0, 1.0, 1.0), pattern=True, seed=33)
        self.polymer = bl.material('gear_polymer', (0.022, 0.022, 0.017), rough=0.45)
        self.metal = bl.material('gear_metal', (0.05, 0.048, 0.044), rough=0.4, metal=0.8)
        self.pad = bl.material('gear_pad', (0.03, 0.028, 0.02), rough=0.7)

    def hit(self, origin, direction, far=2.0):
        loc, normal, _, _ = self.shell.ray_cast(Vector(tuple(map(float, origin))), Vector(tuple(map(float, direction))).normalized(), far)
        return (None, None) if loc is None else (np.array(loc), np.array(normal))

    def front_y(self, x, z, side):
        p, _ = self.hit((x, side * 1.0, z), (0, -side, 0))
        return None if p is None else p[1]


def finish(o, uvscale=8.0, bev=0.0, seg=2):
    if bev:
        bl.bevel(o, bev, seg, angle=40)
    bl.cubic_uv(o, uvscale)
    return o


def slab(name, grid_in, grid_out, mat, bev=0.004, uvscale=8.0):
    """A closed shell between two vertex grids (rows, cols, 3)."""
    r, c, _ = grid_in.shape
    verts = np.vstack([grid_in.reshape(-1, 3), grid_out.reshape(-1, 3)])
    n = r * c
    faces = []
    for i in range(r - 1):
        for j in range(c - 1):
            a = i * c + j
            faces.append((a, a + 1, a + c + 1, a + c))
            faces.append((n + a + c, n + a + c + 1, n + a + 1, n + a))
    rim = [j for j in range(c)] + [i * c + c - 1 for i in range(1, r)] + [(r - 1) * c + j for j in range(c - 2, -1, -1)] + [i * c for i in range(r - 2, 0, -1)]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        faces.append((a, b, n + b, n + a)[::-1])
    o = bl.mesh(name, verts, faces, mat, smooth=True)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return finish(o, uvscale, bev)


def panel(ctx, name, side, zs, half_widths, offset, thick, mat, cx=0.0, cols=15, flat=0.7, bev=0.006):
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
    o = slab(name, inner, outer, mat, bev)
    return o, lambda x, z: side * (float(np.interp(z, zs, [np.interp(x, xs[i], out[i]) for i in range(rows)])) + offset + thick)


def band(ctx, name, z0, z1, a0, a1, offset, thick, mat, centre=(0.0, 0.015), steps=48, rows=4, max_r=0.24):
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
    return slab(name, ring(offset), ring(offset + thick), mat, 0.003)


def ribbon(name, path, side, width, thick, mat, bev=0.002):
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
    return slab(name, inner, inner + up[:, None, :] * thick, mat, bev)


def pouch(name, centre, size, mat, strap_mat, side=FRONT, puff=0.006, flap=True, seed=0.0, yaw=0.0):
    """A soft stitched pouch with a flap and pull tab."""
    w, d, h = size
    parts = []
    def soft(nm, dims, loc, m, bev, noise):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=dims, verts=bm.verts)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=7, use_grid_fill=True)
        for v in bm.verts:
            fx, fz = abs(v.co.x) / (dims[0] / 2), abs(v.co.z) / (dims[2] / 2)
            fy = v.co.y / (dims[1] / 2)
            if fy * side > 0.9:
                v.co.y += side * puff * max(0, 1 - fx ** 3) * max(0, 1 - fz ** 3)
        o = bl.from_bm(nm, bm, m)
        bl.bevel(o, bev, 3, angle=50)
        bl.displace_noise(o, noise, 38, seed)
        finish(o, 9)
        o.location = loc
        return o
    body = soft(name, (w, d, h), (0, 0, 0), mat, min(w, d) * 0.22, 0.0028)
    parts.append(body)
    if flap:
        parts.append(soft(name + '_flap', (w * 1.04, d * 1.08, h * 0.30), (0, side * 0.002, h * 0.37), mat, d * 0.16, 0.0018))
        tab = bl.box(name + '_tab', (0.016, 0.004, 0.034), (0, side * (d * 0.56 + 0.003), h * 0.18), strap_mat, 0.0015)
        parts.append(finish(tab, 12))
    lip = bl.box(name + '_hem', (w * 0.92, d * 1.02, 0.008), (0, 0, -h * 0.40), strap_mat, 0.002)
    parts.append(finish(lip, 12))
    o = bl.join(parts, name)
    o.location = centre
    o.rotation_euler = (0, 0, yaw)
    return o


def rigid_all(ctx, objs, bone):
    for o in objs:
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ctx.person.rigid(o, bone)


# ---------------------------------------------------------------- kit
def plate_carrier(ctx):
    J = ctx.person.joints
    neck = J['mixamorig:Neck'][0][2]
    top, bottom = neck - 0.095, neck - 0.40
    zs = np.linspace(bottom, top, 17)
    hw = np.interp(zs, [bottom, bottom + 0.05, top - 0.11, top - 0.04, top], [0.128, 0.142, 0.136, 0.098, 0.082])
    parts = []
    front, fy = panel(ctx, 'plate_front', FRONT, zs, hw, 0.010, 0.026, ctx.carrier)
    back, by = panel(ctx, 'plate_back', BACK, zs + 0.02, hw, 0.008, 0.026, ctx.carrier)
    parts += [front, back]
    for side in (-1, 1):
        parts.append(band(ctx, 'cummerbund', bottom + 0.015, bottom + 0.135, side * 42, side * 140, 0.012, 0.014, ctx.carrier))
    # shoulder straps over the trapezius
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
        parts.append(ribbon('shoulder_strap', pts, (1, 0, 0), 0.058, 0.012, ctx.carrier, 0.004))
        buckle = bl.box('strap_buckle', (0.05, 0.014, 0.03), (x, fy(x, top - 0.035) - 0.010, top - 0.035), ctx.polymer, 0.004)
        parts.append(finish(buckle))
    # rows of webbing
    for side, f, z0 in ((FRONT, fy, bottom + 0.028), (BACK, by, bottom + 0.05)):
        for k in range(6):
            z = z0 + k * 0.038
            w = float(np.interp(z, zs, hw)) - 0.012
            xs = np.linspace(-w, w, 21)
            pts = [np.array((x, f(x, z) + side * (0.0030 if i % 4 else 0.0005), z)) for i, x in enumerate(xs)]
            parts.append(ribbon('molle', pts, (0, 0, 1), 0.022, 0.0026, ctx.web, 0.0008))
    # magazine pouches, admin pouch, radio
    z = bottom + 0.085
    for i, x in enumerate((-0.085, 0.0, 0.085)):
        parts.append(pouch(f'mag{i}', (x, fy(x, z) - 0.027, z), (0.078, 0.050, 0.145), ctx.pouch, ctx.web, seed=i * 3.1, yaw=-x * 1.2))
    parts.append(pouch('admin', (0.052, fy(0.05, top - 0.085) - 0.017, top - 0.09), (0.115, 0.030, 0.085), ctx.pouch, ctx.web, puff=0.004, seed=9))
    rx, rz = -0.078, top - 0.085
    parts.append(pouch('radio_pouch', (rx, fy(rx, rz) - 0.022, rz), (0.062, 0.040, 0.115), ctx.pouch, ctx.web, flap=False, seed=11))
    ry = fy(rx, rz) - 0.022
    parts.append(finish(bl.box('radio', (0.052, 0.030, 0.05), (rx, ry, rz + 0.075), ctx.polymer, 0.006)))
    parts.append(bl.cylinder('knob', 0.008, 0.018, (rx + 0.013, ry, rz + 0.108), 'Z', ctx.polymer, 14, 0.0015))
    parts.append(bl.cylinder('antenna_base', 0.0075, 0.04, (rx - 0.012, ry, rz + 0.118), 'Z', ctx.polymer, 12, 0.001))
    ant = [np.array((rx - 0.012 - 0.11 * t ** 2, ry + 0.045 * t, rz + 0.13 + 0.30 * t)) for t in np.linspace(0, 1, 16)]
    parts.append(ribbon('antenna', ant, (1, 0.2, 0), 0.0055, 0.0022, ctx.polymer, 0.0008))
    # a small first aid kit and grab handle
    x = 0.158
    parts.append(pouch('ifak', (x, -0.055, bottom + 0.075), (0.052, 0.078, 0.10), ctx.pouch, ctx.web, seed=5, yaw=math.radians(52)))
    for o in parts:
        rigid_all(ctx, [o], 'Spine2' if 'cummerbund' not in o.name else 'Spine1')
    return fy, by


def belt(ctx):
    z = ctx.person.joints['mixamorig:Spine'][0][2] - 0.045
    parts = [band(ctx, 'belt', z - 0.028, z + 0.028, -180, 180, 0.004, 0.014, ctx.web, steps=72, max_r=0.21)]
    parts.append(finish(bl.box('buckle', (0.055, 0.016, 0.042), (0, (ctx.front_y(0, z, FRONT) or -0.11) - 0.022, z), ctx.metal, 0.005)))
    for i, a in enumerate((-128, -88, 92, 132)):
        d = np.array((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))
        p, _ = ctx.hit(np.array((0, 0.015, z)) + d * 0.21, -d, 0.21)
        r = np.linalg.norm(p[:2] - np.array((0, 0.015))) if p is not None else 0.15
        c = np.array((0, 0.015, z - 0.045)) + d * (r + 0.040)
        parts.append(pouch(f'belt_pouch{i}', c, (0.085, 0.048, 0.11), ctx.pouch, ctx.web, seed=20 + i, yaw=math.radians(a)))
    rigid_all(ctx, parts, 'Hips')


def pack(ctx):
    J = ctx.person.joints
    neck = J['mixamorig:Neck'][0][2]
    mid = neck - 0.25
    y = (ctx.front_y(0.0, mid + 0.08, BACK) or 0.12) + 0.135
    parts = [pouch('pack', (0, y, mid), (0.26, 0.135, 0.34), ctx.carrier, ctx.web, side=BACK, puff=0.035, seed=40)]
    parts.append(pouch('pack_lower', (0, y + 0.085, mid - 0.07), (0.21, 0.052, 0.16), ctx.pouch, ctx.web, side=BACK, puff=0.012, seed=41))
    for sx in (-1, 1):
        parts.append(pouch(f'pack_side{sx}', (sx * 0.147, y - 0.01, mid - 0.05), (0.052, 0.085, 0.17), ctx.pouch, ctx.web, side=BACK, seed=42 + sx))
        pts = [np.array((sx * 0.085, y + 0.02 - 0.09 * t, mid + 0.175 + 0.075 * math.sin(t * math.pi * 0.75))) for t in np.linspace(0, 1, 8)]
        parts.append(ribbon('pack_strap', pts, (1, 0, 0), 0.042, 0.010, ctx.web, 0.003))
        cs = [np.array((sx * 0.065, y + 0.090 + 0.012 * math.sin(t * math.pi), mid + 0.16 - 0.30 * t)) for t in np.linspace(0, 1, 9)]
        parts.append(ribbon('compression', cs, (1, 0, 0), 0.024, 0.004, ctx.web, 0.001))
    rigid_all(ctx, parts, 'Spine2')


def knee_pads(ctx):
    for S, sx in (('Left', 1), ('Right', -1)):
        knee = ctx.person.joints[f'mixamorig:{S}Leg'][0]
        zs = np.linspace(knee[2] - 0.075, knee[2] + 0.075, 9)
        hw = [0.038, 0.052, 0.058, 0.060, 0.060, 0.060, 0.056, 0.048, 0.034]
        cap, f = panel(ctx, f'kneecap{S}', FRONT, zs, hw, 0.012, 0.022, ctx.pad, cx=knee[0], cols=11, flat=0.3, bev=0.009)
        parts = [cap]
        inner, _ = panel(ctx, f'kneeface{S}', FRONT, zs[1:-1], [h * 0.68 for h in hw[1:-1]], 0.034, 0.008, ctx.carrier, cx=knee[0], cols=9, flat=0.3, bev=0.004)
        parts.append(inner)
        for dz in (-0.05, 0.055):
            parts.append(band(ctx, f'kneestrap{S}', knee[2] + dz - 0.012, knee[2] + dz + 0.012, -180, 180, 0.006, 0.005, ctx.web,
                              centre=(knee[0], knee[1]), steps=36, rows=2, max_r=0.14))
        rigid_all(ctx, parts, f'{S}Leg')


def cuffs(ctx):
    """Sleeve cuffs with a hook-and-loop tab, hiding the glove join."""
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
            for dz in (-w / 2, w / 2):
                row_i, row_o = [], []
                for t in ang:
                    d = u * math.cos(t) + v * math.sin(t)
                    start = c + axis * dz + d * 0.08
                    p, _ = ctx.hit(start, -d, 0.08)
                    r = np.linalg.norm(p - (c + axis * dz)) if p is not None else 0.033
                    r = min(max(r, 0.026), 0.05) + extra
                    row_i.append(c + axis * dz + d * r)
                    row_o.append(c + axis * dz + d * (r + 0.006))
                grid_i.append(row_i)
                grid_o.append(row_o)
            return slab(name, np.array(grid_i), np.array(grid_o), mat, 0.002)
        parts = [ring(0.052, 0.038, 0.002, f'cuff{S}', ctx.carrier), ring(0.052, 0.018, 0.009, f'cufftab{S}', ctx.web, 40, 140),
                 ring(0.010, 0.022, 0.001, f'glovecuff{S}', ctx.web)]
        rigid_all(ctx, parts, f'{S}ForeArm')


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
            for k, back, size in ((1, -0.002, (0.016, 0.022, 0.008)), (2, -0.016, (0.013, 0.02, 0.0045))):
                a = J[f'mixamorig:{S}Hand{f}{k}'][0]
                d = J[f'mixamorig:{S}Hand{f}{k}'][1] - a
                d /= np.linalg.norm(d)
                c = a - d * back
                p, _ = ctx.hit(c + n * 0.05, -n, 0.07)
                c = (p if p is not None else c + n * 0.01) + n * size[2] * 0.45
                o = bl.box(f'guard{S}{i}{k}', size, mat=ctx.pad, bev=min(size) * 0.45, seg=3)
                x = np.cross(d, n)
                o.rotation_euler = _euler(np.column_stack([x, d, n]))
                o.location = c
                finish(o, 20)
                rigid_all(ctx, [o], f'{S}Hand{f}{k}' if k == 2 else f'{S}Hand')


def _euler(m):
    from mathutils import Matrix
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
    body = bl.box('watch', (0.040, 0.046, 0.014), mat=ctx.polymer, bev=0.005, seg=3)
    face = bl.box('watch_face', (0.028, 0.032, 0.003), mat=bl.material('watch_glass', (0.01, 0.02, 0.015), rough=0.05), bev=0.001)
    body.rotation_euler = face.rotation_euler = _euler(np.column_stack([x, axis, n]))
    body.location, face.location = c, c + n * 0.008
    strap = band_axis(ctx, 'watch_strap', c - n * 0.006, axis, 0.022, ctx.web)
    finish(body, 20)
    finish(face, 20)
    rigid_all(ctx, [body, face, strap], 'LeftForeArm')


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
    return slab(name, np.array(gi), np.array(go), mat, 0.001)


def helmet(ctx, head):
    lo, hi = head.min(0), head.max(0)
    eye = ctx.eye
    skull = head[head[:, 2] > eye[2] + 0.02]
    lo, hi = skull.min(0), skull.max(0)
    c = np.array((0, (lo[1] + hi[1]) / 2, eye[2] + 0.02))
    rx, ry, rz = (hi[0] - lo[0]) / 2 + 0.019, (hi[1] - lo[1]) / 2 + 0.019, hi[2] - c[2] + 0.022
    n_a, n_t = 72, 22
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

    def shell(extra):
        return np.array([[c + (point(a, t) - c) * (1 + extra / np.linalg.norm(point(a, t) - c)) for a in az] for t in np.linspace(0, 0.985, n_t)])

    parts = [slab('helmet', shell(-0.009), shell(0.0), ctx.cover, 0.0025, uvscale=5.5)]
    cap = shell(0.0)[-1]
    top = c + np.array((0, 0, rz + 0.001))
    cap_o = bl.mesh('helmet_top', np.vstack([cap[:-1], top]), [(i, (i + 1) % n_a, n_a) for i in range(n_a)], ctx.cover)
    parts.append(finish(cap_o, 5.5))
    edge = np.array([[c + (point(a, t) - c) * 1.028 for a in az] for t in (-0.01, 0.055)])
    inner = np.array([[c + (point(a, t) - c) * 0.93 for a in az] for t in (-0.005, 0.05)])
    parts.append(slab('helmet_rim', inner, edge, ctx.web, 0.0018, 14))
    # side rails with slots
    for sx in (-1, 1):
        for name, t, w, out, mat in (('rail', 0.20, 0.17, 1.075, ctx.polymer),):
            angs = np.linspace(0.75, 2.25, 14) * sx
            g_o = np.array([[c + (point(a, tt) - c) * out for a in angs] for tt in (t - 0.06, t + 0.09)])
            g_i = np.array([[c + (point(a, tt) - c) * 1.0 for a in angs] for tt in (t - 0.06, t + 0.09)])
            parts.append(slab('rail', g_i, g_o, mat, 0.003, 20))
        for a in (0.95, 1.25, 1.75, 2.05):
            p = c + (point(a * sx, 0.215) - c) * 1.09
            parts.append(finish(bl.box('rail_lug', (0.006, 0.016, 0.009), tuple(p), ctx.metal, 0.0016, rot=(0, 0, a * sx)), 20))
    # front mount
    f = c + (point(0, 0.22) - c) * 1.05
    parts.append(finish(bl.box('shroud', (0.050, 0.014, 0.046), tuple(f), ctx.polymer, 0.005, rot=(math.radians(-18), 0, 0)), 20))
    parts.append(finish(bl.box('shroud_latch', (0.022, 0.012, 0.014), tuple(f + (0, -0.008, 0.004)), ctx.metal, 0.002, rot=(math.radians(-18), 0, 0)), 20))
    for sx in (-1, 1):
        for k in (0.016, -0.016):
            parts.append(bl.cylinder('screw', 0.004, 0.004, tuple(f + (sx * 0.018, -0.008, k)), 'Y', ctx.metal, 12, 0.0008))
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
        return p if h is None else h + d * 0.0042

    for sx in (-1, 1):
        for a_top in (1.02, 2.05):
            start = c + (point(a_top * sx, 0.03) - c) * 0.99
            joint = np.array((sx * 0.066, c[1] - 0.005, eye[2] - 0.055))
            pts = [start + (joint - start) * t for t in np.linspace(0, 1, 7)]
            pts = [pts[0]] + [on_face(p) for p in pts[1:]]
            parts.append(ribbon('chinstrap', pts, (0, 1, 0), 0.016, 0.0028, ctx.web, 0.0008))
        joint = np.array((sx * 0.066, c[1] - 0.005, eye[2] - 0.055))
        end = under + np.array((sx * 0.022, 0.008, 0))
        pts = [on_face(joint + (end - joint) * t) for t in np.linspace(0, 1, 9)]
        parts.append(ribbon('chinstrap', pts, (0, 0.35, 1), 0.017, 0.003, ctx.web, 0.0008))
        parts.append(finish(bl.box('strap_clip', (0.008, 0.022, 0.024), tuple(on_face(joint)), ctx.polymer, 0.0025), 20))
    cup = [on_face(under + np.array((x, 0.008 * abs(x) / 0.025, 0))) for x in np.linspace(-0.026, 0.026, 9)]
    parts.append(ribbon('chincup', cup, (0, 0.5, 1), 0.028, 0.004, ctx.pad, 0.0012))
    rigid_all(ctx, parts, 'Head')
