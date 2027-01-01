"""Look options: the casting stage rendered in several moods, to pick a graphics style.

Needs the stage from casting.py. Saves one picture per look to Saved/Looks and quits the editor.
The stage level itself is not saved.

Run with: UnrealEditor.exe DangerClose.uproject -ExecCmds="py <this file>" -unattended
"""
import os
import time

import unreal

OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Saved", "Looks")

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# sun: (pitch, yaw, intensity, colour); lamp: (intensity, colour); fog: (density, colour)
LOOKS = {
    "a_clear_day": dict(
        sun=(-45, 150, 6.0, (1.0, 0.95, 0.88)), lamp=(0.0, (1, 1, 1)), fog=(0.0, (0, 0, 0)),
        saturation=1.0, contrast=1.0, vignette=0.4, grain=0.0),
    "b_grim_overcast": dict(
        sun=(-55, 150, 9.0, (0.75, 0.82, 0.95)), lamp=(0.0, (1, 1, 1)), fog=(0.08, (0.22, 0.25, 0.28)),
        saturation=0.55, contrast=1.02, vignette=0.7, grain=0.25),
    "c_burning_dusk": dict(
        sun=(-9, 115, 7.0, (1.0, 0.45, 0.16)), lamp=(25.0, (1.0, 0.35, 0.08)), fog=(0.05, (0.35, 0.14, 0.07)),
        saturation=1.1, contrast=1.18, vignette=0.6, grain=0.15),
    "d_night_firelight": dict(
        sun=(-35, 40, 0.8, (0.4, 0.55, 1.0)), lamp=(70.0, (1.0, 0.5, 0.15)), fog=(0.06, (0.02, 0.03, 0.06)),
        saturation=0.9, contrast=1.15, vignette=0.8, grain=0.3),
    "e_gunship_camera": dict(
        sun=(-45, 150, 6.0, (1, 1, 1)), lamp=(0.0, (1, 1, 1)), fog=(0.0, (0, 0, 0)),
        saturation=0.0, contrast=1.45, vignette=0.9, grain=0.6, above=True),
}


def find(label):
    return next(a for a in actors.get_all_level_actors() if a.get_actor_label() == label)


def apply(look, fog, cam):
    pitch, yaw, intensity, colour = look["sun"]
    sun = find("sun")
    sun.set_actor_rotation(unreal.Rotator(roll=0, pitch=pitch, yaw=yaw), False)
    sun.light_component.set_intensity(intensity)
    sun.light_component.set_light_color(unreal.LinearColor(*colour))
    lamp = find("lamp").light_component
    lamp.set_intensity(look["lamp"][0])
    lamp.set_light_color(unreal.LinearColor(*look["lamp"][1]))
    part = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    part.set_editor_property("fog_density", look["fog"][0])
    part.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(*look["fog"][1]))
    fog.set_is_temporarily_hidden_in_editor(look["fog"][0] == 0)

    lens = cam.camera_component
    s = lens.get_editor_property("post_process_settings")
    grade = {
        "auto_exposure_method": unreal.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure": False,
        "color_saturation": unreal.Vector4(*[look["saturation"]] * 3, 1),
        "color_contrast": unreal.Vector4(*[look["contrast"]] * 3, 1),
        "vignette_intensity": look["vignette"],
        "film_grain_intensity": look["grain"],
    }
    for name, value in grade.items():
        s.set_editor_property("override_" + name, True)
        s.set_editor_property(name, value)
    lens.set_editor_property("post_process_settings", s)


def camera(location, look_at):
    rotation = unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*location), unreal.Vector(*look_at))
    return actors.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*location), rotation)


os.makedirs(OUT, exist_ok=True)
levels.load_level("/Game/Casting/Casting")
fog = actors.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
street = camera((330, 150, 150), (0, -10, 100))
above = camera((650, 250, 900), (0, 0, 50))
SHOTS = list(LOOKS.items())
state = {"index": 0, "since": time.time(), "asked": False}


def tick(_delta):
    if state["index"] >= len(SHOTS):
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    name, look = SHOTS[state["index"]]
    cam = above if look.get("above") else street
    path = os.path.join(OUT, name + ".png")
    waited = time.time() - state["since"]
    if not state["asked"]:
        apply(look, fog, cam)
        if waited > (60 if state["index"] == 0 else 12):  # shaders first, then sky light
            if os.path.exists(path):
                os.remove(path)
            unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, path, cam)
            state["asked"] = True
    elif os.path.exists(path) and waited > 3 or waited > 120:
        unreal.log("LOOKS " + ("saved " if os.path.exists(path) else "MISSING ") + path)
        state.update(index=state["index"] + 1, since=time.time(), asked=False)


handle = unreal.register_slate_post_tick_callback(tick)
