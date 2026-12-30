# The materials, field by field

Every material of the game laid out as tables, and what each field of a material record does. The record itself (the
`UMTL` chunk of a scene or character, its versions, the reader) is in [nu20.md](nu20.md#umtl-the-materials); this page
names its fields.

```
python -B tools/materials.py list              counts: files, materials, fields named and unnamed, the harbor's
python -B tools/materials.py table [folder]    the four tables (default folder: extracted/materials)
```

| Table | Rows | One row per |
|---|---|---|
| `materials.tsv` | 37,278 | material of the 2,301 scenes and characters (`.gsc`, `.ghg`, `_nxg` and `_lr`): file, index, version, name, the 192 fields with a meaning (enumerations by the names the exe gives the shader), the texture name of each of the 16 slots, the two vertex declarations, the defines the game would build its shader with, and the 105 other fields in one JSON column |
| `material_fields.tsv` | 346 | field of a record: offset in a version 56 record, size, type, place in the loaded material, name, how it was named (`code` with the address, `inferred`, `unknown`), number of values and number of materials that differ from the most common value, in the game and in the harbor |
| `material_shaders.tsv` | 85,200 | material and shader pass: the key the material holds for it on each of three platforms, and which of them the scene's shader cache holds |
| `material_shader_programs.tsv` | 22,910 | compiled program pair of the shader caches: platform, key, sizes, number of scenes, and the constants and samplers its vertex and pixel programs name |

2,015 of the 2,301 files hold materials (the others are camera, terrain and empty scenes). Counts agree with
[nu20.md](nu20.md#the-cube-map-reflection): 37,278 materials in 2,301 files.

## How a field got its name

Three places in the exe say what a value is for. All addresses are of the Steam exe loaded at `0x400000`.

- **The define builder, `0x47b980`** (read in the code). It takes the stage setup of a material (the block at `+0xaa4`
  of the loaded material, 0xb4 bytes) and writes the list of `#define` the shader source is compiled with: one per
  enumeration (`ELightingModel`, `EReflection`...), one per texture stage in use (`DIFFUSE0`, `NORMAL0`...), one per
  flag (`HASFOG`, `RIMLIGHT`...). Each define names the field it is written from. Its only caller is `0x53cf5d`, in
  the code of the class the exe calls `NuUbershaderBytecodeCache`.
- **The constant filler, `0x4bac90`** (read in the code). It fills the shader constants of a loaded material from its
  lighting and colour fields: the vertex shader's from `+0x190` (`vs_layer0_diffuse`, `vs_bitangentFlip`,
  `vs_dappleLimit`, `vs_vtf_kOffset_kHeight`, `vs_ambientColor`, `vs_fxAttributes`, `vs_fresnel_params`, then the UV
  matrices), the pixel shader's from `+0x280` (`fs_layer0_diffuse` to `fs_carpaint_tints3`), 16 bytes each, in the
  order of the exe's table of constants (`0xa71258`, 32 bytes an entry: name, register, group, number, place in the
  group, count, byte offset, type).
- **The shader sources**, `extracted/*.hlsl` (`tools/extract_hlsl.py`): what each define and constant does.

Which byte of the file becomes which field of the loaded material was read off the game's own reader run in the
emulator (`python tools/re/emu.py levels/compassicons/icon_torch_nxg.gsc UMTL --limit 500`): it logs every read with
the address of the code that asked for it and where the value went. A value that only goes through the stack (the 57
flag bytes, the 17 render bytes) was followed in the disassembly to the bits it sets.

`inferred` means the name comes from the files alone: a value that always goes with another, or with the names of
the materials that carry it. Nothing here was checked in the running game.

## The stage setup (`0x479cf0`)

The first 0x108 bytes of a record. Read in the code unless said otherwise.

