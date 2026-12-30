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

What moves a face during a clip (blinks, brows, mouths), and the hands. A character's `.pac` holds them beside its
clips: `IDLE1_face_DEF.cbs` goes with `Idle1_DEF_ps3.an3` (the names differ in case), `JUMP_hands_DEF.cbs` with the
hands. 3,744 in the game: 1,665 for faces (1,590 with a clip of the same pack, 1,569 of those of the same length),
1,693 for hands, 386 others. `tools/cbs.py` reads them all; `tools/blender_editor.py --anims` puts the face's on the
action of its clip.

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

A cutscene holds the same header from 0x10 on, little-endian, with keys of its own
([cutscenes.md](cutscenes.md#checked)).

A target whose flag has bit 2 is animated: its table entry points to a curve. Otherwise the entry is a float, the
weight it holds through the clip (0 for most). A curve is three pointers (a byte per key, an index of the keys per
32 frames, the keys), and the keys are two floats (the second is the scale of the weights, 1/32768) then one u32
per key: the weight in the high 16 bits, a byte not read, the low byte of the frame (a frame smaller than the one
before is past a multiple of 256). Every curve of the game starts at frame 0 and ends at the last frame.

Target `n` of a face is blend shape `n` of its model (`nu20.morph_targets`): 0 and 1 close the eyes, and the idle
clip of Jack Sparrow blinks four times with them. **Verified** by rendering his face through three clips.

Not known: the byte of each key and the per-key table (slopes, probably: weights are joined by straight lines
here), the first float of a curve, why some weights leave 0 to 1 (seen from -0.98 to 2.75), and which meshes the
386 others move. The `hands` files drive the four grips of each hand of a minifig (first object the right hand):
`tools/blender_editor.py --anims` puts them on the action too.