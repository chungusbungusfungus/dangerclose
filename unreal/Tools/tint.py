"""R1: turn the black Fab outfit military green, then quit.

Edits the outfit materials in place (they are local, not in git): run once after unpacking, before mhshots.py.
The rifle modelled on its back (slot M_Sniper) is still there: see STATUS.md.

Run with: UnrealEditor DangerClose.uproject -ExecCmds="py <this file>" -unattended
"""
import time
import traceback

import unreal

OLIVE = unreal.LinearColor(0.23, 0.27, 0.13)
GAIN = 2.5  # the grey of the original times this, plus LIFT, is what gets coloured
LIFT = 0.12

assets = unreal.EditorAssetLibrary
edit = unreal.MaterialEditingLibrary


def say(text):
    unreal.log("TINT " + text)


def node(material, cls, **values):
    made = edit.create_material_expression(material, cls, -600, 900)
    for key, value in values.items():
        made.set_editor_property(key, value)
    return made


def tint(material):
    base = unreal.MaterialProperty.MP_BASE_COLOR
    source = edit.get_material_property_input_node(material, base)
    if source is None:
        raise RuntimeError("nothing plugged into base colour")
    output = edit.get_material_property_input_node_output_name(material, base)
    grey = node(material, unreal.MaterialExpressionDesaturation)
    gain = node(material, unreal.MaterialExpressionMultiply, const_b=GAIN)
    lift = node(material, unreal.MaterialExpressionAdd, const_b=LIFT)
    colour = node(material, unreal.MaterialExpressionConstant3Vector, constant=OLIVE)
    result = node(material, unreal.MaterialExpressionMultiply)
    edit.connect_material_expressions(source, output, grey, "")
    edit.connect_material_expressions(grey, "", gain, "A")
    edit.connect_material_expressions(gain, "", lift, "A")
    edit.connect_material_expressions(lift, "", result, "A")
    edit.connect_material_expressions(colour, "", result, "B")
    edit.connect_material_property(result, "", base)


def run():
    paths = []
    for folder in ("/Game/Outfits", "/Game/MetaHumans/MH_Soldier"):
        paths += assets.list_assets(folder, recursive=True)
    for path in paths:
        name = path.rsplit(".", 1)[-1]
        if not name.startswith(("M_Textureset", "M_Helmet")):
            continue
        material = unreal.load_asset(path)
        if not isinstance(material, unreal.Material):
            continue
        try:
            if edit.get_material_property_input_node(material, unreal.MaterialProperty.MP_BASE_COLOR).get_class().get_name() == "MaterialExpressionMultiply":
                continue  # already tinted
            tint(material)
            edit.recompile_material(material)
            assets.save_loaded_asset(material)
            say("done " + path)
        except Exception:
            say("FAILED " + path + " " + traceback.format_exc())


started = time.time()


def tick(_delta):
    if time.time() - started < 30:
        return
    unreal.unregister_slate_post_tick_callback(handle)
    try:
        run()
    except Exception:
        say("FAILED " + traceback.format_exc())
    unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(tick)
