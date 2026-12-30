# Cutscenes (`.cu2`)

228 files under `cut/`, one per take, named after the level and the moment (`1-1portroyal_introa1a_pc.cu2`).
`tools/cu2.py` reads who plays in each, where and for how long, their clips, the cameras and the cuts.

    python tools/cu2.py list
    python tools/cu2.py show cut/1-theblackpearl/1-1portroyal/1-1portroyal_introa1a_pc.cu2
    python tools/cu2.py table <folder>      # cutscenes.tsv, cast.tsv and cameras.tsv
    python tools/cu2.py props               # the props the game finds no model for, and the count per source

## The lists that play them

`cut/<film>/<level>.txt` holds one block per cutscene the game plays, between `cutscene_start` and `cutscene_end`:

| Line | Meaning |
| --- | --- |
| `dir`, `file` | the folder and the name of the `.cu2` |
| `level` | the set: a level folder of its own (`1-1PortRoyal_IntroA`), with its scene |
| `commonObject` | a scene of `commonobjects/` holding props of the take, as many lines as needed ([where a prop's model comes from](#where-a-props-model-comes-from)) |
| `next_playcutscene`, `next_playlevel` | what follows |
| `name_tag`, `TrackBank` | the tag of the take and its sound bank |
| `dont_draw_special`, `dont_draw_gizmo...` | objects of the set hidden during the take |
| `camera_blur_exposure`, `character_blur_exposure`, `fade_at_start`, `fade_at_end`, `nearclip`, `farclip` | the picture |

187 of the 228 files are named by a list, and the set of each of them exists. The 41 others are never played:
earlier cuts of a scene (`1-1portroyal_introa2`, since split into `introa2_1`, `introa2_1b` and `introa2_2`) and
whole takes (`1-2tortuga_intro`). `cutscenes.tsv` has a `played` column. `cu2.scripts()` reads the lists.

## Layout

A little-endian memory image: pointers are absolute, and the address the image was saved at is in the header.

| Offset | Content |
| --- | --- |
| 0x00 | version (`0x20e` in every file) |
| 0x04 | base address of the image (`0x11730000`) |
| 0x0c | pointer to the names, one after the other, each ended by a zero |
| 0x10 | pointer to the [camera block](#cameras-and-cuts) |
| 0x14 | pointer to the props: pointer to the first entry, then their count |
| 0x18 | pointer to the actors: same |
| 0x1c | pointer to a last block: a pointer to entries of 100 bytes and, at +8, a byte with their count (14 in `1-1portroyal_introa1a`, placed at the heads of the actors). An entry is a 4x4 matrix, a pointer to a clip at 0x50 and flags at 0x58; not read further |
| 0x5c | 30.0, the frame rate |

A **prop** entry is 92 bytes, an **actor** entry 100:

| Offset | Prop | Actor |
| --- | --- | --- |
| 0 | 4x4 matrix (rows, translation in the last) | same |
| 64 | name: offset in the names, counted from one byte before the first | same |
| 68 | | pointer to the root clip (1 joint) |
| 72 | | pointer to the body clip (114 joints for a minifig) |
| 68, 72 | 0 in the file: the game writes there the scene and the object it bound the prop to | (root and body clips, above) |
| 76 | pointer to its clip (1 joint) | pointer to a blend shape animation, or 0 |
| 80 | pointer to its step list (drawn or not), or 0 | |
| 84 | 0; with the byte at 89 set, the index of an entry of the last block the prop hangs from (`0x657250`). No prop of the 228 files uses it | |
| 88 | u8 flags: 0 to 3 in the file. The game adds bit 2 when it has found the prop's object | |

Names are those of the cutscene's own cast: characters (`JackSparrow_Captain`, `RedCoat`), animals, ships,
ropes, and props made for the scene (`CUT_HatTricorner`). An actor's name is that of a character definition; a
prop's name is that of an object of a scene.

## Where a prop's model comes from

A prop has no file of its own: when a take starts, the game looks for an object ("special") of the prop's name,
compared without case (`0x48e400`, `0x473770`), in the scenes it has loaded, and binds the prop to the first one found
(`0x6daf70`, which calls `0x658f60` then `0x658fe0` once per scene; `0x657250` and `0x6572f0` walk the props). In
this order:

1. the scene of the level the take plays in (`level` in the list), then that level's common scene (`common_dir` and
   `common_file` of its row in `levels/levels.txt`: the `tech` scene of a playable level), and one more scene of the
   level that is not identified (+0x3c of the level's record, the set being +0x34 and the common scene +0x40);
2. the scene of the area, `levels/<area dir>/<area file>.gsc` (`0xf793fc`): no story area has that file;
3. `BuilderDefault` (`0xf76560`), `stuff/things` (`0xf793ec`, the hearts and coins of the HUD), then the other
   builder scenes loaded (`0x7f0880`);
4. last, the prop scenes of the take's own list (`commonObject`), each `CommonObjects\<name>.gsc` (`0x715ab0`). The
   game builds that list per take (`0x7486e0`, from the lines of the take's block only): a scene another take of
   the same file names does not count.

A prop nothing matches stays unbound (bit 2 of its flags) and is not drawn: `0x6577e0` and the update `0x65b1e0`
skip it. `cu2.prop_sources()` follows that order (it takes every builder scene as loaded, and the other scenes of
the set's folder last, for the scene not identified), and `cast.tsv` has the result in its `model` column: the
scene, or `-` followed by the first scene of the archives that has an object of that name, if any.

Over the 7,455 props of the 187 takes the game plays: 4,455 come from a scene of the take's list, 1,845 from the
set, 132 from the level's common scene, 516 from a builder scene, 9 from `stuff/things` (the hearts, the coin and
the portrait rings of the HUD that `3-5maelstrom_outroa2` shows when Will loses his last heart). **498 have no
model**, so the game draws nothing for them:

| Props | Why |
| --- | --- |
| 391 | no scene of the game has an object of that name: marks of the animators (`Carrot_Anim_Reference`, `ShotBottle_CTRL`, `_____Cameras_____`), `_OLD`, `_TEMP` and `DO_NOT_DELETE` objects, objects under the name they had in the animators' scene (`PortRoyal_C:solidDoor1_LEFT`, `Singapore_B:FireWorkBridge01`: 89 in `3-1singapore_outro` alone), seas, sky domes and rain |
| 60 | the object is in a scene of `commonobjects/` that the take's list does not name: 39 in a scene another take of the same file names (`CUT_introBoat` in `1-1portroyal_introa2_2`, the oars and the boat of `2-3dutchmankey_introa1`), 21 in a scene no take of the file names. For `CUT_DirtBrick` the take's line says `cut_DirtBrick`, a file that does not exist: the object is in `cut_debris` |
| 24 | the object is in the scene of another level of the same area (the map pieces of `2-2upriver_c` in `2-2upriver_midtro1c`, the cannon of `3-5maelstrom_b`) |
| 23 | the object is elsewhere: another area's scene, a hat of `chars/minifigs`, a status screen |

Read in the code, not seen in game: that the 60 and the 24 stay undrawn rests on the list being per take and on
the level of the take being the only one loaded.

## Clips

Every pointer to a clip lands on the magic `8INA`: version 8 of the animation format of [an3.md](an3.md), which the
game reads with the same code as version 9 (it only tests that the magic is at least `ANI8`). Here a clip is
little-endian, not deflated, without a name, and its pointers count **from the start of the clip**. The fields are
those of [an3.md](an3.md#the-clip) at the same offsets from the magic. `Cutscene.clip(at)` gives an `an3.Clip`, and
its `values(frame)` every channel of every joint.

What differs from a character's clip:

- **Every channel takes its bytes of a block**, whether the joint's flags mark its group as animated or not: the
  size of a block is the sum over all codes below 12 (true for the 14,704 clips of the 228 files).
- **Channels of a one-joint clip.** A skeleton has 6 or 9 channels per joint (translation, rotation, scale). A
  clip that moves a whole object has more, by its count:

  | Channels | Content |
  | --- | --- |
  | 6 | translation, rotation |
  | 7 | the same, then "shown": 0 or 1, never blended (code 8) |
  | 10 | translation, rotation, scale, then shown (a prop; a few fade between 0 and 1) |
  | 12 | translation, rotation, shown, two zeros, two ones, then the layers of the character drawn, one bit each (`0x43ff`, `0x83ff`, -1 for all; code 10) |
  | 13 | the same, then a copy of "shown" |

- **A prop's clip counts its translation from the entry's matrix.** `0x6573c0` builds the matrix of a prop from
  its clip (rotation if bit 0 of the joint's flags, scale if bit 3, then the translation, then the mirror in z)
  and adds the last row of the entry's matrix. The entry's matrix is the prop at the first key: of the 8,778 prop
  clips, 8,750 start with a translation of zero and the rotation of the matrix. Where a flag is clear the channels
  hold no rotation (or a scale of one), so they can be read whatever the flags. The tenth channel times 1.01,
  kept within 0 to 1, is the opacity. A prop without a clip stays on its matrix. `Cutscene.placement(clip, v, prop)`
  gives the matrix.
- **A clip has its own span**, from its origin (0x4c) to its last frame (0x16). A character that leaves and comes
  back is two entries of the same name, each with its stretch: in `1-1portroyal_midtro1` Mr Brown is one entry for
  frames 61 to 89 and another from 89 on. An actor is drawn during its body clip's span, when "shown" is 1.
- **Codes 7, 8 and 10** are used (a character's clips only use 6).
- Time is `(frame - origin) * rate` (flag `0x80`), with a rate of 1: one key per frame.

A root clip moves the whole actor in the level: at the first frame its translation is the translation of the
entry's matrix with z negated (the clip is in the exporter's space, see
[an3.md](an3.md#into-the-skeletons-space)), and its scale the length of the matrix's rows.

## Cameras and cuts

The block the header points to at 0x10:

| Offset | Content |
| --- | --- |
| 0x00 | number of cameras |
| 0x04 | pointer to the cameras, 0x80 bytes each |
| 0x08 | pointer to the clip that moves them: one joint per moving camera, 9 channels |
| 0x10 | pointer to bytes: camera number to index in the list (`0xff` = none) |
| 0x18 | pointer to the clip of their lens: same joints, 7 channels, the focal length in mm first |
| 0x1c | f32 proportions of the picture (1.778; 1.333 in 6 files) |
| 0x20 | pointer to the cuts |
| 0x28 | pointer to a step list on the frames of the cuts: a number per cut (0, 1, 2... in 76 files, with repeats in the others); what it selects is not known |
| 0x30 | pointer to a one-joint clip of 4 channels: not read |
| 0x38 | pointer to a short step list (48 files): `0xff` or a number that is not a camera's; not known |

A camera:

| Offset | Content |
| --- | --- |
| 0 | 4x4 matrix in the game's space (rows, position in the last, the view along the third) |
| 0x40 | u8: 1 when the move clip drives it, 0 when it stays on its matrix |
| 0x41 | u8 its number (from 1, as in the table at 0x10) |
| 0x42 | u8 its joint in the two clips |
| 0x44 | f32 focal length in mm (35 mostly) |
| 0x48 | f32 unknown (5.6, 15, 20, 30, 60...: a focus setting is likely) |
| 0x4c | f32 x 2 film back in inches (1.417 x 0.945, a 36 x 24 mm frame) |
| 0x54 | u32 0 to 3, unknown |

A **step list** is a u16 count, a u16 (the last frame), a pointer to f32 frames and a pointer to as many bytes: the
value from each frame on. The value at a frame is that of the last step of the list that is not after it.

The cuts are a step list: the index of the camera that takes over at each.

A prop has one too (6,435 of the 9,759 props; 5,579 change during the take): 1 while it is drawn, 0 while it is
not. An egg is drawn only while it breaks, a hat until it sits on a head, and a prop that changes shape is two
props that swap (`CUT_Medallion` until frame 212, another from 212 to 237). The step lists of the props follow
each other in the file, after the one at 0x38 of the camera block. A
take that continues another (`..._introa1b` after `..._introa1a`) carries the cuts of the first at frames below
zero, shifted by the first take's length.

A moving camera reads its position and Euler angles from the move clip like any joint (z negated, `M Rz Ry Rx M`),
and its focal length from the lens clip. The game fits the film's height: the field of view from top to bottom is
`2 atan(film height / 2 / focal)` (13.7 degrees for the 100 mm lens that opens Port Royal, 37.8 for 35 mm), and the
width follows the window. Checked in game on two shots of `1-1portroyal_introa1a` in a 1.85 window
(`captures/224_cutscene.jpg`): fitted on the film's width instead, as a film camera would be, the picture is 1.23
times too tight; fitted on its height, soldiers, animals and actors stand at the same places as in the game.

## Checked

- All 228 files read; every name resolves; every clip pointer lands on `8INA`.
- Every clip decodes at its first, middle and last frame (15,037 with those of the cameras); block sizes agree
  on the 14,704 of the cast.
- `an3.Clip` after the change gives the same poses as before on 1,422 poses of 40 character packs.
- Cameras: of the 1,348 that a clip moves, 1,182 pass through their stored matrix at one frame of the take (worst
  gap under 0.02), which settles the axes and the order of the angles. The 166 others are stored at a moment the
  take does not hold (a camera of the take before, for one). 284 cuts go to a camera that stays on its matrix; 9
  cuts name a camera the list does not have (`0xff`).
- Lengths go from under a second to 26 s at 30 frames per second.
- The first camera of `1-1portroyal_introa1a` after the opening looks at Elizabeth's placement from 2 m.
- Played in Blender (`blender_editor.py import <cutscene>`, [blender-editor.md](blender-editor.md#cutscenes-cu2)):
  on `1-1portroyal_introa3` the actors stand on the battlement of the set, posed, hats on, framed by the cameras.
  That settles that a body clip gives every joint whole, in the order of the skeleton's joints.
- The blend shape animations (entry + 76) have the header of [an3.md](an3.md#blend-shape-animations-cbs) from
  its length on, little-endian, with the pointers of the image: `Cutscene.shapes(entry)`. Two differences: a curve
  is marked by bit 1 of its flag, and a key is four floats: its frame (the first is 1), 1 / the frames to the next
  key, its weight, and the weight gained per frame up to the next key. On the 13,998 curves of the 2,410
  animations: frames rise, the second float is that inverse, the last key is at the length. An actor without a
  body is a face (19 or 20 targets); a body's own are its two hands (2 x 4), or a creature's shapes.
- A take holds more keys than it plays: `1-1portroyal_introa1a` has 792 and hands over at frame 744, where the
  cuts of the next take start.
- Props: placed from their entry, the medallion is in Elizabeth's hand on its rope in `1-1portroyal_introa1a`
  (`captures/blender_cutscene_medallion.png`), the egg, the fan and the chicken's hat are in the shot at frame 400
  (`captures/blender_cutscene_a1a_props.png`), and the hearts, coins and portrait rings of
  `3-5maelstrom_outroa2` line up as the HUD does in front of the camera
  (`captures/blender_cutscene_hud_hearts.png`). Read without that sum, every prop with a clip lay within a
  metre or two of the level's origin.
- Read but not understood: the lists of the camera block at 0x28 and 0x38. Not read: the clip at 0x30.
- Not checked against the game: neither the placements nor a camera have been drawn over a capture yet.
