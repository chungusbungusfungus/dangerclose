"""R1: pictures of the MetaHuman bases beside the current soldier and zombie, day and night.

Uses the casting stage (run casting.ps1 first) without saving over it, writes Saved/MetaHumanShots and quits.

Run with: UnrealEditor DangerClose.uproject -ExecCmds="py <this file>" -unattended
"""
import os
import time

import unreal

OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()),
                   "Saved", "MetaHumanShots")

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

os.makedirs(OUT, exist_ok=True)
levels.load_level("/Game/Casting/Casting")
for name, y in (("MH_Soldier", -200), ("Walker", 200)):
    cls = unreal.EditorAssetLibrary.load_blueprint_class("/Game/MetaHumans/%s/BP_%s" % (name, name))
    # modelled facing +Y, like the others; turn to face the cameras on +X
    actors.spawn_actor_from_class(cls, unreal.Vector(0, y, 0), unreal.Rotator(roll=0, pitch=0, yaw=-90))


def camera(location, look_at):
    rotation = unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*location), unreal.Vector(*look_at))
    actor = actors.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*location), rotation)
    part = actor.camera_component
    settings = part.get_editor_property("post_process_settings")
    settings.set_editor_property("override_auto_exposure_method", True)
    settings.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
    settings.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    settings.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    part.set_editor_property("post_process_settings", settings)
    return actor


def light(night):
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label == "sun":
            actor.light_component.set_intensity(0.3 if night else 6.0)
            actor.light_component.set_light_color(
                unreal.LinearColor(0.45, 0.6, 1.0) if night else unreal.LinearColor(1.0, 0.95, 0.88))
        elif label == "lamp":
            actor.light_component.set_intensity(35.0 if night else 0.0)
            actor.light_component.set_light_color(unreal.LinearColor(1.0, 0.55, 0.2))


VIEWS = [
    ("line_up", camera((620, 0, 130), (0, 0, 100))),
    ("soldier_face", camera((110, -200, 168), (0, -200, 162))),
    ("zombie_face", camera((110, 200, 168), (0, 200, 162))),
    ("soldier_back", camera((-170, -200, 165), (0, -200, 140))),
]
SHOTS = [(night, name, cam) for night in (False, True) for name, cam in VIEWS]
state = {"index": 0, "since": time.time(), "asked": False}


def tick(_delta):
    if state["index"] >= len(SHOTS):
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    night, name, cam = SHOTS[state["index"]]
    path = os.path.join(OUT, "%s_%s.png" % (name, "night" if night else "day"))
    waited = time.time() - state["since"]
    if not state["asked"]:
        light(night)
        if waited > (120 if state["index"] == 0 else 10):  # shaders and skin textures first
            if os.path.exists(path):
                os.remove(path)
            unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, path, cam)
            state["asked"] = True
    elif os.path.exists(path) and waited > 3 or waited > 120:
        unreal.log("MHSHOT " + ("saved " if os.path.exists(path) else "MISSING ") + path)
        state.update(index=state["index"] + 1, since=time.time(), asked=False)


handle = unreal.register_slate_post_tick_callback(tick)
