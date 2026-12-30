# Cutscenes (`.cu2`)

228 files under `cut/`, one per take, named after the level and the moment (`1-1portroyal_introa1a_pc.cu2`).
`tools/cu2.py` reads who plays in each, where and for how long, their clips, the cameras and the cuts.

    python tools/cu2.py list
    python tools/cu2.py show cut/1-theblackpearl/1-1portroyal/1-1portroyal_introa1a_pc.cu2
    python tools/cu2.py table <folder>      # cutscenes.tsv, cast.tsv and cameras.tsv

## The lists that play them

`cut/<film>/<level>.txt` holds one block per cutscene the game plays, between `cutscene_start` and `cutscene_end`:

| Line | Meaning |
| --- | --- |
| `dir`, `file` | the folder and the name of the `.cu2` |
| `level` | the set: a level folder of its own (`1-1PortRoyal_IntroA`), with its scene |
| `commonObject` | a scene of `commonobjects/` holding props of the take, as many lines as needed; a prop is named after an object of one of them or of the set |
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
| 0x1c | pointer to a last block (a matrix, then unknown) |
| 0x5c | 30.0, the frame rate |

A **prop** entry is 92 bytes, an **actor** entry 100:

| Offset | Prop | Actor |
| --- | --- | --- |
| 0 | 4x4 matrix (rows, translation in the last) | same |
| 64 | name: offset in the names, counted from one byte before the first | same |
| 68 | | pointer to the root clip (1 joint) |
| 72 | | pointer to the body clip (114 joints for a minifig) |
| 76 | pointer to its clip (1 joint) | pointer to a blend shape animation, or 0 |
| 80 | pointer to its step list (drawn or not), or 0 | |

Names are those of the cutscene's own cast: characters (`JackSparrow_Captain`, `RedCoat`), animals, ships,
ropes, and props made for the scene (`CUT_HatTricorner`). 510 of the 3,197 names are also the name of a
character definition or of a model file; the others (`CUT_*` mostly) are not matched to a file yet.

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
- Read but not understood: the lists of the camera block at 0x28 and 0x38. Not read: the clip at 0x30.
- Not checked against the game: neither the placements nor a camera have been drawn over a capture yet.
