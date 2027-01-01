"""A street at night by firelight (look D), with buildings, props, soldiers and zombies.

Uses only what is already in this repo (all listed in ASSETS.md). Imports into /Game/Street the first
time, builds /Game/Street/Street, saves pictures to Saved/Street and quits the editor.

Run with: powershell -File unreal/Tools/street.ps1
"""
import math
import os
import random
import time

import unreal

PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
REPO = os.path.abspath(os.path.join(PROJECT, ".."))
ASSETS = os.path.join(REPO, "public", "assets")
POSED = os.path.join(PROJECT, "Saved", "Street", "posed")
OUT = os.path.join(PROJECT, "Saved", "Street")
ROOT = "/Game/Street"
LEVEL = ROOT + "/Street"

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
random.seed(7)


# ---------------------------------------------------------------- imports
def import_file(path, folder):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])


def meshes(path, name):
    folder = ROOT + "/Models/" + name
    if not lib.does_directory_exist(folder):
        import_file(path, folder)
        lib.save_directory(folder)
    found = [unreal.load_asset(p) for p in lib.list_assets(folder, recursive=True)]
    result = [a for a in found if isinstance(a, (unreal.SkeletalMesh, unreal.StaticMesh))]
    if not result:
        unreal.log_warning("STREET no meshes for " + name)
    return result


def texture(relative, kind="colour"):
    base = os.path.splitext(os.path.basename(relative))[0]
    asset = "%s/Textures/%s" % (ROOT, base)
    if not lib.does_asset_exist(asset):
        import_file(os.path.join(ASSETS, "buildings", relative), ROOT + "/Textures")
        tex = unreal.load_asset(asset)
        if kind == "normal":
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("flip_green_channel", True)
        elif kind == "linear":
            tex.set_editor_property("srgb", False)
        lib.save_loaded_asset(tex)
    return unreal.load_asset(asset)


# ---------------------------------------------------------------- materials
def node(mat, cls, x, y, **props):
    expression = mel.create_material_expression(mat, cls, x, y)
    for key, value in props.items():
        expression.set_editor_property(key, value)
    return expression


def scalar(mat, name, value, y):
    return node(mat, unreal.MaterialExpressionScalarParameter, -900, y, parameter_name=name, default_value=value)


def vector(mat, name, value, y):
    return node(mat, unreal.MaterialExpressionVectorParameter, -600, y, parameter_name=name,
                default_value=unreal.LinearColor(*value))


def times(mat, a, b, y, a_out="", b_out=""):
    product = node(mat, unreal.MaterialExpressionMultiply, -250, y)
    mel.connect_material_expressions(a, a_out, product, "A")
    mel.connect_material_expressions(b, b_out, product, "B")
    return product


