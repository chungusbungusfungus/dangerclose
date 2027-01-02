"""Print the rifle's outline slice by slice along its length (mesh space: +Y is the muzzle), to place hands and sights."""
import unreal
mesh = next(a for a in (unreal.load_asset(p) for p in unreal.EditorAssetLibrary.list_assets("/Game/Casting/rifle"))
            if isinstance(a, unreal.StaticMesh) and a.get_name() == "rifle_body")
points = []
for section in range(len(mesh.static_materials)):
    points += unreal.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, section)[0]
for y in range(-12, 52, 4):
    part = [p for p in points if y - 2 <= p.y < y + 2]
    if part:
        unreal.log("SLICE y %d z %.1f..%.1f x %.1f..%.1f" % (y, min(p.z for p in part), max(p.z for p in part), min(p.x for p in part), max(p.x for p in part)))
