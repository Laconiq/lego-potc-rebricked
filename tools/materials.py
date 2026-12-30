"""Every material of the game as tables: the `UMTL` records of all scenes (`.gsc`) and characters (`.ghg`).

    python tools/materials.py list              counts: files, materials, fields named and unnamed, the harbor's
    python tools/materials.py table [folder]    the four tables below (default folder: extracted/materials)

- materials.tsv                one row per material: its file, index and name, every field with a meaning as a column
                               (enumerations by the names the exe gives the shader), the texture of each slot by
                               name, the defines the game would build its shader with, and every other field in one
                               JSON column, so that nothing is dropped
- material_fields.tsv          one row per field of the record: where it is in the file and in the loaded material,
                               its type, its name, how it was named (read in the code, with the address; inferred from
                               the files; unknown), how many values it takes and how many materials differ from the
                               most common one, in the whole game and in the harbor
- material_shaders.tsv         one row per material and shader pass: the keys the material holds for it, one per
                               platform, and which of them the scene's shader cache (`BCSH`) holds
- material_shader_programs.tsv one row per compiled program pair of the caches: platform, key, sizes, and the
                               constants and samplers its two programs name

What a field means comes from three places in the exe (docs/materials.md): the function that writes the shader's
defines from the stage setup (0x47b980), the one that fills the shader constants from the material (0x4bac90), and the
game's shader sources (extracted/*.hlsl), which say what each define and constant does. The reader is tools/nu20.py.
"""
import collections
import json
import re
import struct
import sys
from pathlib import Path

import guard

import dat
import nu20

ROOT = Path(__file__).resolve().parents[1]

# The enumerations of the shader, in the order the exe lists their names (0x47b9b8 to 0x47d4c5).
SHADER_TYPES = ("Custom", "Water", "LEGO_Hard", "LEGO_Metallic", "LEGO_Chrome", "LEGO_Canvas", "LEGO_Flourescent",
                "LEGO_Glitter", "LEGO_Hands", "LEGO_HardRubber", "LEGO_SoftRubber", "LEGO_Pearlescent", "LEGO_Plants",
                "LEGO_Soft", "LEGO_Stippled", "LEGO_Transparent", "LEGO_SuperChar", "LEGO_GamePlayChrome",
                "LEGO_GamePlaySonar", "LEGO_Unused3", "LEGO_Unused4", "LEGO_Unused5", "LEGO_Unused6", "LEGO_Unused7",
                "LEGO_Unused8", "LEGO_Unused9", "LEGO_LAST", "Default", "DefaultRock", "DefaultMetalShiny",
                "DefaultMetalDull", "DefaultMetalChrome", "DefaultCloth", "FurFeather")
LIGHTING_MODELS = ("NonReflective", "Lambert", "BlinnPhong", "Anisotropic", "Skin", "ComplexSkin", "Hair")
FRESNEL_MODES = ("Constant", "VaryingSpecular", "VaryingDiffuseAndSpecular", "RealisticVaryingSpecular",
                 "RealisticVaryingAll")
FRESNEL_ALPHA_MODES = ("Disabled", "EdgeAlpha", "FinAlpha", "CenterAlpha")
SURFACE_MAP_METHODS = ("Smooth", "NormalMapped", "ParallaxMapped", "TangentMapped", "SelfShadowNormalMapped",
                       "DisplacementMapped")
SURFACE_MAP_FORMATS = ("xyzh", "hyzx", "xyZh", "hyZx", "xy__")
REFRACTIONS = ("Disabled", "AdditiveSpecular", "ReflectiveRefractiveBlend", "WiiWater", "WiiGlass")
REFLECTIONS = ("Disabled", "CustomEnvironmentMap", "SceneEnvironmentMap", "OpacitySimulatedReflections")
OCCLUSIONS = ("None", "PerVertexScalar", "PerVertexDirectionalHL2", "PerVertexDirectionalLinSH",
              "PerVertexDirectionalQuadSH")
BAKED_LIGHTINGS = ("None", "FlatLit", "TextureLit", "VertexLit", "QuadraticSH", "Ambient")
LIGHT_SHAPES = ("Directional", "Point", "Spot", "Ambient", "SkyLight", "Invalid")
DEPTH_ACCESS = ("Invalid", "FromColor", "ARG", "Float", "None")
PCF_METHODS = ("Manual", "Fetch4", "Hardware")
BLENDS = ("Disabled", "Over", "Add", "Subtract", "Multiply")
SHADER_VERSIONS = ("FIXEDFUNCTION", "DEFUNCT3", "VS20_PS14", "VS20_PS20", "DEFUNCT1", "DEFUNCT2", "VS30_PS30")
GPU_VENDORS = ("NVidia", "ATI", "Intel", "GenericPC", "PS3", "XBox360", "Wii", "PSP2")

# The texture stages, in the order of their pairs in the record (0x47a071 on) and of their defines (0x47d596 on),
# and the texture slot each one reads (inferred: a stage is in use exactly when its slot holds a texture, in every
# material of the game; slots 3, 9 and 13 to 15 never hold one).
STAGES = ("DIFFUSE0", "DIFFUSE1", "DIFFUSE2", "DIFFUSE3", "NORMAL0", "NORMAL1", "SPECULAR0", "SPECULAR1", "ENVMAP",
          "VTFH", "VTFN", "DIFFENV", "SHINEMAP", "SPHEREMAP")
SLOTS = {0: "diffuse0", 1: "diffuse1", 2: "diffuse2", 3: "diffuse3", 4: "specular0", 5: "specular1", 6: "normal0",
         7: "normal1", 8: "envmap", 10: "shinemap", 11: "vtfh", 12: "vtfn"}

