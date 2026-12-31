"""The VH-7 "Kestrelane" carbine: an original, fictional design, built by script.

    python tools/art/build_rifle.py public/assets

Rifle space: origin at the trigger, forward -Y, up +Z, the shooter's right -X.
Below, `f` means distance forward of the trigger (f = -y).
"""
import sys, math, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import tex, bl
import bpy, bmesh
from mathutils import Matrix, Vector

OUT = Path(sys.argv[1]) / 'weapons'
OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix='rifle-'))
AXIS = 0.055  # height of the bore


def surface_set(name, colour, rough, metal, edge=None, grain=0.05, scratch=0.5, seed=1, stipple=0.0):
    size = 1024 if name in ('anodised', 'furniture') else 512
    broad = tex.tile_fbm(size, 4, 5, seed)
    fine = tex.tile_fbm(size, 256, 2, seed + 1)
    dirt = tex.smooth(0.5, 0.78, tex.tile_fbm(size, 7, 5, seed + 2))
    col = np.asarray(colour, np.float32) * (1 + (broad - 0.5)[..., None] * 0.35 + (fine - 0.5)[..., None] * grain * 4)
    r = rough + (broad - 0.5) * 0.3 + (fine - 0.5) * 0.12
    # hairline scratches
    img = Image.new('L', (size, size), 0)
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    for _ in range(int(260 * scratch)):
        x, y = rng.integers(0, size, 2)
        a, ln = rng.normal(0, 0.6), rng.exponential(22) + 4
        d.line((x, y, x + ln * math.cos(a), y + ln * math.sin(a)), fill=int(rng.uniform(60, 200)), width=1)
    s = np.asarray(img, np.float32) / 255
    col = tex.mix(col, np.minimum(np.asarray(colour) * 2.2 + 0.12, 0.6), s * 0.55)
    r = r - s * 0.18
    col = tex.mix(col, [0.30, 0.25, 0.18], dirt * 0.22)
    r = r + dirt * 0.2
    h = fine * 0.5 + (tex.tile_fbm(size, 300, 1, seed + 4) * stipple * 3)
    a, n, rr = TMP / f'{name}.jpg', TMP / f'{name}_n.jpg', TMP / f'{name}_r.jpg'
    tex.save(a, col, 90)
    tex.save(n, tex.normal_map(h.astype(np.float32), 0.8), 90)
    tex.save(rr, np.dstack([np.clip(r, 0.05, 1)] * 3), 88)
    base = bl.material(name, tex=a, nrm=n, rtex=rr, metal=metal)
    if edge is None:
        return (base, None)
    # worn edges: the finish has rubbed through in patches
    patch = tex.smooth(0.45, 0.85, tex.tile_fbm(size, 24, 4, seed + 9)) * 0.55
    ec = tex.mix(col, edge, patch)
    e, er = TMP / f'{name}_edge.jpg', TMP / f'{name}_edge_r.jpg'
    tex.save(e, ec, 90)
    tex.save(er, np.dstack([np.clip(r - patch * 0.16, 0.05, 1)] * 3), 88)
    return (base, bl.material(name + '_edge', tex=e, rtex=er, metal=min(1, metal + 0.15)))


bl.reset()
ANOD = surface_set('anodised', (0.19, 0.19, 0.18), 0.40, 0.6, edge=(0.42, 0.40, 0.36), seed=3)
FURN = surface_set('furniture', (0.34, 0.285, 0.19), 0.58, 0.05, edge=(0.48, 0.42, 0.30), seed=13, stipple=0.35)
STEEL = surface_set('steel', (0.17, 0.16, 0.15), 0.34, 0.9, edge=(0.5, 0.47, 0.42), seed=23, scratch=1.0)
RUBBER = surface_set('rubber', (0.055, 0.052, 0.047), 0.85, 0.0, seed=33, stipple=0.6, scratch=0.15)
MAGM = surface_set('magazine', (0.24, 0.22, 0.17), 0.5, 0.1, edge=(0.34, 0.31, 0.24), seed=43, stipple=0.2)
HOLE = bl.material('bore', (0.004, 0.004, 0.004), rough=0.9)
BRASS = bl.material('brass', (0.6, 0.42, 0.14), rough=0.32, metal=1.0)
GLASS = bl.material('optic_glass', (0.10, 0.22, 0.24), rough=0.02, metal=0.3, double=True)
DOT = bl.material('optic_dot', (0.2, 0.0, 0.0), rough=0.5, emissive=(1.0, 0.04, 0.02), estrength=6.0)

