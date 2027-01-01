"""R1: make the MetaHuman soldier and zombie bases, then quit the editor.

Creates /Game/MetaHumans/<name>, auto-rigs it and downloads skin textures (both use Epic's cloud, so the
editor must be signed in), then builds a game-ready character. Each step logs a METAHUMAN line.

Run with: powershell -File unreal/Tools/metahuman.ps1
"""
import time
import traceback

import unreal

FOLDER = "/Game/MetaHumans"
# name: skin tone (u, v)
CAST = {"MH_Soldier": (0.35, 0.45), "MH_Zombie": (0.15, 0.80)}

assets = unreal.EditorAssetLibrary


def say(text):
    unreal.log("METAHUMAN " + text)


def make(name, tone):
    path = "%s/%s" % (FOLDER, name)
    character = unreal.load_asset(path) if assets.does_asset_exist(path) else \
        unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            asset_name=name, package_path=FOLDER, asset_class=unreal.MetaHumanCharacter,
            factory=unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
    system = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    if not system.try_add_object_to_edit(character):
        raise RuntimeError("cannot open " + name)
    try:
        settings = character.get_editor_property("skin_settings")
        skin = settings.skin
        skin.u, skin.v = tone
        settings.skin = skin
        system.commit_skin_settings(character, settings)

        rig = unreal.MetaHumanCharacterAutoRiggingRequestParams()
        rig.blocking, rig.report_progress = True, False
        rig.rig_type = unreal.MetaHumanRigType.JOINTS_ONLY
        say(name + " auto rig requested")
        system.request_auto_rigging(character, rig)

        textures = unreal.MetaHumanCharacterTextureRequestParams()
        textures.blocking, textures.report_progress = True, False
        say(name + " textures requested")
        system.request_texture_sources(character, textures)

        build = unreal.MetaHumanCharacterEditorBuildParameters()
        build.pipeline_type = unreal.MetaHumanDefaultPipelineType.OPTIMIZED
        build.pipeline_quality = unreal.MetaHumanQualityLevel.HIGH
        build.absolute_build_path = FOLDER
        build.common_folder_path = FOLDER + "/Common"
        build.enable_wardrobe_item_validation = False
        say(name + " building")
        system.build_meta_human(character=character, params=build)
        say(name + " built")
    finally:
        if system.is_object_added_for_editing(character):
            system.remove_object_to_edit(character)
    assets.save_directory(FOLDER)


started = time.time()


def tick(_delta):
    if time.time() - started < 45:
        return
    unreal.unregister_slate_post_tick_callback(handle)
    for name, tone in CAST.items():
        if assets.does_asset_exist("%s/%s/BP_%s" % (FOLDER, name, name)):
            say(name + " already built")
            continue
        try:
            make(name, tone)
        except Exception:
            say(name + " FAILED " + traceback.format_exc())
    assets.save_directory(FOLDER)
    say("done")
    unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(tick)
