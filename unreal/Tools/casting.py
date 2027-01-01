"""R1 casting stage: soldier, zombie and rifle side by side, day and night.

Imports the models into /Game/Casting the first time (after that the old browser-game folders are not
needed), builds the stage, saves six pictures to Saved/Casting and quits the editor.

Run with: powershell -File unreal/Tools/casting.ps1
"""
import os
import time

import unreal

PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
REPO = os.path.abspath(os.path.join(PROJECT, ".."))
OUT = os.path.join(PROJECT, "Saved", "Casting")
LEVEL = "/Game/Casting/Casting"

# name: (old file it was imported from, y position in cm)
CAST = {
    "soldier": ("public/assets/characters/soldier.glb", -90),
    "zombie": ("public/assets/characters/zombie.glb", 90),
    "rifle": ("public/assets/weapons/vk7.glb", 0),
}

assets = unreal.EditorAssetLibrary
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def meshes(name):
    folder = "/Game/Casting/" + name
    if not assets.does_directory_exist(folder):
        task = unreal.AssetImportTask()
        task.filename = os.path.join(REPO, CAST[name][0])
        task.destination_path = folder
        task.automated = True
        task.save = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        assets.save_directory(folder)
    found = [unreal.load_asset(p) for p in assets.list_assets(folder, recursive=True)]
    result = [a for a in found if isinstance(a, (unreal.SkeletalMesh, unreal.StaticMesh))]
    unreal.log("CASTING %s: %d meshes" % (name, len(result)))
    return result


def spawn(cls, location, rotation=(0, 0, 0)):
    pitch, yaw, roll = rotation
    return actors.spawn_actor_from_class(
        cls, unreal.Vector(*location), unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw))


def build():
    # new_level fails if the stage already exists, which would leave the start map open and
    # build on top of it. So open the old stage and empty it instead.
    if assets.does_asset_exist(LEVEL):
        levels.load_level(LEVEL)
        actors.destroy_actors(actors.get_all_level_actors())
    elif not levels.new_level(LEVEL):
        raise RuntimeError("could not create " + LEVEL)
    floor = spawn(unreal.StaticMeshActor, (0, 0, 0))
    floor.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    floor.set_actor_scale3d(unreal.Vector(60, 60, 1))

    for name, (_, y) in CAST.items():
        height = 110 if name == "rifle" else 0
        for mesh in meshes(name):
            # the people are modelled facing +Y; turn them to face the cameras on +X
            turn = unreal.Rotator(roll=0, pitch=0, yaw=0 if name == "rifle" else -90)
            actor = actors.spawn_actor_from_object(mesh, unreal.Vector(0, y, height), turn)
            actor.set_actor_label(name + "_" + mesh.get_name())

    sun = spawn(unreal.DirectionalLight, (0, 0, 500), (-45, 150, 0))
    sun.set_actor_label("sun")
    sky = spawn(unreal.SkyLight, (0, 0, 400))
    sky.light_component.set_editor_property("real_time_capture", True)
    spawn(unreal.SkyAtmosphere, (0, 0, 0))
    lamp = spawn(unreal.PointLight, (180, 220, 260))
    lamp.set_actor_label("lamp")
    levels.save_current_level()


def light(night):
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label == "sun":
            part = actor.light_component
            part.set_intensity(0.3 if night else 6.0)
            part.set_light_color(unreal.LinearColor(0.45, 0.6, 1.0) if night else unreal.LinearColor(1.0, 0.95, 0.88))
        elif label == "lamp":
            part = actor.light_component
            part.set_intensity(35.0 if night else 0.0)
            part.set_light_color(unreal.LinearColor(1.0, 0.55, 0.2))


def camera(location, look_at):
    rotation = unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*location), unreal.Vector(*look_at))
    actor = actors.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*location), rotation)
    # Fixed exposure, so night looks like night instead of being brightened automatically.
    part = actor.camera_component
    settings = part.get_editor_property("post_process_settings")
    settings.set_editor_property("override_auto_exposure_method", True)
    settings.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
    settings.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    settings.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    part.set_editor_property("post_process_settings", settings)
    return actor


os.makedirs(OUT, exist_ok=True)
build()
VIEWS = [
    ("side", camera((420, 0, 130), (0, 0, 100))),
    ("soldier_face", camera((150, -90, 165), (0, -90, 160))),
    ("zombie_2m", camera((200, 90, 150), (0, 90, 135))),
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
        settle = 60 if state["index"] == 0 else 10  # shaders first, then exposure
        if waited > settle:
            if os.path.exists(path):
                os.remove(path)
            unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, path, cam)
            state["asked"] = True
    elif os.path.exists(path) and waited > 3 or waited > 120:
        unreal.log("CASTING " + ("saved " if os.path.exists(path) else "MISSING ") + path)
        state.update(index=state["index"] + 1, since=time.time(), asked=False)
        return


handle = unreal.register_slate_post_tick_callback(tick)