| File | Loaded material | Name | Define or meaning |
|---|---|---|---|
| `stage_setup` 0 | `+0xaa8`, byte 0 | `shader_type` | `EShaderType`: 0 `Custom`, 1 `Water`, 2 `LEGO_Hard`, 3 `LEGO_Metallic`, 4 `LEGO_Chrome`, 5 `LEGO_Canvas`, 6 `LEGO_Flourescent`, 7 `LEGO_Glitter`, 8 `LEGO_Hands`, 9 `LEGO_HardRubber`, 10 `LEGO_SoftRubber`, 11 `LEGO_Pearlescent`, 12 `LEGO_Plants`, 13 `LEGO_Soft`, 14 `LEGO_Stippled`, 15 `LEGO_Transparent`, then 18 more. The files hold 0, 2 to 6, 9 to 13 and 15. 2 to 15 give the define `LEGO` (`0x47d8eb`), 1 gives `EShaderType_EQUALS_EShaderType_Water` |
| 1 | `+0xaa8`, bits 8 to 12 | `lighting_model` | `ELightingModel`: `NonReflective`, `Lambert`, `BlinnPhong`, `Anisotropic`, `Skin`, `ComplexSkin`, `Hair` |
| 2 | bits 13 to 17 | `fresnel_mode` | `EFresnelMode`: `Constant`, `VaryingSpecular`, `VaryingDiffuseAndSpecular`, `RealisticVaryingSpecular`, `RealisticVaryingAll` |
| 3 | bits 18 to 21 | `fresnel_alpha_mode` | `EFresnelAlphaMode`: `Disabled`, `EdgeAlpha`, `FinAlpha`, `CenterAlpha` |
| 4 | `+0xaac` | `surface_map_method` | `ESurfaceMapMethod`: `Smooth`, `NormalMapped`, `ParallaxMapped`, `TangentMapped`, `SelfShadowNormalMapped`, `DisplacementMapped` |
| 5, 6, 7 | `+0xab0`, `+0xab4`, `+0xab8` | `surface_map_format1`, `2`, `_vtfn` | `ESurfaceMapFormat1`, `2`, `VTFN`, the channels of each normal map: `xyzh`, `hyzx`, `xyZh`, `hyZx`, `xy__` |
| 8 | `+0xac4` | `occlusion` | `EOcclusion`: `None`, `PerVertexScalar`, `PerVertexDirectionalHL2`, `...LinSH`, `...QuadSH` |
| 9 | `+0xabc` | `refraction` | `ERefraction`: `Disabled`, `AdditiveSpecular`, `ReflectiveRefractiveBlend`, `WiiWater`, `WiiGlass` |
| 10 | `+0xac0` | `reflection` | `EReflection`: `Disabled`, `CustomEnvironmentMap`, `SceneEnvironmentMap`, `OpacitySimulatedReflections` |
| 11, 12, 13 | `+0xac8`, `+0xacc`, `+0xad0` | `layer_blend2`, `3`, `4` | `ELayerBlend2` to `4`, how each further colour layer goes over the first: `Disabled`, `Over`, `Add`, `Subtract`, `Multiply`. `NUM_LAYERS` is 1 plus the number of blends that are not `Disabled` (`0x47d554`) |
| `u_flag0` | `+0xad4` | `wii_layers` | on the Wii alone, 0 forces one layer (`0x47d54f`) |
| `u_ad8` | `+0xad8` | `num_uv_sets` | `NUM_UV_SETS` |
| `u_stage_a` 0 | `+0xadc` | `lightmap_uv_set` | inferred: a UV set exactly when `baked_lighting` is `TextureLit` (14,026 materials), `ffffffff` otherwise |
| `u_stage_a` 1, 2 | `+0xb18`, `+0xb1c` | | unknown (1 and 7 in 29,606 materials, 1 and 8 in 6,747) |
| `u_b20`, `u_b21` | `+0xb20`, `+0xb21` | `motion_blur_samples`, `num_bones` | `MOTION_BLUR_SAMPLES`, `NUM_BONES` (4 also gives `FOUR_WEIGHT_SKINNING`) |
| `stage_pairs` | 14 pairs of i16 from `+0xae0` | `diffuse0`, `diffuse0_uv_set`... | per texture stage, 1 when the stage is used, then its UV set: `DIFFUSE0` to `DIFFUSE3`, `NORMAL0`, `NORMAL1`, `SPECULAR0`, `SPECULAR1`, `ENVMAP`, `VTFH`, `VTFN`, `DIFFENV`, `SHINEMAP`, `SPHEREMAP`, each with its `_UVSet` define (`0x47d596` on) |
| `stage_flags` | bits of `+0xb24`, `+0xb28`, `+0xb2c` | one name per define | below |
| `u_b30` | `+0xb30` to `+0xb33` | `colour_rt`, `normal_rt`, `albedo_rt`, `depthascolour_rt` | the render target each output goes to, `ff` for none: 0, 1, 2, none in 34,102 materials, 0 and three times none in the others |
| `u_fc` | `+0xb34`, `+0xb35` | `shader_version`, `gpu_vendor` | `ESHADERVERSION` (6, `VS30_PS30`, everywhere) and `EGPUVendor` (`NVidia`, `ATI`, `Intel`, `GenericPC`, `PS3`, `XBox360`, `Wii`, `PSP2`): 7 in every `_nxg` file, 3 in every `_lr` one. The game writes its own vendor at load (`0x4bad66`, from the display adapter at `0xf464cc`) |
| `u_104` | `+0xb38` | `linear_lighting` | `LINEAR_LIGHTING`: 0 everywhere |
| `u_105` | `+0xb3c` | `baked_lighting` | `EBakedLighting`: 0 `None`, 1 `FlatLit`, 2 `TextureLit` (a lightmap), 3 `VertexLit`, 4 `QuadraticSH`, 5 `Ambient`. This is the "field `+0x98`" of the `COLOR_FACTOR` rule: 2 and 3 give 1.0, the others 2.0 |
| `u_109` 0 to 9 | `+0xb40`, 5 pairs of i16 | `light0_shape`... | `EDiscreteLight0` to `4`, from `ENuLightShape`: `Directional`, `Point`, `Spot`, `Ambient`, `SkyLight`, `Invalid`; the second value of a pair is unknown |
| `u_109` 10 to 13 | `+0xb54` to `+0xb57` | `scene_z_access`, `shadow_z_access`, `pcf_method`, `glow_mode` | `ESceneZAccess` and `EShadowZAccess` (`EDepthAccessMethod`: `Invalid`, `FromColor`, `ARG`, `Float`, `None`), `EPCFMethod` (`Manual`, `Fetch4`, `Hardware`), and the glow: not 0 gives `GLOW` when the glow flag is set, 1 also `HDR_PRESERVESATURATION` (`0x47d97d`) |

