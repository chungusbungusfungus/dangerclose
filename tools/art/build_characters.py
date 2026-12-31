"""Soldier, first-person arms and zombie, assembled from CC0 MakeHuman data.

    python tools/art/build_characters.py <humanforge/assets/human> public/assets [soldier|arms|zombie]
"""
import os, sys, json, math, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
import mh, tex, bl, camo, gear
from pose import Pose, rot, unit, B
from poses_soldier import write_poses
try:
    import head  # faces, skin and hair (the head pass); the plain versions below stand in without it
except ModuleNotFoundError as e:
    if not e.name.startswith('head'):  # that pass is still being written
        raise
    head = None
import bpy, bmesh
from mathutils import Vector

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
# which characters: CHARS="soldier" (or the names after the paths); any name starting 'zombie' goes to zombie.py
WHICH = os.environ.get('CHARS', '').split() or sys.argv[3:] or ['soldier', 'soldier_b', 'arms', 'zombie', 'zombie_b', 'zombie_c', 'zombie_d', 'zombie_e', 'zombie_f', 'zombie_g', 'zombie_h']
TMP = Path(tempfile.mkdtemp(prefix='art-'))
(OUT / 'characters').mkdir(parents=True, exist_ok=True)
PKG = mh.Package(SRC, os.environ.get('MH_PACKS'))


# ---------------------------------------------------------------- textures
def texture_of(name):
    """A proxy's colour (`<id>.webp`) or normal (`<id>_n.webp`) map, official files first."""
    stem = name.rsplit('.', 1)[0]
    kind = 'normal' if stem.endswith('_n') else 'texture'
    full = stem[:-2] if kind == 'normal' else stem
    if PKG.official and full in PKG.official.dirs:
        return PKG.official.meta(full)[kind]
    return SRC / 'textures' / name


def skin_of(skin_id):
    if PKG.official and skin_id in PKG.official.skins:
        folder = PKG.official.skins[skin_id]
        return folder / mh.read_mhmat(next(folder.glob('*.mhmat')))['diffuseTexture']
    return SRC / 'skins' / f'{skin_id}_2k.webp'


def eye_of(colour):
    if PKG.official and colour in PKG.official.eyes:
        return PKG.official.eyes[colour]
    return SRC / 'eyes' / f'{colour}.webp'


def shade_of(img, size):
    """Folds, seams and pockets of an outfit texture with its own colours taken out."""
    lum = img[..., :3] @ np.array([0.3, 0.59, 0.11])
    solid = lum > 0.02
    pil = Image.fromarray((np.where(solid, lum, np.median(lum[solid])) * 255).astype(np.uint8))
    low = np.asarray(pil.filter(ImageFilter.GaussianBlur(size / 40)), np.float32) / 255
    mid = np.median(lum[solid])
    return np.clip((lum / (low + 0.04)) ** 0.75 * (low / mid) ** 0.18, 0.45, 1.45)


def uniform_texture(pos, uv, tris, src, name, size=2048):
    """Recolour the outfit: our camouflage, the original folds, then dirt."""
    img = tex.load(src, size)
    P, mask = tex.raster_uv(pos, uv, tris, size)
    col = camo.colour(P) * shade_of(img, size)[..., None]
    # the striped shirt under the jacket becomes a plain tan undershirt
    red = ((img[..., 0] - img[..., 1] > 0.045) & (img[..., 0] - img[..., 2] > 0.02) & mask).astype(np.uint8) * 255
    shirt = np.asarray(Image.fromarray(red).filter(ImageFilter.GaussianBlur(size / 170)), np.float32) / 255
    col = tex.mix(col, np.array([0.36, 0.30, 0.20]) * (0.85 + 0.3 * tex.noise3(P, 90, 6))[..., None], tex.smooth(0.08, 0.2, shirt))
    # dirt: heavy at the ankles and knees, light everywhere in blotches
    z = P[..., 2]
    low = 1 - tex.smooth(0.05, 0.45, z)
    knees = np.exp(-((z - 0.50) / 0.09) ** 2) * (P[..., 1] < -0.03)
    blot = tex.fbm(P, 16, 4, 71)
    d = np.clip((low * 0.9 + knees * 0.8) * tex.smooth(0.34, 0.7, blot) + tex.smooth(0.58, 0.85, tex.fbm(P, 7, 4, 72)) * 0.35, 0, 0.85)
    col = tex.mix(col, [0.34, 0.27, 0.18], d)
    col *= (0.93 + 0.14 * tex.noise3(P, 420, 5))[..., None]  # thread grain
    out = TMP / f'{name}.jpg'
    tex.save(out, np.where(mask[..., None], col, 0.3), 91)
    return out


