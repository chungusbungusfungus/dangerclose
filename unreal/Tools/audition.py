"""R1 motion audition: play each zombie motion on its pack's mannequin and save frames to
Saved/Audition/<pack>__<name>__<n>.png, with clips.json listing them. Then quit the editor.

Run with: powershell -File unreal/Tools/audition.ps1
The packs are free Fab downloads, kept out of git (see ASSETS.md).
"""
import json
import os

import unreal

OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Audition")
LEVEL = "/Game/Casting/Audition"
FPS = 10
MAX_SECONDS = 5.0
WIDTH, HEIGHT = 320, 360

QUOKKA = "/Game/ZombieAnimationPack"
COSINDRA = "/Game/InfectedNPCSampler"
GEM = "/Game/FreeZombieVol1"
DARKANIA = "/Game/DramaticDeath"  # CC BY 4.0, credit Darkania Works
# long death performances: fewer frames a second, more seconds, so the review page stays small
SLOW = {"Darkania": (6, 10.0)}

PACKS = {
    "QuokkaVoid": (
        QUOKKA + "/Demo/EpicContent/Mannequin_UE5/Meshes/SK_Manny_Simple",
        QUOKKA + "/Animations/Mannequin_UE5",
        ["anim_Walk", "anim_Run", "anim_Attack", "anim_Burst_A", "anim_Burst_B", "anim_Burst_C"],
    ),
    "Cosindra": (
        COSINDRA + "/Characters/Mannequins/Meshes/SKM_Manny_Simple",
        COSINDRA + "/Animations/RootMotion",
        ["A_Infected_Walk", "A_Infected_Attack", "A_Infected_Death", "A_Infected_Hit"],
    ),
    "GemGames": (
        GEM + "/Demo/Characters/Mannequins/Meshes/SKM_Quinn_Simple",
        GEM + "/Animations",
        ["Attack", "Shot"],
    ),
    "Darkania": (
        DARKANIA + "/Demo/ControlRig/Characters/Mannequins/Meshes/SKM_Manny_Simple",
        DARKANIA + "/Animations",
        ["SK_DramaticDeath"],
    ),
}

assets = unreal.EditorAssetLibrary
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world_system = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)


def spawn(cls, location=(0, 0, 0), pitch=0, yaw=0):
    return actors.spawn_actor_from_class(cls, unreal.Vector(*location), unreal.Rotator(roll=0, pitch=pitch, yaw=yaw))


if assets.does_asset_exist(LEVEL):
    levels.load_level(LEVEL)
    actors.destroy_actors(actors.get_all_level_actors())
elif not levels.new_level(LEVEL):
    raise RuntimeError("could not create " + LEVEL)

floor = spawn(unreal.StaticMeshActor)
floor.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
floor.set_actor_scale3d(unreal.Vector(40, 40, 1))
spawn(unreal.DirectionalLight, (0, 0, 500), -45, 150).light_component.set_intensity(6.0)
sky = spawn(unreal.SkyLight, (0, 0, 400))
sky.light_component.set_editor_property("real_time_capture", True)
spawn(unreal.SkyAtmosphere)

world = world_system.get_editor_world()
target = unreal.RenderingLibrary.create_render_target2d(
    world, WIDTH, HEIGHT, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
capture = spawn(unreal.SceneCapture2D)
camera = capture.capture_component2d
camera.set_editor_property("texture_target", target)
camera.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
camera.set_editor_property("capture_every_frame", False)
camera.set_editor_property("fov_angle", 45.0)

clips = []
meshes = {}
for pack, (mesh_path, folder, prefixes) in PACKS.items():
    mesh = unreal.load_asset(mesh_path)
    for path in sorted(assets.list_assets(folder, recursive=True)):
        anim = unreal.load_asset(path)
        name = anim.get_name()
        if isinstance(anim, unreal.AnimSequence) and any(name.startswith(p) for p in prefixes):
            length = anim.get_play_length()
            fps, longest = SLOW.get(pack, (FPS, MAX_SECONDS))
            frames = max(2, int(min(length, longest) * fps))
            meshes[pack] = mesh
            clips.append({"pack": pack, "name": name, "seconds": round(length, 2), "frames": frames, "fps": fps, "anim": anim})
unreal.log("AUDITION %d clips" % len(clips))

os.makedirs(OUT, exist_ok=True)
actor = None
state = {"clip": 0, "frame": 0, "wait": 120}  # first wait lets shaders compile


def pose():
    clip = clips[state["clip"]]
    actor.skeletal_mesh_component.set_position(state["frame"] / clip["fps"], False)


def start_clip():
    global actor
    if actor:
        actors.destroy_actor(actor)
    clip = clips[state["clip"]]
    actor = actors.spawn_actor_from_object(meshes[clip["pack"]], unreal.Vector(0, 0, 0))
    part = actor.skeletal_mesh_component
    part.set_update_animation_in_editor(True)
    part.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    part.set_animation(clip["anim"])
    pose()


def aim():
    """Keep the camera on the hips, three quarters from the front (the mannequin faces +Y)."""
    hips = actor.skeletal_mesh_component.get_socket_location("pelvis")
    look = unreal.Vector(hips.x, hips.y, 90)
    eye = unreal.Vector(hips.x + 270, hips.y + 270, 150)
    capture.set_actor_location_and_rotation(
        eye, unreal.MathLibrary.find_look_at_rotation(eye, look), False, False)


def tick(_delta):
    if state["wait"] > 0:
        state["wait"] -= 1
        return
    if actor is None:
        start_clip()
        state["wait"] = 30
        return
    clip = clips[state["clip"]]
    aim()
    camera.capture_scene()
    file = "%s__%s__%02d.png" % (clip["pack"], clip["name"], state["frame"])
    unreal.RenderingLibrary.export_render_target(world, target, OUT, file)
    state["frame"] += 1
    if state["frame"] == clip["frames"]:
        state.update(clip=state["clip"] + 1, frame=0)
        if state["clip"] == len(clips):
            with open(os.path.join(OUT, "clips.json"), "w") as out:
                json.dump([{k: v for k, v in c.items() if k != "anim"} for c in clips], out)
            unreal.unregister_slate_post_tick_callback(handle)
            unreal.SystemLibrary.quit_editor()
            return
        start_clip()
        state["wait"] = 5
    else:
        pose()
        state["wait"] = 2


handle = unreal.register_slate_post_tick_callback(tick)