# The bits the 57 bytes of stage_flags set (0x47a3ab to 0x47b600): word of the stage setup (0 at +0xb24, 1 at +0xb28,
# 2 at +0xb2c of the material), first bit, width, and the define the bit gives the shader (0x47d914 to 0x47dda6), None
# where the exe was not seen testing it.
FLAGS = [
    None,  # byte 0 is read and dropped
    (0, 1, 1, "TANGENT_SWAP"), (0, 2, 1, "WOBBLY_WATER"), (0, 4, 1, "NEXTGENSHINE"), (0, 5, 1, "GLOW"),
    (0, 6, 1, "CAR_PAINT"), (0, 7, 1, "FRACTAL"), (0, 8, 1, "FRACTAL_BUMP"), (0, 9, 1, "HASFOG"),
    (0, 10, 1, "DISABLE_V_FOG"), (0, 11, 1, "HDRALPHA_DIFFUSE"), (0, 12, 1, "HDRALPHA_ENVMAP"), (0, 13, 1, "DAPPLE"),
    (0, 14, 1, "INDEPENDENT_SPECULAR"), (0, 15, 1, "BLEND_WRINKLES"), (0, 16, 2, "LAYER2_FX"),
    (0, 20, 1, "SMOOTH_LIGHTMAP"), (0, 22, 1, "RIMLIGHT"), (0, 23, 1, "IGNORE_EXPOSURE"), (0, 24, 1, None),
    (0, 21, 1, "DIRECTIONAL_BAKED_LIGHTING"), (0, 25, 1, "FLIP_PARALLAX"), (0, 26, 1, None),
    (0, 27, 1, "DONT_RECEIVE_SHADOW"), (0, 28, 1, None), (0, 18, 1, None), (0, 19, 1, "BRDF_SPEC_MAP"),
    (0, 29, 1, None),
    (1, 0, 1, "VERT_ALBEDO"), (1, 1, 1, "SKINNED"), (1, 2, 1, "FAST_BLENDSHAPE"), (1, 3, 1, "HAS_WRINKLE_MAP"),
    (1, 4, 1, "PERSPECTIVE_DIVIDE_IN_VERTEX_SHADER"), (1, 5, 2, "NUM_ALPHA_LAYERS"), (1, 7, 1, "USE_2D_W"),
    (1, 8, 1, "UNTRANSFORMED"), (1, 9, 1, "WATER_AMPLITUDE"), (1, 10, 1, "IGNORE_VERTEX_OPACITY"),
    (2, 0, 1, "WII_WATER"), (2, 1, 1, "WII_GLASS"), (2, 2, 1, None), (2, 3, 1, None), (2, 4, 1, None),
    (2, 5, 1, None), (2, 6, 1, None), (2, 7, 1, None), (2, 8, 1, None), (2, 9, 1, "MOTION_BLUR"),
    (2, 10, 1, "SUPPORT_VTF"), (2, 11, 1, "UV_ANIMATION"), (2, 12, 1, None), (2, 13, 1, None), (2, 14, 1, None),
    (2, 15, 1, "CREASE_MESH_SHADER"), (2, 16, 1, "TT_ANIMATION"), (2, 17, 1, "CULLED"), (2, 18, 1, None),
]
FLAG_ADDRESS = {"TANGENT_SWAP": 0x47d914, "WOBBLY_WATER": 0x47d92c, "NEXTGENSHINE": 0x47d95c, "GLOW": 0x47d974,
                "CAR_PAINT": 0x47d9b9, "FRACTAL": 0x47d9d1, "FRACTAL_BUMP": 0x47d9ee, "HASFOG": 0x47da05,
                "DISABLE_V_FOG": 0x47da20, "HDRALPHA_DIFFUSE": 0x47da3b, "HDRALPHA_ENVMAP": 0x47da56,
                "DAPPLE": 0x47da71, "INDEPENDENT_SPECULAR": 0x47da8c, "BLEND_WRINKLES": 0x47daa7,
                "LAYER2_FX": 0x47dac2, "SMOOTH_LIGHTMAP": 0x47daf7, "RIMLIGHT": 0x47db12, "IGNORE_EXPOSURE": 0x47db2d,
                "DIRECTIONAL_BAKED_LIGHTING": 0x47d895, "FLIP_PARALLAX": 0x47db48, "DONT_RECEIVE_SHADOW": 0x47db63,
                "BRDF_SPEC_MAP": 0x47db7e, "VERT_ALBEDO": 0x47db99, "SKINNED": 0x47dbb1, "FAST_BLENDSHAPE": 0x47dbc9,
                "HAS_WRINKLE_MAP": 0x47dbe1, "PERSPECTIVE_DIVIDE_IN_VERTEX_SHADER": 0x47dc02,
                "NUM_ALPHA_LAYERS": 0x47dc86, "USE_2D_W": 0x47dc29, "UNTRANSFORMED": 0x47dc41,
                "WATER_AMPLITUDE": 0x47dc58, "IGNORE_VERTEX_OPACITY": 0x47dca6, "WII_WATER": 0x47dcbd,
                "WII_GLASS": 0x47dcd5, "MOTION_BLUR": 0x47dced, "SUPPORT_VTF": 0x47dd08, "UV_ANIMATION": 0x47dd1f,
                "CREASE_MESH_SHADER": 0x47dd3a, "TT_ANIMATION": 0x47dd70, "CULLED": 0x47dd55}

# The bit fields the 17 bytes of render_bits set (0x474320): word (0 at +0xd90, 1 at +0xd94), first bit, width.
RENDER_BITS = [(0, 0, 6), (0, 6, 4), (0, 10, 3), (0, 13, 8), (0, 21, 3), (0, 24, 3), (0, 27, 1), (0, 28, 4),
               (1, 0, 3), (1, 3, 3), (1, 6, 2), (1, 8, 2), (1, 10, 1), (1, 11, 2), (1, 13, 1), (1, 14, 1), (1, 15, 4)]

CODE, INFERRED, UNKNOWN = "code", "inferred", "unknown"