def master(name, textured, blend=None):
    path = ROOT + "/Materials/" + name
    if lib.does_asset_exist(path):
        return unreal.load_asset(path)
    mat = tools.create_asset(name, ROOT + "/Materials", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)
    if blend is not None:
        mat.set_editor_property("blend_mode", blend)
        mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    tint = vector(mat, "Tint", (1, 1, 1, 1), 0)
    base = tint
    if textured:
        coords = node(mat, unreal.MaterialExpressionTextureCoordinate, -1200, 500)
        tiling = node(mat, unreal.MaterialExpressionAppendVector, -1050, 600)
        mel.connect_material_expressions(scalar(mat, "TileU", 1.0, 600), "", tiling, "A")
        mel.connect_material_expressions(scalar(mat, "TileV", 1.0, 700), "", tiling, "B")
        uv = times(mat, coords, tiling, 550)

        def sample(param, default, sampler, y):
            s = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -700, y,
                     parameter_name=param, texture=default, sampler_type=sampler)
            mel.connect_material_expressions(uv, "", s, "UVs")
            return s

        colour = sample("Colour", unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"),
                        unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, 200)
        base = times(mat, colour, tint, 100, "RGB")
        if blend is None:
            normal = sample("Normal", unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"),
                            unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, 800)
            mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
            rough = sample("Rough", texture("ph/concrete_wall_008_rough.jpg", "linear"),
                           unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 1100)
            mel.connect_material_property(times(mat, rough, scalar(mat, "Roughness", 1.0, 1300), 1200, "R"),
                                          "", unreal.MaterialProperty.MP_ROUGHNESS)
        else:
            alpha = times(mat, colour, scalar(mat, "Opacity", 1.0, 400), 400, "A")
            mel.connect_material_property(alpha, "", unreal.MaterialProperty.MP_OPACITY)
    else:
        mel.connect_material_property(scalar(mat, "Roughness", 0.8, 200), "", unreal.MaterialProperty.MP_ROUGHNESS)
        if blend is not None:
            mel.connect_material_property(scalar(mat, "Opacity", 0.25, 300), "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(scalar(mat, "Metallic", 0.0, 900), "", unreal.MaterialProperty.MP_METALLIC)
    glow = vector(mat, "Glow", (0, 0, 0, 1), 1500)
    mel.connect_material_property(times(mat, base, glow, 1500), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)
    return mat


def srgb(code):
    return tuple(((code >> shift & 255) / 255.0) ** 2.2 for shift in (16, 8, 0)) + (1.0,)


def instance(name, parent, vectors=None, scalars=None, textures=None):
    path = ROOT + "/Materials/MI_" + name
    if lib.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mi = tools.create_asset("MI_" + name, ROOT + "/Materials", unreal.MaterialInstanceConstant,
                                unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for key, value in (vectors or {}).items():
        mel.set_material_instance_vector_parameter_value(mi, key, unreal.LinearColor(*value))
    for key, value in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, key, value)
    for key, value in (textures or {}).items():
        mel.set_material_instance_texture_parameter_value(mi, key, value)
    mel.update_material_instance(mi)
    lib.save_loaded_asset(mi)
    return mi


def building_materials():
    surface = master("M_Surface", True)
    plain = master("M_Plain", False)
    decal = master("M_Decal", True, unreal.BlendMode.BLEND_TRANSLUCENT)
    glass = master("M_Glass", False, unreal.BlendMode.BLEND_TRANSLUCENT)
    out = {}

    def photo(name, stem, tile, tint=0xffffff, metal=0.0):
        d, n, r = ("_diff", "_nor", "_rough") if stem.startswith("ph/") else ("", "_n", "_r")
        out[name] = instance(name, surface, {"Tint": srgb(tint)},
                             {"TileU": 1 / tile, "TileV": 1 / tile, "Metallic": metal},
                             {"Colour": texture(stem + d + ".jpg"), "Normal": texture(stem + n + ".jpg", "normal"),
                              "Rough": texture(stem + r + ".jpg", "linear")})

    def flat(name, tint, rough=0.8, metal=0.0, glow=(0, 0, 0)):
        out[name] = instance(name, plain, {"Tint": srgb(tint), "Glow": glow + (1,)},
                             {"Roughness": rough, "Metallic": metal})

    def picture(name, file, tint=0xffffff, glow=0.0, tile=1.0):
        out[name] = instance(name, surface, {"Tint": srgb(tint), "Glow": (glow, glow * 0.75, glow * 0.5, 1)},
                             {"TileU": tile, "TileV": tile, "Roughness": 1.0}, {"Colour": texture(file)})

    for name, stem, tile in [("brick", "ph/red_brick_03", 1.15), ("brick_mixed", "ph/brick_wall_001", 1.35),
                             ("brick_white", "ph/whitewashed_brick", 1.7), ("brick_brown", "ph/factory_brick", 1.3),
                             ("brick_old", "ph/castle_brick_02_red", 1.6), ("concrete", "ph/concrete_wall_008", 2.7),
                             ("tar", "tar", 3.0)]:
        photo(name, stem, tile)
    photo("brick_painted", "ph/painted_worn_brick", 2.0, 0xa79c92)
    photo("plywood", "ph/weathered_brown_planks", 3.4, 0xe8d6b4)
    photo("wood", "ph/weathered_brown_planks", 1.8, 0xc8b49a)
    photo("shutter", "ph/painted_metal_shutter", 1.5, 0xb4b8b0, 0.45)
    photo("shutter_rust", "ph/rusty_metal_shutter", 1.5, 0xffffff, 0.45)
    photo("stone", "ph/rough_concrete", 1.2, 0x9d9b94)
    photo("room_burnt", "ph/damaged_plaster", 2.2, 0xb4a490)
    photo("burlap", "ph/hessian_230", 0.42, 0xc9bd94)
    for name, tint, metal in [("frame", 0xcfc8b4, 0), ("trim", 0x2c4236, 0), ("door", 0x57251c, 0),
                              ("metal", 0x565b5c, 0.6), ("metal_light", 0xa9a79c, 0.35), ("iron", 0x24221f, 0.6),
                              ("blind", 0xd8d0ba, 0), ("curtain_a", 0x8a3f34, 0), ("curtain_b", 0xbfb59a, 0),
                              ("curtain_c", 0x4a5a66, 0), ("awning_a", 0x2f5a45, 0), ("awning_b", 0xd9d0b8, 0),
                              ("terracotta", 0x8a4a30, 0), ("brass", 0xa8823a, 0.9), ("furniture", 0x2a1c12, 0),
                              ("goods_a", 0x7a2f26, 0), ("goods_b", 0x8f8a78, 0), ("goods_c", 0x28455a, 0),
                              ("room_dark", 0x15120f, 0), ("room_dark_shell", 0x0c0a09, 0)]:
        flat(name, tint, 0.6 if metal else 0.85, metal)
    for name, tint in [("curtain_a_lit", 0x8a3f34), ("curtain_b_lit", 0xbfb59a), ("curtain_c_lit", 0x4a5a66)]:
        flat(name, tint, glow=(0.6, 0.36, 0.18))
    flat("room_lit_shell", 0x6a5a48, glow=(0.9, 0.5, 0.2))
    flat("room_tube_lit", 0xbdbab0, glow=(8.0, 6.5, 4.5))
    flat("room_tube_dim", 0xbdbab0, 0.3)
    picture("room_lit", "rooms.jpg", 0xb09870, 1.2)
    for lit, glow in (("lit", 0.9), ("dim", 0.0)):
        picture("room_wall_" + lit, "ph/damaged_plaster_diff.jpg", 0xb7b39c, glow, 0.4)
        picture("room_floor_" + lit, "floor.jpg", 0x9a9a9a, glow)
        picture("room_goods_" + lit, "labels.jpg", 0xffffff, glow)
        flat("room_shelf_" + lit, 0x6b5a46, glow=(glow * 0.4, glow * 0.25, glow * 0.12))
    for name in ("sign_drug", "sign_diner", "sign_tap", "sign_hardware", "sign_laundry", "sign_market"):
        picture(name, name + ".jpg", glow=0.12)
    picture("posters", "posters.jpg")
    picture("banner", "banner.jpg")
    for name, file in [("graffiti", "graffiti.png"), ("ghostsign", "ghostsign.png"), ("scorch", "scorch.png"),
                       ("streaks", "streaks.png"), ("grime", "grime.png")]:
        out[name] = instance(name, decal, {"Tint": (1, 1, 1, 1)}, {"Opacity": 0.9}, {"Colour": texture(file)})
    for name in ("glass", "glass_shop"):
        out[name] = instance(name, glass, {"Tint": srgb(0x0a1116)}, {"Roughness": 0.05, "Opacity": 0.22})
    return out, surface


# ---------------------------------------------------------------- scene
def rot(yaw=0, pitch=0, roll=0):
    return unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw)


