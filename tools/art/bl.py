"""Small Blender (bpy) helpers shared by the art build scripts."""
import math
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, noise as mnoise
from mathutils.bvhtree import BVHTree


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def image(path, srgb=True):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
    return img


def material(name, color=(0.8, 0.8, 0.8), rough=0.6, metal=0.0, tex=None, nrm=None, rtex=None,
             alpha=None, nstrength=1.0, double=False, emissive=None, estrength=1.0):
    """A glTF-exportable Principled material. `color` is linear."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    m.use_backface_culling = not double
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = image(tex)
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
        if alpha:
            if alpha == 'clip':
                r = nt.nodes.new('ShaderNodeMath')
                r.operation = 'ROUND'
                nt.links.new(t.outputs['Alpha'], r.inputs[0])
                nt.links.new(r.outputs[0], b.inputs['Alpha'])
            else:
                nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
                m.surface_render_method = 'BLENDED'
    if nrm:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = image(nrm, False)
        n = nt.nodes.new('ShaderNodeNormalMap')
        n.inputs['Strength'].default_value = nstrength
        nt.links.new(t.outputs['Color'], n.inputs['Color'])
        nt.links.new(n.outputs['Normal'], b.inputs['Normal'])
    if rtex:  # roughness in green, as glTF wants it
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = image(rtex, False)
        s = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(t.outputs['Color'], s.inputs['Color'])
        nt.links.new(s.outputs['Green'], b.inputs['Roughness'])
    if emissive:
        b.inputs['Emission Color'].default_value = (*emissive, 1)
        b.inputs['Emission Strength'].default_value = estrength
    return m


def mesh(name, verts, faces, mat=None, uv=None, smooth=True, parent=None):
    """uv: per-vertex, glTF convention (v=0 at top)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    me.update()
    if uv is not None:
        layer = me.uv_layers.new(name='UVMap')
        loops = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get('vertex_index', loops)
        data = np.asarray(uv, np.float32)[loops].copy()
        data[:, 1] = 1 - data[:, 1]
        layer.data.foreach_set('uv', data.ravel())
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if mat:
        me.materials.append(mat)
    if parent:
        o.parent = parent
    return o


def from_bm(name, bm, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if mat:
        me.materials.append(mat)
    return o


def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    return o


def bevel(o, width, segments=2, angle=35, mat_index=-1, apply=True):
    m = o.modifiers.new('bevel', 'BEVEL')
    m.width, m.segments, m.limit_method, m.angle_limit = width, segments, 'ANGLE', math.radians(angle)
    m.material = mat_index
    m.harden_normals = False
    if apply:
        apply_mods(o)
    return o


def box(name, size, loc=(0, 0, 0), mat=None, bev=0.0, seg=2, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    o = from_bm(name, bm, mat, smooth=False)
    if bev:
        bevel(o, bev, seg)
    o.location = loc
    if rot:
        o.rotation_euler = rot
    return o


def cylinder(name, radius, length, loc=(0, 0, 0), axis='Y', mat=None, seg=24, bev=0.0, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=radius, radius2=radius if r2 is None else r2, depth=length)
    rot = {'X': Matrix.Rotation(math.pi / 2, 3, 'Y'), 'Y': Matrix.Rotation(-math.pi / 2, 3, 'X'), 'Z': Matrix.Identity(3)}[axis]
    bmesh.ops.rotate(bm, matrix=rot, verts=bm.verts)
    o = from_bm(name, bm, mat, smooth=True)
    for p in o.data.polygons:
        if len(p.vertices) > 4:
            p.use_smooth = False
    if bev:
        bevel(o, bev, 2, 50)
    o.location = loc
    return o


def cubic_uv(o, scale, offset=0.0):
    """Box-project UVs in object space, `scale` repeats per metre."""
    me = o.data
    layer = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name='UVMap')
    mw = o.matrix_basis
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        u, v = [(1, 2), (0, 2), (0, 1)][ax]
        for li in poly.loop_indices:
            co = mw @ me.vertices[me.loops[li].vertex_index].co
            layer.data[li].uv = (co[u] * scale + offset, co[v] * scale + offset)
    return o


def displace_noise(o, amp, scale, seed=0.0):
    me = o.data
    normals = [v.normal.copy() for v in me.vertices]
    for v, n in zip(me.vertices, normals):
        v.co += n * (mnoise.noise(v.co * scale + Vector((seed, seed * 2.3, seed * 0.7))) * amp)
    me.update()
    return o


def join(objs, name):
    objs = [o for o in objs if o]
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(objs) > 1:
        bpy.ops.object.join()
    objs[0].name = name
    return objs[0]


def bvh(verts, faces):
    return BVHTree.FromPolygons([Vector(tuple(map(float, v))) for v in verts], [tuple(map(int, f)) for f in faces])


def export(path, **kw):
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', export_yup=True,
                              export_image_format='AUTO', export_apply=False,
                              export_animations=False, export_morph=False, **kw)