def _names():
    """(record field, index) -> (name, how, address, enumeration, note). Everything not here is unknown."""
    n = {}

    def put(field, index, name, how, address=None, enum=None, note=""):
        n[field, index] = (name, how, address, enum, note)

    setup = [("shader_type", 0x47c1d6, SHADER_TYPES, "EShaderType: LEGO for 2 to 15 (0x47d8eb), water for 1"),
             ("lighting_model", 0x47c321, LIGHTING_MODELS, "ELightingModel"),
             ("fresnel_mode", 0x47c420, FRESNEL_MODES, "EFresnelMode"),
             ("fresnel_alpha_mode", 0x47c4f7, FRESNEL_ALPHA_MODES, "EFresnelAlphaMode"),
             ("surface_map_method", 0x47c61e, SURFACE_MAP_METHODS, "ESurfaceMapMethod"),
             ("surface_map_format1", 0x47c717, SURFACE_MAP_FORMATS, "ESurfaceMapFormat1: channels of the first normal map"),
             ("surface_map_format2", 0x47c72a, SURFACE_MAP_FORMATS, "ESurfaceMapFormat2: of the second"),
             ("surface_map_format_vtfn", 0x47c73d, SURFACE_MAP_FORMATS, "ESurfaceMapFormatVTFN: of the water's"),
             ("occlusion", 0x47ca00, OCCLUSIONS, "EOcclusion"),
             ("refraction", 0x47c836, REFRACTIONS, "ERefraction"),
             ("reflection", 0x47c907, REFLECTIONS, "EReflection"),
             ("layer_blend2", 0x47d041, BLENDS, "ELayerBlend2: how the second colour layer goes over the first"),
             ("layer_blend3", 0x47d088, BLENDS, "ELayerBlend3"),
             ("layer_blend4", 0x47d0cf, BLENDS, "ELayerBlend4")]
    for i, (name, address, enum, note) in enumerate(setup):
        put("stage_setup", i, name, CODE, address, enum, note)
    put("u_flag0", None, "wii_layers", CODE, 0x47d54f, None, "on the Wii, 0 gives one layer whatever the blends say")
    put("u_ad8", None, "num_uv_sets", CODE, 0x47d584, None, "NUM_UV_SETS")
    put("u_stage_a", 0, "lightmap_uv_set", INFERRED, None, None,
        "a UV set exactly when baked_lighting is TextureLit, ffffffff otherwise, in every material")
    put("u_b20", None, "motion_blur_samples", CODE, 0x47d7c6, None, "MOTION_BLUR_SAMPLES")
    put("u_b21", None, "num_bones", CODE, 0x47d7d9, None, "NUM_BONES; 4 also gives FOUR_WEIGHT_SKINNING")
    for i, stage in enumerate(STAGES):
        low = stage.lower()
        put("stage_pairs", 2 * i, low, CODE, 0x47d596 + 0x28 * i if i < 11 else None, None,
            f"1 gives the define {stage}")
        put("stage_pairs", 2 * i + 1, low + "_uv_set", CODE, None, None, f"{stage}_UVSet")
    for i, f in enumerate(FLAGS):
        if f and f[3]:
            note = {"LAYER2_FX": "2 bits: any value gives LAYER2_FX, 2 also HIDE_DIFFUSE2",
                    "NUM_ALPHA_LAYERS": "2 bits, a count",
                    "GLOW": "needs glow_mode too",
                    "DIRECTIONAL_BAKED_LIGHTING": "with baked light and no SMOOTH_LIGHTMAP; "
                                                  "PER_VERTEX_BASIS_BAKED_LIGHTING without it",
                    "TT_ANIMATION": "with HQ_REFRACTION and CHROMATIC_ABERRATION; "
                                    "HORIZONTAL_ONLY_REFRACTION without it",
                    "HAS_WRINKLE_MAP": "needs LAYER2_FX too",
                    "PERSPECTIVE_DIVIDE_IN_VERTEX_SHADER": "with DO_PERSPECTIVE_IN_VS",
                    "WATER_AMPLITUDE": "with FUNC_WATERCOEF"}.get(f[3], "")
            put("stage_flags", i, f[3].lower(), CODE, FLAG_ADDRESS[f[3]], None, note)
    for i, name in enumerate(("colour_rt", "normal_rt", "albedo_rt", "depthascolour_rt")):
        put("u_b30", i, name, CODE, 0x47d801 + 0x16 * i, None, name.upper() + ": the render target of that output, ff for none")
    put("u_fc", 0, "shader_version", CODE, 0x47badc, SHADER_VERSIONS, "ESHADERVERSION")
    put("u_fc", 1, "gpu_vendor", CODE, 0x47bc51, GPU_VENDORS,
        "EGPUVendor as exported; the game writes its own at load (0x4bad66)")
    put("u_104", None, "linear_lighting", CODE, 0x47d859, None, "LINEAR_LIGHTING")
    put("u_105", None, "baked_lighting", CODE, 0x47cb2c, BAKED_LIGHTINGS,
        "EBakedLighting; TextureLit and VertexLit give COLOR_FACTOR 1.0, the others 2.0 (0x47d8c1)")
    for i in range(5):
        put("u_109", 2 * i, f"light{i}_shape", CODE, 0x47cc99, LIGHT_SHAPES, f"EDiscreteLight{i}")
    put("u_109", 10, "scene_z_access", CODE, 0x47cde7, DEPTH_ACCESS, "ESceneZAccess")
    put("u_109", 11, "shadow_z_access", CODE, 0x47ce30, DEPTH_ACCESS, "EShadowZAccess")
    put("u_109", 12, "pcf_method", CODE, 0x47cf11, PCF_METHODS, "EPCFMethod")
    put("u_109", 13, "glow_mode", CODE, 0x47d97d, None, "not 0: GLOW (with the glow flag); 1: HDR_PRESERVESATURATION")
    for i in range(4):
        for j, (part, note) in enumerate((("u", "byte: 0 none, 2 on ripples, mist and tides, 3, 4 on branches"),
                                          ("v", "byte, same values"))):
            put("layers", (i, j), f"uv_anim{i}_{part}", INFERRED, None, None,
                "moving UV set %d: %s" % (i, note))
        for j in range(4):
            put("layers", (i, 2 + j), f"uv_anim{i}_p{j}", INFERRED, None, None, "its four numbers")
    put("colour", None, "colour", CODE, 0x4bb0ea, None,
        "0xAABBGGRR: fs_layer0_diffuse and vs_layer0_diffuse, times the colour texture")
    for i in range(3):
        put("u_c94", i, f"layer{i + 1}_colour", CODE, 0x4bb104 + 0x1a * i, None,
            f"0xAABBGGRR: fs_layer{i + 1}_diffuse")
    put("u_ca0", None, "bitangent_flip", CODE, 0x4bafce, None, "vs_bitangentFlip.x: -1 when set, 1 otherwise")
    put("u_ca4", 0, "normal_scale", CODE, 0x4bb216, None, "fs_surface_params.x: scales the normal map's x and y")
    put("u_ca4", 1, "normal2_scale", CODE, 0x4bb29a, None, "fs_surface_params2.x: the second normal map's")
    put("u_ca4", 2, "parallax_scale", CODE, 0x4bb1fc, None, "x 0.035 into fs_surface_params.y and .z")
    put("u_ca4", 3, "parallax_bias", CODE, 0x4bb260, None, "minus 1 into fs_surface_params.w")
    for i, (name, address, note) in enumerate((
            ("specular_colour", 0x4bb144, "fs_specular_specular, the reflectivity without a specular map"),
            ("specular2_colour", 0x4bb15e, "fs_specular2_specular"),
            ("ambient_colour", 0x4baffb, "vs_ambientColor and fs_ambientColor"),
            (None, None, ""),
            ("rim_light_colour", 0x4bb2ef, "fs_rimLightColour (its alpha is 0 for an additive blend, 1 otherwise)"),
            ("refraction_colour", 0x4bb3c0, "fs_refraction_color, its alpha from refraction_alpha"))):
        if name:
            put("u_cb4", i, name, CODE, address, None, "0xAABBGGRR: " + note)
    put("u_ccc", 0, "refraction_index", CODE, 0x4bb41f, None, "(index - 1) x 0.1 is fs_refraction_kIndex.x")
    put("u_ccc", 1, "refraction_alpha", CODE, 0x4bb406, None, "fs_refraction_color.a")
    put("u_cd8", None, "glow_colour", CODE, 0x4bb2d3, None, "0xAABBGGRR: fs_incandescentGlow")
    for i, (name, address, note) in ((0, ("reflectivity", 0x4bb1d6, "fs_specular_params.y")),
                                     (1, ("specular_exponent", 0x4bb1de, "fs_specular_params.x, its root in .w")),
                                     (2, ("envmap_strength", 0x4bb3a5, "fs_envmap_params.y")),
                                     (3, ("envmap_param_x", 0x4bb3ad, "fs_envmap_params.x: no shader source reads it")),
                                     (5, ("fresnel_facing", 0x4bb35d, "fs_fresnel_params.x")),
                                     (6, ("fresnel_power", 0x4bb353, "fs_fresnel_params.z")),
                                     (7, ("vtf_height", 0x4bb030, "vs_vtf_kOffset_kHeight.y: height of the water's waves")),
                                     (8, ("vtf_normal_scale", 0x4bb48a, "fs_vtf_kNormal.x")),
                                     (9, ("vtf_offset", 0x4bb038, "vs_vtf_kOffset_kHeight.x"))):
        put("u_cdc", i, name, CODE, address, None, note)
    for i in range(4):
        put("u_d0c", i, f"carpaint_tint{i}", CODE, 0x4bb555 + (0, 0x6f, 0x89, 0xa3)[i], None,
            f"0xAABBGGRR: fs_carpaint_tints{i}")
    for i, (name, address, note) in ((0, ("carpaint_view_power", 0x4bb4f2, "fs_carpaint_params.x")),
                                     (1, ("carpaint_light_power", 0x4bb4ea, "fs_carpaint_params.y")),
                                     (2, ("roughness", 0x4bb1ce, "fs_specular_params.z; x 4 in fs_brdf_params.x")),
                                     (3, ("brdf_param_y", 0x4bb53d, "fs_brdf_params.y: no shader source reads it")),
                                     (4, ("dapple_limit", 0x4bb014, "vs_dappleLimit.x")),
                                     (6, ("fractal_scale", 0x4bb57a, "x 0.1 is fs_fractal_params.x")),
                                     (7, ("fractal_colour", 0x4bb586, "fs_fractal_params.w: how much the noise changes the colour")),
                                     (8, ("fractal_specular", 0x4bb28c, "fs_surface_params2.z: how much it changes the reflectivity")),
                                     (9, ("fractal_param_y", 0x4bb596, "fs_fractal_params.y")),
                                     (10, ("fractal_param_z", 0x4bb58e, "fs_fractal_params.z")),
                                     (11, ("fractal_bump", 0x4bb286, "divided by fractal_scale: fs_surface_params2.y")),
                                     (15, ("diffenv_strength", 0x4bb3ee, "fs_diffenv_params.x")),
                                     (16, ("diffenv_specular", 0x4bb3e6, "fs_diffenv_params.y")),
                                     (17, ("diffenv_fresnel", 0x4bb3de, "fs_diffenv_params.z")),
                                     (18, ("diffenv_fresnel_power", 0x4bb3d6, "fs_diffenv_params.w")),
                                     (19, ("brdf_normal_blend", 0x4bb52f, "fs_brdf_params.z")),
                                     (20, ("brdf_param_w", 0x4bb537, "into fs_brdf_params.w")),
                                     (22, ("shinemap_strength", 0x4bb39d, "fs_envmap_params.z")),
                                     (23, ("fresnel_colour_kept", 0x4bb34b, "fs_fresnel_params.w"))):
        put("u_d1c", i, name, CODE, address, None, note)
    blend = {0: "opaque", 1: "alpha", 2: "add"}
    put("render_bits", 0, "blend", CODE, 0x4bb2e9, blend,
        "6 bits; 2 is the additive blend for the exe (0x4bb2fc); 0 and 1 by the material names; 15 not known")
    put("render_bits", 1, "alpha_func", INFERRED, 0x4baee6, None,
        "4 bits: 5 where the alpha test is on, 1 elsewhere, the numbers of Direct3D's greater and never; the exe turns "
        "5 into 8 in one case (0x4baee6)")
    put("render_bits", 3, "alpha_ref", INFERRED, None, None, "8 bits: the alpha test's reference")
    put("render_bits", 4, "two_sided", INFERRED, None, None, "3 bits: 2 on foliage, flags and water, 0 elsewhere")
    put("render_bits", 16, "colour_write", INFERRED, None, None, "4 bits: 15 but on 270 materials: a mask of four channels")
    for i in range(3):
        put("u_da0", i, f"fx_attribute_{'xyz'[i]}", CODE, 0x4bb07b - 8 * i, None, "float: vs_fxAttributes." + "xyz"[i])
    put("colour_texture", None, "colour_texture", INFERRED, None, None, "equal to texture slot 0 in every material")
    put("u_db4", None, "legacy_type", CODE, 0x4bacb0, None,
        "at load, any value outside ab, af, b0, 97, b2, a8, b3 becomes b4: the file's is dropped")
    put("definition_slot", None, "definition_slot", INFERRED, None, None,
        "on a character, the number a character definition gives a texture to")
    put("stage_flags", 0, "unused_flag", CODE, 0x47a3c8, None, "read and stored nowhere")
    put("u_db8", 1, "unused_word", CODE, 0x48baa1, None, "read and stored nowhere")
    put("u_a90", None, "uv_anim0_u_copy", INFERRED, None, None, "equal to uv_anim0_u in every material")
    put("u_a91", None, "uv_anim0_v_copy", INFERRED, None, None, "equal to uv_anim0_v in every material")
    return n