def fabric_normal(src_normal, name, size=2048, weave=1.0):
    """The garment's own normal map plus a fine cloth weave."""
    base = tex.load(src_normal, size)[..., :3] * 2 - 1 if src_normal else np.zeros((size, size, 3)) + [0, 0, 1]
    y, x = np.mgrid[0:size, 0:size]
    h = (np.sin(x * math.pi / 2.0) * np.sin(y * math.pi / 2.0)) * 0.35 + tex.tile_fbm(size, 320, 2, 9) * 0.7
    w = tex.normal_map(h.astype(np.float32), 0.55 * weave)[..., :3] * 2 - 1
    n = np.dstack([base[..., 0] + w[..., 0], base[..., 1] + w[..., 1], base[..., 2]])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    out = TMP / f'{name}_n.jpg'
    tex.save(out, n * 0.5 + 0.5, 92)
    return out


def skin_textures(pos, uv, tris, skin_id, name, dress):
    size = 2048
    img = tex.load(skin_of(skin_id), size)[..., :3]
    P, mask = tex.raster_uv(pos, uv, tris, size)
    # paint only the texels the mesh actually uses
    col, rough = img.copy(), np.full(mask.shape, 0.6, np.float32)
    col[mask], rough[mask] = dress(img[mask], P[mask])
    d, r = TMP / f'{name}_skin.jpg', TMP / f'{name}_skin_r.jpg'
    tex.save(d, col, 92)
    tex.save(r, np.dstack([rough] * 3), 88)
    # pores and creases: from the painted detail plus fine noise
    lum = col @ np.array([0.3, 0.59, 0.11], np.float32)
    blur = np.asarray(Image.fromarray((np.clip(lum, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    h = (lum - blur) * 2.2 + (tex.noise3(P, 1100, 8) - 0.5) * 0.22 + (tex.noise3(P, 480, 9) - 0.5) * 0.25
    n = TMP / f'{name}_skin_n.jpg'
    tex.save(n, tex.normal_map(h.astype(np.float32), 0.8), 92)
    return d, n, r


def png_of(src, name, size=None, tint=None, alpha_gain=1.0):
    a = tex.load(src, size)
    if tint is not None:
        a[..., :3] *= np.asarray(tint, np.float32)
    a[..., 3] = np.clip(a[..., 3] * alpha_gain, 0, 1)
    out = TMP / f'{name}.png'
    tex.save(out, a)
    return out


# ---------------------------------------------------------------- rig and meshes
class Person:
    def __init__(self, name, P):
        self.name, self.P = name, P
        j = PKG.joints(P)
        self.joints = {k: (mh.to_blender(h), mh.to_blender(t), par) for k, (h, t, par) in j.items()}
        self.order = [b['name'] for b in PKG.bones]
        self.joints = {k: self.joints[k] for k in self.order}
        arm = bpy.data.armatures.new(name)
        self.arm = bpy.data.objects.new(name, arm)
        bpy.context.scene.collection.objects.link(self.arm)
        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.object.mode_set(mode='EDIT')
        for k, (h, t, par) in self.joints.items():
            e = arm.edit_bones.new(k)
            e.head, e.tail = Vector(h), Vector(t)
            if par:
                e.parent = arm.edit_bones[par]
        bpy.ops.object.mode_set(mode='OBJECT')

    def skin(self, o, joints, weights):
        """joints/weights: (n, k) arrays of bone indices and weights."""
        groups = {}
        for vi, (js, ws) in enumerate(zip(np.asarray(joints), np.asarray(weights, float))):
            tot = ws.sum() or 1
            for jn, w in zip(js, ws):
                if w > 0:
                    nm = self.order[int(jn)]
                    g = groups.get(nm) or o.vertex_groups.new(name=nm)
                    groups[nm] = g
                    g.add([vi], float(w / tot), 'ADD')
        o.parent = self.arm
        m = o.modifiers.new('rig', 'ARMATURE')
        m.object = self.arm
        return o

    def rigid(self, o, bone):
        g = o.vertex_groups.new(name=B + bone)
        g.add(range(len(o.data.vertices)), 1.0, 'REPLACE')
        o.parent = self.arm
        o.modifiers.new('rig', 'ARMATURE').object = self.arm
        return o

    def follow(self, o, ref):
        """Copy skin weights from the nearest vertex of a reference (pos, joints, weights)."""
        pos, joints, weights = ref
        co = np.array([v.co for v in o.data.vertices])
        idx = np.array([np.argmin(((pos - c) ** 2).sum(1)) for c in co])
        return self.skin(o, joints[idx], weights[idx])


def normals_of(pos, tris):
    n = np.zeros_like(pos)
    fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    for k in range(3):
        np.add.at(n, tris[:, k], fn)
    # average across UV seams
    key = np.round(pos * 1e5).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    acc = np.zeros((inv.max() + 1, 3))
    np.add.at(acc, inv.ravel(), n)
    n = acc[inv.ravel()]
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def compact(pos, uv, tris, joints, weights):
    used = np.unique(tris)
    remap = np.full(len(pos), -1)
    remap[used] = np.arange(len(used))
    return pos[used], uv[used], remap[tris], joints[used], weights[used]


def head_parts(person, hair=None, hair_tint=(0.3, 0.22, 0.16), eyes='brown', eye_tint=None, teeth_tint=(0.9, 0.85, 0.75), brows='eyebrow001'):
    """Eyes, brows, lashes, teeth, tongue, hair."""
    P, out = person.P, []
    ids = [f'eyebrows-{brows}', 'eyelashes-eyelashes01', 'teeth-teeth_base', 'tongue-tongue01'] + ([f'hair-{hair}'] if hair else [])
    for full in ['eyes-high-poly'] + ids:
        pos, uv, tris, J, W, meta = PKG.proxy(full, P)
        pos = mh.to_blender(pos)
        kind = meta['kind']
        if kind == 'eyes':
            path = png_of(eye_of(eyes), f'{person.name}_eyes', tint=eye_tint)
            img = tex.load(path)
            h, w = img.shape[:2]
            c = uv[tris].mean(1)
            alpha = img[np.clip((c[:, 1] * h).astype(int), 0, h - 1), np.clip((c[:, 0] * w).astype(int), 0, w - 1), 3]
            for label, sel, mat in (
                ('eyeball', alpha > 0.5, bl.material(f'{person.name}_eye', tex=path, rough=0.22)),
                ('cornea', alpha <= 0.5, bl.material(f'{person.name}_cornea', (0.02, 0.02, 0.02), rough=0.03, double=True))):
                if not sel.any():
                    continue
                p2, u2, t2, j2, w2 = compact(pos, uv, tris[sel], J, W)
                o = bl.mesh(f'{person.name}_{label}', p2, t2, mat, u2)
                if label == 'cornea':
                    mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 0.08
                    mat.surface_render_method = 'BLENDED'
                out.append(person.skin(o, j2, w2))
            continue
        tint = hair_tint if kind in ('hair', 'eyebrows') else (teeth_tint if kind == 'teeth' else None)
        if kind == 'eyelashes':
            tint = (0.25, 0.2, 0.18)
        path = png_of(meta['texture'] if 'path' in meta else texture_of(Path(meta['texture']).name), f'{person.name}_{kind}', tint=tint,
                      alpha_gain=1.35 if kind == 'hair' else 1.0)
        mat = bl.material(f'{person.name}_{kind}', tex=path, rough=0.6 if kind != 'teeth' else 0.3,
                          alpha='clip' if kind in ('hair', 'teeth', 'tongue') else 'blend', double=True)
        o = bl.mesh(f'{person.name}_{kind}', pos, tris, mat, uv)
        out.append(person.skin(o, J, W))
    return out


def surface(worn):
    """A ray-castable shell of clothes plus skin, for fitting gear."""
    verts, faces, base = [], [], 0
    for pos, tris in worn:
        verts.append(pos)
        faces.append(tris + base)
        base += len(pos)
    return np.vstack(verts), np.vstack(faces)


ARMS = ('Shoulder', 'Arm', 'ForeArm', 'Hand')


def bone_weight(person, joints, weights, test):
    ids = [i for i, n in enumerate(person.order) if test(n.replace(B, ''))]
    return (np.isin(joints, ids) * weights).sum(1) / np.maximum(weights.sum(1), 1e-6)


# ---------------------------------------------------------------- first-person sleeves
def add_twist_bones(person):
    """Two extra bones down each forearm (see pose.Pose.solve). The game poses them like any other bone."""
    bpy.context.view_layer.objects.active = person.arm
    bpy.ops.object.mode_set(mode='EDIT')
    bones = person.arm.data.edit_bones
    for S in ('Left', 'Right'):
        fore = f'{B}{S}ForeArm'
        h, t, _ = person.joints[fore]
        for k in (0, 1):
            e = bones.new(f'{fore}Twist{k}')
            e.head, e.tail, e.parent = Vector(h), Vector(t), bones[fore]
            person.joints[f'{fore}Twist{k}'] = (h, t, fore)
    bpy.ops.object.mode_set(mode='OBJECT')


def sleeve_weights(person, o, cloth):
    """Only the arms are on screen, so the sleeve follows arm bones alone, and twist is spread along the forearm."""
    names = [g.name for g in o.vertex_groups]
    for v in o.data.vertices:
        S = 'Left' if v.co.x > 0 else 'Right'
        w = {}
        for g in v.groups:
            n = names[g.group]
            if cloth and any(k in n for k in ('Spine', 'Neck', 'Hips', 'Shoulder', 'Head', 'Leg')):
                n = f'{B}{S}Arm'       # a torso left behind would drag the sleeve into long smears
            elif cloth and 'Hand' in n:
                n = f'{B}{S}ForeArm'   # a sleeve does not follow the fingers
            w[n] = w.get(n, 0) + g.weight
        for side in ('Left', 'Right'):
            fore = f'{B}{side}ForeArm'
            if fore in w:
                a, b = person.joints[fore][0], person.joints[f'{B}{side}Hand'][0]
                t = float(np.clip((np.array(v.co) - a) @ (b - a) / ((b - a) @ (b - a)), 0, 0.9)) / 0.9 * 2
                all_w = w.pop(fore)
                lo = 0 if t < 1 else 1
                chain = (f'{fore}Twist0', f'{fore}Twist1', fore)
                for n, part in ((chain[lo], 1 - (t - lo)), (chain[lo + 1], t - lo)):
                    if part > 1e-4:
                        w[n] = w.get(n, 0) + all_w * part
        for g in list(v.groups):
            o.vertex_groups[g.group].remove([v.index])
        for n, x in w.items():
            (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add([v.index], x, 'REPLACE')


# ---------------------------------------------------------------- soldier
def soldier_skin(img, P):
    col = img.copy()
    col = (col - 0.5) * 1.06 + 0.49
    z = P[..., 2]
    # stubble on the jaw, weathering, sweat and grime
    grime = tex.smooth(0.55, 0.82, tex.fbm(P, 22, 5, 31)) * 0.4
    col = tex.mix(col, [0.36, 0.27, 0.19], grime)
    col = col * (0.94 + 0.12 * tex.noise3(P, 260, 33))[..., None]
    jaw = tex.smooth(1.60, 1.57, z) * tex.smooth(1.50, 1.53, z) * tex.smooth(-0.06, -0.085, P[..., 1])
    stub = jaw * (tex.smooth(0.42, 0.80, tex.noise3(P, 1100, 34)) * 0.42 + 0.16)
    col = tex.mix(col, [0.20, 0.15, 0.12], stub)
    rough = np.clip(0.50 + (tex.fbm(P, 30, 3, 35) - 0.5) * 0.35 + grime * 0.4, 0.3, 0.9)
    return col, rough


def build_soldier(arms_only=False, name='soldier'):
    bl.reset()
    name = 'arms' if arms_only else name
    other = name == 'soldier_b'  # a second man, so the line is not one face repeated
    P = PKG.shape(gender=1, age_years=29, muscle=0.68, weight=0.53, race=(0.08, 0.04, 0.88), detail={
        'head/head-square': 0.35, 'chin/chin-width-incr': 0.4, 'chin/chin-prominent-incr': 0.2,
        'neck/neck-scale-horiz-incr': 0.5, 'nose/nose-hump-incr': 0.25, 'cheek/l-cheek-bones-incr': 0.2,
        'cheek/r-cheek-bones-incr': 0.2, 'mouth/mouth-scale-horiz-incr': 0.15,
    }, expressions={'expr/eye-left-slit': 0.12, 'expr/eye-right-slit': 0.12, 'expr/eye-left-opened-up': 0.15,
                    'expr/eye-right-opened-up': 0.15, 'expr/eyebrows-left-down': 0.25,
                    'expr/eyebrows-right-down': 0.25, 'expr/mouth-compression': 0.2}) if not other else PKG.shape(
        gender=1, age_years=36, muscle=0.6, weight=0.58, race=(0.85, 0.05, 0.1),
        detail={'head/head-square': 0.15, 'chin/chin-width-incr': 0.2, 'neck/neck-scale-horiz-incr': 0.4},
        expressions={'expr/eyebrows-left-down': 0.2, 'expr/eyebrows-right-down': 0.2})
    if head:
        P = head.shape(PKG, name)
    person = Person(name, P)
    if arms_only:
        add_twist_bones(person)
    if os.environ.get('POSES_ONLY'):
        eye = mh.to_blender(PKG.proxy('eyes-high-poly', P)[0]).mean(0)
        write_poses(name, person, eye, OUT)
        return
    worn_ids = ['clothes-male_casualsuit05', 'clothes-toigo_ankle_boots_male']
    skin_id = 'middleage_african_male' if other else 'young_caucasian_male'

    fitted = {}
    for full in worn_ids:
        pos, uv, tris, J, W, meta = PKG.proxy(full, P)
        fitted[full] = [mh.to_blender(pos), uv, tris, J, W, meta]

    # body skin
    pos, uv, tris, J, W, mhi = PKG.body(P, worn_ids)
    pos = mh.to_blender(pos)
    eye = mh.to_blender(PKG.proxy('eyes-high-poly', P)[0]).mean(0)

    hand_w = bone_weight(person, J, W, lambda n: 'Hand' in n)
    fore_w = bone_weight(person, J, W, lambda n: 'ForeArm' in n)
    wristL = person.joints[B + 'LeftHand'][0]
    wristR = person.joints[B + 'RightHand'][0]
    near_wrist = (np.minimum(np.linalg.norm(pos - wristL, axis=1), np.linalg.norm(pos - wristR, axis=1)) < 0.075)
    glove_v = (hand_w > 0.45) | ((fore_w + hand_w > 0.5) & near_wrist)
    glove_t = glove_v[tris].all(1)

    jacket = fitted['clothes-male_casualsuit05']
    pants_and_jacket_tex = uniform_texture(jacket[0], jacket[1], jacket[2], texture_of('clothes-male_casualsuit05.webp'), f'{name}_uniform',
                                             size=4096 if arms_only else 2048)
    cloth_n = fabric_normal(texture_of('clothes-male_casualsuit05_n.webp'), f'{name}_uniform', 4096 if arms_only else 2048)
    cloth = bl.material(f'{name}_uniform', tex=pants_and_jacket_tex, nrm=cloth_n, rough=0.88, double=True)

    jpos, juv, jtris, jJ, jW, _ = jacket
    if arms_only:
        keep = bone_weight(person, jJ, jW, lambda n: any(a in n for a in ('Arm', 'Hand'))) > 0.35
        jtris = jtris[keep[jtris].all(1)]
    jp, ju, jt, jj, jw = compact(jpos, juv, jtris, jJ, jW)
    cloth_obj = bl.mesh(f'{name}_uniform', jp, jt, cloth, ju)
    person.skin(cloth_obj, jj, jw)
    if arms_only:
        m = cloth_obj.modifiers.new('sub', 'SUBSURF')
        m.levels, m.subdivision_type = 1, 'CATMULL_CLARK'
        cloth_obj.modifiers.move(len(cloth_obj.modifiers) - 1, 0)

    if not arms_only:
        head_v = bone_weight(person, J, W, lambda n: n in ('Head', 'Neck', 'Spine2'))
        keep = tris[~glove_t & (head_v[tris] > 0.3).any(1)]
        if head:
            head.build(PKG, person, pos, uv, keep, J, W, name, TMP)
        else:
            d, n, r = skin_textures(pos, uv, tris, skin_id, name, soldier_skin)
            skin_mat = bl.material(f'{name}_skin', tex=d, nrm=n, rtex=r, nstrength=0.8)
            p2, u2, t2, j2, w2 = compact(pos, uv, keep, J, W)
            body = bl.mesh(f'{name}_body', p2, t2, skin_mat, u2)
            person.skin(body, j2, w2)
            head_parts(person, hair='short04' if other else 'short02',
                       hair_tint=(0.06, 0.05, 0.04) if other else (0.22, 0.16, 0.11))

        spos, suv, stris, sJ, sW, _ = fitted['clothes-toigo_ankle_boots_male']
        boot_tex = gear.boot_texture(TMP, spos, suv, stris, texture_of('clothes-toigo_ankle_boots_male.webp'))
        boots = bl.mesh(f'{name}_boots', spos, stris, bl.material('boots', tex=boot_tex, rough=0.8), suv)
        person.skin(boots, sJ, sW)

    # gloves: the hand itself, thickened, so fingers keep a real shape
    normals = normals_of(pos, tris)
    gv = pos + normals * 0.0022
    gp, gu, gt, gj, gw = compact(gv, uv, tris[glove_t], J, W)
    glove_tex = gear.glove_maps(TMP, gp, gu, gt, person)
    gloves = bl.mesh(f'{name}_gloves', gp, gt, bl.material(f'{name}_glove', tex=glove_tex[0], nrm=glove_tex[1], rtex=glove_tex[2]), gu)
    person.skin(gloves, gj, gw)
    if arms_only:
        m = gloves.modifiers.new('sub', 'SUBSURF')
        m.levels = 1
        gloves.modifiers.move(len(gloves.modifiers) - 1, 0)

    ctx = gear.Ctx(TMP, person, surface([(jpos, fitted['clothes-male_casualsuit05'][2]), (pos, tris)]),
                   (jpos, jJ, jW), eye, pos, J, W)
    gear.glove_details(ctx, gp, gj, gw)
    gear.cuffs(ctx)
    if arms_only:
        gear.watch(ctx)
    else:
        gear.plate_carrier(ctx)
        gear.belt(ctx)
        gear.pack(ctx)
        gear.knee_pads(ctx)
        gear.helmet(ctx, pos[bone_weight(person, J, W, lambda n: n == 'Head') > 0.9])

    if hasattr(gear, 'finish_kit'):
        gear.finish_kit(ctx)  # gear's own pass: kit atlas and cloth folds
    if arms_only:
        for o in (cloth_obj, gloves):
            # weld the UV seams first, or smoothing opens cracks along them
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            bm.to_mesh(o.data)
            bm.free()
            o.modifiers.remove(o.modifiers['rig'])
            bl.apply_mods(o)
            o.modifiers.new('rig', 'ARMATURE').object = person.arm
        for o in [o for o in bpy.data.objects if o.type == 'MESH']:
            sleeve_weights(person, o, o is cloth_obj)
    bl.export(OUT / 'characters' / f'{name}.glb', export_rest_position_armature=True)
    write_poses(name, person, eye, OUT)


# ---------------------------------------------------------------- zombie
def build_zombie(name='zombie'):
    import zombie
    zombie.build(sys.modules[__name__], name)


if __name__ == '__main__':
    for w in WHICH:
        print('== building', w)
        if w.startswith('zombie'):
            build_zombie(w)
        else:
            {'soldier': build_soldier, 'soldier_b': lambda: build_soldier(name='soldier_b'),
             'arms': lambda: build_soldier(True)}[w]()
