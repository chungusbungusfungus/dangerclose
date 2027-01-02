"""Fit the Fab zombie clips (UE5 mannequin) onto the current zombie (mixamo skeleton) in /Game/Anim.

Run with: UnrealEditor-Cmd.exe DangerClose.uproject -run=pythonscript -script=Tools/retarget.py
Needs /Game/Casting (casting.py) and the free packs ZombieAnimationPack and InfectedNPCSampler.
"""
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

source = unreal.load_asset("/Game/InfectedNPCSampler/Characters/Mannequins/Meshes/SKM_Manny_Simple")
target = unreal.load_asset("/Game/Casting/zombie/zombie/SkeletalMeshes/zombie_body")
if lib.does_directory_exist(OUT):
    lib.delete_directory(OUT)


def rig(name, mesh):
    asset = tools.create_asset(name, OUT, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    control = unreal.IKRigController.get_controller(asset)
    control.set_skeletal_mesh(mesh)
    control.apply_auto_generated_retarget_definition()
    control.apply_auto_fbik()
    return asset


retargeter = tools.create_asset("RTG_Zombie", OUT, unreal.IKRetargeter, unreal.IKRetargetFactory())
control = unreal.IKRetargeterController.get_controller(retargeter)
control.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, rig("IK_Mannequin", source))
control.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, rig("IK_Zombie", target))
control.add_default_ops()
control.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
control.auto_align_all_bones(unreal.RetargetSourceOrTarget.TARGET)
lib.save_directory(OUT)

for name, (path, on_spot) in CLIPS.items():
    data = lib.find_asset_data(path)
    made = unreal.IKRetargetBatchOperation.duplicate_and_retarget([data], source, target, retargeter,
                                                                  prefix="Z_", include_referenced_assets=False)
    if not made:
        unreal.log_error("RETARGET failed " + name)
        continue
    old = str(made[0].package_name)
    new = OUT + "/" + name
    if not lib.rename_asset(old, new):
        unreal.log_error("RETARGET could not move " + old)
        continue
    clip = unreal.load_asset(new)
    if on_spot:
        clip.set_editor_property("force_root_lock", True)
    lib.save_asset(new)
    unreal.log("RETARGET made %s %.2fs" % (new, clip.get_editor_property("sequence_length")))
lib.save_directory(OUT)