NAMES = _names()
SIZES = {"I": 4, "f": 4, "B": 1, "H": 2}
# Where the reader puts each value in the loaded material (0xdd0 bytes), from the reads of the game's own reader
# (tools/re/emu.py): a start and a step, a list, or text for values that go through the stack.
MEMORY = {
    "u_aa4": [0xaa4],
    "stage_setup": ["+0xaa8 byte 0", "+0xaa8 bits 8-12", "+0xaa8 bits 13-17", "+0xaa8 bits 18-21", 0xaac, 0xab0, 0xab4,
                    0xab8, 0xac4, 0xabc, 0xac0, 0xac8, 0xacc, 0xad0],
    "u_flag0": [0xad4], "u_ad8": [0xad8], "u_stage_a": [0xadc, 0xb18, 0xb1c], "u_b20": [0xb20], "u_b21": [0xb21],
    "stage_pairs": (0xae0, 2), "u_b30": (0xb30, 1), "u_fc": [0xb34, 0xb35], "u_104": [0xb38], "u_105": [0xb3c],
    "u_109": [0xb40 + 2 * i for i in range(10)] + [0xb54, 0xb55, 0xb56, 0xb57],
    "textures": "stack", "u_b98": (0xb98, 4), "u_bc0": (0xbc0, 4), "u_be8": (0xbe8, 4), "colour": [0xc90],
    "u_c94": (0xc94, 4), "u_ca0": [0xca0], "u_ca4": (0xca4, 4), "u_cb4": (0xcb4, 4), "u_ccc": (0xccc, 4),
    "u_cd8": [0xcd8], "u_cdc": [0xcdc, 0xce4, 0xce8, 0xcec, 0xcf0, 0xcf4, 0xcf8, 0xd00, 0xd04, 0xd08],
    "u_d0c": (0xd0c, 4), "u_d1c": [0xd1c, 0xd20, 0xce0] + [0xd24 + 4 * i for i in range(20)] + [0xcfc],
    "name": [0xdc4], "u_d74": [0xd74], "declaration": [0xa4c], "declaration2": [0xa6c], "u_a8c": [0xa8c],
    "u_14c": [0x14c], "u_d88": ["+0xd88 bit %d" % b for b in (0, 1, 2, 4, 5)], "u_d89": [0xd89], "u_da0": (0xda0, 4),
    "colour_texture": "stack", "u_db4": [0xdb4], "definition_slot": [0xdb5], "u_db8": [0xdb8, "dropped"],
    "u_a90": [0xa90], "u_a91": [0xa91], "u_a94": (0xa94, 4), "u_tail": [0xd7c, 0xd80],
    "u_dbc": ["+0xdbc bit %d" % b for b in (0, 1, 2, 20, 3, 4, 5, 6)], "id": "stack", "u_dc0": [0xdc0],
}
# The 30 shader keys: three lists of ten slots of 12 bytes, one list per platform (+0x8ec, +0x964, +0x9dc). The file
# holds the first eight of each list, then the last two of each.
SHADER_SLOTS = [(g, p) for g in range(3) for p in range(8)] + [(g, p) for g in range(3) for p in (8, 9)]
PLATFORMS = ("xbox360", "ps3", "psp2")
# The type of a cache entry is the EGPUVendor of its programs: 4 holds PlayStation 3 programs (Cg, profiles 0x1b5b and
# 0x1b5c), 5 Xbox 360 ones (magic 102a1100), 7 four zero bytes each, or a "CGO" object in a few old scenes.
CACHE_TYPES = {4: "ps3", 5: "xbox360", 7: "psp2"}


