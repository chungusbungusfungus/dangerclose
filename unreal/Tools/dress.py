"""R1: put the free Fab outfit and helmet on MH_Soldier and build the free Death Walker zombie, then quit.

Needs the two Fab packages unpacked into Content/Outfits and Content/EditableCharacters (see ASSETS.md).
Delete Content/MetaHumans/MH_Soldier first to rebuild the soldier. Logs DRESS lines.

Run with: UnrealEditor DangerClose.uproject -ExecCmds="py <this file>"
"""
import time
import traceback

import unreal

FOLDER = "/Game/MetaHumans"
SOLDIER = FOLDER + "/MH_Soldier"
ZOMBIE = "/Game/EditableCharacters/Walker/Walker"
OUTFITS = ["/Game/Outfits/Soldier_Outfit_v1/WI_Soldier_Outfit_v1",
           "/Game/Outfits/Helmet_Outfit_v1/WI_Helmet_Outfit_v1"]

assets = unreal.EditorAssetLibrary


def say(text):
    unreal.log("DRESS " + text)


def build(system, character):
    params = unreal.MetaHumanCharacterEditorBuildParameters()
    params.pipeline_type = unreal.MetaHumanDefaultPipelineType.OPTIMIZED
    params.pipeline_quality = unreal.MetaHumanQualityLevel.HIGH
    params.absolute_build_path = FOLDER
    params.common_folder_path = FOLDER + "/Common"
    params.enable_wardrobe_item_validation = False
    system.build_meta_human(character=character, params=params)


def rig_and_texture(system, character):
    rig = unreal.MetaHumanCharacterAutoRiggingRequestParams()
    rig.blocking, rig.report_progress = True, False
    rig.rig_type = unreal.MetaHumanRigType.JOINTS_ONLY
    system.request_auto_rigging(character, rig)
    textures = unreal.MetaHumanCharacterTextureRequestParams()
    textures.blocking, textures.report_progress = True, False
    system.request_texture_sources(character, textures)


def dress(character):
    collection = character.internal_collection
    for path in OUTFITS:
        key = collection.try_add_item_from_wardrobe_item("Outfits", unreal.load_asset(path))
        added = collection.default_instance.try_add_slot_selection(
            unreal.MetaHumanPipelineSlotSelection(slot_name="Outfits", selected_item=key))
        say("%s selected: %s" % (path.rsplit("/", 1)[1], added))


def run(path, clothe):
    name = path.rsplit("/", 1)[1]
    if assets.does_asset_exist("%s/%s/BP_%s" % (FOLDER, name, name)):
        say(name + " already built")
        return
    character = unreal.load_asset(path)
    if clothe:
        dress(character)
    system = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    if not system.try_add_object_to_edit(character):
        raise RuntimeError("cannot open " + name)
    try:
        try:
            build(system, character)
        except Exception as error:
            say("%s did not build as it came (%s); rigging first" % (name, error))
            rig_and_texture(system, character)
            build(system, character)
        say(name + " built")
    finally:
        if system.is_object_added_for_editing(character):
            system.remove_object_to_edit(character)
    assets.save_loaded_asset(character)
    assets.save_directory(FOLDER)


started = time.time()


def tick(_delta):
    if time.time() - started < 45:
        return
    unreal.unregister_slate_post_tick_callback(handle)
    for path, clothe in ((SOLDIER, True), (ZOMBIE, False)):
        try:
            run(path, clothe)
        except Exception:
            say(path + " FAILED " + traceback.format_exc())
    say("done")
    unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(tick)
