# `.an3`: animation clips (`ANI9`)

A character's clips are in its `.pac` (the same container as the other character packs: a count at 4, then 28-byte
entries from 24: name offset, data offset, size), one `.an3` per clip, next to the `.cbs`, `.cd`, `.as` and `.wav`
files. The game has 254 `.pac` with 2293 clips, all `ANI9`. `tools/an3.py` reads them, `tools/deflate_v1.py` inflates
them, `tools/blender_editor.py --anims` puts them on a character's armature ([blender-editor.md](blender-editor.md)).

```sh
python tools/an3.py list chars/creatures/lego_horse/lego_horse.pac
python tools/an3.py dump chars/creatures/lego_horse/lego_horse.pac run_DEF_ps3.an3 4
```

## The wrapper: `Deflate_v1.0`

Most clips are deflated; a few `.pac` hold them as they are (the fifth byte is then already `A` of `ANI9`).

| Offset | Field |
|---|---|
| 0 | `Deflate_v1.0`, zero-padded |
| 0x20 | u32 little-endian: inflated size |
| 0x24 | the stream |

The stream is deflate (RFC 1951) with two block types swapped: the game's reader (`0x46e980`, called by `0x46eaa0`)
takes type 2 as a stored block (`0x46e820`) and type 0 as a dynamic one (`0x46e480`); type 1 is fixed as usual. zlib
therefore refuses it. Checked: the Python inflater gives byte for byte what the game's routine gives in the emulator
on the 14 clips of the horse, and the size of the head on all 2293.

## The clip

Inflated, a clip is a u32 big-endian (its size), then the memory image of the game's structure, big-endian, with
every pointer stored **relative to its own position** (0 = none); the game swaps and rebases it in place (`0x4d9d90`).
Offsets below are from the structure (file offset minus 4).

| Offset | Field |
|---|---|
| 0 | `ANI9` |
| 4 | u16 joints: the skeleton's joint count (25 for the horse, 114 for every minifig clip) |
| 6 | u16 keys |
| 8 | u16 bytes of one block of the stream |
| 0xa | u16 frames: the clip's length, at 30 frames a second |
| 0xc | u16 channels per joint: 6, or 9 with scale |
| 0xe | i16 first frame |
| 0x11 | u8 number of values for codes 8 and 10, at the start of the table at 0x28 |
| 0x13 | u8 flags: `0x10` constants are floats, `0x20` constants are quantised in the code itself, `0x40` no scale group, `0x80` time is `(frame - [0x4c]) * [0x48]` |
| 0x16 | u16 last frame |
| 0x1c, 0x20 | f32 minimum, f32 step of the quantised constants |
| 0x24 | pointer: (scale, offset) f32 pairs, one per curve |
| 0x28 | pointer: table of constants (u16, or f32 with `0x10`), indexed by code minus 16 |
| 0x2c | pointer: u16 codes, joints x groups x 3 |
| 0x30 | pointer: the stream, one block per four keys |
| 0x34 | pointer: u8 flags per joint: `0x02` translation animated, `0x01` rotation, `0x08` scale |
| 0x48, 0x4c | f32 rate, f32 origin of the time (flag `0x80`) |
| 0x50 | name, 32 bytes (`RUN_PS3`) |

## Evaluating a pose (`0x4dc3c0`)

A frame becomes a position in keys (`0x4daa10`): `(frame - first) * (keys - 1) / (frames - 1)`, clamped. Its integer
part is the key, `key >> 2` the block of the stream, `key & 3` the place in the block, the fraction the blend to the
next key.

For each joint, for each group (translation, rotation, scale) its flags mark as animated, three channels x, y, z,
each with a code:

| Code | Value | Takes |
|---|---|---|
| 6 | curve (`0x4da7a0`): the block holds a u32 = a key byte and four 6-bit positions (`>> 8`, 6 bits per place); the value at a place is `key + (next block's key - key) * position / 63`, then `* scale + offset` | 4 bytes of the block, one pair |
| 7 | curve (`0x4da570`): a u16 key and four 12-bit positions over 4095 | 8 bytes, one pair |
| 8 | a byte per place: the index of an i16 in the table at 0x28; never blended | 4 bytes |
| 10 | the same, two table entries read as one 32-bit integer | 4 bytes |
| 11 | four floats, one per place | 16 bytes |
| 14 | 0 | nothing |
| 15 | 1 | nothing |
| 16 and more | a constant: with flag `0x20`, `code * step + minimum`; else the table at 0x28 | nothing |

The bytes taken by codes 0 to 11 are the table at `0xa89e34`; only 6 and 7 take a pair. The table at 0x28 starts
with the values of codes 8 and 10 (their count is the byte at 0x11), and the constants follow. A channel can be
marked as not blending between two keys: the top bit of its code with flag `0x20`, else a byte per channel after
the codes. The clips of the characters only use 6, 14, 15 and constants (2293 clips); the cutscenes also use 7, 8
and 10 ([cutscenes.md](cutscenes.md#clips)), where a clip is version 8, little-endian, with pointers counted from
its start. 0 to 5 and 9 are not written.

The result per joint is a translation, three Euler angles in radians and a scale, **relative to the parent**. A group
that is not animated keeps the rest pose of the skeleton ([nu20.md](nu20.md#hgol-the-skeleton-of-a-character)).

## In a scene: one joint that moves an object

A scene (`.gsc`) holds the same clip in its `ALA3` and `TANB` chunks, **written field by field** by the scene's
serializer instead of as a memory image ([nu20.md](nu20.md#ala3-the-objects-that-move-appear-and-fade), the layout is
Rebricked Studio's): the head, the pairs, the codes, the joint flags, then the stream typed by a list of its codes.
`nu20.curve` reads it and `Clip.from_scene` rebuilds the image above around the fields, so the same evaluator reads
both. Such a clip has one joint and **ten channels**, flags `0xa0`: translation, rotation and scale as here, and a
tenth channel, the opacity of the object. `0x4dc9e0` evaluates it (`Clip.placement`): the time is the frame minus 1,
rotation and scale follow the joint's flags, the translation is always the channels' (the game adds the object's
rest position), the opacity is the tenth channel x 1.01 kept within 0 to 1. Codes 6 and 7 only.

## Into the skeleton's space

The clip is in the exporter's right-handed space, the skeleton in the game's: negate z of the translation, and the
rotation is `M Rz Ry Rx M` (column vectors, `M` = z mirror), transposed for the skeleton's row vectors. Found by
fitting the horse's idle clip to its rest pose: translations match to 1 mm on the 25 joints, and of the conventions
tried (the six axis orders, transposed or not, mirrored or not) this one is the only one whose worst joint stays near
the rest pose.

## Checked, and not

- Checked by eye in Blender: the horse's `run` (a gallop), Jack Sparrow's `Run` and `Swordcombo1` on `super_minifig`
  (`captures/blender_horse_run.png`, `blender_minifig_run.png`, `blender_minifig_sword.png`).
- All 2293 clips decode at their first, middle and last frame.
- Not compared with the running game pose for pose. Not decoded: the fields at 0x10 to 0x12, 0x38 to 0x44, and what
  follows the joint flags. Writing a clip back is not done.

## Blend shape animations (`.cbs`)

What moves a face during a clip (blinks, brows, mouths), the hands of a minifig, the beard of Davy Jones, the hands
and feet of a monkey and the eyes of an animal. A character's `.pac` holds them beside its clips. 3,744 in the game,
in 125 packs: 1,665 named `<clip>_face`, 1,693 named `<clip>_hands`, 386 others. `tools/cbs.py` reads them all,
`python tools/cbs.py table extracted/animations` lists them (`blend_shapes.tsv`: the action that names each, the
parts it moves), and `tools/blender_editor.py --anims` puts them on the action of their clip.

Deflated like a clip (224 are stored as they are); inflated, a big-endian memory image. Its pointers are absolute
and share one base, the first of them (at 4).

| Offset | Field |
|---|---|
| 0x00 | u32 version: 3 (3,535 files) or 2 (209), read the same way |
| 0x04 | pointer to the start of the file: the base of the others |
| 0x10 | float: the length in frames, the same as the clip's |
| 0x14 | u16 objects, u16 targets per object: 1 x 19 for a face, 2 x 4 for the hands |
| 0x18 | 2 u16, not read |
| 0x1c | pointers: the table (one u32 per object and target), the flags (one byte each), a third block not read |
| 0x28 | u32: how many objects the list below was numbered among (2 for two hands; 47 in 59 files), 0 without a list |
| 0x2c | u16: the length of the list, u16 0 |
| 0x30 | pointer to the list: one byte per object, the number of the part it moves (see below) |

A cutscene holds the same header from 0x10 on, little-endian, with keys of its own and no list
([cutscenes.md](cutscenes.md#checked)).

A target whose flag has bit 2 is animated: its table entry points to a curve. Otherwise the entry is a float, the
weight it holds through the clip (0 for most). A curve is three pointers (a byte per key, an index of the keys per
32 frames, the keys), and the keys are two floats (the second is the scale of the weights, 1/32768) then one u32
per key: the weight in the high 16 bits, a byte not read, the low byte of the frame (a frame smaller than the one
before is past a multiple of 256). Every curve of the game starts at frame 0 and ends at the last frame.

### Which file goes with a clip

**Read in the code** (`0x544ce0`, the loader of an animation set's files): an action (`Character Anim Entry` of the
`.as`, [tools/animset.py](../tools/animset.py)) has nine "Joint Animation File N" and nine "Blend Shape Animation
File N". The loader walks both lists the same way: each name, followed by the set's suffix (`""`, `_IMP` or `_DEF`,
table at `0xdf9524`, picked by the set's field at +0x2c) and by `_ps3.an3` or `.cbs`, is asked from the set's
`.pac`; the handles go to the action at +0x68 (clips) and +0x8c (blend shapes). So blend shape file N plays with
clip N of the same action, whatever its name.

**Read in the tables** (`actions.tsv`, `blend_shapes.tsv`): the 308 sets pair 2,250 clips with a blend shape file
of their pack, 2,036 different files: 1,655 of the `_hands` files and 381 of the others. Three pairs are not
namesakes: the donkey's `Slide` plays `RUNSTOP`, Bootstrap Bill's `Sword_idle` plays `Idle_hands`, and `build` of
the small characters plays `BUILDIT_hands`. `cbs.bound` gives the pairs of a pack; the importer falls back on the
name (`<clip>_hands`, then `<clip>`) for a clip no action names.

No action names a `_face` file: a face is a character of its own (`face_jacksparrow`), worn by the body. How the
game finds a face's file is **not read**; the importer takes the file named after the clip (1,590 of the 1,665
have a clip of their name in their pack, 75 have none and are not applied).

### Which mesh an object moves

**Inferred** from the files and the models; the code that hands the weights to the meshes is not read.

A character file has blend shapes on a few parts ([nu20.md](nu20.md#blend-shapes)), and these parts sit in its
first layers. An object of a file moves the parts of one layer: the number in the file's list, or the object's
place without a list, counts the layers that hold such parts, in the order of the layers (`cbs.slots`,
`cbs.drives`):

| Model | Layers with blend shapes, in order | Files |
|---|---|---|
| minifig (`super_minifig`), small character (`super_small`) | `TT0_LeftHand`, `TT1_RightHand`: each the hand and the hand of the skeleton pirates, 4 targets (3 for the small hand) | 2 x 4, 2 x 3, 1 x 4 |
| Davy Jones | `TT0_Beard` (`Face_Mesh`: 21 targets, and 5 on its second draw), `TT1_RightHand` (4) | 2 x 21 |
| monkeys | `TT0_Hands` (`HandsFeet` and its skeleton twin, 12) | 1 x 12 |
| donkey, goat, dog, chicken, parrot, pig | the eyes (1) | 1 x 1, 2 x 1 |

What supports it:

- Davy Jones is the one model with two different parts. In his 195 files object 0 alone animates targets up to
  20, and its targets 0 and 1 close his eyes twice in `Sword_idle` (**verified** in Blender and in the FBX read
  back: eyes open at frame 22, shut at frame 34). His one `_hands` file lists `1, 0` and animates its object 1.
- **Object 0 is the left hand of a minifig, object 1 the right one.** The action `ATTACK10` of `holding.as` has
  the triggers "Stolen Hat Right Hand On" at frame 77 and "Stolen Hat Left Hand On" at frame 112. In
  `ATTACK10_hands` object 1 goes from the flat shape (target 2) to the closed one (target 1) at frames 75 to 78
  and back at 112 to 116; object 0 closes at 111 to 115 and opens at 127 to 131. And in every sword clip of Jack
  Sparrow and Barbossa object 1 holds no shape at all (the hand at rest is the clip that holds the hilt) while
  object 0 moves as it does without a sword.
- The four targets of a hand, seen in Blender: 0 a looser clip, 1 closed (curled), 2 flat, 3 wide open.
- A list of 47 (59 files, written `0 45 1 46` or `0 1 45 46`, 4 x 4 targets): 0 and 1 are the hands; 45 and 46
  are never animated in any file. They are taken for the two hands of the skeleton pirates and left out.
- 18 files list their hands as `1 0`, and one file of Jack Sparrow (`Compass_Idle_hands`) has the right hand
  alone (`1`).

A file moves a part only if it has the target count of one of the parts it names; a part with more targets than
the file is left alone. Over the 3,744 files (`blend_shapes.tsv`, column `drives`):

| | Files | |
|---|---|---|
| applied | 3,482 | 1,590 faces, 1,518 `_hands`, 374 others |
| a face without a clip of its name | 75 | |
| named by no action | 43 | 38 `_hands` and 5 others: the game never asks for them |
| no part with its target count | 144 | 137 `_hands` (86 of 1 x 6, 25 of 1 x 1, 18 of 1 x 8, 6 of 1 x 19: other rigs; 2 of the phantom minifig, whose model has no blend shape) and 7 others |

The 386 others, one by one:

- 195 of Davy Jones (2 x 21): his face and his right hand, applied;
- 42 of the monkeys (1 x 12), 53 of the dog, 18 of the parrot, 15 of the pig, 12 of the goat, 8 of the chicken,
  6 of the donkey (1 x 1; five of the goat and three of the pig have a second object, past the model's one part):
  applied;
- 25 in the packs of the minifigs (2 x 4, 4 x 4, 1 x 4: `Dive_down`, `RIDE35`, Will Turner's `Sword_Out`,
  Ragetti's `Throw_Eye`...): hands files without `_hands` in their name, bound by their action, applied;
- 5 named by no action, in the builder packs left from LEGO Indiana Jones (`BUILDER_DOUBLEJUMP` twice,
  `Salah_push`, `Salah_walk` 7 x 17, `Satipo_fall` 10 x 16): not applied;
- 7 with a target count no part has: `Block61` to `Block65` (2 x 19) and `attacked19` (1 x 1) on the minifig,
  `ATTACK37` (1 x 19) on the monkey: not applied.

Two `_hands` files of the access pirate (4 x 1 and 5 x 1, version 2) fit only his parrot's one target and are
counted as applied to it. 17 of the 125 packs are listed by no character definition (`models` is 0 in their rows): their files are
measured against the character file of their folder, or the minifig.

**Verified** by rendering: Jack Sparrow's face through three clips (blinks with targets 0 and 1); his hands on
`sword_walk` in Blender and in the FBX read back (`captures/206_hands.jpg`: the left hand closed at frame 28 and
flat open at frame 90, the right hand in its clip shape at both).

Not known: the byte of each key and the per-key table (slopes, probably: weights are joined by straight lines
here), the first float of a curve, the third block of the header, why some weights leave 0 to 1 (seen from -0.98
to 2.75), what the game does with a file whose target count fits no part, and whether a hands object also moves
the skeleton hand of its layer (the importer drives both: a definition shows one of the two). Nothing here was
compared with the running game.