def _memory(field, i, count):
    where = MEMORY.get(field)
    if where is None:
        return ""
    if isinstance(where, str):
        return where
    if isinstance(where, tuple):
        return f"+0x{where[0] + where[1] * i:x}"
    v = where[i] if i < len(where) else ""
    return f"+0x{v:x}" if isinstance(v, int) else v


def schema():
    """The fields of a record, one per value, in file order: a dict per field (key: how to get it from a material
    of nu20.material(); offset: in a version 56 record, from its start, then from the end of the name, then from the
    end of the two vertex declarations)."""
    out, offset, base = [], 0, ""
    for field, code in nu20.MATERIAL:
        t, count = code[-1], int(code[:-1] or 1)
        many = code[0] in "0123456789"
        if t in "ND":
            name = field
            out.append({"key": (field, None), "offset": f"{base}{offset:#x}", "size": "", "type": {"N": "u8 array", "D": "declaration"}[t],
                        "name": name, "how": CODE if t == "D" else INFERRED, "address": 0x4772a0 if t == "D" else None,
                        "enum": None, "memory": _memory(field, 0, 1),
                        "note": "the Maya material name" if t == "N" else "vertex declaration: count, then key and format << 8 | offset"})
            if t == "N" or field == "declaration2":
                base, offset = ("name+" if t == "N" else "decl+"), 0
            continue
        if t == "L":
            for i in range(count):
                for j in range(6):
                    out.append(_one(field, (i, j), f"{field}[{i}].{'ab'[j] if j < 2 else 'f%d' % (j - 2)}",
                                    "u8" if j < 2 else "float", 1 if j < 2 else 4, f"{base}{offset:#x}",
                                    f"+0x{0xc40 + 0x14 * i + (j if j < 2 else 4 * (j - 1)):x}"))
                    offset += 1 if j < 2 else 4
            continue
        size = SIZES[t]
        for i in range(count):
            key = (field, i if many else None)
            raw = f"{field}[{i}]" if many else field
            memory = _memory(field, i, count)
            kind = {"I": "u32", "f": "float", "B": "u8", "H": "u16"}[t]
            if field == "stage_flags":
                f = FLAGS[i]
                memory = "dropped" if f is None else "+0x%x bit%s %s" % (
                    0xb24 + 4 * f[0], "s" if f[2] > 1 else "", f[1] if f[2] == 1 else f"{f[1]}-{f[1] + f[2] - 1}")
            elif field == "render_bits":
                w, b, n = RENDER_BITS[i]
                memory = "+0x%x bit%s %s" % (0xd90 + 4 * w, "s" if n > 1 else "", b if n == 1 else f"{b}-{b + n - 1}")
            elif field == "shaders":
                g, p = SHADER_SLOTS[i]
                memory = f"+0x{0x8ec + 0x78 * g + 0xc * p:x}"
            elif field == "stage_pairs":
                kind = "u32 (i16 in memory)"
            out.append(_one(field, key[1], raw, kind, size, f"{base}{offset:#x}", memory))
            offset += size
    return out


