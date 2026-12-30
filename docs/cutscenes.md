# Cutscenes (`.cu2`)

228 files under `cut/`, one per take, named after the level and the moment (`1-1portroyal_introa1a_pc.cu2`).
`tools/cu2.py` reads who plays in each, where and for how long, their clips, the cameras and the cuts.

    python tools/cu2.py list
    python tools/cu2.py show cut/1-theblackpearl/1-1portroyal/1-1portroyal_introa1a_pc.cu2
    python tools/cu2.py table <folder>      # cutscenes.tsv, cast.tsv, cameras.tsv, locators.tsv, actor_rows.tsv,
                                            # texture_animations.tsv, and the lists: flags.tsv, lists.tsv,
                                            # words.tsv, frame_overrides.tsv
    python tools/cu2.py props               # the props the game finds no model for, and the count per source

## The lists that play them

`cut/cutscenes_main.txt` is the list of the lists. The game reads it once at start (`0x942654`, reader `0x748230`):
30 `txt_file` lines, each naming a list, then `global_nearclip 0.1` and `global_farclip 1000`, kept in the
cutscene player (+0xa8, +0xac; what reads them back is not read). The last `txt_file` line, for
`cut\gizcutscenes.txt`, ends with `force_gizcutscenes`: every block of that list gets the bits that
`can_be_gizcutscene` sets (`0x6db0e0`, `0x77ad20`). The 30 lists are 28 `cut/<film>/<level>.txt`,
`cut/titles/titles.txt` and `cut/gizcutscenes.txt`.

A list holds one block per cutscene the game plays, between `cutscene_start` and `cutscene_end`: 187 blocks,
2,465 lines. A line is a word and what follows; `//` starts a comment, and so does `;` in `cutscenes_main.txt`.
The game looks the word up, without case, in a table of 55 words and their functions (`0xe0cda0`), and each
function fills a record of 0xcc bytes (`0xf6d09c` while the block is read). `cutscene_start` (`0x77ad20`) makes
the record: 30 frames per second, no level, no next level. `cutscene_end` (`0x7487f0`) adds it to the game's list
and numbers it.