**The flags.** Each of the 57 bytes of `stage_flags` sets one or two bits (`0x47a3ab` to `0x47b600`); the builder
tests the bit and writes the define (`0x47d914` to `0x47dda6`). Byte 0 is read and dropped.

| Bytes | Bits | Defines, in byte order |
|---|---|---|
| 1 to 27 | `+0xb24`: 1, 2, 4 to 15, 16 and 17, 20, 22, 23, 24, 21, 25, 26, 27, 28, 18, 19, 29 | `TANGENT_SWAP`, `WOBBLY_WATER`, `NEXTGENSHINE`, `GLOW`, `CAR_PAINT`, `FRACTAL`, `FRACTAL_BUMP`, `HASFOG`, `DISABLE_V_FOG`, `HDRALPHA_DIFFUSE`, `HDRALPHA_ENVMAP`, `DAPPLE`, `INDEPENDENT_SPECULAR`, `BLEND_WRINKLES`, `LAYER2_FX` (two bits; the value 2 also gives `HIDE_DIFFUSE2`), `SMOOTH_LIGHTMAP`, `RIMLIGHT`, `IGNORE_EXPOSURE`, unknown, `DIRECTIONAL_BAKED_LIGHTING`, `FLIP_PARALLAX`, unknown, `DONT_RECEIVE_SHADOW`, unknown, unknown, `BRDF_SPEC_MAP`, unknown |
| 28 to 37 | `+0xb28`: 0 to 4, 5 and 6, 7 to 10 | `VERT_ALBEDO`, `SKINNED`, `FAST_BLENDSHAPE`, `HAS_WRINKLE_MAP` (with `LAYER2_FX`), `PERSPECTIVE_DIVIDE_IN_VERTEX_SHADER`, `NUM_ALPHA_LAYERS` (two bits, a count), `USE_2D_W`, `UNTRANSFORMED`, `WATER_AMPLITUDE`, `IGNORE_VERTEX_OPACITY` |
| 38 to 56 | `+0xb2c`: 0 to 18 | `WII_WATER`, `WII_GLASS`, seven unknown, `MOTION_BLUR`, `SUPPORT_VTF`, `UV_ANIMATION`, three unknown, `CREASE_MESH_SHADER`, `TT_ANIMATION` (with `HQ_REFRACTION` and `CHROMATIC_ABERRATION`; `HORIZONTAL_ONLY_REFRACTION` without it), `CULLED`, unknown |