def _one(field, index, raw, kind, size, offset, memory):
    name, how, address, enum, note = NAMES.get((field, index), (raw, UNKNOWN, None, None, ""))
    if field == "textures":
        name, how = "texture_" + SLOTS.get(index, f"slot{index}"), INFERRED
        note = "index into TXGH, ffffffff for none" + ("" if index in SLOTS else "; never set")
    elif field == "shaders":
        g, p = SHADER_SLOTS[index]
        name, how, address = f"shader_{PLATFORMS[g]}_{p}", INFERRED, None
        note = "key of a BCSH entry: pass %d of the platform" % p
    return {"key": (field, index), "offset": offset, "size": size, "type": kind, "name": name, "how": how,
            "address": address, "enum": enum, "memory": memory, "note": note}


SCHEMA = schema()


def value(m, key):
    field, index = key
    v = m[field]
    if index is None:
        return v
    if isinstance(index, tuple):
        a, b, f = v[index[0]]
        return (a, b, *f)[index[1]]
    return v[index]


def shown(v, f=None):
    """A value as the tables write it: the name of an enumeration, a colour or a key in hex, a short float."""
    if f and f["enum"] is not None:
        e = f["enum"]
        if isinstance(e, dict):
            return e.get(v, str(v))
        return e[v] if 0 <= v < len(e) else str(v)
    if isinstance(v, float):
        return f"{v:.6g}"
    if isinstance(v, int) and v > 0xFFFF:
        return f"{v:08x}"
    return str(v)


def defines(m):
    """The defines the exe's builder (0x47b980) writes for a material, from the record as the file holds it. Left
    out: ESHADERVERSION and EGPUVendor (the game's own at run time) and EDisplayMode (a global, 0xe55b48)."""
    s, pairs, flags = m["stage_setup"], m["stage_pairs"], m["stage_flags"]
    lights, baked = m["u_109"], m["u_105"]

    def name(table, v):
        return table[v] if 0 <= v < len(table) else str(v)

    bit = {f[3]: flags[i] for i, f in enumerate(FLAGS) if f and f[3]}
    out = []
    if s[0] == 1:
        out.append("EShaderType_EQUALS_EShaderType_Water")
    out += ["ELightingModel=" + name(LIGHTING_MODELS, s[1]), "EFresnelMode=" + name(FRESNEL_MODES, s[2]),
            "EFresnelAlphaMode=" + name(FRESNEL_ALPHA_MODES, s[3]), "ESurfaceMapMethod=" + name(SURFACE_MAP_METHODS, s[4]),
            "ESurfaceMapFormat1=" + name(SURFACE_MAP_FORMATS, s[5]), "ESurfaceMapFormat2=" + name(SURFACE_MAP_FORMATS, s[6]),
            "ESurfaceMapFormatVTFN=" + name(SURFACE_MAP_FORMATS, s[7]), "ERefraction=" + name(REFRACTIONS, s[9]),
            "EReflection=" + name(REFLECTIONS, s[10])]
    if s[8] == 1 and not bit["VERT_ALBEDO"]:
        out.append("EOcclusion_EQUALS_EOcclusion_PerVertexScalar")
    out.append("EBakedLighting=" + name(BAKED_LIGHTINGS, baked))
    out += [f"EDiscreteLight{i}=" + name(LIGHT_SHAPES, lights[2 * i]) for i in range(5)]
    out += ["ESceneZAccess=" + name(DEPTH_ACCESS, lights[10]), "EShadowZAccess=" + name(DEPTH_ACCESS, lights[11]),
            "EPCFMethod=" + name(PCF_METHODS, lights[12])]
    out += [f"ELayerBlend{i + 2}=" + name(BLENDS, s[11 + i]) for i in range(3)]
    out.append("NUM_LAYERS=%d" % (1 + sum(1 for v in s[11:14] if v)))
    out.append("NUM_UV_SETS=%d" % m["u_ad8"])
    for i, stage in enumerate(STAGES):
        if pairs[2 * i] == 1:
            uv = pairs[2 * i + 1]
            out += [stage, "%s_UVSet=%d" % (stage, uv - (1 << 16 if uv & 0x8000 else 0) if uv < 0x10000 else -1)]
    out += ["MOTION_BLUR_SAMPLES=%d" % m["u_b20"], "NUM_BONES=%d" % m["u_b21"]]
    if m["u_b21"] == 4:
        out.append("FOUR_WEIGHT_SKINNING")
    for i, rt in enumerate(("COLOUR_RT", "NORMAL_RT", "ALBEDO_RT", "DEPTHASCOLOUR_RT")):
        v = m["u_b30"][i]
        out.append("%s=%d" % (rt, v - 256 if v > 127 else v))
    out.append("LINEAR_LIGHTING=%d" % m["u_104"])
    if baked in (2, 3):
        out.append("SMOOTH_BAKED_LIGHTING" if bit["SMOOTH_LIGHTMAP"] else
                   "DIRECTIONAL_BAKED_LIGHTING" if bit["DIRECTIONAL_BAKED_LIGHTING"] else "PER_VERTEX_BASIS_BAKED_LIGHTING")
    out.append("COLOR_FACTOR=" + ("1.0" if baked in (2, 3) else "2.0"))
    if 2 <= s[0] <= 15:
        out.append("LEGO")
    out.append("HDR_OUTPUT")
    for d in ("TANGENT_SWAP", "WOBBLY_WATER", "NEXTGENSHINE"):
        if bit[d]:
            out.append(d)
    if bit["GLOW"] and lights[13]:
        out.append("GLOW")
        if lights[13] == 1:
            out.append("HDR_PRESERVESATURATION")
    for d in ("CAR_PAINT", "FRACTAL", "FRACTAL_BUMP", "HASFOG", "DISABLE_V_FOG", "HDRALPHA_DIFFUSE", "HDRALPHA_ENVMAP",
              "DAPPLE", "INDEPENDENT_SPECULAR", "BLEND_WRINKLES"):
        if bit[d]:
            out.append(d)
    if bit["LAYER2_FX"]:
        out.append("LAYER2_FX")
        if bit["LAYER2_FX"] == 2:
            out.append("HIDE_DIFFUSE2")
    for d in ("SMOOTH_LIGHTMAP", "RIMLIGHT", "IGNORE_EXPOSURE", "FLIP_PARALLAX", "DONT_RECEIVE_SHADOW", "BRDF_SPEC_MAP",
              "VERT_ALBEDO", "SKINNED", "FAST_BLENDSHAPE"):
        if bit[d]:
            out.append(d)
    if bit["HAS_WRINKLE_MAP"] and bit["LAYER2_FX"]:
        out.append("HAS_WRINKLE_MAP")
    if bit["PERSPECTIVE_DIVIDE_IN_VERTEX_SHADER"]:
        out += ["PERSPECTIVE_DIVIDE_IN_VERTEX_SHADER", "DO_PERSPECTIVE_IN_VS"]
    for d in ("USE_2D_W", "UNTRANSFORMED"):
        if bit[d]:
            out.append(d)
    if bit["WATER_AMPLITUDE"]:
        out += ["WATER_AMPLITUDE", "FUNC_WATERCOEF=WATERCOEF_AMPLITUDE"]
    out.append("NUM_ALPHA_LAYERS=%d" % bit["NUM_ALPHA_LAYERS"])
    for d in ("IGNORE_VERTEX_OPACITY", "WII_WATER", "WII_GLASS", "MOTION_BLUR", "SUPPORT_VTF", "UV_ANIMATION",
              "CREASE_MESH_SHADER", "CULLED"):
        if bit[d]:
            out.append(d)
    out += ["TT_ANIMATION", "HQ_REFRACTION", "CHROMATIC_ABERRATION"] if bit["TT_ANIMATION"] else ["HORIZONTAL_ONLY_REFRACTION"]
    return out


