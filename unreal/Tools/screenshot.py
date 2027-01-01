"""Open the start level (make it if missing), save a screenshot to Saved/Proof, then quit the editor.

Run with: powershell -File unreal/Tools/screenshot.ps1
"""
import os
import time

import unreal

LEVEL = "/Game/Maps/Start"
SHOT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Proof", "start.png")

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if unreal.EditorAssetLibrary.does_asset_exist(LEVEL):
    levels.load_level(LEVEL)
else:
    levels.new_level_from_template(LEVEL, "/Engine/Maps/Templates/Template_Default")
    levels.save_current_level()

os.makedirs(os.path.dirname(SHOT), exist_ok=True)
if os.path.exists(SHOT):
    os.remove(SHOT)

started = time.time()
asked = False


def tick(_delta):
    global asked
    waited = time.time() - started
    if not asked and waited > 30:  # let shaders and textures settle
        unreal.AutomationLibrary.take_high_res_screenshot(1920, 1080, SHOT)
        asked = True
    elif asked and (os.path.exists(SHOT) and waited > 35 or waited > 180):
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.log("PROOF screenshot " + ("saved " + SHOT if os.path.exists(SHOT) else "MISSING"))
        unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(tick)