parts = []


def finish(o, mats, bev=0.0012, seg=2, uv=9.0, smooth=True):
    base, edge = mats
    o.data.materials.clear()
    o.data.materials.append(base)
    if edge:
        o.data.materials.append(edge)
    if bev:
        bl.bevel(o, bev, seg, angle=28, mat_index=1 if edge else -1)
    bpy.context.view_layer.objects.active = o
    if smooth:
        o.data.set_sharp_from_angle(angle=math.radians(34))
    else:
        o.data.polygons.foreach_set('use_smooth', [False] * len(o.data.polygons))
    bl.cubic_uv(o, uv, (hash(o.name) % 17) * 0.13)
    parts.append(o)
    return o


def prism(name, profile, width, mats, bev=0.0014, x=0.0, uv=9.0, seg=2):
    """Extrude a side profile [(f, z), ...] to `width`."""
    bm = bmesh.new()
    vs = [bm.verts.new((x - width / 2, -f, z)) for f, z in profile]
    face = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, vec=(width, 0, 0), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(bl.from_bm(name, bm, smooth=True), mats, bev, seg, uv)


def lathe(name, f0, stations, mats, z=AXIS, x=0.0, sides=32, bev=0.0006, open_ends=False, rot=0.0):
    """Revolve [(f, radius), ...] around the bore."""
    bm = bmesh.new()
    rings = []
    for f, r in stations:
        rings.append([bm.verts.new((x + r * math.cos(a + rot), -(f0 + f), z + r * math.sin(a + rot)))
                      for a in np.linspace(0, 2 * math.pi, sides, endpoint=False)])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    if not open_ends:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(bl.from_bm(name, bm, smooth=True), mats, bev, 1)


def cut(target, cutter):
    m = target.modifiers.new('cut', 'BOOLEAN')
    m.operation, m.object, m.solver = 'DIFFERENCE', cutter, 'EXACT'
    bl.apply_mods(target)
    bpy.data.objects.remove(cutter)
    bl.cubic_uv(target, 9)


def slot(length, height, depth=0.08, round_=True):
    """A rounded slot cutter lying along the bore, cutting in X."""
    bm = bmesh.new()
    pts = []
    for cx, a0 in ((length / 2 - height / 2, -90), (-(length / 2 - height / 2), 90)):
        for a in np.linspace(a0, a0 + 180, 9):
            pts.append((cx + math.cos(math.radians(a)) * height / 2, math.sin(math.radians(a)) * height / 2))
    vs = [bm.verts.new((-depth / 2, -u, v)) for u, v in pts]
    face = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, vec=(depth, 0, 0), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm('cutter', bm, HOLE, smooth=False)


def screw(f, z, x, r=0.0036, mats=None):
    side = 1 if x > 0 else -1
    o = bl.cylinder('screw', r, 0.003, (x, -f, z), 'X', seg=20)
    cutter = bl.cylinder('hex', r * 0.52, 0.004, (x + side * 0.0016, -f, z), 'X', HOLE, 6)
    o.data.materials.append(STEEL[0])
    cut(o, cutter)
    o.location = (x, -f, z)
    finish(o, mats or STEEL, 0.0004, 1, smooth=False)


def pin(f, z, width, r=0.0045):
    for side in (-1, 1):
        o = bl.cylinder('pin', r, 0.0024, (side * (width / 2 + 0.0008), -f, z), 'X', seg=24)
        finish(o, STEEL, 0.0005, 1)
        d = bl.cylinder('dimple', r * 0.45, 0.0006, (side * (width / 2 + 0.0021), -f, z), 'X', HOLE, 16)
        parts.append(d)


