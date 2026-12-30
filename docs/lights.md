# Lights of the levels

`python -B tools/lights.py table extracted/levels` writes four tables; `python -B tools/lights.py list` prints the
counts. The game holds lights in two places:

- **the lighting file** of a level, `<name>_lighting.led` (166 files): the lights the game draws while playing
  (class `DeferredLight`, 659) and the post effects placed in the level (class `PostEffect`, 432);
- **the scenes** (`.gsc`): a `DLGT` chunk for the scene and one per lighting volume (`IVL4`), 13,403 lights in 308
  of the 2,112 scenes. Their names are those of the artists' scene (`|DAY_sunLight|DAY_sunLight`).

| Table | Rows | One row per |
|---|---|---|
| `lights.tsv` | 659 | light of a lighting file: 312 spot, 248 directional, 99 point |
| `post_effects.tsv` | 432 | post effect of a lighting file: 155 fog, 130 bloom, 93 depth of field, 24 exposure, 16 process colour, 14 water distortion |
| `light_settings.tsv` | 166 | lighting file: counts, the sun, and the widest enabled effect of each type |
| `scene_lights.tsv` | 13,403 | light of a scene: 7,804 point, 4,386 spot, 623 directional, 590 sky |

Each fact below is marked **read in the code** (the game's executable, static analysis with `tools/re/exe.py`),
**read in the files**, or **inferred**. Nothing here was checked in the running game.

## Where the names come from

- **A lighting file names its own fields** (read in the files): a `.led` holds its class list, each field with its
  type and name ([level-files.md](level-files.md#led), `tools/led.py`). All 166 files read; three hold no object
  (`global/gameglobal_lighting.led`, the tech files of `1-3pearlvinter_b` and `4-1london_a`).
- **The game builds the same class lists** (read in the code): `0x63b540` registers `DeferredLight` and `0x630590`
  `PostEffect`, one call of `0x586210` per field with its type name, its name, its place, a table of value names
  when the field is a choice, and flags. A place below `0x80000000` is an offset in the light; a place
  `0x800000xx` is a number handed to the class's own getter (`0x645cd0`) and setter (`0x646100`). A field with flag
  `0x10000000` is an editor control and is not stored (`Cast Light`, `Cast Shadows`, `Render Stage`, `Forward Pass`,
  `Spot Near Width`, `Spot Near Height`, `Shadow Falloff End`, `Enable Spread Ratio`, `Preview`, `Show Debug`,
  `Shadow focus on cursor`, `Mesh`; `DOF Aperture` and `DOF Focal Length` for a post effect).
- **A scene light has no names in its file.** Its reader (`0x488f20`, common part `0x4880e0`) fills the same
  structure at the offsets the class list gives (read in the code): a field of `scene_lights.tsv` carries the name
  of the lighting-file field stored at that offset, and `at_<offset>` when no field of the class sits there.
- **The file name** `_LIGHTING.LED` is used at `0x4f61c8` and `0x7c91d8` (read in the code: the string is added to
  the level's path at `0x7c91d8`); the loading itself was not followed.

## The values of the choices (read in the code)

| Field | Table in the exe | Values |
|---|---|---|
| `Type` | `0xe05dd0` | 0 Directional, 1 Point, 2 Spot |
| scene light kind | `ENuLightShape`, names set at `0x47cb45` | Directional, Point, Spot, Ambient, SkyLight, Invalid, in that order: 0 to 5 by their order (inferred; 0 to 2 agree with `Type`, and the lights named `skyLight` hold 4) |
| `Render Pass` | `0xe05ed0` | 1 Deferred, 0 Forward |
| `Importance` | `0xe05f00` | 0 Gameplay, 2 Incidental (scene lights also hold 1 and 3, not named) |
| `Shading Model` | `0xe05e80` | 0 Additive No Shadows, 1 Additive With Shadows, 2 Modulative Shadows Only, 3 Additive No Shadows (Low Quality) |
| `Shadow Method (Dir)` | `0xe05e10` | 0 Slices along view dir, 1 Centered on character, 5 Grid (expensive) |
| `Shadow Method (Point)` | `0xe05e50` | 2 Automatic Spot Lights, 3 Cube map |
| post effect `Type` | `0xe05f30` | 0 Bloom, 1 Depth of Field, 2 Exposure, 3 Process Colour, 4 SSAO, 5 LOTR Ring, 6 Fog, 7 Lens Filter, 8 Acc Motion Blur, 9 Water Distortion |
| `Jitter Samples` | `0xe05fe0` | 1, 2, 3, 4, 8, 16 |

Both shadow method fields are stored at the same offset (`+0x114`): the two fields of a file always hold the same
number (read in the files), and the table gives it once.

## A light of a lighting file (`DeferredLight`)

The object starts with its `PRM` chunk (class `DeferredLightCreateParams`: `Name`), then base class `Placeable`
(`Attributes`, `Name`, `Platform`, `Mtx`, `Layer`), then the fields below in file order. "Place" is the offset in the
light, or the getter number.

| Field | Type | Place | Column | Notes |
|---|---|---|---|---|
| `Version` | Int | getter 8 | `version` | 4 in 654 lights, 0 to 3 in five |
| `Type` | Int | `+0x24` | `kind` | |
| `Enabled` | Char | `+0x1c` | `enabled` | 118 of 659 are off |
| `Render Pass` | Char | getter 6: `+0x110` | `render_pass` | 570 deferred, 89 forward |
| `Importance` | Int | `+0x34` | `importance` | |
| `Shading Model` | Char | getter 7: `+0x2c` | `shading_model` | the editor's `Cast Light` and `Cast Shadows` write the same number |
| `Terrain Shadows` | Char | `+0x339` | `terrain_shadows` | second name given to the class (`0x58d750`): "Cast Shadows From Terrain" |
| `Specials Shadows` | Char | `+0x338` | `specials_shadows` | second name: "Cast Shadows From Specials" |
| `Position` | Vec3 | `+0x70` | `x`, `y`, `z` | equal to the position of `Placeable`'s matrix in every light (read in the files) |
| `Direction` | Vec3 | `+0x60` | `dir_x`, `dir_y`, `dir_z` | |
| `Up` | Vec3 | `+0x50` | | |
| `Inner Radius`, `Outer Radius` | Float | `+0xd4`, `+0xd8` | `inner_radius`, `outer_radius` | |
| `Spot FOV` | Float | getter 0xd: `+0xe8` | `spot_fov` | degrees (inferred: the scene lights keep its cosine beside it) |
| `Spot Cone Inner FOV` | Float | `+0xf0` | `spot_inner_fov` | |
| `Spot Near Plane`, `Spot Aspect Ratio`, `Spot Negative Distance` | Float | `+0xf8`, `+0xfc`, `+0x100` | | |
| `Spot Texture` | String | getter 0xa: a texture id at `+0xe4` | `spot_texture` | 15 lights name a file of `stuff\RTL_Light_Textures` |
| `Base Color` | Colour3 | `+0x90` | `red`, `green`, `blue` | |
| `Ambient Intensity`, `Diffuse Intensity`, `Specular Intensity`, `Shadow Intensity` | Float | `+0xc4`, `+0xc8`, `+0xcc`, `+0xd0` | `ambient`, `diffuse`, `specular`, `shadow_intensity` | |
| `Light Falloff Start`, `Light Falloff Range` | Float | `+0xdc`, `+0xe0` | `falloff_start`, `falloff_range` | missing in one old file |
| `Shadow Falloff Start`, `Shadow Falloff Range` | Float | `+0x308`, `+0x30c` | `shadow_falloff_start`, `shadow_falloff_range` | one old file stores `Shadow Falloff End` instead, the sum of the two (getter 0x17); the table gives the range |
| `Shadow Z Bias`, `Additional 2sided Z Bias` | Float | `+0x310`, `+0x314` | | |
| `Shadow Method (Dir)`, `Shadow Method (Point)` | Int | `+0x114` both | `shadow_method` | |
| `Shadow Range 0` to `4` | Float | `+0x2cc` to `+0x2dc` | `shadow_ranges` | the far end of each cascade (inferred from the name) |
| `Use cutscene shadow ranges`, `Shadow Range 0 (cutscene)` to `4` | Char, Float | `+0x2f4`, `+0x2e0` to `+0x2f0` | | |
| `Shadows from Front faces` | Char | `+0x2c6` | | |
| `Dynamic Cascades (In Game)`, `(Cutscene)` | Char | getters 0x1c, 0x1d | | kept in the editor object, outside the light; second name `Dynamic Cascades`, the one two old files store: a second name is an older one (inferred) |
| `Dynamic Cascades Count` | Int | `+0x304` | | |
| `Soft Shadows` | Char | `+0x318` | `soft_shadows` | on in 8 lights |
| `Fixed Spread (mm)`, `Base Spread (mm)`, `Spread Ratio (mm/m)` | Float | getters 0x19, 0x18, 0x16 | | kept in the editor object |
| `Sample Count`, `Shadowmap Overlap` | Int, Float | `+0x324`, `+0x328` | | 13 in every light |
| `Noise`, `Noise Scale`, `Noise Intensity` | Char, Float | `+0x32c`, `+0x330`, `+0x334` | | |
| `Wii Dark level` | Float | getter 9 | `wii_dark_level` | |
| `createdFromGScene (Hidden)` | Char | `+0x351` | | 0 in every light |
| `Spot Shadow Box (In Game)`, `(Cutscenes)` | Char | `+0x2c4`, `+0x2c5` | | |
| `Bounding Box 1` to `6` | Mtx | getters 0xe to 0x13: `+0x120`, a byte of six bits then six matrices | `shadow_boxes` | the count of boxes with a size |
| `Radius` | Float | getter 0x15 | | hidden, 0 in 654 lights |

Column `platforms` is `Placeable`'s `Platform` byte: `0xff` (492 lights), `0x3e` (161), `0x00`, `0xe1`, `0xdb`.
Which bit is the PC was not read: until then a light with `0x3e` may or may not be drawn on PC.

**What a light lights is not a field.** The record has no choice between characters and scenery. What it stores:
the render pass, the shading model (light with or without shadows, or shadows alone: 89 forward directional lights
are "Modulative Shadows Only") and what casts shadows into it (terrain, specials). Which meshes each pass lights was
not read in the code.

**There is no ambient or sky light in a lighting file**: the kinds are directional, point and spot, and every light
has its own `Ambient Intensity`. The shadow direction of a level is the `Direction` of its directional light.

## A post effect (`PostEffect`)

`Placeable`, then `Type` (`+0x0`), `Enabled` (`+0x4`), `Position` (`+0x10`), `Inner Radius` (`+0x20`), `Outer
Radius` (`+0x24`), then every value of every type, whatever the type of the object (read in the files: a fog holds
bloom values too). `post_effects.tsv` gives the values of the object's own type as JSON (`settings`), chosen by the
start of the field name (inferred grouping; the names are the file's).

| Type | Fields (place) |
|---|---|
| Bloom | `Bloom Hide Original Image` (`+0x44`), `Bloom Source Available` (`+0x54`), `Bloom Start Angle`, `Bloom End Angle` (`+0x30`, `+0x38`), `Bloom Min Intensity`, `Bloom Max Intensity` (`+0x34`, `+0x3c`), `Bloom Fragment Glow Factor` (`+0x4c`), `Bloom Source Direction` (`+0x58`), `Bloom Source Inner Intensity`, `Inner Radius`, `Outer Intensity`, `Outer Radius`, `Falloff Power` (`+0x68`, `+0x64`, `+0x70`, `+0x6c`, `+0x74`), `Bloom Threshold (Last-Gen)`, `Bloom Intensity (Last-Gen)` (getters 9, 8), `Bloom Factor (Next-Gen)` (`+0x40`) |
| Depth of Field | `DOF Slow HD Mode` (`+0x88`), `DOF FStop` (`+0x8c`), `DOF Focal Plane` (`+0x94`), `DOF Blur Passes` (`+0x98`), `DOF Technique` (`+0x9c`) |
| Exposure | `Exposure Max Exposure`, `Min Exposure` (`+0xb8`, `+0xbc`; second names "Exposure Max Luminance", "Exposure Min Luminance"), `Ideal Luminance` (`+0xc0`), `Bright Adapt Speed`, `Dark Adapt Speed` (`+0xc4`, `+0xc8`), `Contrast Control` (`+0xcc`) |
| Process Colour | `Gain` (`+0x104`), `Brightness`, `Contrast`, `Saturation`, `Gamma` (`+0xd8` to `+0xe4`), `Cyan-Red`, `Magenta-Green`, `Yellow-Blue` (`+0xe8` to `+0xf0`), `Process Colour` (getter 5) |
| SSAO | `SSAO Contrast` (`+0x114`) |
| Fog | `Fog Colour` (getter 4, stored twice), `Lower Fog Colour` (getter 0xb), `Fog Near`, `Fog Far`, `Fog Density`, `Fog Height`, `Fog Multiplier` (`+0x130` to `+0x140`), the four Wii distances (`+0x144` to `+0x150`) |
| Lens Filter | `Film Grain Noise`, `Exposure Boost`, `Size` (`+0xf4` to `+0xfc`), `Barrel Distortion` (`+0x160`): grouped here by guess (inferred) |
| Acc Motion Blur | `Samples Per Frame` (`+0x170`), `Center Bias` (`+0x174`), `Shutter Time` (`+0x178`), `Jitter Samples` (getter 7): inferred grouping |
| Water Distortion | `Surface Height` (`+0x1a0`), `Anim Speed` (`+0x188`), `Sin Scale X`, `Y`, `Cos Scale X`, `Y` (`+0x18c` to `+0x198`), `Camera Upper Bound` (`+0x19c`): inferred grouping |

`Collision Radius` (getter 0xa) is hidden. Types 4, 5, 7 and 8 have no object in the game's files.

## The settings of a level (`light_settings.tsv`)

One row per lighting file (152 level folders: a level and its tech folder may each have one). Derived, so
**inferred** as a whole:

- `sun`: the first enabled directional light that is not "shadows only"; 124 files have one. Its direction is the
  level's shadow direction.
- `ambient_sum`: the sum of `Ambient Intensity` over the enabled lights.
- `fog`, `bloom`, `exposure`, `depth_of_field`, `process_colour`, `water_distortion`: for each type, the enabled
  effect with the largest outer radius, with its main values. A level can hold several effects of a type, each over
  its own sphere (the four `ExposureFilm` of the harbor are 1.25 units wide): `post_effects.tsv` has them all. How
  the game blends overlapping effects between the two radii was not read.
- The sky is not in a lighting file: it is geometry of the scene. The scenes' sky lights are in `scene_lights.tsv`.

## A scene light (`DLGT`)

`DLGT` versions in the files: 0x15, 0x16, 0x17 and 0x1a (no light in any), 0x18 (269 lights), 0x1b (13,134). The reader
`0x488f20` tests the version for each addition; versions below 0x17 go through another reader (`0x47fbe0`), not laid
out. In file order (big-endian, as the whole scene), with the offset each value is read into:

| Field | Type | Offset | Notes |
|---|---|---|---|
| name | byte array | `+0x10` | |
| `Enabled` | u8 | `+0x1c` | 1 in every light |
| `at_20` | u32, from 0x16 | `+0x20` | 0 in every light |
| `Type` | u32 | `+0x24` | column `kind` |
| `at_28` | u32 | `+0x28` | 0, 1 or 2 |
| `Shading Model` | u32 | `+0x2c` | |
| `at_30` | u32 | `+0x30` | 1, 3 or 4 |
| `Importance` | u32 | `+0x34` | |
| `bits_38` | 4 u32 | `+0x38` | four fields of 6 bits of one word (read in the code), not named |
| `at_40`, `Up`, `Direction`, `Position` | 16 floats | `+0x40` to `+0x70` | the light's matrix: its rows are the class's `Up`, `Direction` and `Position` |
| `at_80` | vec3 | `+0x80` | not named; often only its first value is set |
| `Base Color` | vec3 | `+0x90` | |
| `at_a0`, `at_b0` | vec3 | `+0xa0`, `+0xb0` | two more colours (inferred from their values), not named |
| `Ambient`, `Diffuse`, `Specular`, `Shadow Intensity` | 4 floats | `+0xc4` to `+0xd0` | |
| `at_c0` | u8 | `+0xc0` | 0 or 1 |
| `Inner Radius`, `Outer Radius` | floats | `+0xd4`, `+0xd8` | |
| `Light Falloff Start`, `Range` | floats, from 0x13 | `+0xdc`, `+0xe0` | |
| `Spot Texture id` | u32 | `+0xe4` | `0xffffffff`: none |
| `Spot FOV`, `at_ec`, `Spot Cone Inner FOV`, `at_f4` | floats | `+0xe8` to `+0xf4` | `at_ec` and `at_f4` are the cosines of the two angles (inferred from the values: 55 and 0.5736) |
| `Spot Near Plane`, `Spot Aspect Ratio`, `Spot Negative Distance` | floats | `+0xf8` to `+0x100` | |
| shadow boxes | u8, then a matrix per bit set | `+0x120` | `0x47fb80`; no scene light has a box |
| `at_11c` | u32 | `+0x11c` | 13 values from 1 to 50, not named |
| `Render Pass` | u32 | `+0x110` | deferred in every light |
| `Shadow Method` | u32 | `+0x114` | |
| `at_118` | u32 | `+0x118` | 0 |
| `Shadow Ranges` | 5 floats | `+0x2cc` | |
| cutscene ranges, `Use cutscene shadow ranges` | 5 floats, u8, from 0x19 | `+0x2e0`, `+0x2f4` | |
| `Spot Shadow Box (In Game)`, `(Cutscenes)` | u8, from 0x1a | `+0x2c4`, `+0x2c5` | |
| `Shadows from Front faces` | u8, from 0x1b | `+0x2c6` | |
| `at_2f6`, `at_2f8` | u8, vec3 | `+0x2f6`, `+0x2f8` | 0 |
| `Dynamic Cascades Count` | u32, from 0x1c | `+0x304` | version not met |
| `Shadow Falloff Start`, `Range`, `Shadow Z Bias`, `Additional 2sided Z Bias` | floats (the last from 0x14) | `+0x308` to `+0x314` | |
| `Shadow Intensity` | float | `+0xd0` | read a second time: this value stays |
| `Soft Shadows` | u8 | `+0x318` | |
| `at_31c`, `at_320` | floats | `+0x31c`, `+0x320` | 5.0 and 0.0 in every light |
| `Sample Count`, `Shadowmap Overlap`, `Noise`, `Noise Scale`, `Noise Intensity` | u32, float, u8, floats | `+0x324` to `+0x334` | |
| `Specials Shadows`, `Terrain Shadows`, `at_33a` | u8, from 0x18 | `+0x338` to `+0x33a` | |

`scene_lights.tsv` keeps the unnamed values and the less useful named ones as JSON in `other`. Column `list` is
`scene` for the scene's own chunk and `volume <n>` for the chunk of the n-th lighting volume holding one: told by the
chunk's place after `TANB` (inferred, the volumes are not parsed here). Both versions of a scene are listed (`_nxg`,
7,017 lights, and `_lr`, 6,386).

**Not read**: what the game does with the scene lights (bake only, light probes of the volumes, or lights created at
run time: the class has a hidden `createdFromGScene` flag, 0 in every file); the two arrays that follow the scene's
`DLGT` (`0x4cd770`, `0x4cca40`).

## The harbor, against `seamless-harbor.md`

Compared with the "Sounds and lights" paragraph of [seamless-harbor.md](seamless-harbor.md) (rows of `lights.tsv`
and `post_effects.tsv` for `hub/hub_a`, `hub_b`, `hub_c`):

- A: one sun (`Directional`, diffuse 1.8, 1.125 by night) and a disabled spot. C: only a sun. Agrees.
- B: three directional lights and seven spots (`Pub1_Light01` to `04`, `Pub2_Light01` to `03`). `Directional` has
  three shadow boxes; `Directional01` and `Directional02`, the suns of the two rooms, one box each around x -48.8 and
  x -71.2, inside the rooms' x -80 to -41.5. Agrees.
- Post effects 40 to 300 units wide: bloom, exposure and depth of field 40 / 45, fog 299 / 300. Agrees. A also has
  a water distortion (4 / 5) and four small exposures (0.75 / 1.25).
- "The same values in the three zones" holds for bloom and exposure, **not for the fog**: the upper colour, near, far
  and density are the same, but `Lower Fog Colour` is (0.149, 0.502, 0.502) in A against (0.757, 0.839, 0.773) in B
  and C, `Fog Height` -0.1671 / -1.671 / 0, and `Fog Multiplier` 45 in A against 1.
