"""Make our own soft puff (fire, smoke, blasts) and sunset sky materials in /Game/FX. No outside assets.

Run with: UnrealEditor-Cmd.exe DangerClose.uproject -run=pythonscript -script=Tools/fx.py -AllowCommandletRendering
"""
import unreal

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
OUT = "/Game/FX"
if lib.does_directory_exist(OUT):
    lib.delete_directory(OUT)


def material(name):
    mat = tools.create_asset(name, OUT, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    return mat


def node(mat, cls, **props):
    n = mel.create_material_expression(mat, cls, -600, 0)
    for key, value in props.items():
        n.set_editor_property(key, value)
    return n


def custom(mat, code, inputs, size):
    """one line of shader code with named inputs: [(name, node)]"""
    n = node(mat, unreal.MaterialExpressionCustom, code=code, output_type=size)
    pins = []
    for name, _ in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    n.set_editor_property("inputs", pins)
    for name, source in inputs:
        mel.connect_material_expressions(source, "", n, name)
    return n


def finish(mat):
    mel.recompile_material(mat)
    lib.save_loaded_asset(mat)


# a ball that is thick in the middle, ragged at the edge and churning
puff = material("M_DCPuff")
puff.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
tint = node(puff, unreal.MaterialExpressionVectorParameter, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
glow = node(puff, unreal.MaterialExpressionScalarParameter, parameter_name="Glow", default_value=1.0)
alpha = node(puff, unreal.MaterialExpressionScalarParameter, parameter_name="Opacity", default_value=0.8)
world = node(puff, unreal.MaterialExpressionWorldPosition)
clock = node(puff, unreal.MaterialExpressionTime)
normal = node(puff, unreal.MaterialExpressionPixelNormalWS)
view = node(puff, unreal.MaterialExpressionCameraVectorWS)
churn = custom(puff, "return P * 0.01 + float3(0, 0, -T * 0.8);", [("P", world), ("T", clock)], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
noise = node(puff, unreal.MaterialExpressionNoise, noise_function=unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_TEX,
             scale=1.0, levels=2, output_min=0.0, output_max=1.0, turbulence=False, quality=1)
mel.connect_material_expressions(churn, "", noise, "Position")
thick = custom(puff, "float f = saturate(abs(dot(normalize(N), V))); return saturate(pow(f, 2.0) * saturate(Q * 3.4 - 1.25) * 1.5) * A;",
               [("N", normal), ("V", view), ("Q", noise), ("A", alpha)], unreal.CustomMaterialOutputType.CMOT_FLOAT1)
colour = custom(puff, "return C.rgb * G * (0.55 + 0.9 * Q);", [("C", tint), ("G", glow), ("Q", noise)], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.connect_material_property(thick, "", unreal.MaterialProperty.MP_OPACITY)
finish(puff)

# dusk: deep blue overhead falling to a burnt orange horizon
sky = material("M_DCSky")
sky.set_editor_property("two_sided", True)
sky.set_editor_property("is_sky", True)
view = node(sky, unreal.MaterialExpressionCameraVectorWS)
dusk = custom(sky, "float h = saturate(-V.z);"
                   "float3 c = lerp(float3(0.55, 0.20, 0.055), float3(0.10, 0.065, 0.10), saturate(h * 5.0));"
                   "return lerp(c, float3(0.006, 0.014, 0.045), saturate((h - 0.16) * 3.0));",
              [("V", view)], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
mel.connect_material_property(dusk, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
finish(sky)
unreal.log("DCFX done")

# the rifle optic's lens: a faint tint you look through
glass = material("M_DCGlass")
glass.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
glass.set_editor_property("two_sided", True)
mel.connect_material_property(node(glass, unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.05, 0.12, 0.09, 1)),
                              "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.connect_material_property(node(glass, unreal.MaterialExpressionConstant, r=0.08), "", unreal.MaterialProperty.MP_OPACITY)
mel.recompile_material(glass)
lib.save_asset(OUT + "/M_DCGlass")
unreal.log("FX made glass")