def texture_names(d):
    """The names of the TXGH entries of a scene, without its images; None when the chunk is not found."""
    try:
        r = nu20.Reader(d, nu20.find_chunk(d, "TXGH", nu20.TXGH_VERSIONS))
    except ValueError:
        return None
    version = r.chunk("TXGH")
    r.raw(4 * r.u32())
    return [t["name"] for t in r.array(lambda: nu20.texture_entry(r, version))]


NAMED_IN_PROGRAM = re.compile(rb"(?:[vf]s_[A-Za-z0-9_]+|[A-Za-z0-9]+_sampler(?:Cube)?|texture[0-9]|lightmap[0-9])")


def program_names(program):
    """The constants and samplers a compiled program names (both console formats keep them as text)."""
    return sorted({x.decode() for x in NAMED_IN_PROGRAM.findall(program)})


def files():
    return sorted(p for p in dat.A if p.lower().endswith((".gsc", ".ghg")))


def read(path):
    """(version, materials, texture names, shader cache) of a scene, None when it has no UMTL chunk."""
    d = dat.load(path)
    try:
        at = nu20.find_chunk(d, "UMTL", nu20.UMTL_VERSIONS)
    except ValueError:
        return None
    m = nu20.materials(d, at)
    for x in m["materials"]:  # 24 keys before version 51, three lists of eight: the first 24 of the later order
        x["shaders"] += [0] * (30 - len(x["shaders"]))
    return m["version"], m["materials"], texture_names(d), m["shaders"]


def is_harbor(path):
    return re.match(r"levels/hub/hub_[abcd]/", path.lower().replace("\\", "/")) is not None


def tsv(path, columns, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(columns) + "\n")
        n = 0
        for row in rows:
            f.write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in row) + "\n")
            n += 1
    return n


def survey(folder=None):
    """Reads every file once. With a folder, writes the three per-material tables as it goes. Returns the counts."""
    named = [f for f in SCHEMA if f["how"] != UNKNOWN and f["key"][0] not in ("name", "textures", "shaders", "declaration", "declaration2")]
    unknown = [f for f in SCHEMA if f["how"] == UNKNOWN]
    counts = {"all": [collections.Counter() for _ in SCHEMA], "harbor": [collections.Counter() for _ in SCHEMA]}
    total = collections.Counter()
    programs = {}
    out = {}
    if folder:
        folder.mkdir(parents=True, exist_ok=True)
        out["m"] = open(folder / "materials.tsv", "w", encoding="utf-8", newline="\n")
        out["m"].write("\t".join(["file", "index", "version", "name"] + [f["name"] for f in named]
                                 + ["tex_" + SLOTS.get(i, f"slot{i}") for i in range(16)]
                                 + ["declaration", "declaration2", "defines", "unnamed"]) + "\n")
        out["s"] = open(folder / "material_shaders.tsv", "w", encoding="utf-8", newline="\n")
        out["s"].write("\t".join(["file", "index", "name", "pass", *PLATFORMS, "in_cache"]) + "\n")
    for path in files():
        got = read(path)
        total["files"] += 1
        if got is None:
            total["files without UMTL"] += 1
            continue
        version, mats, textures, cache = got
        harbor = is_harbor(path)
        total["materials"] += len(mats)
        total["files with materials"] += bool(mats)
        total["harbor materials"] += len(mats) if harbor else 0
        total["harbor files"] += harbor
        total["files with a shader cache"] += bool(cache)
        for key, s in cache.items():
            kind = CACHE_TYPES.get(s["type"], str(s["type"]))
            total["cache entries"] += 1
            total["cache entries " + kind] += 1
            total["cache entries of four bytes"] += len(s["vs"]) <= 4 and len(s["ps"]) <= 4
            p = programs.get((kind, key))
            sizes = (len(s["vs"]), len(s["ps"]))
            if p is None:
                programs[kind, key] = [sizes, program_names(s["vs"]), program_names(s["ps"]), 1, path, 0]
            else:
                p[3] += 1
                p[5] += p[0] != sizes
        for index, m in enumerate(mats):
            values = [value(m, f["key"]) for f in SCHEMA]
            for i, v in enumerate(values):
                v = repr(v) if isinstance(v, list) else v
                counts["all"][i][v] += 1
                if harbor:
                    counts["harbor"][i][v] += 1
            if not folder:
                continue
            by_key = {f["key"]: v for f, v in zip(SCHEMA, values)}
            row = [path, index, version, m["name"]] + [shown(by_key[f["key"]], f) for f in named]
            for i, t in enumerate(m["textures"]):
                row.append("" if t == 0xFFFFFFFF else textures[t] if textures and t < len(textures) else f"#{t}")
            row += [" ".join(f"{k}:{v:04x}" for k, v in m[x]) for x in ("declaration", "declaration2")]
            row.append(" ".join(defines(m)))
            row.append(json.dumps({f["name"]: shown(by_key[f["key"]]) for f in unknown}, separators=(",", ":")))
            out["m"].write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in row) + "\n")
            keys = [[0] * 10 for _ in PLATFORMS]
            for (g, p), k in zip(SHADER_SLOTS, m["shaders"]):
                keys[g][p] = k
            for p in range(10):
                ks = [keys[g][p] for g in range(3)]
                if not any(ks):
                    continue
                total["material passes"] += 1
                held = [PLATFORMS[g] for g in range(3) if ks[g] in cache]
                total["keys"] += sum(1 for k in ks if k)
                total["keys in the scene's cache"] += len(held)
                out["s"].write("\t".join([path, str(index), m["name"], str(p)] + [f"{k:08x}" if k else "" for k in ks]
                                         + [" ".join(held)]) + "\n")
    for f in out.values():
        f.close()
    return total, counts, programs