def place(found, x, y, z=0.0, yaw=0.0, label="", materials=None, ground=False, roll=0.0):
    """Spawn every mesh of one model at the same spot. With ground, its lowest point is set at z."""
    placed = []
    for mesh in found:
        actor = actors.spawn_actor_from_object(mesh, unreal.Vector(x, y, z), rot(yaw, roll=roll))
        actor.set_actor_label(label + "_" + mesh.get_name())
        placed.append(actor)
        if materials:
            part = actor.static_mesh_component
            for index, slot in enumerate(mesh.static_materials):
                key = str(slot.material_slot_name)
                if key not in materials:
                    key = key.rsplit("_", 1)[0]  # a numbered copy of a name
                if key in materials:
                    part.set_material(index, materials[key])
                else:
                    unreal.log_warning("STREET unmatched material %s on %s" % (slot.material_slot_name, label))
    if ground and placed:
        lows = []
        for actor in placed:
            origin, extent = actor.get_actor_bounds(False)
            lows.append(origin.z - extent.z)
        lift = z - min(lows)
        for actor in placed:
            actor.add_actor_world_offset(unreal.Vector(0, 0, lift), False, False)
    return placed


def box(label, x, y, z, sx, sy, sz, mat, plane=False):
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, z), rot())
    actor.set_actor_label(label)
    shape = "/Engine/BasicShapes/Plane" if plane else "/Engine/BasicShapes/Cube"
    actor.static_mesh_component.set_static_mesh(unreal.load_asset(shape))
    actor.set_actor_scale3d(unreal.Vector(sx / 100.0, sy / 100.0, 1 if plane else sz / 100.0))
    actor.static_mesh_component.set_material(0, mat)
    return actor


