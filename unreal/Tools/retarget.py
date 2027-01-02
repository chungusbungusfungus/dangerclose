"""Fit the Fab zombie clips (UE5 mannequin) onto the current zombie (mixamo skeleton) in /Game/Anim.

Run with: UnrealEditor-Cmd.exe DangerClose.uproject -run=pythonscript -script=Tools/retarget.py
Needs /Game/Casting (casting.py) and the free packs ZombieAnimationPack and InfectedNPCSampler.
"""
import os
import shutil

import unreal

lib = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
OUT = "/Game/Anim"
PACK = "/Game/ZombieAnimationPack/Animations/Mannequin_UE5/anim_"
INFECTED = "/Game/InfectedNPCSampler/Animations/RootMotion/A_Infected_"
# name in the game: (source clip, stays on the spot)
CLIPS = {
    "walk_a": (PACK + "Walk_A", True), "walk_b": (PACK + "Walk_B", True), "walk_c": (PACK + "Walk_C", True),
    "run": (PACK + "Run_A", True), "attack_a": (PACK + "Attack_A", True), "attack_b": (PACK + "Attack_B", True),
    "death_back": (INFECTED + "Death_Back", False), "death_forward": (INFECTED + "Death_Forward", False),
}

# the soldier takes the rifle animations that ship with the engine's templates
MANNEQUINS = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.engine_dir()), "..",
                          "Templates", "TemplateResources", "High", "Characters", "Content", "Mannequins")
HERE = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Characters", "Mannequins")
if not os.path.isdir(HERE):
    shutil.copytree(MANNEQUINS, HERE)
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game/Characters"], True)
RIFLE = "/Game/Characters/Mannequins/Anims/"
SOLDIER = {
    "s_idle": (RIFLE + "Rifle/MF_Rifle_Idle_ADS", True), "s_walk": (RIFLE + "Rifle/Walk/MF_Rifle_Walk_Fwd", True),
    "s_reload": (RIFLE + "Rifle/MM_Rifle_Reload", True),
}

if lib.does_directory_exist(OUT):
    lib.delete_directory(OUT)


def rig(name, mesh):
    asset = tools.create_asset(name, OUT, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    control = unreal.IKRigController.get_controller(asset)
    control.set_skeletal_mesh(mesh)
    control.apply_auto_generated_retarget_definition()
    control.apply_auto_fbik()
    return asset




def fit(label, clips, source_path, target_path):
    source = unreal.load_asset(source_path)
    target = unreal.load_asset(target_path)
    retargeter = tools.create_asset("RTG_" + label, OUT, unreal.IKRetargeter, unreal.IKRetargetFactory())
    control = unreal.IKRetargeterController.get_controller(retargeter)
    control.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, rig("IK_" + label + "_from", source))
    control.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, rig("IK_" + label, target))
    control.add_default_ops()
    # this skeleton's root IS its hips, so the step that writes root motion would put them on the floor
    for index in range(control.get_num_retarget_ops()):
        op = str(control.get_op_name(index))
        if "Root" in op:
            control.set_retarget_op_enabled(index, False)
        unreal.log("RETARGET op %s %s" % (op, "off" if "Root" in op else "on"))
    control.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    control.auto_align_all_bones(unreal.RetargetSourceOrTarget.TARGET)
    lib.save_directory(OUT)
    for name, (path, on_spot) in clips.items():
        made = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
            [lib.find_asset_data(path)], source, target, retargeter, prefix="Z_", include_referenced_assets=False)
        if not made:
            unreal.log_error("RETARGET failed " + name)
            continue
        new = OUT + "/" + name
        if not lib.rename_asset(str(made[0].package_name), new):
            unreal.log_error("RETARGET could not move " + name)
            continue
        clip = unreal.load_asset(new)
        # no root lock: the hips are this skeleton's root, and locking them drops the body; the game holds it on the spot
        clip.set_editor_property("force_root_lock", False)
        # a fall IS the hips moving; with root motion on, the game pins them and the dead stay standing
        if not on_spot:
            clip.set_editor_property("enable_root_motion", False)
        # on the spot: hold the hips where this clip starts, not at the standing pose, or walking knees come up
        else:
            clip.set_editor_property("root_motion_root_lock", unreal.RootMotionRootLock.ANIM_FIRST_FRAME)
        lib.save_asset(new)
        unreal.log("RETARGET made %s %.2fs" % (new, clip.get_editor_property("sequence_length")))


fit("Zombie", CLIPS, "/Game/InfectedNPCSampler/Characters/Mannequins/Meshes/SKM_Manny_Simple",
    "/Game/Casting/zombie/zombie/SkeletalMeshes/zombie_body")
fit("Soldier", SOLDIER, RIFLE.replace("Anims/", "Meshes/SKM_Manny_Simple"),
    "/Game/Casting/soldier/soldier/SkeletalMeshes/soldier_body")
# the templates' death clip came out upright and sliding; the fall that works on the dead works on soldiers too
fit("Fall", {"s_death": (INFECTED + "Death_Back", False)}, "/Game/InfectedNPCSampler/Characters/Mannequins/Meshes/SKM_Manny_Simple",
    "/Game/Casting/soldier/soldier/SkeletalMeshes/soldier_body")

# simpler versions for far away, or a crowd costs too much to draw
skeletal = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
for folder in ("zombie/zombie", "soldier/soldier"):
    for path in lib.list_assets("/Game/Casting/%s/SkeletalMeshes" % folder):
        mesh = unreal.load_asset(path)
        if isinstance(mesh, unreal.SkeletalMesh) and skeletal.get_lod_count(mesh) < 4:
            skeletal.regenerate_lod(mesh, 4)
            lib.save_loaded_asset(mesh)
            unreal.log("RETARGET lods %s %d" % (mesh.get_name(), skeletal.get_lod_count(mesh)))
lib.save_directory(OUT)