With a baked light (`TextureLit` or `VertexLit`), the builder writes `SMOOTH_BAKED_LIGHTING` when `SMOOTH_LIGHTMAP` is
set, otherwise `DIRECTIONAL_BAKED_LIGHTING` or `PER_VERTEX_BASIS_BAKED_LIGHTING` by the bit of that name (`0x47d86f`).
Bit 3 of `+0xb24` (`GLASS`) is not in the file.

The `defines` column of `materials.tsv` is this builder written again in Python, from the record as the file holds it:
2,124 different lists for 37,278 materials. It leaves out `ESHADERVERSION` and `EGPUVendor` (the game's own at run
time) and `EDisplayMode` (a global, `0xe55b48`). What the game changes in the setup between the load and the build
(`0x4bac90` starts with ten calls of `0x46d890`) was not traced: `SKINNED` and `NUM_BONES` in particular may be set per
draw.

## The texture slots

16 indices into the scene's `TXGH` list, `ffffffff` for none. Inferred from the whole game: a stage is in use exactly
when its slot holds a texture.

| Slot | Stage | Materials | Sampler in the shader (by its name) |
|---|---|---|---|
| 0, 1, 2 | `DIFFUSE0`, `1`, `2` | 31,604, 4,461, 12 | `layer0_sampler` to `layer2_sampler` |
| 4, 5 | `SPECULAR0`, `1` | 14,729, 754 | `specular_sampler`, `specular2_sampler` |
| 6, 7 | `NORMAL0`, `1` | 15,575, 2,138 | `surface_sampler`, `surface2_sampler` |
| 8 | `ENVMAP`, when `reflection` is `CustomEnvironmentMap` | 1,721 | `envmap_samplerCube` (`sceneEnvmap_samplerCube` for the scene's) |
| 10 | `SHINEMAP` | 812 | `ps2_shinemap_sampler` (`gold_ttshine`, `bluesky_ttshine`, `specular`) |
| 11, 12 | `VTFH`, `VTFN` | 181, 212 | the water's height and normal maps (`vs_vertexFetch_sampler`, `vtfNormal_sampler`) |
| 3, 9, 13 to 15 | | 0 | never set |

`colour_texture`, near the end of the record, equals slot 0 in every material.

## Lighting and colour (`0x47e840`), and the constants they become

Read in the code (`0x4bac90`). A colour is `0xAABBGGRR`; `0x4b9af0` turns its bytes into four floats.

| File | Loaded material | Name | Constant |
|---|---|---|---|
| `colour` | `+0xc90` | `colour` | `fs_layer0_diffuse` and `vs_layer0_diffuse` |
| `u_c94` | `+0xc94` to `+0xc9c` | `layer1_colour` to `layer3_colour` | `fs_layer1_diffuse` to `fs_layer3_diffuse` |
| `u_ca0` | `+0xca0` | `bitangent_flip` | `vs_bitangentFlip.x`: -1 when set, 1 otherwise |
| `u_ca4` | `+0xca4` to `+0xcb0` | `normal_scale`, `normal2_scale`, `parallax_scale`, `parallax_bias` | `fs_surface_params` = (normal scale, parallax scale x 0.035 x second normal scale, parallax scale x 0.035 x normal scale, bias - 1), or (normal scale, parallax scale x 0.035, 1, bias) when a global setting is on (`0x52de80`); `fs_surface_params2.x` = second normal scale. The shader multiplies the x and y of a normal map by the scale |
| `u_cb4` 0, 1 | `+0xcb4`, `+0xcb8` | `specular_colour`, `specular2_colour` | `fs_specular_specular`, `fs_specular2_specular`: the reflectivity colour without a specular map |
| `u_cb4` 2 | `+0xcbc` | `ambient_colour` | `vs_ambientColor`, `fs_ambientColor` |
| `u_cb4` 3 | `+0xcc0` | | unknown |
| `u_cb4` 4 | `+0xcc4` | `rim_light_colour` | `fs_rimLightColour`; its alpha is replaced: 0 for an additive blend, 1 otherwise (`0x4bb2e9`), which the fog reads |
| `u_cb4` 5, `u_ccc` 1 | `+0xcc8`, `+0xcd0` | `refraction_colour`, `refraction_alpha` | `fs_refraction_color` |
| `u_ccc` 0 | `+0xccc` | `refraction_index` | `fs_refraction_kIndex.x` = (index - 1) x 0.1 |
| `u_cd8` | `+0xcd8` | `glow_colour` | `fs_incandescentGlow`, scaled by a value at `+0xb58` that is not in the file |
| `u_cdc` 0, 1, `u_d1c` 2 | `+0xcdc`, `+0xce4`, `+0xce0` | `reflectivity`, `specular_exponent`, `roughness` | `fs_specular_params` = (exponent, reflectivity, roughness, root of the exponent, or 0 for the lighting models 0 and 1) |
| `u_cdc` 2, 3, `u_d1c` 22 | `+0xce8`, `+0xcec`, `+0xd70` | `envmap_strength`, `envmap_param_x`, `shinemap_strength` | `fs_envmap_params` = (x, strength of the cube map, strength of the shine map, 0) |
| `u_cdc` 5, 6, `u_d1c` 23 | `+0xcf4`, `+0xcf8`, `+0xcfc` | `fresnel_facing`, `fresnel_power`, `fresnel_colour_kept` | `fs_fresnel_params` and `vs_fresnel_params` = (facing, 1 - facing, power, colour kept) |
| `u_cdc` 7, 9, 8 | `+0xd00`, `+0xd08`, `+0xd04` | `vtf_height`, `vtf_offset`, `vtf_normal_scale` | `vs_vtf_kOffset_kHeight` = (offset, height): the waves of the water; `fs_vtf_kNormal.x` |
| `u_d0c` | `+0xd0c` to `+0xd18` | `carpaint_tint0` to `3` | `fs_carpaint_tints0` to `3` |
| `u_d1c` 0, 1 | `+0xd1c`, `+0xd20` | `carpaint_view_power`, `carpaint_light_power` | `fs_carpaint_params.x`, `.y` |
| `u_d1c` 3, 19, 20 | `+0xd24`, `+0xd64`, `+0xd68` | `brdf_param_y`, `brdf_normal_blend`, `brdf_param_w` | `fs_brdf_params` (x is the roughness x 4) |
| `u_d1c` 4 | `+0xd28` | `dapple_limit` | `vs_dappleLimit.x` |
| `u_d1c` 6 to 11 | `+0xd30` to `+0xd44` | `fractal_scale`, `fractal_colour`, `fractal_specular`, `fractal_param_y`, `fractal_param_z`, `fractal_bump` | `fs_fractal_params` = (scale x 0.1, y, z, colour); `fs_surface_params2` = (second normal scale, bump / scale, specular, 0) |
| `u_d1c` 15 to 18 | `+0xd54` to `+0xd60` | `diffenv_strength`, `diffenv_specular`, `diffenv_fresnel`, `diffenv_fresnel_power` | `fs_diffenv_params` |
| `u_da0` 0, 1, 2 | `+0xda0`, `+0xda4`, `+0xda8` | `fx_attribute_x`, `y`, `z` | floats: `vs_fxAttributes` = (x, y, z, z x y x 0.2) |
| `layers` | `+0xc40`, 4 x (2 u8, 4 floats) | `uv_anim0_u`, `uv_anim0_v`, `uv_anim0_p0`... | inferred: how each of the four UV sets moves. Set on 1,067 materials: wake ripples, mist, tides, tree branches |
| `u_b98`, `u_bc0` | `+0xb98`, `+0xbc0` | | unknown; ten times 4 and ten times 0.0 in every material of the game |
| `u_be8` | `+0xbe8`, 14 u32 | | unknown: `ffffffff`, or a small number that follows which textures are set |

`fs_lego_params` is the same for every material: (0, 0.5, 0.3, 1).

## The end of the record (`0x48b470`, `0x474320`)

| File | Loaded material | Name | Meaning |
|---|---|---|---|
| `render_bits` 0 | `+0xd90`, bits 0 to 5 | `blend` | 0 opaque (32,157), 1 alpha (4,463), 2 additive (500), 15 (152) and 3 (6) not known. That 2 is the additive blend is read in the code (`0x4bb2fc`); 0 and 1 are inferred from the material names |
| 1 | bits 6 to 9 | `alpha_func` | inferred: 5 on the 3,387 materials with an alpha test, 1 elsewhere: the numbers Direct3D gives "greater" and "never". `0x4baee6` turns 5 into 8 ("always") when byte 2 is 1 and byte 5 is 0 |
| 3 | bits 13 to 20 | `alpha_ref` | inferred: the reference of the alpha test (`0x7c` by default) |
| 4 | bits 21 to 23 | `two_sided` | inferred: 2 on foliage, flags and water, 0 elsewhere |
| 16 | `+0xd94`, bits 15 to 18 | `colour_write` | inferred: 15 on all but 270 materials, a mask of the four channels |
| 2, 5 to 15 | the bits between | | unknown. Byte 5 is 1 on 2,619 materials (transparent bricks, tides, `LEGO_Null`) and 3 on 557 (icons, coins, far floors); byte 15 is 1 on foliage, trees and mud |
| `u_d88`, `u_d89` | bits 0, 1, 2, 4, 5 of `+0xd88`; `+0xd89` | | unknown; 0 in every material |
| `u_db4` | `+0xdb4` | `legacy_type` | read in the code (`0x4bacb0`): at load, any value outside `ab`, `af`, `b0`, `97`, `b2`, `a8`, `b3` becomes `b4`. The files hold `9d`, `a7` (the 14,026 lightmapped materials), 0, `8e`, `91`, `b2`: all but one end as `b4` |
| `definition_slot` | `+0xdb5` | `definition_slot` | see [nu20.md](nu20.md#umtl-the-materials) |
| `u_db8` | `+0xdb8` (i16), then a value read and dropped | | unknown |
| `u_a90`, `u_a91` | `+0xa90`, `+0xa91` | `uv_anim0_u_copy`, `uv_anim0_v_copy` | inferred: equal to the first two bytes of `layers` in every material |
| `u_a94` | `+0xa94` to `+0xaa0` | | unknown: four floats, 1.0 by default |
| `u_tail` | `+0xd7c`, `+0xd80` | | unknown: `ffffffff` twice in 37,086 materials |
| `u_dbc` | bits 0, 1, 2, 20, 3, 4, 5, 6 of `+0xdbc` | | unknown. `0x4bac90` tests bits 3 and 5 to choose a value at `+0xd9c` |
| `id`, `u_dc0` | stack, `+0xdc0` | | unknown: 11,826 different `id` in the game |

## The shaders

**A material does not point at a compiled shader on the PC** (inferred from what follows; the compile call itself was
not traced).

- Read in the files: a material holds 30 keys, three lists of ten (in the loaded material, 12 bytes a slot from
  `+0x8ec`, `+0x964` and `+0x9dc`; the file holds the first eight of each list, then the last two of each). The type
  of a `BCSH` entry is the `EGPUVendor` of its programs: **type 5 holds Xbox 360 programs** (magic `102a1100`, the
  profile string `vs_3_0` / `ps_3_0`), **type 4 PlayStation 3 programs** (Cg, profile numbers `0x1b5b` and `0x1b5c`
  in the header, inputs named `ATTR0`), **type 7 nothing**: four zero bytes for each program in 26,651 of its 26,838
  entries, and an object that starts with `CGO` in the 187 others, in old scenes (status screens, icons, some props; the 13
  looked at are all `UMTL` version 47). The first list of keys
  names type 5 entries, the second type 4, the third type 7. No entry holds Direct3D 9 bytecode for the PC.
- Read in the files: every key of every material is in the cache of its own scene (235,890 keys), and **no `_lr`
  material holds a key**: all 30 are 0, and the `_lr` scenes have no `BCSH`.
- Read in the code: the key is made by running the stage setup's own serializer on a hash stream (`0x48780e` calls
  `0x479cf0`; the function tests the stream's tag `HASH` at `0x479d07` and skips or forces some fields then). The
  hash function was not reproduced, so a key cannot be computed from a record yet.
- Read in the code: the define builder is called from the `NuUbershaderBytecodeCache` code (`0x53cf5d`), which then
  takes another path for the vendors 0 to 3, the PC ones (`0x53d03b`), and the exe imports `D3DXCompileShader`.

So on the PC the shader of a material is what the sources in `extracted/*.hlsl` give with the `defines` column, and
the constants above. The console programs are still useful: they are the same sources compiled with the same defines,
and each one names the constants and samplers it reads (`material_shader_programs.tsv`): that says which fields of a
material a given pass really uses.

**Passes** (inferred from the constants the Xbox 360 programs name): every `_nxg` material has pass 0 (the colour:
lights, fog, the material's textures) and pass 1 (`vs_prevWorld`, `vs_blur_params`: the motion vectors; no key for the
third platform); 17,010 have passes 8 and 9, which read the same constants as pass 0; 1,960 have passes 2 to 7. What
selects a pass was not read.

A key is not one program for the whole game: 583 of the 22,910 distinct keys (469 PlayStation 3, 114 Xbox 360) have
programs of another size in another scene (`other_sizes` in the table).

## What is named

`python -B tools/materials.py list`:

| | Fields | Read in the code | Inferred | Unknown |
|---|---|---|---|---|
| in a record | 346 | 161 | 80 | 105 |
| that take more than one value in the game | 229 | 109 | 68 | 52 |
| that change in the harbor (`hub_a` to `hub_d`, 38 files, 1,960 materials) | 179 | 85 | 59 | 35 |

A field is one value of the file: each of the 57 flag bytes, each of the 30 shader keys and each of the 16 texture
slots counts for one. The 80 inferred ones include those 46.

The 35 unknown fields that change in the harbor: `u_stage_a` 1 and 2; the flag bytes 25, 50, 51 and 52 (bit 18 of
`+0xb24`, bits 12 to 14 of `+0xb2c`); ten values of `u_be8`; `u_cb4` 3; `u_ccc` 2; `u_d1c` 21; the render bytes 5, 6,
10, 14 and 15; `u_db8` 0; the four floats of `u_a94`; the bits 2, 3, 5 and 6 of `u_dbc`; `id`; `u_dc0`.

## What a renderer can use

- **`baked_lighting`** says where the light of a material comes from: a lightmap (`TextureLit`, with
  `lightmap_uv_set`), the vertex colours (`VertexLit`), or the scene's lights and spherical harmonics (`QuadraticSH`,
  `FlatLit`). It also gives the `COLOR_FACTOR` of [nu20.md](nu20.md#umtl-the-materials): 1.0 for the first two, 2.0
  for the others.
- **The specular colour** is `reflectivity` x `specular_colour` x the specular map (slot 4), with `specular_exponent`
  for the Blinn-Phong highlight and `roughness`; `lighting_model` says whether there is a highlight at all (1,287
  materials are `NonReflective`, 10,055 `Lambert`).
- **The normal map** (slot 6) is scaled by `normal_scale`, and `surface_map_format1` says which channels hold it.
- **Layers**: `layer_blend2` and the texture of slot 1 give the second colour layer, with `layer1_colour`.
- **Transparency**: `blend`, `alpha_func`, `alpha_ref`, `two_sided`; `refraction`, `refraction_colour` and
  `refraction_index` for water and glass.