What each function stores is **read in the code**. What the stored value then does is **inferred from the word**
unless the line says "read" (left to read: #273). Lines: how many of the 2,465 use the word.

| Word | Lines | Stored | Meaning |
| --- | --- | --- | --- |
| `dir` (or `path`), `file` (or `name`) | 187, 187 | +0x0c, +0x08 names | the folder and the name of the `.cu2`: `cut\<dir>\<file>.cu2` (read) |
| `level` | 187 | +0x10 level number | the set: a level folder of its own (`1-1PortRoyal_IntroA`), with its scene. Also the next level while no `next_playlevel` was given (read: `0x6b6d30`) |
| `commonObject` (or `common_object`) | 777 | a list of scenes | a scene of `commonobjects/` holding props of the take ([where a prop's model comes from](#where-a-props-model-comes-from)) (read) |
| `next_playcutscene` | 94 | +0x20 name | the take that follows |
| `next_playlevel` | 56 | +0x24 level number | the level loaded after the take ([levels.md](levels.md)) |
| `arrival_door` | 4 | +0x28 name | the door of the next level the players arrive by (`INTERDOOR2`, `Bathhouse`) |
| `dynamicload_cutscenesequence` | 1 | +0x2c name | a take to load while this one plays (`4-2QueenAnn_Outro`, named by `4-2queenann_midtro`) |
| `name_tag` (or `tag_name`) | 92 | +0x18 a text | the label of a text of `text.csv` (`1-1_CLIP1`): the title of the take (read: the text is looked up, `0x6b70a0`; where it shows is not) |
| `TrackBank` | 85 | +0xb8 | its sound bank, looked up by name (read) |
| `level_intro` | 51 | +0xca bit 1 | the take opens its level. Read: `0x7704bc` plays the take found for a level unless it has this bit and `0x6ff1b0` answers yes (a test on `play_once`, `play_always_in_area` and the takes already seen, not read further) |
| `play_always_in_area` | 1 | +0xca bit 4 cleared | `titles_start` only; one of the tests of `0x6ff1b0` |
| `titles_cutscene` | 1 | +0xc9 bits 4 and 5, +0xca bit 4 cleared | `titles` only: the take behind the title screen. Read: the start of a take (`0x7b2e1b`) and `0x6daf30` test bit 4 on every take of the chain; what they then do is not read |
| `disable_borders` | 1 | +0xc9 bit 5 | `titles_start` only: no black bars |
| `camera_blur_exposure`, `character_blur_exposure` | 176, 176 | +0x3c, +0x40 floats | two numbers of the motion blur ([below](#the-picture-blur-and-fades)): 1 and 0.5 in 165 takes, 0 and 0 in 8, 1 and 0.1 in 2, 1 and no number in one; 11 takes give neither |
| `fade_at_start`, `fade_at_end`, `fade_screen` (or `fadescreen`) | 47, 42, 7 | fade records | [below](#the-picture-blur-and-fades) (read) |
| `nearclip`, `farclip` | 16, 17 | +0x30 float, +0x34 u16 | the clip distances of the take ([below](#the-picture-blur-and-fades)); 12 and 14 lines count on PC (read) |
| `lsv_scale` | 1 | +0x38 float | 100000 in `1-1portroyal_outrob`; kept as 0 when not above a threshold (`0x6b6f70`); what it scales is not read |
| `stop_debris` | 7 | +0x44 float | a number: 1 in 5 takes, 586 in `1-5islademuerta_midtro2a` (a frame, by its size), nothing in one; what reads it is not read |
| `subtitle` | 2 | a text record | a text on screen: `text_char` or `text` and a label, `colour` r g b a, `align` (`bottom_left`...), `start_time`, `end_time`, `fade_time`, `pos` (words read at `0x749430`): the place cards of `4-mainintro` and `4-1london_introa` |
| `dont_draw_special` | 118 | names at +0xa8 | an object of the set hidden during the take |
| `dont_draw_gizmo` | 22 | names at +0x84 | a gizmo hidden by its name |
| `dont_draw_gizmo_type` | 46 | a bit per type at +0xb4 | every gizmo of a type (`GizmoPickup`, `GizHint`, `zipUp`), looked up without case among the game's gizmo types (read: `0x6cda10`; an unknown name is dropped) |
| `dont_draw_any_gizmos` | 62 | +0xc9 bit 6, names at +0x90 and +0x9c | every gizmo, but those named after `except` (1 line) and the instances of those named after `except_instancesof` (7 lines: candles and fires) (read: `0x7489a0`) |
| `dont_draw_any_ropes` | 2 | +0xc9 bit 7 | no rope of the level: when the take starts the game clears a byte of the object at `0xe3a03c` (`0x7b2f4b`; that it is the ropes' switch is inferred) |

Words of the table no list uses: `can_be_gizcutscene` and `in_game` (+0xc9 bit 0; the first also bit 1),
`looping` (bit 3), `draw_krawlies` (+0xca bit 0), `allowed_in_freeplay` (bit 2), `play_once` (bit 3),
`disable_rigid_postrender` and `disable_rigid_callbacks` (bit 5 cleared), `fpsec` (+0x14, 30 without it: every take
plays at 30 frames per second), `movie` (+0x12), `play_sfx`, `disable_debris`, `cutsceneplayerobj`,
`rigid_callbacks_start`, `enable_auto_dump` (the last five not read). A new record has bits 4 and 5 of +0xca set.

Every word of the 30 lists is in the game's table. `extracted/cutscenes/` has them as tables:

| Table | Rows | Content |
| --- | --- | --- |
| `flags.tsv` | 2,465 | every line of every block: the cutscene, its list and line number, the word, the value |
| `lists.tsv` | 32 | every line outside a block: the 30 `txt_file` lines with the blocks of each list, the two global distances |
| `words.tsv` | 55 | the game's table: word, function, what it stores, the lines that use it |
| `frame_overrides.tsv` | 53 | `cut/frateoverrides.txt` (below) |

`cu2.lines()` gives every line, `cu2.scripts()` the blocks by cutscene.

Two more files under `cut/` are **not read by the game**:

- `frateoverrides.txt`: per cutscene, `char <name> fpwii,100` and `rigid <name> fpwii,100` lines (35 and 18, under
  17 `cutscene` lines; `#` starts a comment). Its own header says it overrides "the joint animation and rigid
  object frame percentage values" per platform. Read in the exe image: neither the file's name nor `fpwii` nor any
  other of its words is there, and the only file names the cutscene code builds are `cut\<dir>\<file>.cu2` and
  those of the `txt_file` lines, which do not name it. Inferred: it is a file of the studio's exporter (how many
  keys a clip keeps), and every line of it is for the Wii. Two of its cutscenes have no `.cu2`
  (`3-3DutchmanEscape_IntroA`, `4-1Fountain_Midtro1`).
- `startcutscene.txt`: comments only, left from an earlier game (`cut\ident\Ij2_IDENT.cu2`).

187 of the 228 files are named by a list, and the set of each of them exists. The 41 others are never played:
earlier cuts of a scene (`1-1portroyal_introa2`, since split into `introa2_1`, `introa2_1b` and `introa2_2`) and
whole takes (`1-2tortuga_intro`). `cutscenes.tsv` has a `played` column.

## Layout

A little-endian memory image: pointers are absolute, and the address the image was saved at is in the header.

| Offset | Content |
| --- | --- |
| 0x00 | version (`0x20e` in every file) |
| 0x04 | base address of the image (`0x11730000`) |
| 0x08 | f32 length in frames (792); the u16 at 0x42 is its last frame (791), after a byte 1 at 0x41 |
| 0x0c | pointer to the names, one after the other, each ended by a zero; their size in bytes is at 0x64 |
| 0x10 | pointer to the [camera block](#cameras-and-cuts) |
| 0x14 | pointer to the props: pointer to the first entry, then their count |
| 0x18 | pointer to the actors: same |
| 0x1c | pointer to the [last block](#the-last-block-focus-points-and-effects): the points a view focuses on, the particle effects and the effect scenes of the take |
| 0x20, 0x24 | 0 in every file. The game reads a pointer at 0x20 and a block at 0x24 (a count and entries of 12 bytes, `0x658b10`) |
| 0x28 | pointer to the image itself |
| 0x38 | u32 0x80 (0 in two files): not read in the code read |
| 0x4c | u32 the offset where the step lists and the clips start (inferred: it is the end of the kinds of the last block in the 219 files that have one, rounded up to 16) |
| 0x50 | pointer to the [actor rows](#actor-rows), which follow the header at 0x70 (200 files: those with actors) |
| 0x5c | 30.0, the frame rate |
| 0x60 | pointer to the [texture animations](#texture-animations) of the take (59 files) |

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
| 0x0c | u32 0x4000 in every file: not read in the code read |
| 0x10 | pointer to 64 bytes: camera number to index in the list (`0xff` = none) |
| 0x17 | u8 1 in every file; the game keeps its inverse, use not read |
| 0x18 | pointer to the clip of their lens: same joints, 7 channels (below) |
| 0x1c | f32 proportions of the picture (1.778; 1.333 in 6 files) |
| 0x20 | pointer to the cuts |
| 0x24 | the cuts of a second view: null in 194 files, one step in 25 (no camera, `0xff`, from frame 1) |
| 0x28 | pointer to a step list on the frames of the cuts (201 files): the locator the view focuses on from each cut |
| 0x2c | the same for the second view: null in 194 files, one step in the same 25 (no locator) |
| 0x30 | pointer to a clip of one joint and two channels, without joint flags: the first, rounded, turns the second view on, the second is a number kept with it (`0x65a167`). Both are 0 in the 219 files that have cameras: no cutscene splits the picture |
| 0x38 | pointer to a step list (48 files): a second focus locator, or `0xff` for none |
| 0x3c | the same for the second view: null in 217 files; one step without a locator in `4-4poncedeleon_introb`, five steps in `2-4islacruces_midtro3` (locator 13 twice) |
| 0x40 | u8 x 2 the second focus locator of each view before the first step (`0xff` in 194 files) |
| 0x44 | f32 the second channel of the clip at 0x30 before it plays (0) |
| 0x48 | u8 the first channel of that clip before it plays (0) |
| 0x4a | u8 number of views: 2 in every file |
| 0x4b | u8 x 2 the camera of each view before the first cut (`0xff` for the second) |
| 0x4d | u8 x 2 the focus locator of each view before the first step |

The block is fixed up at `0x655c80`, its state set at `0x656000` and a view computed at `0x659520`.

A camera:

| Offset | Content |
| --- | --- |
| 0 | 4x4 matrix in the game's space (rows, position in the last, the view along the third) |
| 0x40 | u8: 1 when the move clip drives it, 0 when it stays on its matrix |
| 0x41 | u8 its number (from 1, as in the table at 0x10) |
| 0x42 | u8 its joint in the two clips |
| 0x44 | f32 focal length in mm (35 mostly) |
| 0x48 | f32 f-stop of the lens (5.6, 15, 20, 30, 60...) |
| 0x4c | f32 x 2 film back in inches (1.417 x 0.945, a 36 x 24 mm frame) |
| 0x54 | u8 how the film fits the picture, 0 to 3 (below): 0 for 613 cameras, 1 for 535, 2 for 4, 3 for 486 |
| 0x58 | f32 x 2 near and far planes of the camera (`0x655f90`); 0 and 0 for 1,291 of the 1,638 cameras ([which planes the game draws with](#the-clip-planes)) |
| 0x60 | 32 bytes, 0 in every camera |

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
and its lens from the lens clip, whose 7 channels are: the focal length in mm (0 reads as 35), a value the game
does not read (0.5 for most cameras, animated for 40: the focus distance of the exporter is likely), the f-stop
(that of the camera at 0x48 on the first frame for 1,347 cameras of 1,348; animated for 20), three values copied
to three variables nothing reads (`0xe06b98`, 1, 1, 1 everywhere), and a strength the game uses once above 0.01
(0 for all cameras but two, 0.08 and 0.1). Read in the code: the draw of a cutscene frame (`0x7fcd0f`) hands the
strength to the renderer's settings, a switch at +0x127c and the value at +0x1280 of the object at `0xf67a14`;
what the renderer draws with it is not read. `cameras.tsv` has the skipped channel (`exporter_focus`) and the
strength per cut.

**The field of view** (`0x92cd80`). The game sets how much film the picture shows from left to right, and the
height follows the window: `vertical field = 2 atan(12.7 x width x (window height / window width) / focal)`, the
film in inches. The byte at 0x54 of the camera picks the width:

- 2 or 3: the film's height times the proportions of the file (0x1c of the block). In a 16/9 window a 16/9 file
  shows the whole height of its film, `2 atan(film height / 2 / focal)`: 13.7 degrees for the 100 mm lens that
  opens Port Royal, 37.8 for 35 mm. Checked in game on two shots of `1-1portroyal_introa1a`, whose 11 cameras all
  have 3, in a 1.85 window (`captures/224_cutscene.jpg`): soldiers, animals and actors stand at the same places
  as in the game, where a fit on the film's width is 1.23 times too tight.
- 0 or 1: the film's width, as a film camera would: 32.3 degrees for 35 mm in a 16/9 window. Read in the code, not
  compared with the game yet: 1,237 of the 1,797 cuts are filmed by such a camera.

Past 16/9 the mod keeps the 16/9 height and lets the width follow the window (the game cropped the top and the
bottom). `Cutscene.film(k)` gives the width in mm, and `cameras.tsv` the vertical field in a 16/9 window.

## The picture: blur and fades

**The blur of the background** is a depth of field (`0x7f99f0`): the focal length, the f-stop and the distance of a
focus point. The list at 0x28 of the camera block names, from each cut on, a locator of the last block of the file
(`0xff`: none), looked up through a table of the take when there is one. A locator is placed like a prop: the
translation of its clip, z negated, counted from the place of its entry (`0x656170`). The focus distance is its
depth along the view. Without a locator the game sets the f-stop to 64 and draws no blur; it draws none either
under f/0.1 or for a point behind the camera. In `1-1portroyal_introa1a` every cut has its own locator, 0.2 to 1.9
units in front of its camera and within 0.3 of its axis. Over the 228 files, 1,705 of the 1,797 cuts have a focus
point and 1,691 get a blur. The second point (0x38) is computed the same way and kept beside the first (without one it
takes the first one's value): 180 cuts of 45 files have one (`second_focus` in `cameras.tsv`). Nothing of the
cutscene code (`0x655500` to `0x65d000`) reads it back, and the blend between two takes (`0x659fd0`) carries the
focal length, the f-stop, the strength and the first point only: read in the code, it has no effect.
`Cutscene.lens(k, frame)` gives the focal length, the f-stop and the distance; `cameras.tsv` has them per cut.
The draw of a frame hands the three to the renderer's settings (`0x7fd0a8`: a switch at +0x1244 of the object at
`0xf67a14`, the f-stop at +0x124c, the focal length at +0x1250, the distance at +0x1254). How the renderer turns
them into a blur radius is not read.

`camera_blur_exposure` and `character_blur_exposure` (`0x6b6e80`, `0x6b6ea0`) are two numbers of the motion blur,
not of that depth of field: 1 and 0.5 in nearly all of the 176 takes that give them.

**The fades** are records the list adds to the take (`cu2.fades(script, frames)`):

| Line | Fade |
| --- | --- |
| `fade_at_start [seconds] [circular] [rgb r g b]` | from the colour to the picture, over the first seconds (0.6 without a number): 47 takes (`0x748fd0`) |
| `fade_at_end [seconds] [circular] [rgb r g b]` | from the picture to the colour, over the last seconds: 42 takes, one of them to white (`0x7490f0`) |
| `fade_screen a b c d` | out from frame a to frame b, then in from c to d, in black: 7 takes. A line with fewer than four numbers is dropped (one take) (`0x748e30`) |

The colour is black without `rgb`; `circular` closes the picture as an iris (no list of the game uses it).

`nearclip` and `farclip` (`0x6b6ee0`, `0x6b6f30`) take a number, then the machine it is for: the line counts on PC
when nothing follows the number or when `nxg` does, so `0.01 wii` does not. Three lines write the number between
angle brackets (`<0.1>`, one of them for PC): how the number reader takes that is not read.

The fades and the two exposures are lines of the list, kept in the list's record: none of them is in the camera
block of the `.cu2`, whose other fields are the focus lists at +0x28 and +0x38 and the clip at +0x30.
`flags.tsv` has every one of these lines per cutscene.

### The clip planes

Read in the code (`0x7fcd0a` to `0x7fd1cd`), not compared with the game. For each plane the game takes the first
of these that is above zero:

| Plane | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| near | the camera's (+0x58): 345 cameras | `nearclip` of the take's list | `global_nearclip` | the level's own |
| far | the camera's (+0x5c): 249 cameras | `farclip` of the take's list | `global_farclip` (1000) | the level's own |

The getter of the near plane (`0x6dae50`) returns the list's number cut to a whole number. Every `nearclip` of the
lists is between 0.001 and 0.1, and `global_nearclip` is 0.1: all count as zero, so **no `nearclip` line has an
effect** and a camera without a near plane of its own keeps the level's. `Cutscene.planes(k, script)` gives the two
(None: the level's), and `cameras.tsv` has them per cut (`near_drawn`, `far_drawn`): 405 cuts get a near plane and
all get a far plane, 1000 for 1,521 of them.

## The last block: focus points and effects

The block the header points to at 0x1c (219 files) is a pointer to **entries** of 100 bytes, a pointer to **kinds**
of 12 bytes, and their two counts as bytes at +8 and +9 (14 and 2 in `1-1portroyal_introa1a`). 3,742 entries and
629 kinds over the 228 files. Read in the code: `0x656090` fixes the block up, `0x656b20` binds the kinds when the
take is bound to its scenes, `0x65ade0` walks the entries each frame and `0x65ac90` plays one by the flags of its
kind.

A kind:

| Offset | Content |
| --- | --- |
| 0 | name: offset in the names, as for the cast; 0 for the first kind of every file |
| 4 | u8 flags, one bit: what the name is (below) |
| 6 | u16 `0xff` in the file: the game writes there what it found for the name |

| Flag | Kinds | Entries | What the game does with the name |
| --- | --- | --- | --- |
| 8 | 219 | 1,722 | nothing, and the kind has no name: its entries are **points**, the focus points of the [depth of field](#the-picture-blur-and-fades) |
| 1 | 400 | 2,010 | a **particle effect** found by name (`0x62e420`): those of the particle files ([particles.md](particles.md)) |
| 0x10 | 10 | 10 | an **effect scene** (`0x6479d0`): the name is cut at its last `_` when a digit follows, and looked up among the effect scenes loaded (`MUZ_Musket_1_2` is `MUZ_Musket_1`) |
| 2 | 0 | 0 | a function of a table the game hands the cutscene code (`0x658dd0`): the game hands none |
| 4 | 0 | 0 | a callback (`0xf672c0`) that nothing sets |

An entry:

| Offset | Content |
| --- | --- |
| 0 | 4x4 matrix: its place (rows, translation in the last) |
| 0x40 | f32 x 3 an offset added to its place when bit 2 of the flags is set: 15 entries, the splashes of `2-5kraken_midtro1` and `2-5kraken_outro` |
| 0x4c | f32 its amount when it has no clip (below) |
| 0x50 | pointer to its clip, one joint; null for 3 entries |
| 0x54 | u32 0, or 5 for 14 particle entries (`Bubble_Blast1`, `Fuse1c`, `WaterfallSpray2`): not read in the code read |
| 0x58 | u8 flags: 4 = the offset counts, 8 = on when it has no clip, 0x10 = emitted once, 0x20 = one emitter kept while on |
| 0x59 | u8 its kind, an index |
| 0x5b | u8 x 5: 0, 1, 1, 2, 3 for every point, zeros for the others (the eye code, below) |

The place of an entry at a frame is the translation of its clip, z negated, counted from the place of its entry
(`0x656170`), turned by the clip's rotation when bit 0 of the joint's flags is set; then the offset.

**A point** has a clip of five channels: its translation, then 1 and 0. 1,596 of the 1,722 are named by a focus
list of the camera block. The code that plays a point (`0x65a440`) is not about the blur: it finds an actor by the
byte at 0x5b (the number of its [row](#actor-rows)), a joint by the byte at 0x5c and three parts by the bytes that
follow, and turns the actor's eyes towards the point while the fourth channel is on, swapping a picture of the
part while the fifth is. It needs the character from a function (`0xf6728c`) that no instruction of the exe sets:
read in the code, **the eye code never runs** in this game, and the bytes are the same in every point.

**A particle entry** has a clip of nine channels (2,007 of 2,010): translation, rotation, the amount, on (0 or 1)
and a scale (1 for 1,583 at their first frame, 0.5 to 5 for the others). `0x656520` reads on, amount and scale;
without a clip they are bit 3 of the flags, the float at 0x4c and 1. `0x656ce0` then plays it:

- an amount below zero is that many times a number of the effect itself (the s16 at 0x12 of its record; inferred:
  its own particles per second), unless the entry is emitted once. 314 entries only ever have such an amount;
- nothing is played while the entry is off or its amount is not above 0.1;
- flags 0x10 (54 entries): the amount is emitted once, the first frame the entry is on (`0x64ef40`);
- flags 0x20 (413 entries): an emitter is made the first frame it is on (`0x643dc0`), follows the entry, and is
  stopped when it goes off (`0x63a530`);
- otherwise (1,543 entries): the amount is emitted every frame it is on (`0x64ef90`).

129 effect names are used. 113 are effects of `extracted/particles/effects.tsv`; 16 names (26 entries) are not,
so the game finds nothing and plays nothing for them (`ExploOran_1A` beside the real `EXPLO_ORAN_1A`,
`PlayerRipple1` beside `Player_Ripple1`, `NOTYPE`): read in the code, not seen in game. 16 particle entries are
never on.

**An effect scene** entry (`0x656fa0`) has a clip of eight channels, without the scale. While it is on with an
amount above 0.1 or below -0.1, one copy of the scene is shown at the entry's place (`0x651520`) and follows it
(`0x64e200`); it is removed when the entry goes off (`0x64e3e0`). The ten entries are the dizzy stars
(`CUT_Dizzy`, 6), the two medallion shock waves of `1-1portroyal_introb1` and two musket flashes of
`4-5fountain_midtro1`; all ten names are scene nodes of `levels/vfx/vfx_gen`.

`Cutscene.kinds` and `Cutscene.marks` give the block, `Cutscene.effect(i, frame)` on, amount and scale, and
`Cutscene.locator(i, frame)` the place. `locators.tsv` has one row per entry: its kind and name, how it is played,
its place at its first frame, its clip, its amount at the first frame and the highest, its scale, the first and
last frames it plays at and how many, and for a point how many steps of the focus lists name it.

## Actor rows

The header points at 0x50 to a table that follows it at 0x70: one row of 0x24 bytes per actor, in the order of the
actors (4,658 rows in 200 files).

| Offset | Content |
| --- | --- |
| 0 | u8 a number from 1 for a body that has a face among the actors, 0 for every other actor (1,645 numbered) |
| 1 | u8 x 2: `0xff` and 0 (`0xff` and `0xff` for the first row of a file): not read in the code read |
| 3 | u8 for a face, the number of its body (1,617 rows); 0 for the others |
| 8 | u32 the layers of the character drawn, one bit each (`0xffffffff` for 4,545 rows; `0x43ff`, `0x83ff`): the value a root clip of 12 channels animates |
| 0x18 | f32 x 3: 0.05 for a face, 1e30 for 340 rows, else about 0.2 x 0.4 x 0.3 for a minifig, larger when it moves (inferred: half the size of a box around the actor over the take) |

Numbers are unique in a file. In 23 files a face names a number no body of the file has. `1-2tortuga_midtro`
(not played) has rows of 16 bytes, without the three floats. The eye code of the last block reads byte 0
(`0x656740`); what reads the rest was not looked for. `Cutscene.rows` gives them, `actor_rows.tsv` one row each.

## Texture animations

59 files point at 0x60 to texture animations: a u16 version (4), a u16 count and a pointer to entries of 0x44
bytes, 163 in all. It is the record a scene keeps in memory for its own texture animations
([nu20.md](nu20.md), `nu20.texture_animations`): a hash (+0), an id and eight materials (+4, all `0xffff` here),
a count of tracks (+0x18), a pointer to the tracks (+0x1c) and one to a clip of one joint per track (+0x20). A
track is 12 bytes: a value, its start and length in frames (s16), playing, a byte whose bit 0 is "loops" and bit
1 "wraps", a byte "changed", and its target: the picture of a texture slot (1 to 10) or the u or v offset of a
layer (11 to 18). 520 tracks: 492 move an offset and 28 swap a picture; 481 loop and wrap, 38 play once.

Read in the code: when the take is bound to a scene, each entry is paired with the entry of the same hash among
that scene's own texture animations (`0x6571d0`, kept at +0x28), and every frame the scene's update runs on the
take's block at the take's frame (`0x65cf3a`, `0x4e40a0`). So the take drives animated textures of its set on its
own clock. Compared by hash with the scenes of the archives, for the 156 entries of the takes the game plays: 35
have their hash in the set of the take, 7 only in scenes the take does not search, and 114 in no scene. What an
entry without a pair does is not read. `Cutscene.texture_animations` gives them, `texture_animations.tsv` one row
per track.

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
- Camera block: the lists at 0x28 and 0x38 name locators that sit in front of their camera (above); the clip at
  0x30 reads as two zeros everywhere (one key; two in the two `1-3pearlvinter` files named below). The second focus point and the lens channel the
  game skips have no reader in the cutscene code; what the renderer does with the last lens channel is not read.
- Every byte of the 228 files belongs to a structure `cu2.py` reads, the clips and the blend shape animations
  taken as running to the next structure (114,278,080 bytes; 26,982 of padding). Fields read but not explained,
  constant or nearly so: header 0x38, camera block 0x0c, entry 0x54 of the last block, bytes 1 and 2 of an actor
  row.
- The new tables: 3,742 entries of the last block in 219 files (1,722 points, 2,010 particle entries, 10 effect
  scenes), 4,658 actor rows, 520 texture animation tracks of 163 entries. The header's length is the frame count
  of `cutscenes.tsv` for 223 files; `1-3pearlvinter_intro` and `1-3pearlvinter_midtro` say 91 where a clip of
  their cast says 40,272, and three files differ by one or by 11.
- Not compared with the game: the field of the cameras whose fit is 0 or 1, the amount of blur, the fades, the
  particle effects and effect scenes of the last block, the clip planes, the texture animations.
- Not checked against the game: neither the placements nor a camera have been drawn over a capture yet.