def point(label, x, y, z, intensity, colour, radius=1500, shadows=True):
    light = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x, y, z), rot())
    light.set_actor_label(label)
    part = light.point_light_component
    part.set_intensity(intensity)
    part.set_light_color(unreal.LinearColor(*colour))
    part.set_attenuation_radius(radius)
    part.set_editor_property("source_radius", 12.0)
    part.set_editor_property("cast_shadows", shadows)
    return light


def build():
    if lib.does_asset_exist(LEVEL):
        levels.load_level(LEVEL)
        actors.destroy_actors(actors.get_all_level_actors())
    elif not levels.new_level(LEVEL):
        raise RuntimeError("could not create " + LEVEL)
    mats, surface = building_materials()

    def ground_mat(name, stem, tile_u, tile_v, rough=1.0, tint=0xffffff):
        return instance(name, surface, {"Tint": srgb(tint)}, {"TileU": tile_u, "TileV": tile_v, "Roughness": rough},
                        {"Colour": texture(stem + "_diff.jpg"), "Normal": texture(stem + "_nor.jpg", "normal"),
                         "Rough": texture(stem + "_rough.jpg", "linear")})

    # road along X, 10 m wide, with a pavement and kerb each side
    box("ground", 1500, 0, -2, 9000, 5000, 0, ground_mat("dirt", "ph/concrete_debris", 60, 34, tint=0x777770), plane=True)
    box("road", 1500, 0, 0, 6000, 1000, 0, ground_mat("asphalt", "ph/asphalt_02", 20, 3.33, 0.55, 0x9a9a9a), plane=True)
    paving = ground_mat("paving", "ph/concrete_pavement", 33, 1.7, 0.85)
    for side in (-1, 1):
        box("pavement", 1500, side * 650, 7, 6000, 300, 14, paving)
    for x in range(-300, 3000, 340):
        box("line", x, 0, 0.6, 170, 12, 0, instance("paint_yellow", mats["frame"].parent, {"Tint": srgb(0x8a7020)},
                                                     {"Roughness": 0.7}), plane=True)

    # buildings: fronts face +Y as modelled, width runs along +X from their origin
    def building(name, x, y, yaw):
        place(meshes(os.path.join(ASSETS, "buildings", name + ".glb"), name), x, y, 14, yaw, name, mats)

    x = -500
    for name, width in [("row_flats", 900), ("row_diner", 800), ("row_loft", 1100), ("row_hardware", 1000)]:
        building(name, x, -800, 0)
        x += width + 20
    x = -400
    for name, width in [("row_hardware", 1000), ("corner_tap", 900), ("row_flats", 900), ("corner_drug", 900)]:
        building(name, x + width, 800, 180)
        x += width + 20
    # the far end of the street (yaw 90: front faces back down the road, width runs along +Y)
    building("row_loft", 3500, -1200, 90)
    building("corner_drug", 3500, -80, 90)
    building("row_diner", 3500, 840, 90)

    # props
    def prop(name, x, y, yaw=0.0, z=0.0):
        flat_on_ground = 90.0 if name == "old_tyre" else 0.0
        place(meshes(os.path.join(ASSETS, "props", name + ".glb"), name), x, y, z, yaw, name, ground=True,
              roll=flat_on_ground)

    for x, y, yaw in [(-330, 190, 84), (-340, 370, 97), (330, -430, 20), (1500, -300, 75), (1520, -110, 100)]:
        prop("concrete_road_barrier", x, y, yaw)
    prop("covered_car", 560, 330, 68)
    prop("covered_car", 1250, -380, 105)
    prop("covered_car", 2250, 250, 20)
    prop("fire_hydrant", 250, 545, 0, 14)
    for x, y in [(60, -590), (130, -560), (820, 600), (1640, -600)]:
        prop("metal_trash_can", x, y, random.uniform(0, 360), 14)
    for x, y in [(190, -600), (220, -540), (900, 640), (870, 560), (1750, -590), (-150, -620)]:
        prop("trashbag", x, y, random.uniform(0, 360), 14)
    prop("utility_box_01", 700, -640, 90, 14)
    for x, y, yaw in [(-380, -230, 15), (-300, -320, 70), (1900, 520, 35)]:
        prop("old_military_crate", x, y, yaw)
    for x, y, z in [(-420, -420, 0), (-425, -425, 52), (-330, -450, 0), (1100, 600, 14)]:
        prop("wooden_crate_02", x, y, random.uniform(60, 120), z)
    for x, y in [(420, -470), (480, -520), (-200, 530)]:
        prop("barrel_03", x, y)
    for i in range(16):
        prop(random.choice(["cardboard_box_01", "old_tyre"]), random.uniform(-200, 2600),
             random.choice([-1, 1]) * random.uniform(360, 620), random.uniform(0, 360), 14)
    prop("water_manhole_cover", 150, -120)

    # two walls of sandbags in front of the soldiers
    bag = meshes(os.path.join(ASSETS, "buildings", "sandbags.glb"), "sandbags")
    for x0, y0, count in [(-250, -330, 6), (-180, 30, 4)]:
        for row in range(4):
            for i in range(count - row % 2):
                place(bag, x0 + random.uniform(-4, 4), y0 + i * 58 + (row % 2) * 29, 6 + row * 19,
                      90 + random.uniform(-6, 6), "bag", {"burlap": mats["burlap"]})

    # people. Models face +Y: yaw -90 looks down the street, +90 looks back at the soldiers
    def person(name, x, y, facing, z=0.0):
        place(meshes(os.path.join(POSED, name + ".glb"), name), x, y, z, facing, name, ground=True)

    for name, x, y, facing in [("soldier_aim", -340, -180, -84), ("soldier_ready", -280, 110, -104)]:
        person(name, x, y, facing)
        gun = meshes(os.path.join(POSED, name + "_rifle.glb"), name + "_rifle")
        soldiers = [a for a in actors.get_all_level_actors() if a.get_actor_label().startswith(name + "_")]
        feet = soldiers[-1].get_actor_location().z
        place(gun, x, y, feet, facing, name + "gun")
    horde = [("z_reach", 120, -20), ("z_lurch", 300, -230), ("z_shamble", 420, 90), ("z_reach2", 640, -120),
             ("z_limp", 780, 210), ("z_drunk", 900, -300), ("z_wounded", 1000, 40), ("z_lurch2", 1180, -190),
             ("z_reach", 1350, 150), ("z_shamble", 1500, -20), ("z_lurch", 1750, 260), ("z_limp", 1900, -260),
             ("z_reach2", 2150, 20), ("z_drunk", 2400, -140), ("z_wounded", 2600, 180)]
    for name, x, y in horde:
        person(name, x, y, 90 + random.uniform(-22, 22))

    # night sky with a low moon, fog, street lamps and fires
    sun = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 900), rot(35, -32))
    sun.light_component.set_intensity(0.6)
    sun.light_component.set_light_color(unreal.LinearColor(0.4, 0.55, 1.0))
    sky = actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 900), rot())
    sky.light_component.set_editor_property("real_time_capture", True)
    actors.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), rot())
    fog = actors.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0), rot())
    haze = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    haze.set_editor_property("fog_density", 0.035)
    haze.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.02, 0.03, 0.06))
    for x, y in [(150, -560), (950, 560), (1700, -560), (2700, 560)]:
        box("post", x, y, 225, 10, 10, 450, mats["iron"])
        point("lamp", x, y * 0.9, 440, 130.0, (1.0, 0.62, 0.3), 1600)
    for x, y, z, strength in [(450, -420, 170, 55.0), (1290, -260, 70, 110.0), (2260, 140, 70, 90.0)]:
        point("fire", x, y, z, strength, (1.0, 0.33, 0.07), 1400)
    point("fill", -520, -20, 260, 14.0, (1.0, 0.55, 0.25), 900, shadows=False)
    levels.save_current_level()