def field_rows(total, counts):
    for i, f in enumerate(SCHEMA):
        row = [f["offset"], f["size"], f["type"], f["memory"], f["key"][0] + ("" if f["key"][1] is None else str(list(f["key"][1]) if isinstance(f["key"][1], tuple) else [f["key"][1]])),
               f["name"], f["how"], f"0x{f['address']:x}" if f["address"] else ""]
        for where, n in (("all", total["materials"]), ("harbor", total["harbor materials"])):
            c = counts[where][i]
            top = c.most_common(1)[0] if c else (None, 0)
            row += [len(c), n - top[1]]
            if where == "all":
                v = top[0]
                row.append(shown(v, f) if not isinstance(v, str) else v[:40])
        note = f["note"]
        if f["enum"] is not None:
            e = f["enum"]
            note += " (" + ", ".join(f"{k} {v}" for k, v in (e.items() if isinstance(e, dict) else enumerate(e))) + ")"
        yield row + [note]


FIELD_COLUMNS = ("offset", "size", "type", "memory", "record_field", "name", "how", "address", "values", "differ",
                 "most_common", "harbor_values", "harbor_differ", "note")


def summary(total, counts):
    """Fields named and unnamed, in the whole record and among those that change in the harbor."""
    out = collections.Counter()
    for i, f in enumerate(SCHEMA):
        out[f["how"]] += 1
        if len(counts["harbor"][i]) > 1:
            out["harbor " + f["how"]] += 1
        if len(counts["all"][i]) > 1:
            out["varying " + f["how"]] += 1
    return out


def report(total, counts, programs):
    s = summary(total, counts)
    lines = [f"{total['files']} files, {total['files with materials']} with materials, "
             f"{total['files without UMTL']} without a UMTL chunk the reader knows: {total['materials']} materials",
             f"{len(SCHEMA)} fields in a record: {s[CODE]} read in the code, {s[INFERRED]} inferred, {s[UNKNOWN]} unknown",
             "that take more than one value in the game: %d read in the code, %d inferred, %d unknown"
             % (s["varying " + CODE], s["varying " + INFERRED], s["varying " + UNKNOWN]),
             f"harbor ({total['harbor files']} files, {total['harbor materials']} materials): "
             "%d fields change, %d read in the code, %d inferred, %d unknown"
             % (sum(s["harbor " + h] for h in (CODE, INFERRED, UNKNOWN)), s["harbor " + CODE], s["harbor " + INFERRED],
                s["harbor " + UNKNOWN]),
             "unknown fields that change in the harbor: " + ", ".join(
                 f["name"] for i, f in enumerate(SCHEMA) if f["how"] == UNKNOWN and len(counts["harbor"][i]) > 1),
             f"shader caches: {total['files with a shader cache']} files, {total['cache entries']} entries ("
             + ", ".join(f"{total['cache entries ' + k]} {k}" for k in ("xbox360", "ps3", "psp2"))
             + f"; {total['cache entries of four bytes']} with two empty programs), {len(programs)} distinct",
             f"{total['material passes']} material passes hold {total['keys']} keys, "
             f"{total['keys in the scene\'s cache']} of them in the cache of their scene"]
    return lines


def table(folder):
    total, counts, programs = survey(folder)
    n = tsv(folder / "material_fields.tsv", FIELD_COLUMNS, field_rows(total, counts))
    rows = ([kind, f"{key:08x}", p[0][0], p[0][1], p[3], p[5], p[4], " ".join(p[1]), " ".join(p[2])]
            for (kind, key), p in sorted(programs.items()))
    np = tsv(folder / "material_shader_programs.tsv",
             ("platform", "key", "vertex_bytes", "pixel_bytes", "scenes", "other_sizes", "first_scene", "vertex_names",
              "pixel_names"), rows)
    print(f"materials.tsv: {total['materials']} rows")
    print(f"material_fields.tsv: {n} rows")
    print(f"material_shaders.tsv: {total['material passes']} rows")
    print(f"material_shader_programs.tsv: {np} rows")
    for line in report(total, counts, programs):
        print(line)


def main():
    guard.limit(minutes=60)
    a = sys.argv[1:]
    if a[:1] == ["list"]:
        for line in report(*survey()):
            print(line)
    elif a[:1] == ["table"]:
        table(Path(a[1]) if len(a) > 1 else ROOT / "extracted/materials")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