def rail(f0, f1, z, width=0.021):
    prism('rail_base', [(f0, z), (f1, z), (f1, z + 0.005), (f0, z + 0.005)], width * 0.72, ANOD, 0.0007)
    f = f0 + 0.003
    while f < f1 - 0.006:
        bm = bmesh.new()
        h = width / 2
        sect = [(-h * 0.72, 0.004), (-h, 0.0075), (-h * 0.8, 0.0105), (h * 0.8, 0.0105), (h, 0.0075), (h * 0.72, 0.004)]
        vs = [bm.verts.new((x, -f, z + dz)) for x, dz in sect]
        face = bm.faces.new(vs)
        r = bmesh.ops.extrude_face_region(bm, geom=[face])
        bmesh.ops.translate(bm, vec=(0, -0.0052, 0), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        finish(bl.from_bm('tooth', bm), ANOD, 0.0005, 1)
        f += 0.0100


# ---- receiver
prism('lower', [(-0.075, 0.004), (-0.046, -0.002), (-0.018, 0.004), (0.036, 0.004), (0.040, -0.040), (0.047, -0.047),
                (0.108, -0.047), (0.114, -0.040), (0.106, 0.012), (0.122, 0.020), (0.122, 0.040), (-0.075, 0.040)], 0.030, ANOD, 0.0022)
prism('magwell_flare', [(0.036, -0.036), (0.041, -0.050), (0.112, -0.050), (0.116, -0.036)], 0.0345, ANOD, 0.0018)
upper = prism('upper', [(-0.086, 0.040), (0.125, 0.040), (0.125, 0.062), (0.092, 0.086), (-0.062, 0.086), (-0.086, 0.066)], 0.036, ANOD, 0.0045, seg=3)
cut(upper, bl.box('port_cut', (0.012, 0.066, 0.022), (-0.020, -0.040, 0.060), HOLE))
finish_bolt = lathe('bolt', 0.008, [(0, 0.0095), (0.07, 0.0095)], STEEL, z=0.060, x=-0.009)
for k in range(5):
    lathe('bolt_groove', 0.014 + k * 0.005, [(0, 0.0099), (0.0022, 0.0099)], STEEL, z=0.060, x=-0.009)
prism('dust_cover', [(0.006, 0.040), (0.076, 0.040), (0.072, 0.022), (0.010, 0.022)], 0.003, ANOD, 0.0008, x=-0.0205)
lathe('hinge', 0.002, [(0, 0.002), (0.078, 0.002)], STEEL, z=0.0405, x=-0.0205, sides=12)
prism('deflector', [(-0.012, 0.050), (0.000, 0.050), (0.000, 0.078)], 0.010, ANOD, 0.0015, x=-0.022)
for f in (-0.052, 0.096):
    pin(f, 0.020 if f < 0 else 0.026, 0.030)
pin(0.008, 0.016, 0.030, 0.0026)
pin(-0.016, 0.022, 0.030, 0.0026)
# left side controls: selector, bolt catch, magazine release
lathe_sel = bl.cylinder('selector_hub', 0.0085, 0.005, (0.0172, 0.030, 0.021), 'X', seg=28)
finish(lathe_sel, STEEL, 0.0008)
prism('selector', [(-0.036, 0.0175), (-0.028, 0.0255), (-0.006, 0.0225), (-0.007, 0.0185)], 0.0045, STEEL, 0.001, x=0.0215)
prism('bolt_catch', [(0.026, 0.012), (0.040, 0.012), (0.043, 0.050), (0.030, 0.056), (0.028, 0.030)], 0.004, STEEL, 0.001, x=0.0178)
for k in range(4):
    prism('catch_rib', [(0.031, 0.040 + k * 0.004), (0.041, 0.040 + k * 0.004), (0.041, 0.042 + k * 0.004), (0.031, 0.042 + k * 0.004)], 0.002, STEEL, 0.0003, x=0.0203)
rel = bl.cylinder('mag_release', 0.0068, 0.006, (-0.017, -0.040, 0.014), 'X', seg=24)
finish(rel, STEEL, 0.001)
prism('release_fence', [(0.026, 0.002), (0.056, 0.002), (0.056, 0.027), (0.050, 0.027), (0.048, 0.008), (0.026, 0.008)], 0.004, ANOD, 0.0012, x=-0.0165)
# charging knob, left side, in a track
prism('charge_track', [(0.030, 0.064), (0.092, 0.064), (0.092, 0.071), (0.030, 0.071)], 0.002, (HOLE, None), 0.0003, x=0.0182)
prism('charge_shoe', [(0.070, 0.062), (0.086, 0.062), (0.086, 0.074), (0.070, 0.074)], 0.005, STEEL, 0.001, x=0.0200)
knob = bl.cylinder('charge_knob', 0.0058, 0.018, (0.0300, -0.078, 0.068), 'X', seg=20)
finish(knob, STEEL, 0.0012)

# ---- handguard: a six-sided tube with raked slot pairs and round vents
RR = math.radians(0)
hg = lathe('handguard', 0.126, [(0, 0.0295), (0.004, 0.0315), (0.250, 0.0315), (0.272, 0.0270)], FURN, sides=6, rot=RR, open_ends=True, bev=0)
m = hg.modifiers.new('wall', 'SOLIDIFY')
m.thickness, m.offset = 0.0042, -1
m.use_even_offset = True
bl.apply_mods(hg)
for k in range(5):
    f = 0.158 + k * 0.047
    for ang in (30, 90, 150):
        c = slot(0.030, 0.0065)
        c.rotation_euler = (math.radians(32), math.radians(ang - 90), 0) if ang != 90 else (math.radians(32), 0, 0)
        c.location = (0, -f, AXIS)
        cut(hg, c)
    if k < 4:
        cut(hg, bl.cylinder('vent', 0.0042, 0.09, (0, -(f + 0.0235), AXIS), 'X', HOLE, 16))
bl.bevel(hg, 0.0010, 1, angle=30, mat_index=1)
hg.data.set_sharp_from_angle(angle=math.radians(34))
lathe('barrel_nut', 0.118, [(0, 0.026), (0.004, 0.031), (0.024, 0.031), (0.028, 0.029)], ANOD, sides=8, rot=RR, bev=0.0012)
for f in (0.128, 0.142):
    for side in (-1, 1):
        screw(f, AXIS, side * 0.0292)

# ---- barrel and muzzle
lathe('barrel', 0.12, [(0, 0.0115), (0.20, 0.0115), (0.215, 0.0092), (0.385, 0.0090)], STEEL, sides=28)
lathe('gas_block', 0.355, [(0, 0.0135), (0.028, 0.0135)], STEEL)
lathe('gas_tube', 0.13, [(0, 0.0032), (0.235, 0.0032)], STEEL, z=AXIS + 0.0155, sides=12)
brake = lathe('brake', 0.50, [(0, 0.011), (0.004, 0.0132), (0.052, 0.0132), (0.060, 0.0118)], STEEL, sides=32)
for k in range(3):
    c = bl.box('port', (0.04, 0.0065, 0.0075), (0, -(0.515 + k * 0.012), AXIS + 0.002), HOLE, 0.002)
    cut(brake, c)
c = bl.cylinder('bore_cut', 0.0046, 0.08, (0, -0.545, AXIS), 'Y', HOLE, 20)
cut(brake, c)
lathe('crown', 0.497, [(0, 0.0105), (0.005, 0.0105)], STEEL)

# ---- rails and iron sights
rail(-0.070, 0.118, 0.085)
rail(0.130, 0.392, 0.081)
prism('rear_sight', [(-0.066, 0.0955), (-0.036, 0.0955), (-0.040, 0.104), (-0.062, 0.104)], 0.024, ANOD, 0.0018)
prism('front_sight', [(0.362, 0.0915), (0.388, 0.0915), (0.384, 0.101), (0.366, 0.101)], 0.022, ANOD, 0.0018)
for f in (-0.050, 0.375):
    screw(f, 0.0985, 0.0128, 0.0028)

# ---- angled foregrip, sling loop
prism('foregrip', [(0.198, 0.029), (0.308, 0.029), (0.300, 0.016), (0.284, -0.004), (0.262, -0.010), (0.214, 0.018)], 0.028, FURN, 0.006, seg=3)
for k in range(5):
    prism('grip_rib', [(0.270 + k * 0.006, -0.008 + k * 0.0055), (0.274 + k * 0.006, -0.008 + k * 0.0055), (0.282 + k * 0.006, 0.000 + k * 0.0055), (0.278 + k * 0.006, 0.000 + k * 0.0055)], 0.030, RUBBER, 0.0008)
for f, x in ((0.345, 0.031), (-0.245, 0.0165)):
    loop = bl.cylinder('loop', 0.0085, 0.005, (x, -f, AXIS - 0.012), 'X', seg=20)
    loop.data.materials.append(STEEL[0])
    cut(loop, bl.cylinder('loop_hole', 0.0048, 0.02, (x, -f, AXIS - 0.012), 'X', HOLE, 16))
    loop.location = (x, -f, AXIS - 0.012)
    finish(loop, STEEL, 0.0008)

# ---- grip, trigger, guard
grip = prism('grip', [(-0.014, 0.004), (-0.018, -0.012), (-0.028, -0.030), (-0.044, -0.096), (-0.048, -0.103), (-0.084, -0.095),
                      (-0.086, -0.088), (-0.068, -0.030), (-0.066, -0.014), (-0.078, -0.002), (-0.070, 0.006)], 0.029, FURN, 0.008, seg=3)
for side in (-1, 1):
    prism('grip_panel', [(-0.034, -0.030), (-0.048, -0.090), (-0.072, -0.085), (-0.058, -0.028)], 0.0016, RUBBER, 0.0006, x=side * 0.0148, uv=22)
screw(-0.060, -0.091, 0.0158, 0.0032)
prism('trigger', [(0.004, 0.006), (0.010, 0.006), (0.006, -0.008), (0.004, -0.017), (0.009, -0.026), (0.004, -0.027), (-0.002, -0.017), (-0.001, -0.005)], 0.0065, STEEL, 0.0012)
guard = [(-0.022, -0.026), (-0.004, -0.038), (0.030, -0.038), (0.040, -0.030), (0.040, 0.004), (0.035, 0.004), (0.035, -0.028), (0.027, -0.033), (-0.002, -0.033), (-0.018, -0.022)]
prism('guard', guard, 0.012, ANOD, 0.0012)

# ---- magazine: curved, ribbed
def mag_pt(t, off):
    """Centre line of the magazine; t 0..1 downward, off = front/back offset."""
    z = 0.0 - 0.190 * t
    f = 0.074 + 0.040 * t ** 2
    ang = math.atan2(0.080 * t, 0.190)
    return (f + off * math.cos(ang), z + off * math.sin(ang))


ts = np.linspace(0.02, 1.0, 14)
prism('magazine', [mag_pt(t, 0.029) for t in ts] + [mag_pt(t, -0.029) for t in ts[::-1]], 0.022, MAGM, 0.003, seg=3)
for off in (-0.016, 0.000, 0.016):
    for side in (-1, 1):
        ts2 = np.linspace(0.30, 0.94, 10)
        prism('mag_rib', [mag_pt(t, off + 0.0035) for t in ts2] + [mag_pt(t, off - 0.0035) for t in ts2[::-1]], 0.0026, MAGM, 0.0009, x=side * 0.0115)
prism('mag_base', [mag_pt(0.985, 0.033), mag_pt(1.055, 0.033), mag_pt(1.055, -0.031), mag_pt(0.985, -0.031)], 0.027, RUBBER, 0.003)

# ---- stock
prism('stock_strut', [(-0.190, 0.042), (-0.078, 0.042), (-0.078, 0.074), (-0.092, 0.080), (-0.190, 0.072)], 0.024, ANOD, 0.0035)
stock = prism('stock', [(-0.150, 0.070), (-0.165, 0.080), (-0.300, 0.076), (-0.318, 0.066), (-0.318, -0.038), (-0.296, -0.046),
                        (-0.262, -0.020), (-0.205, 0.020), (-0.158, 0.034), (-0.150, 0.044)], 0.031, FURN, 0.0055, seg=3)
cut(stock, bl.box('stock_window', (0.06, 0.055, 0.030), (0, 0.262, 0.016), HOLE, 0.008, rot=(math.radians(-26), 0, 0)))
prism('cheek_pad', [(-0.180, 0.080), (-0.290, 0.078), (-0.290, 0.086), (-0.184, 0.087)], 0.024, RUBBER, 0.0035, seg=3)
prism('butt_pad', [(-0.318, 0.068), (-0.332, 0.064), (-0.336, -0.034), (-0.318, -0.042)], 0.034, RUBBER, 0.0045, seg=3)
for k in range(7):
    prism('butt_rib', [(-0.334, 0.052 - k * 0.013), (-0.339, 0.052 - k * 0.013), (-0.339, 0.046 - k * 0.013), (-0.334, 0.046 - k * 0.013)], 0.028, RUBBER, 0.001)
prism('adjust_lever', [(-0.165, 0.040), (-0.205, 0.028), (-0.203, 0.020), (-0.163, 0.032)], 0.012, STEEL, 0.001)
screw(-0.285, 0.050, 0.0162, 0.0042)

# ---- sight: a compact open-emitter optic
SZ = 0.128  # sight line
prism('mount', [(-0.010, 0.0955), (0.052, 0.0955), (0.048, 0.108), (-0.006, 0.108)], 0.030, ANOD, 0.0022)
for f in (0.004, 0.038):
    screw(f, 0.101, 0.0158, 0.0042)
    screw(f, 0.101, -0.0158, 0.0042)
prism('optic_base', [(-0.008, 0.108), (0.050, 0.108), (0.050, 0.115), (-0.008, 0.115)], 0.040, ANOD, 0.0025)


def rounded_rect(w, h, r, z0, n=6):
    pts = []
    for cx, cz, a0 in ((w / 2 - r, h - r, 0), (-w / 2 + r, h - r, 90), (-w / 2 + r, r, 180), (w / 2 - r, r, 270)):
        for a in np.linspace(a0, a0 + 90, n):
            pts.append((cx + r * math.cos(math.radians(a)), z0 + cz + r * math.sin(math.radians(a))))
    return pts


def window(name, f0, f1, outer, inner, mats):
    bm = bmesh.new()
    rings = [[bm.verts.new((x, -f, z)) for x, z in loop] for f, loop in ((f0, outer), (f1, outer), (f1, inner), (f0, inner))]
    n = len(outer)
    for a, b in zip(rings, rings[1:] + rings[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(bl.from_bm(name, bm), mats, 0.0007, 2)


out_ = rounded_rect(0.040, 0.036, 0.011, 0.111)
in_ = rounded_rect(0.031, 0.027, 0.008, 0.1155)
window('hood', 0.016, 0.040, out_, in_, ANOD)
bm = bmesh.new()
bm.faces.new([bm.verts.new((x, -0.032, z)) for x, z in in_])
lens = bl.from_bm('lens', bm, GLASS, smooth=False)
parts.append(lens)
dot = bl.cylinder('dot', 0.00055, 0.0002, (0, -0.0318, SZ), 'Y', DOT, 10)
parts.append(dot)
prism('optic_rear', [(-0.008, 0.115), (0.008, 0.115), (0.004, 0.1205), (-0.008, 0.1205)], 0.026, ANOD, 0.0012)
turret = bl.cylinder('turret', 0.006, 0.006, (-0.0215, -0.012, 0.122), 'X', seg=24)
finish(turret, STEEL, 0.001)
for k in range(14):
    a = k / 14 * 2 * math.pi
    parts.append(bl.box('knurl', (0.0066, 0.0011, 0.0011), (-0.0215, -0.012 + 0.0061 * math.cos(a), 0.122 + 0.0061 * math.sin(a)), STEEL[0], 0.0002))
brightness = bl.cylinder('brightness', 0.0048, 0.004, (0.0215, -0.000, 0.1115), 'X', seg=16)
finish(brightness, RUBBER, 0.0008)

# ---- engraved markings (fictional)
def font(sz):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default(sz)


def decal(name, lines, f, z, x, w, h, rows_px=(256, 64)):
    img = Image.new('RGBA', rows_px, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for text, pos, size in lines:
        d.text(pos, text, font=font(size), fill=(200, 196, 184, 190))
    p = TMP / f'{name}.png'
    img.save(p)
    mat = bl.material(name, tex=p, rough=0.35, metal=0.6, alpha='blend', double=True)
    s = 1 if x > 0 else -1
    # seen from the left side (+X) the text runs front (left) to back (right)
    ys = [-(f + w / 2), -(f - w / 2)] if s > 0 else [-(f - w / 2), -(f + w / 2)]
    verts = [(x, ys[0], z + h / 2), (x, ys[1], z + h / 2), (x, ys[1], z - h / 2), (x, ys[0], z - h / 2)]
    o = bl.mesh(name, verts, [(0, 3, 2, 1)], mat, uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False)
    parts.append(o)


decal('mark_maker', [('VERNHALT', (4, 2), 34), ('VH-7  KESTRELANE  6.2x40', (4, 40), 18)], 0.075, -0.012, 0.01545, 0.052, 0.013)
decal('mark_serial', [('SN  KL-004172', (4, 20), 30)], 0.074, -0.030, 0.01545, 0.046, 0.0115)
decal('mark_select', [('SAFE  SEMI  AUTO', (4, 18), 28)], -0.020, 0.033, 0.0153, 0.048, 0.012)
decal('mark_optic', [('VH RD-1', (50, 16), 34)], 0.020, 0.1115, 0.0203, 0.026, 0.0065)

# ---- a few rounds of dust in the rail and tape on the handguard
prism('tape', [(0.315, AXIS - 0.026), (0.333, AXIS - 0.026), (0.333, AXIS + 0.026), (0.315, AXIS + 0.026)], 0.0615, RUBBER, 0.012, seg=3)

# ---- export: moving parts stay separate, everything else is one mesh
def group(name, pred):
    sel = [o for o in parts if o.name in bpy.data.objects and pred(o.name)]
    return bl.join(sel, name) if sel else None


live = [o for o in bpy.data.objects if o.type == 'MESH']
parts[:] = live
names = {o.name for o in live}
bolt = [o for o in live if o.name.startswith('bolt') and not o.name.startswith('bolt_catch')]
mag = [o for o in live if o.name.startswith('mag') and not o.name.startswith(('magwell', 'mag_release'))]
trig = [o for o in live if o.name.startswith('trigger')]
moving = {o.name for o in bolt + mag + trig}
body = [o for o in live if o.name not in moving]
for objs, label in ((bolt, 'bolt'), (mag, 'magazine'), (trig, 'trigger'), (body, 'body')):
    bl.join(objs, 'rifle_' + label)
for label, co in (('muzzle', (0, -0.565, AXIS)), ('eject', (-0.026, -0.040, 0.062)), ('sight', (0, -0.032, SZ))):
    e = bpy.data.objects.new(label, None)
    bpy.context.scene.collection.objects.link(e)
    e.location = co
tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' for p in o.data.polygons)
print('rifle triangles:', tris)
bl.export(OUT / 'vk7.glb')

# a spent casing for the ejection effect
bl.reset()
case = lathe('casing', 0, [(0, 0.0047), (0.0015, 0.0047), (0.002, 0.004), (0.004, 0.0048), (0.032, 0.0046), (0.037, 0.0035), (0.040, 0.0035)],
             (bl.material('brass', (0.6, 0.42, 0.14), rough=0.3, metal=1.0), None), z=0.0, sides=20, bev=0.0002)
bl.export(OUT / 'casing.glb')