def camera(location, look_at, fov):
    rotation = unreal.MathLibrary.find_look_at_rotation(unreal.Vector(*location), unreal.Vector(*look_at))
    actor = actors.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*location), rotation)
    lens = actor.camera_component
    lens.set_editor_property("field_of_view", fov)
    s = lens.get_editor_property("post_process_settings")
    grade = {
        "auto_exposure_method": unreal.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure": False,
        "color_saturation": unreal.Vector4(0.92, 0.92, 0.92, 1),
        "color_contrast": unreal.Vector4(1.12, 1.12, 1.12, 1),
        "vignette_intensity": 0.7,
        "film_grain_intensity": 0.2,
    }
    for name, value in grade.items():
        s.set_editor_property("override_" + name, True)
        s.set_editor_property(name, value)
    lens.set_editor_property("post_process_settings", s)
    return actor


os.makedirs(OUT, exist_ok=True)
build()
SHOTS = [
    ("1_behind_the_line", camera((-700, 60, 230), (500, -10, 110), 78)),
    ("2_in_the_street", camera((-40, 230, 160), (700, -90, 110), 72)),
    ("3_from_above", camera((-700, -420, 1150), (800, 30, 0), 70)),
]
state = {"index": 0, "since": time.time(), "asked": False}


def tick(_delta):
    if state["index"] >= len(SHOTS):
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    name, cam = SHOTS[state["index"]]
    path = os.path.join(OUT, name + ".png")
    waited = time.time() - state["since"]
    if not state["asked"]:
        if waited > (120 if state["index"] == 0 else 20):  # shaders first
            if os.path.exists(path):
                os.remove(path)
            unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, path, cam)
            state["asked"] = True
    elif os.path.exists(path) and waited > 3 or waited > 180:
        unreal.log("STREET " + ("saved " if os.path.exists(path) else "MISSING ") + path)
        state.update(index=state["index"] + 1, since=time.time(), asked=False)


handle = unreal.register_slate_post_tick_callback(tick)
