"""Turns Poly Haven downloads (CC0, see ASSETS.md) into game files.

    python tools/art/import_ph.py <download dir> public/assets

The download dir has one folder per asset id: diff.jpg/nor.jpg/rough.jpg for surfaces,
<size>.hdr for skies, <id>.gltf plus its files for props.
"""
import shutil, sys
from pathlib import Path
from PIL import Image
import bpy

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
PROPS = {  # id: (texture size, triangle budget)
    'covered_car': (1024, 14000), 'fire_hydrant': (512, 5000), 'concrete_road_barrier': (512, 2500), 'trashbag': (512, 4000),
    'metal_trash_can': (512, 4000), 'old_military_crate': (512, 4000), 'utility_box_01': (512, 3000), 'barrel_03': (512, 3000),
    'cardboard_box_01': (512, 4000), 'old_tyre': (512, 2500), 'water_manhole_cover': (512, 1500), 'wooden_crate_02': (512, 1200),
}

# some downloads hold two variants side by side: the one to keep, and its x offset
VARIANT = {
    'fire_hydrant': (lambda n: n.endswith('_aged'), 0.3),
    'metal_trash_can': (lambda n: '_rust' in n, -0.5),
    'old_military_crate': (lambda n: n.endswith('_a'), -0.5),
}

for folder in sorted(SRC.iterdir()):
    name = folder.name
    if (folder / 'diff.jpg').exists() and (folder / 'nor.jpg').exists():
        (OUT / 'buildings' / 'ph').mkdir(parents=True, exist_ok=True)
        for kind in ('diff', 'nor', 'rough'):
            Image.open(folder / f'{kind}.jpg').convert('RGB').save(OUT / 'buildings' / 'ph' / f'{name}_{kind}.jpg', quality=82)
    for hdr in folder.glob('*.hdr'):
        shutil.copy(hdr, OUT / 'env' / f'{name}_{hdr.stem}.hdr')
    if name not in PROPS:
        continue
    size, budget = PROPS[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(folder / f'{name}.gltf'))
    for image in bpy.data.images:
        if image.size[0] > size:
            image.scale(size, size)
            image.pack()
    if name in VARIANT:
        keep, offset = VARIANT[name]
        for o in list(bpy.context.scene.objects):
            if not keep(o.name):
                bpy.data.objects.remove(o)
        for o in bpy.context.scene.objects:
            if o.parent is None:
                o.location.x -= offset
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    total = sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons)
    if total > budget:
        for o in meshes:
            o.data = o.data.copy()
            bpy.context.view_layer.objects.active = o
            mod = o.modifiers.new('less', 'DECIMATE')
            mod.ratio = budget / total
            bpy.ops.object.modifier_apply(modifier='less')
    (OUT / 'props').mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / 'props' / f'{name}.glb'), export_format='GLB', export_image_format='JPEG', export_jpeg_quality=80)
    print('prop', name, total, '->', min(total, budget))
