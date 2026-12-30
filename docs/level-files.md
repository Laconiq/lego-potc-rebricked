# The side files of a level

Next to its scenes (`.gsc`, [nu20.md](nu20.md)), a level has files that say what is placed in it and how it is wired.
`tools/level_tables.py` lays them out as tables for every level of the game:

    python tools/level_tables.py list                     # every side file: read or not, and why
    python tools/level_tables.py table extracted/levels

| File | Count | What | Table |
| --- | --- | --- | --- |
| `.giz` | 153 | gizmos: obstacles, breakables, ledges, pickups, doors... | `gizmo_types`, `gizmo_instances`, `gizmo_placed`, `obstacles`, `gizmo_records`, `doors` |
| `.led` | 787 | level editor objects: locators, areas, sounds, lights, particles, AI, the walk graph | `objects` |
| `.sfx` | 95 | the sounds tied to named objects of a scene | `object_sounds` |
| `.git` | 99 | the logic of the gizmos, as text (18 other zones keep it in a `_flow.led`) | `logic_boxes`, `logic_wires`, `logic_gizmos`, `logic_actions`, `logic_chains`, `logic_unresolved`: `tools/logic.py`, [logic.md](logic.md) |
| `.dno` | 321 | collision: the objects of the physics, their shapes and joints | `collision_shapes`, `collision_joints`, `collision_names`, `collision`: `tools/dno.py`; the faces of a mesh: `tools/terr.py`, [seamless-harbor.md](seamless-harbor.md) |
| `.por` | 18 | the rooms of a level and the openings between them | `rooms`, `room_openings` |
| `.anm` | 1 | the particle effects on named objects of `levels/builder/buildercore` | `object_effects` |
| `.scp` | 781 | the scripts of the characters and of the levels, as text: states, conditions, actions | `script_states`, `script_lines`, `script_refs`, `script_unresolved`, `script_messages`, `script_users`, `script_commands`, `script_notes`: `tools/scripts.py`, [scripts.md](scripts.md) |
| `.as` | 308 | the animation sets of the characters (not scripts) | `extracted/animations/actions.tsv`: `tools/animset.py`, [audio.md](audio.md) |

`files.tsv` lists every one of these 2,563 files with its size and its result; a file that is not read carries the
reason. The rows of the `.scp` and `.as` files are added by `python tools/scripts.py table extracted/levels`, which
also looks up every name a script gives (a gizmo, a message, a locator, an area, a character) in the tables above.

## `.giz`

The format is in [seamless-harbor.md](seamless-harbor.md#gizmos-one-giz-for-the-three-zones), written for the harbor.
What reading all 153 files adds:

- **The header is one u32 before version 16.** 102 files are version 17 and 17 are version 16 (version, then a zero
  u32); the 34 older ones (7 to 15) go straight from the version to the first section.
- **A type name can hold a digit** (`PushBlocks2`, in 15 files). 31 types in all: `GizObstacle` (131 files, 3,614
  templates), `Blowup` (109, 1,411), `Door` (87, 348), `ComplexGizmo` (80), `GizmoPickup` (75, 8,540), `MiniCut`,
  `Plug`, `GizSpellIt`, `GizItem`, `GizDig`, `Ledge` (40, 940), `Grapple`, `Techno`, `Tube`, `Ladder`, `TightRope`,
  `Zipup`, `PushBlocks2`, `Teleport`, `GizSwitch`, `Pole`, `GizTurret`, `GizHint`, `LightBeam`, `ShadowEditor`,
  `GizFlock`, `Socket`, `GizmoGroup`, `SecurityDoor`, `GizCutscene`, `GizBuildit`.
- `ShadowEditor` (4 files) is settings, not records: its count is left empty.
- **The instance list is read in all 153** (7,015 instances: 3,056 `ComplexGizmo`, 1,990 `GizObstacle`, 1,265
  `Blowup`, 520 `GizItem`, 144 `GizSwitch`, 24 `GizTurret`).
- **A door record is read field by field** (`doors.tsv`, 348 doors in 87 files, every section to its last byte;
  the game's reader is 0x731c50). Version 9, after the u32 version and the u32 count: the trigger box (vec3 half
  sizes, u8 shape, two u16 angles), u32 number of path points, the points (u16, vec3, u16 each), three level names
  of 32 bytes (the first is where the door usually leads; 183 doors have one), u8, u8, u32 flags, a text of 32
  bytes (a cutscene, `None` mostly), u16 number of characters, their names (32 bytes each: `PIG`, `BONEYBALL`, the
  character the door asks for; 7 doors), the arrival point, 2 u16 angles, a text, then the "gizmo" part below,
  whose position is the trigger. The fields are named [below](#the-fields-of-the-gizmo-records).
- **An obstacle record is read field by field** (`obstacles.tsv`, 3,614 records in the 131 files that have some,
  one column per field). The layout comes from the game's own reader (0x6db7d0), run on every file in an emulator
  (`tools/re/emu_giz.py`), which ends on the last byte of every section. Version 35, after the u8 version and the
  u16 count:

  | Part | Content |
  | --- | --- |
  | box | vec3 centre, 2 f32, vec3 size |
  | numbers | u16, u32, u32, u8, u8, 5 f32, u8 |
  | objects | u8 3 (the list's version), u8 count; each: text, 2 f32 (1 and 64 mostly), u32, u16: the scene objects the obstacle is made of |
  | numbers | 3 f32, a text (empty), u32, u16, u16, vec3, f32, u16 |
  | texts | three texts (two sounds, then a character), u16, u16, a text (an object), u8 x 3, a text (a `Blowup`) |
  | gizmo | text (its name, the template the instances use), vec3 position, u8 flags, u16, u8, u32, then u8: 1 when it rides a scene object (then a text, the object, and a vec3, its place on it), 3 when it rides a character (then its name and a u8: three plugs, on a monkey, a fishman and a piranha), u8 |

  A text is a u8 length with the zero, then the characters; 0 for none. Every type's record ends with the same
  "gizmo" part; what comes before is the type's own. Each field is named [below](#the-fields-of-the-gizmo-records).

  Four sections of `levels/builder` are older. Version 34 has no u16 before the three texts. Versions 29, 32 and
  33 also have a u16 where the u32 of the second "numbers" row is, and two u32 where the two u16 of the "texts" row
  are. This is read in the reader: between versions 29 and 35 it only tests for "up to 33" (twice: the u16 in
  place of the u32, the two u32 in place of the two u16) and for "35 and later" (the u16). Each text of the record
  is read from one version on (10, 13, 14, 16, 24 and 26), so every one of these sections has all of them: a
  one-byte read there is the length of an empty text.
- **The "gizmo" part depends on the version of the file**, not of the section. The game reads it at 0x75fa80, the
  function that first calls the type's reader (slot 45 of the record class, the same for every type), and what a
  gizmo rides at 0x73e690. Read from that code:

  | File version | After the name and the position |
  | --- | --- |
  | 15 to 17 | u8 flags, u16, u8, u32, rides, u8 |
  | 14 | the same (`builder_ladyjump`, `builder_signs1`) |
  | 13 | u8, u8, u8, u32, rides, u8 (`builder_placeholder`, `vfx_gen`) |
  | 12 | u8, u8, u32, rides, u8 |
  | 9 to 11 | u8, u8, u32, rides (`builderballoons`, `buildertreesbasic`) |
  | 8 | u8, u32, rides (`builderbpcity`) |
  | 7 | u32, u32, rides (`buildercharacternulls`) |

  "Rides" is a u8, then for 1 a text and, when the text is not empty, a vec3; for 3 a text and, when it is not
  empty, a u8; nothing more for any other value. Below version 7 there is no "rides", below 4 no name and
  position: no file of the game is that old.
- **Twenty-five types are read the same way** (`gizmo_records.tsv`, 12,555 rows; `LAYOUTS` in
  `tools/level_tables.py` gives each type's record as a list of `type:name` fields). The fields of each type, with
  what the game does with them, are [below](#the-fields-of-the-gizmo-records).

  Some of these gizmos ride a scene object (a minikit on its `KitCube`), named in the `rides` column. Every section
  of every file is read to its last byte, those of the eight older files included (versions 7 to 14: seven of
  `levels/builder` and `vfx/vfx_gen`). The one `GizTurret` of version 9 has no scene object and empty texts. Its
  record has the sizes of version 10: the reader's only test between the two is on its last text, which version 9
  reads and drops and version 10 keeps. An element of its list is the element of every list of scene objects
  (`0x863400`: a text, two f32, and a u32 of flags when the list's own version is above 1), followed by what the
  type adds (`0x6c2930`: two u8 from section version 5 on, one u16 in versions 3 and 4, nothing before).
  "Small header": the section starts with a u8 version and a u16 count, like the obstacles, where the others have
  two u32 (`giz_header`).
- **`ComplexGizmo`** has its own shape (`complex_gizmos`; 80 sections, version 5 and one of version 4): a group of
  scene objects the level moves, breaks or shows as one. First the templates (`gizmo_templates.tsv`, 329 rows): a
  name, a place, a u32 (1) and its parts, each a scene object name and a u32 of flags. Then a u32 count and the
  placed ones (456, in `gizmo_records.tsv`): `heading` (u16, kept at +0x62 like every heading), `template` (the
  template's name, looked up in the section, `0x71dcdb`), `flags` (u32, from version 4; 0x1 is an "off" state
  the class reads, sets and flips through three of its functions, `0x6b9ce0`), and the shared end. The game's
  reader is 0x71dc70. The templates are read by eye.
- **The file loader** is `0x775410` (level, file name). It reads the version, the second u32 from version 16 on,
  then section after section until a name length of 0: the name (into 32 bytes), the u32 size, and the type of
  that name among those the game registered (`0x6cda10`, which compares the name with each type's). A known type
  loads the section (slot 29 of the type, `0x75fc00` for most: the version and the count, as two u32 or as a u8
  and a u16 when the type says so, then the records). **A name the game does not know, an empty section, or a
  type that answers 0, and the loader reads `size` bytes one by one and drops them.** After the last section it
  reads the instance list (`0x774f70`, from file version 2 on).
- **Four types the game does not read**: its exe holds no type named `Socket`, `ShadowEditor`, `GizBuildit` or
  `GizFlock`, so the loader steps over those sections by their size, as read above. They are in five files of
  `levels/builder`, left by the tool that wrote them. Their layout is therefore split by eye, from the values: `Socket` (version 2, two records in each of two files: a u8),
  `GizBuildit` (version 14, small header, one record `PushBlock_Bu`: u8, u16, 2 f32, u32 (1000), 2 u8, f32, 21
  zero bytes, f32 (1.75), u32, u8), `ShadowEditor` (70 bytes, no record: u8 version 13, u8 1, a vec3 that is a
  direction, (-2, -10, -2) or the same at length 1, 12 f32, a u32, an f32; one row of `gizmo_records.tsv` per file)
  and `GizFlock` (always empty).
- **The readers**, found by trying each candidate on every section until one ends on the last byte (all of them
  sit at slot 46 of their record class): `GizObstacle` 0x6db7d0, `Door` 0x731c50, `Blowup` 0x6dd690, `Ledge`
  0x6c1a20, `Grapple` 0x6c0e70, `Ladder` 0x6bece0, `Techno` 0x6c6990, `TightRope` 0x73a8c0, `Zipup` 0x6c8a00, `Tube`
  0x6bda40, `Pole` 0x6bdf10, `GizmoPickup` 0x6bf950, `MiniCut` 0x6c51a0, `GizSwitch` 0x6df2b0, `GizDig` 0x6c3d50,
  `GizCutscene` 0x726a40, `PushBlocks2` 0x76a4e0, `LightBeam` 0x72d160, and, with their class table for the readers
  that call their own functions: `GizSpellIt` 0x737de0 (0xa789ac), `GizItem` 0x71f540 (0xbed9e4), `Plug` 0x6e61a0
  (0xbecdc4), `GizTurret` 0x755d70 (0xbecbec), `GizmoGroup` 0x7373a0 (0xbee91c), `Teleport` 0x75c650 (0xbec444),
  `GizHint` 0x6f5740 (0xbea44c), `SecurityDoor` 0x6efca0 (0xbee3c4). What the running level would have set is
  null in the emulator: page zero is readable there and a call through it returns nothing, which is enough for
  these readers.
- `gizmo_placed.tsv` (33,068 rows) is every name followed by a world position inside the templates of the types that
  have one. It is found by that pattern, not by the layout of each type: a row can be a point of a path as well as the
  gizmo itself.

### The fields of the gizmo records

Each field of a record has a name in the tables, taken from what the game does with the value. The exe has no
label for them (the editor's interface is not in it), so a name comes from the code that uses the field: the reader
of the type says where the value is kept in the gizmo, and the functions that read that place say what it is for
(a sound looked up by name, an object, a timer, a distance compared with the player's, the output it drives).
The form of a name says how sure it is:

| Name | Meaning |
| --- | --- |
| plain (`hold_time`) | read in the game's code: the address is in the tables below |
| ending in `?` (`liquid?`) | inferred from the values in the files, or from the place of the field next to a known one |
| `at_<offset>` | not understood yet. The name is where the reader keeps it: `at_344` is +0x344 of the gizmo, `at_1d8_20` bit 0x20 of the flags at +0x1d8, `at_d_44` +0x44 of the block a `Blowup` has of its own |
| `unused`, `unnamed_<n>` | read and dropped by the reader; kept somewhere that is not the gizmo |

A name "read in the code" says what the code does, as read in the disassembly: none was checked in the running
game, by changing a value in a copy of a level and looking. The bits of a `flags` field are named only where the
table says so. In `gizmo_records.tsv` the fields are the JSON object of the `fields` column; `obstacles.tsv` and
`doors.tsv` have one column per field.

| Type | Fields | Read in the code | Inferred | Read and dropped | Not named |
| --- | --- | --- | --- | --- | --- |
| `GizObstacle` | 42 | 36 | 3 | 1 | 2 |
| `Blowup` | 35 | 13 | 8 | 1 | 13 |
| `GizmoPickup` | 5 | 3 | 0 | 0 | 2 |
| `GizItem` | 7 | 4 | 2 | 0 | 1 |
| `Ledge` | 7 | 6 | 0 | 0 | 1 |
| `Ladder` | 4 | 4 | 0 | 0 | 0 |
| `Tube` | 12 | 9 | 0 | 0 | 3 |
| `Pole` | 12 | 8 | 1 | 3 | 0 |
| `Grapple` | 14 | 7 | 2 | 0 | 5 |
| `Zipup` | 20 | 11 | 2 | 0 | 7 |
| `TightRope` | 17 | 8 | 1 | 0 | 8 |
| `Techno` | 9 | 6 | 0 | 0 | 3 |
| `GizSwitch` | 35 | 25 | 0 | 0 | 10 |
| `GizDig` | 22 | 15 | 2 | 2 | 3 |
| `Plug` | 13 | 9 | 3 | 0 | 1 |
| `Teleport` | 5 | 5 | 0 | 0 | 0 |
| `SecurityDoor` | 3 | 3 | 0 | 0 | 0 |
| `PushBlocks2` | 3 | 1 | 0 | 0 | 2 |
| `LightBeam` | 12 | 7 | 3 | 0 | 2 |
| `GizmoGroup` | 5 | 5 | 0 | 0 | 0 |
| `MiniCut` | 17 | 13 | 1 | 0 | 3 |
| `GizHint` | 15 | 1 | 1 | 0 | 13 |
| `GizCutscene` | 10 | 4 | 3 | 0 | 3 |
| `GizSpellIt` | 27 | 14 | 1 | 1 | 11 |
| `GizTurret` | 42 | 24 | 4 | 0 | 14 |
| all | 393 | 241 | 37 | 8 | 107 |

The 13 fields of `GizBuildit` and `Socket` have no name and never will from the game: it does not read these types.

**The end every record shares** (`0x75fa80`), in the `end` column:

| Field | Type | What the game does with it |
| --- | --- | --- |
| `flags` | u8 (u32 up to file version 7) | 0x1 "shared": a gizmo of another loaded level can name this one (`0x7f0862`), and a logic box that names a gizmo takes the local one only with this bit (`0x77511e`); kept as bit 0x20 of +0x66. From file version 15, 0x2 is kept as bit 0x400 of +0x66 (not named) and 0x4 marks the gizmo's scene object (`0x76e440`; what the mark does is not read) |
| `at_6a` | u16 (i8 in file versions 9 to 13) | kept at +0x6a; when 0 the parent's is used, and above a number of the level it is given to the gizmo's object as a float (`0x700bc3`). Not named |
| `layer` | u8, from file version 13 | 0 to 63, kept at +0x76: a bit of a 64-bit mask of the gizmo manager that switches gizmos off together (`0x6cce00`) |
| | u32 | read and dropped (`0x75fba8`) |
| `rides` | | the scene object or the character it rides, in its own column |
| `at_66_80` | u8, from file version 12 | kept as bit 0x80 of +0x66; only the writer reads it |

**A list of scene objects** (`0x863400`) is in an obstacle, a switch, a dig, a spell-it, a turret and a plug: a
u8 version (3 everywhere), a u8 count, then per object: `object` (its name, looked up by `0x810ac0`),
`first_frame` and `last_frame` (two f32, kept at +0xc and +0x10 of the element: the part of the object's
animation to play, clamped to the animation's length at `0x80fb44`; which of the two is first is inferred from the
values, 1 then 30, 32 or 64), `flags` (a u32 when the list's version is above 1, its low 16 bits kept at +0x14;
the bits are not read: 1 on walls to break, 16 on crane gears, 8 on a rope bridge), then what the type adds.

**`GizObstacle`** (versions 29, 32, 33, 34, 35). Reader `0x6db7d0`, class table `0xbf0684`. The animation state the outputs test is at `[+0x2e0]+0x24`: 0 at start, 1 playing forward, 2 at end, 3 playing backward. Versions 29 to 34 (four sections of `levels/builder`): `studs` is a u16 up to 33, the two `active_frame` are u32 up to 33, and `studs_frame` comes with 35.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `box_centre` | vec3 | +0xa8: every distance test is measured from it (`0x7197c0`) |
| `hold_time` | f32 | +0x314: copied to a timer counted down at the end before going back (`0x71a049`, `0x71a514`) |
| `radius` | f32 | +0x31c: squared and compared with the squared distance (`0x719837`); kinds 5, 6 and 13 replace it by the length of `box_size` |
| `box_size` | vec3 | +0x350: the box test of kinds 5, 6 and 13 (`0x6b84a0`) |
| `box_angle` | u16 | +0x388: the offset is turned by minus this angle before the box test (`0x6b84cd`) |
| `flags` | u32 | +0x35c: see the bits below |
| `target_mask` | u32 | +0x360: the obstacle is a candidate of a target search when the mask meets the one asked for (`0x6dcfda`); the masks asked for are globals (`0xf6d234` and the two after it) that nothing found in the exe sets; their neighbours are set by the keywords `whip_actiontarget` and `whip_actionspin`. Bits by the names of the gizmos that have them (inferred): 1 compass nodes, 4 strength handles, 8 voodoo objects |
| `move_mode` | u8 | +0x3e8: see the values below |
| `kind` | u8 | +0x3e9: what starts it, the index of its handler (table `0xe0d028`); see the values below |
| `weight_needed` | f32 | +0x33c: when not 0, the weights of the characters in range are summed and divided by it: how far it is pushed (`0x7197e1`) |
| `latch_from` | f32 | +0x338: once the travel is past it and the push is full, the obstacle latches (`0x719ffa`). 0 in every file |
| `camera_shake` | f32 | +0x340: above 0, the camera shakes while it moves (`0x7953fb`, flags 0x10000 and 0x20000 say when); only tested, the amount is not passed |
| `interest_weight?` | f32 | inferred. +0x36c: while moving, the manager keeps the obstacle with the highest value (`0x7952a5`) and gives its place and this value to a caller that is not identified |
| `needed_player_value` | i8 | +0x3ea: -1 for none; otherwise the player's byte +0x1148 must equal it (`0x6b8580`). What that byte is is not read; six records (9, 15, 20, 24) |
| `objects` | list | a list of scene objects, as below |
| `objects.part_flags` | u16 | what the obstacle adds to an element (from section version 8): bit 1 not a part to stand on, bit 4 a player on it counts as negative weight (`0x6b7910`, `0x6b8616`) |
| `speed_forward` | f32 | +0x324: times the push, the rate of the animation (`0x6dcc5e`) |
| `speed_backward` | f32 | +0x328: the same going back (`0x6dcc3f`); before version 5, the forward speed |
| `unused` | text | a text read and dropped (`0x6dba0e`); empty in every file |
| `studs` | u32 | +0x394: the studs it gives (`0x770a36`, to the stud spawner `0x76e070`), or its price for kind 8 (`0x6dcf02`) |
| `studs_angle_a` | u16 | +0x37c: passed by pointer to the stud spawner; which angle is which is not read |
| `studs_angle_b` | u16 | +0x37e: as `studs_angle_a` |
| `studs_offset` | vec3 | +0x370: passed to the stud spawner: where the studs come out, from the gizmo |
| `studs_launch?` | f32 | inferred. +0x380: a float passed to the stud spawner; speed or height is not read. 1.75 nearly everywhere |
| `studs_frame` | u16 | +0x392: playing forward, the studs are given once the animation reaches this frame (`0x795478`) |
| `sound_forward` | text | +0x398 (a sound id, `0x5cc090`): played at the start or while playing forward (`0x7953ce`) |
| `sound_backward` | text | +0x39a: played at the end or while playing backward (`0x79536a`) |
| `only_character` | text | +0x2f0: only that character triggers it (`0x719b22`): `PartyMember<n>` for a player, or a character's name (`0x8bf200`) |
| `active_frame_first` | u16 | +0x368: the output `WithinActiveFrames` is true while the frame is between the two (`0x6dbf41`) |
| `active_frame_last` | u16 | +0x36a |
| `trigger_object` | text | +0x300: an object looked up by name (`0x7f80b0`); its position triggers kinds 1, 2, 5, 6 and 13 when in range (`0x719869`) |
| `studs_repeats` | u8 | +0x3eb: how many times the studs are given (`0x7954b1`) |
| `price_payer` | u8 | +0x3ed, kind 8: 0 player 1's studs, 1 player 2's, 2 both added (`0x6dce95`) |
| `liquid?` | u8 | inferred. +0x3ee: only the reader and the writer touch it; set on the three taps: water 1, mud 2, lava 3 |
| `blowup` | text | +0x38c: a `Blowup` gizmo by name (`0x6f17a0`), blown up at the end; the output `Destroyed` follows (`0x794b60`) |
| not named | | `at_344` (f32), `at_330` (f32) |

**`Blowup`** (versions 12, 14, 16, 17). Reader `0x6dd690`, class table `0xbed25c`. The reader keeps most fields in a block of its own (0x94 bytes, its pointer at +0xa8): `at_d_44` is +0x44 of that block. Outputs: state word +0x108, `BlownUp` 0x10 without 0x2, `Punched` 0x20, `HitCharacter` 0x8000, `Thrown` 0x4000 (`0x6b8d30`). Versions 12, 14 and 16 end earlier: one sound before 17, no `max_move_distance` before 16 (version 14 ends with a text the reader drops, version 12 with `at_d_67`).

| Field | Type | What the game does with it |
| --- | --- | --- |
| `name` | text | +0x34: the gizmo's name, read here by the type's own reader |
| `object` | text | the scene object that breaks, looked up by name (`0x6dd798`) |
| `position` | vec3 | +0x54: the gizmo's position |
| `unused` | u32 | a u32 read and dropped (`0x6dd7bf`) |
| `touch_radius?` | f32 | inferred. block +0x40: the test of a character touching it skips on 0 and adds it to a distance (`0x6de792`) |
| `effect_1?` | text | inferred. block +0x5c (an id, looked up by `0x62e480`): `EXPLO_ORAN_1A`, `DUST_POP_...`: the explosion effects |
| `effect_2?` | text | inferred. block +0x5e |
| `effect_3?` | text | inferred. block +0x60 |
| `debris_1?` | text | inferred. block +0x54 (an id, looked up by `0x62b190`): `PAR_ANVIL`, `BROWN_1`, `CHROME_2`: the bricks it leaves |
| `debris_2?` | text | inferred. block +0x56 |
| `flags` | u32 | block +0x30: see the bits below. In version 12 it is the second of the two u32, the first is dropped |
| `stud_value` | u32 | block +0x6c: on break, when above 0, times `stud_multiplier`, the studs given (`0x77cadc`, to the stud spawner `0x76e070`) |
| `stud_multiplier` | i8 | block +0x68 (`0x77cb04`) |
| `stud_count?` | u8 | inferred. block +0x66: passed next to the total (`0x77cb08`) |
| `decal` | text | block +0x04: a gizmo or a scene object by name (`0x6ddaa3`), the mark left after the break (`0x71c2a0`); `DefaultDecal` everywhere |
| `decal_size` | f32 | block +0x38: replaced at load by the decal's measured size when there is one (`0x6ddd24`) |
| `sound_id_old` | u16 | block +0x8c: a sound number, replaced by `sound_break` from version 9 on (`0x6ddb7e`) |
| `sound_break` | text | block +0x8c (a sound id, `0x5cc090`): played when it breaks (`0x71c685`) |
| `sound_break_2` | text | block +0x8e: played with it (`0x71c6e4`); version 17 |
| `sound_hit?` | text | inferred. block +0x90: the other branch of the same function (`0x71c5a2`): `B_Damage`, `Wood_ImpactMed`; version 17 |
| `break_delay` | f32 | block +0x50: the time before it blows up once hit (`0x78cd20`, `0x71be04`) |
| `max_move_distance` | f32 | block +0x4c: when above 0 and the object is farther than this from its place, it blows up (`0x795c33`); from version 16 |
| not named | | `unnamed_7` (text), `at_d_58` (text), `at_d_5a` (text), `at_d_62` (text), `at_d_64` (text), `at_d_34` (u32), `at_d_88_7` (u8), `at_d_3c` (f32), `at_d_88_8` (u8), `at_d_88_10` (u8), `at_d_44` (f32), `at_d_67` (u8), `at_d_48` (f32) |

**`GizmoPickup`** (version 13). Reader `0x6bf950`, class table `0xbee1cc`. Before the first record, the section keeps 28 bytes (`0x6bf8d0`, slot 31 of the type): a u32 (0), an f32 (10, a distance: its square is kept), `size_scale` (1: times the kind's size, the half width of the box tested around a pickup, `0x728792`), an f32 (100), `size_scale_big` (5: the same for the pickups with flag 0x10, `0x72878a`), two f32 (-6, -6).

| Field | Type | What the game does with it |
| --- | --- | --- |
| `type` | letter | +0xa8: a letter, looked up in the table of pickup kinds (`0x727ea6`, `0xf6d174`): `g` (4,493), `s` (3,035), `b` (633), `m` (291: the minikits), `p` (56), `r` (21: the red hats); likely gold, silver, blue and purple studs for the first three and `p` |
| `flags` | u8 | +0xa9: bit 0x1 starts hidden (`0x7727b5`), bit 0x10 the big size (`0x727034`; 10 minikits); 0x2 (161 records), 0x4 and 0x20 (the red hats) are not read |
| `group` | u8 | +0xab: when not 0, the pickups of the section with the same value are shown and hidden together (`0x767ff8`) |
| not named | | `at_ae` (u16), `at_cc` (f32) |

**`GizItem`** (version 7). Reader `0x71f540`, class table `0xbed9e4`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `angle_x?` | u16 | inferred. +0x60: kept next to the heading |
| `heading` | u16 | +0x62 |
| `angle_z?` | u16 | inferred. +0x64 |
| `item_type` | text | +0xcc: the kind of item by name (`0x6e18a0`): `SuperCarry`, `Hat`, `Goblet` |
| `object` | text | its scene object by name, attached to the item (`0x71f634`) |
| `linked_gizmo` | text | +0x10c: a gizmo looked up by name in every section (`0x71f687`); empty in every file |
| not named | | `at_13c` (u16) |

**`Ledge`** (version 9). Reader `0x6c1a20`, class table `0xbec204`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `heading` | u16 | +0x62: the ledge's matrix is built from it (`0x6ee92b`) |
| `style` | letter | +0x118: a letter (`1 2 3 4 8 e i`), looked up in the table of ledge styles (`0x6ee8c9`, `0xf6baf0`) |
| `neighbour_a` | text | +0x148: the next ledge on one side, by name, kept only when that ledge names this one back (`0x6ef123`); in the files it lies on the ledge's local -x |
| `neighbour_b` | text | +0x128: the same on the other side (`0x6ef182`) |
| `flags` | u16 | +0x11c: 0x1 draws the style's second model (`0x6eee9f`), 0x2 and 0x4 the character can leave at the end `a` or `b` when no ledge is linked there (`0x730388`, `0x730349`), 0x20 nothing drawn (`0x6eee9b`), 0x100 with a parent, the heading is not taken from it (`0x6ee99d`); 0x8, 0x10, 0x40, 0x80, 0x200, 0x800 not named |
| `parent` | text | +0x108: a scene object by name (`0x6c1b84`): the ledge follows it (`0x6ee957`) |
| `parent_offset` | vec3, when there is a parent | +0x10c: its place on the object (`0x6ee94a`) |
| `parent_heading` | u16, when there is a parent | +0x124: the heading used in place of `heading` (`0x6ee93c`) |
| not named | | `at_11e` (u16) |

**`Ladder`** (version 5). Reader `0x6bece0`, class table `0xbedff4`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `style` | text, 16 bytes | +0xa8: looked up by name in the ladder styles (`0x6bf1fb`); `default` everywhere |
| `heading` | u16 | +0x62 |
| `rungs` | u8 | +0xbc: times 0.0762, the height kept at +0xc0 (`0x6bed62`) |
| `draw_flags` | u8 | +0xbd: bit 1 the model is drawn (`0x6e922a`); bit 2 not named |

**`Tube`** (version 13). Reader `0x6bda40`, class table `0xbec6cc`. The bits are those of +0xc8.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `heading` | u16 | +0x62 |
| `length` | f32 | +0xac: the top is y + length (`0x6bdca0`); with `horizontal`, along the heading |
| `radius` | f32 | +0xb0: squared for the distance test (`0x6bdcb4`) |
| `turn_fraction` | f32 | +0xb4: with `pushes` and `push_reverses`, the push turns round above this part of the length (`0x6e71ce`) |
| `object` | text | +0xa8: a scene object by name (`0x6bdb2d`); empty in every file |
| `horizontal` | u8 | bit 0x8: lying along its heading (`0x6e6fc5`); 22 of 47 |
| `pushes` | u8 | bit 0x10: gives the character a vertical speed (`0x6e71a4`); 0 in every file |
| `push_reverses` | u8 | bit 0x20 (`0x6e71c2`); 0 in every file |
| `push_speed` | f32 | +0xb8: that vertical speed (`0x6e71f1`) |
| not named | | `at_c8_1` (u8), `at_c8_4` (u8), `at_c8_40` (u8) |

**`Pole`** (versions 2, 3). Reader `0x6bdf10`, class table `0xbec8a4`. Version 2 ends at `reversed`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `heading` | u16 | +0x62 |
| `length` | f32 | +0xac: the axis is (0, length, 0) through the matrix (`0x6e7831`) |
| `radius?` | f32 | inferred. +0xb0: 0.1 mostly, the same place as the tube's |
| `unused` | f32 | read and dropped by the reader |
| `unused` | u8 | read and dropped by the reader |
| `object` | text | +0xa8: a scene object by name: the pole follows it (`0x6bdf98`, `0x6e7854`) |
| `unused` | u8 | read and dropped by the reader |
| `object_offset` | vec3 | +0xb4: added to the object's position (`0x6e78bb`) |
| `reversed` | u8 | +0xc8 bit 0x2: the base is moved by the axis (`0x6e7af0`); 0 in every file |
| `flags` | u32 | +0xcc: bit 0x1 it can be grabbed from one side only (`0x725949`); 0x2 and 0x4 not named; version 3 |
| `grab_direction` | f32 | +0xc0: that side, an angle in radians (`0x725995`) |
| `grab_half_angle` | f32 | +0xc4: how far from it, in radians, at most a quarter turn (`0x7259f4`) |

**`Grapple`** (version 15). Reader `0x6c0e70`, class table `0xbeb9d4`. The bits are those of +0xaa.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `name` | text | +0x34 |
| `position` | vec3 | +0x54: the hook point |
| `heading` | u16 | +0x62 |
| `rope_length` | f32 | +0xdc: the character hangs this far below, at most the height above the ground (`0x6ed656`) |
| `pitch?` | u16 | inferred. +0x60: the angle kept next to the heading; 16384 in 63 of 87 |
| `object` | text | +0x208: a scene object by name (`0x6c0fbf`) |
| `user_class` | u8 | +0xad: compared with a class of characters (`0x754337`) |
| `linked_gizmo?` | text | inferred. +0x20c: a name resolved at start (`0x76868c`); what it finds was not followed |
| `flags2` | u8 | +0xac: bit 0x1 the class comes from the character and the rope is at least 2 long (`0x754318`); the others not named |
| not named | | `at_d8` (f32), `at_aa_1` (u8), `at_aa_2` (u8), `at_aa_8` (u8), `at_aa_ff0` (u8) |

**`Zipup`** (version 12). Reader `0x6c8a00`, class table `0xbeb41c`. The bits are those of +0x1d8.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `end_a` | vec3 | +0x130: the first place to stand, dropped to the ground (`0x6f9e01`) |
| `hook` | vec3 | +0x13c: where the hook is drawn (`0x75dc6f`); the highest of the three points |
| `end_b` | vec3 | +0x148: the second place to stand |
| `hook_pitch?` | u16 | inferred. +0x158: an angle of the hook model (`0x75dc4b`); which axis is inferred |
| `hook_heading` | u16 | +0x15a (`0x75dc5d`) |
| `two_way` | u8 | bit 0x8: a second hook and anchor at `end_b` (`0x75dcff`); 0 in every file |
| `hook_model` | u8 | bit 0x10: the hook model is drawn (`0x75dc2e`) |
| `anchor_a_style` | u8 | +0x1ec: 2 none, 0 a plate and a part, else a plate (`0x75dde1`) |
| `anchor_b_style` | u8 | +0x1ed: the same, with `two_way` |
| `ends_pitch?` | u16 | inferred. +0x15c (`0x6f9d25`); which axis is inferred |
| `ends_heading` | u16 | +0x15e: turns the places to stand (`0x6f9de0`) |
| `no_ground_snap` | u8 | bit 0x800: the places to stand are not dropped to the ground (`0x6f9e28`) |
| `launch_on_activate` | u8 | bit 0x1000: turned on, it throws its hook (`0x6c918a`) |
| not named | | `at_1d8_1` (u8), `at_1d8_2` (u8), `at_1d8_20` (u8), `at_1d8_4` (u8), `at_1d8_100` (u8), `at_1d8_200` (u8), `at_1d8_400` (u16) |

**`TightRope`** (version 9). Reader `0x73a8c0`, class table `0xbeb764`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `name` | text | +0x34 |
| `end_a` | vec3 | +0xa8: where the character's place on the rope is counted from (`0x73ab4b`) |
| `end_b` | vec3 | +0xb4 (`0x73ab7a`) |
| `end_a_model` | u8 | +0xec: 0 and 1 pick a model for that end, anything else none (`0x6fad0c`) |
| `end_b_model` | u8 | +0xed |
| `rope_style?` | u8 | inferred. +0x104: passed to the drawing of the rope (`0x6fb821`) |
| `end_a_object` | text | +0xf0: a scene object by name: its position replaces `end_a` (`0x6faa7c`) |
| `end_b_object` | text | +0xf4 |
| `unroll_mode` | u16 | +0x108: when not 0, turning it on starts a timer and the rope is drawn in part (`0x6c998e`); 0 in every file |
| not named | | `at_c0` (vec3), `at_cc` (vec3), `at_e4` (u16), `at_e6` (u16), `at_e8` (u16), `at_ea` (u16), `at_ee` (u8), `at_10c` (u16) |

**`Techno`** (version 11). Reader `0x6c6990`, class table `0xbeace4`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `heading` | u16 | +0x62 |
| `kind` | text | +0xc4: looked up by name (`0x6c6a1f`): `Winch`, `BarrelRunner` |
| `target_kind` | u8 | +0xeb: how the target answers `Active`, 0 for none (`0x6f684c`); 3 in 47 of 50 |
| `target` | text, u32 length | +0x114: the name of the obstacle it turns, looked up at start (`0x75bbc3`) |
| `reach` | f32 | +0xb8: the half width of a band tested around a character's place (`0x6f6202`) |
| `flags` | u32 | +0xec: bit 0x2 it starts without its handle (`0x75bb79`: the output `Got Handle`); the others not named |
| not named | | `at_ea` (u8), `at_148` (f32), `at_16c` (f32) |

**`GizSwitch`** (versions 18, 19). Reader `0x6df2b0`, class table `0xbed43c`. The bits are those of +0x1a8. Outputs (`0x6dfeb0`): `Failing` state 8, `Pulling` state 2, output 4 + step. Version 18 has no `use_offset_y` and no `keep_offset_y`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `heading` | u16 | +0x62 |
| `objects` | list | a list of scene objects, as below |
| `objects.at_18` | u16 | what the switch adds to an element: a u16 kept in the object's own word |
| `use_anim` | text | +0x176: the animation of the character that starts using it (`0x7b16cc`): `winder`, `sword_lvr_pull` |
| `object_anim_speed` | f32 | +0x18c: the rate of the objects' animation (`0x74c15c`) |
| `use_offset_x` | f32 | +0x180: where the character stands, from the switch, turned by its heading (`0x71cf77`) |
| `use_offset_y` | f32 | +0x184: only with `keep_offset_y`; otherwise the place is dropped to the ground; version 19 |
| `use_offset_z` | f32 | +0x188 |
| `down_time` | f32 | +0x194: how long it stays down before it comes back (`0x74c0cc`) |
| `step_count` | u8 | +0x1a0: each pull adds a step up to this; output 4 + step is true (`0x74c236`, `0x6dff0c`) |
| `start_step` | u8 | +0x1a5: the step after a reset, less one (`0x766521`) |
| `springs_back` | u8 | bit 0x1: waits `down_time` then comes back; otherwise stays down (`0x74c0c3`) |
| `loops` | u8 | bit 0x2: after the last step, back to the first (`0x74c264`) |
| `update_use_point` | u8 | bit 0x8: the place to stand is worked out again every frame (`0x74bfa4`); 0 in every file |
| `keep_offset_y` | u8 | bit 0x40 (`0x71cf90`); version 19 |
| `use_flags` | u8 | +0x1d8: bit 1 a switch to hold (the character stays in `hold_anim`), bits 2 and 4 which of two abilities can use it (`0x74c055`, `0x7b0e4e`) |
| `hold_anim` | text | +0x178: the character's animation while holding (`0x74c072`): `Spyglass_Idle`, `Cannon_Aim` |
| `end_anim` | text | +0x17a (`0x7b0d99`): `Spyglass_Detach`, `Cannon_Fire` |
| `down_from_object` | u8 | bit 0x1000: the output `Down` follows a linked object (`0x6dfe4d`) |
| `offset` | vec3 | +0x114: turned and tested when `down_from_object` is set (`0x6b9916`) |
| `toggle` | u8 | bit 0x2000: `Down` is a state that each use flips (`0x6dfe6a`) |
| not named | | `at_17c` (u32), `at_190` (f32), `at_1a1` (u8), `at_19c` (text), `at_19e` (text), `at_1a8_4` (u8), `at_1a8_10` (u8), `at_1a8_20` (u8), `at_138` (text) |

**`GizDig`** (versions 23, 24). Reader `0x6c3d50`, class table `0xa77f9c`. Version 23 has no `at_15c`. The section starts with a u8 version and a u16 count.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `start_position` | vec3 | +0xa8: with flag 4 the object starts here, otherwise at the gizmo's position (`0x6f2805`) |
| `flags` | u32 | +0x108: bit 4 uses `start_position`, bit 8 the particles come from the start point (`0x6f2aac`), bit 1 tested at `0x6c3ca8` |
| `objects` | list | a list of scene objects, as below |
| `objects.unused` | u16 | what the dig adds to an element: a u16 read and dropped (`0x6c3d40`) |
| `object_anim_speed` | f32 | +0x104: the rate of the objects' animation (`0x77319b`) |
| `object_name?` | text | inferred. +0xbc: `TreasureChrome_Ob` in one record |
| `unused` | u8 | a u8 read and dropped (`0x6c3e38`) |
| `studs` | u16 | +0x158: when not 0 and the dig is done, the studs given (`0x7731e4`, to the stud spawner `0x76e070`); 1000 in 80 records |
| `studs_angle_a` | u16 | +0x11c: passed by pointer to the stud spawner; which angle is which is not read |
| `studs_angle_b` | u16 | +0x11e: as `studs_angle_a` |
| `studs_offset` | vec3 | +0x110: passed to the stud spawner: where the studs come out, from the gizmo |
| `studs_launch?` | f32 | inferred. +0x120: a float passed to the stud spawner; speed or height is not read. 1.75 nearly everywhere |
| `dig_count` | u8 | +0x12a: the output `AtEnd` is true when this many digs are done (`0x6c3bd5`) |
| `debris_kind` | u16 | +0x128: 0 or 1, which table of particles (`0x6f29cf`) |
| not named | | `at_100` (f32), `at_132` (text), `at_15c` (text) |

**`Plug`** (version 17). Reader `0x6e61a0`, class table `0xbecdc4`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `rotation_x?` | u16 | inferred. +0x60: kept next to the heading |
| `heading` | u16 | +0x62 |
| `rotation_z?` | u16 | inferred. +0x64 |
| `type_mask` | u16 | +0xa8: a plug is found only when this mask meets the one asked for (`0x6e6a37`): 1, 2, 8, 16, 32, 64, 8192 |
| `flags` | u16 | +0xaa: the reader moves the bits before keeping them (`0x6e6247`: 0x1 to 0x2, 0x2..0x20 to 0x8..0x80, 0x40 to 0x4, 0x80..0x400 to 0x100..0x800); the file's 0x100 is what the output `Plugged` tests (`0x6bd966`) |
| `size?` | vec3 | inferred. +0xb8: 0.5, 0.3, 0.15 mostly |
| `specials_version` | u8 | a list of scene objects named `PlugSpecials` (`0x6e6804`): version 3 |
| `specials` | list | empty in every record |
| not named | | `at_ae` (u8) |

**`Teleport`** (version 4). Reader `0x75c650`, class table `0xbec444`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `heading` | u16 | +0x62 |
| `flags` | u8 | +0xa8: bits 2 and 8 tested (`0x6c747d`, `0x6f7311`), not named |
| `teleport_type` | text | +0xcc: looked up by name (`0x75c72d`): `SmallAccess`, `FloorSlurp`, `WallSlurp` |
| `links` | list | +0xd4: names kept in a list (`0x75c753`): the other teleports |
| `links.name` | text |  |

**`SecurityDoor`** (version 6). Reader `0x6efca0`, class table `0xbee3c4`. One record in the game.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `heading` | u16 | +0x62 |
| `door_type` | text | +0xf8: looked up by name in the table at `0xf6d1d8` (`0x6efd15`): `Pirate` |
| `object` | text | +0x134: an object looked up by name (`0x6efd68`); empty |

**`PushBlocks2`** (version 2). Reader `0x76a4e0`, class table `0xbea6fc`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `object` | text | an object looked up by name and attached to the gizmo (`0x76a526`) |
| not named | | `at_f4` (u8), `at_108` (u16) |

**`LightBeam`** (version 14). Reader `0x72d160`, class table `0xbea094`.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `rotation_x?` | u16 | inferred. +0x60 |
| `heading` | u16 | +0x62 |
| `rotation_z?` | u16 | inferred. +0x64 |
| `beam_pitch?` | u16 | inferred. +0x128: an angle of the beam's matrix (`0x72b88e`); which axis is inferred |
| `beam_yaw` | u16 | +0x12a: turned as a heading (`0x72b880`) |
| `direction_angle_1` | u16 | +0x12c: with the next, turns the beam's direction (`0x72b9c6`) |
| `direction_angle_2` | u16 | +0x12e |
| `cycle_time_1` | f32 | +0x114: in mode 0, a clock is compared with it, then with the second, to pick the beam's phase (`0x72d715`) |
| `cycle_time_2` | f32 | +0x118 |
| `flags` | u16 | +0x134: the low two bits are the mode (`0x72d6dc`), 0x10 no timing (`0x72d708`); the reader moves the high bits (`0x72d2a8`) |
| not named | | `at_11c` (f32), `at_120` (f32) |

**`GizmoGroup`** (version 2). Reader `0x7373a0`, class table `0xbee91c`. Small header.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `heading` | u16 | +0x62 |
| `members_version` | u32 | read and dropped (1) |
| `members` | list, u32 count | +0xa8: the gizmos of the group (3 everywhere) |
| `members.name` | text |  |
| `members.flags` | u32 | the member with bit 1 is the group's main one (`0x737433`): 1 on the obstacle, 0 on the dig, 2 on the blowup |

**`MiniCut`** (version 4). Reader `0x6c51a0`, class table `0xbebd8c`. The shots are queued into the camera's script (`0x6f47d0`, `0x87e5c0`).

| Field | Type | What the game does with it |
| --- | --- | --- |
| `name` | text | +0x34 |
| `duration` | f32 | +0xa34: on the last shot, the wait is this less the shots' times (`0x87ed27`) |
| `blend_in_time` | f32 | +0xa38: the time of the opening move (`0x87e7a5`) |
| `blend_out_time?` | f32 | inferred. +0xa3c: kept at the end of the last shot (`0x87edf4`) |
| `time_limit` | f32 | +0xa40: when not 0, the sequence ends once it is reached (`0x87f181`) |
| `shots` | list | +0xa28 |
| `shots.target_object` | text | an object by name: the camera follows its position (`0x6c5300`) |
| `shots.target` | vec3 | the point the camera looks at (`0x6f4889`) |
| `shots.distance` | f32 | how far the camera is from it (`0x6f484f`) |
| `shots.angle_1` | u16 | the first turn of that offset (`0x6f485a`); pitch by its values |
| `shots.angle_2` | u16 | the second (`0x6f4877`); heading by its values |
| `shots.move_time` | f32 | the time to reach the shot (`0x87ec9a`) |
| `shots.shot_time` | f32 | the time of the shot, the move included (`0x87eccb`) |
| `flags` | u8 | +0xa44: bits 2 and 4 read (`0x6f4964`, `0x6f47d4`), not named |
| not named | | `at_a2d_1` (u8), `at_a30` (f32), `shots.at_40` (u16) |

**`GizHint`** (version 7). Reader `0x6f5740`, class table `0xbea44c`. Six records in the game. Small header.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `hint_type` | text | +0x10c: matched by name against the table at `0xf77950` (`0x6f59b0`): `DEFAULT`, `HINT_TENTACLE` |
| `hint_text?` | text | inferred. +0x108: `HINT_SILVER`, `CANNONS`: the id of the text shown |
| not named | | `at_f0` (u32), `at_b4` (vec3), `at_104` (f32), `at_f8` (vec3), `at_d0` (f32), `at_d4` (f32), `at_130` (text), `at_120` (text), `at_114_8` (u32), `at_114_2` (u32), `at_114_4` (u32), `at_e0` (u32), `at_e8` (u32) |

**`GizCutscene`** (version 2). Reader `0x726a40`, class table `0xbedd54`. Three records in the game.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `cutscenes` | list | the cutscenes it plays |
| `cutscenes.folder?` | text | inferred. read and never used by the game (`0x726aad`) |
| `cutscenes.cutscene` | text | found by name in the cutscene player's list |
| `events` | list of 8 | +0xc8: eight of them |
| `events.name` | text | (`0x726b4b`) |
| `events.clip?` | u32 | inferred. -1 or which cutscene |
| `events.frame?` | u32 | inferred. 1, 31, 125, 400 |
| not named | | `at_1c8_1` (u8), `at_1c8_2` (u8), `at_1c8_4` (u8) |

**`GizSpellIt`** (version 7). Reader `0x737de0`, class table `0xa78db4`. Small header.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `pieces_position` | vec3 | +0x100: the loose pieces are laid out around it (`0x73815c`) |
| `build_position` | vec3 | +0x110: where the thing is built (`0x7380ac`) |
| `objects` | list | the pieces: scene objects looked up by name (`0x810ac0`) |
| `studs` | u16 | +0x1a8: the studs given (`0x774268`, to the stud spawner `0x76e070`); 1000 mostly |
| `scatter_scale` | f32 | +0x19c: times the size of the pieces, how far apart they lie (`0x738107`) |
| `studs_angle_a` | u16 | +0x1b8: passed by pointer to the stud spawner; which angle is which is not read |
| `studs_angle_b` | u16 | +0x1ba: as `studs_angle_a` |
| `studs_offset` | vec3 | +0x1ac: passed to the stud spawner: where the studs come out, from the gizmo |
| `studs_launch?` | f32 | inferred. +0x1bc: a float passed to the stud spawner; speed or height is not read. 1.75 nearly everywhere |
| `flags` | u32 | +0x1c8: bits 2, 8, 0x10, 0x20 read (`0x737fc0`), not named |
| `unused` | u8 | when not 0, 32 bytes follow and are dropped (`0x737f7e`); 0 in every file |
| not named | | `at_120` (vec3), `at_130` (vec3), `at_1c4` (u8), `at_1a4` (f32), `at_1a0` (f32), `at_18c` (f32), `at_190` (f32), `at_194` (f32), `at_198` (f32), `at_1cc_4` (u8), `at_e8` (u16) |

**`GizTurret`** (versions 9, 10). Reader `0x755d70`, class table `0xbecbec`. Ten records in the game. Version 9 (one record) has the same sizes. Small header.

| Field | Type | What the game does with it |
| --- | --- | --- |
| `name` | text | +0x34 |
| `objects` | list | a list of scene objects, as below |
| `objects.at_0` | u8 | what the turret adds to an element: two u8 (from section version 5) |
| `position` | vec3 | +0x54 |
| `yaw_max` | u32 | +0xe0: the turret's heading is kept between the two; 0 for no limit (`0x7569de`) |
| `yaw_min` | u32 | +0xe4 |
| `pitch_max` | u32 | +0xe8 (`0x756a27`) |
| `pitch_min` | u32 | +0xec |
| `rest_yaw` | u32 | +0xf0: the angles it goes back to (`0x756beb`) |
| `rest_pitch` | u32 | +0xf4 |
| `flags` | u32 | +0x18c: bits 1, 0x40, 0x80, 0x100, 0x200, 0x1000 tested, not named |
| `at_f8` | list | +0xf8: points, the muzzles by their look |
| `at_f8.point` | vec3 |  |
| `fire_range?` | f32 | inferred. +0x174: its square is compared with a distance before it fires by itself (`0x757008`) |
| `fire_delay` | f32 | +0x180: the reload timer starts again from it (`0x756b31`) |
| `yaw_speed` | f32 | +0x184: times the stick (`0x7569c7`) |
| `pitch_speed` | f32 | +0x188 (`0x756a10`) |
| `studs` | u16 | +0x190: the studs given (`0x78f504`, to the stud spawner `0x76e070`) |
| `studs_angle_a` | u16 | +0x1a4: passed by pointer to the stud spawner; which angle is which is not read |
| `studs_angle_b` | u16 | +0x1a6: as `studs_angle_a` |
| `studs_offset` | vec3 | +0x198: passed to the stud spawner: where the studs come out, from the gizmo |
| `studs_launch?` | f32 | inferred. +0x1a8: a float passed to the stud spawner; speed or height is not read. 1.75 nearly everywhere |
| `heading` | u16 | +0x62 |
| `projectile?` | text | inferred. `Bullet`, `CannonBall3` |
| `blowup?` | text | inferred. `blow_SKELEHEAD`: the name of a `Blowup`; version 9 reads it and drops it |
| not named | | `objects.at_1` (u8), `at_b4` (vec3), `at_c0` (vec3), `at_cc` (vec3), `at_170` (f32), `at_178` (f32), `at_1e7` (u8), `at_1e9` (u8), `at_1b4` (text), `at_1b2` (text), `at_1b6` (text), `at_1ee` (u16) |

**The flags of an obstacle** (`flags`, +0x35c), each read at the address given:

| Bit | Meaning |
| --- | --- |
| 0x1 | `Proximity` is true when nobody is in range (`0x71a250`) |
| 0x2 | at reset, the centre is taken from the bounds of the parts (`0x7193fa`) |
| 0x4 | only a character a player holds counts (`0x719b3a`) |
| 0x8, 0x4000, 0x20000000 | the character's definition needs a flag: 0x2000, 4, or both of 0x40002000 (`0x719bcb`, `0x719bb4`, `0x719be2`) |
| 0x10 | the player must stand on one of the parts (`0x6b85b0`) |
| 0x20 | only players with bit 0x400 of their +0x50 (`0x719b47`) |
| 0x80 | the studs are given without counting `studs_repeats` (`0x7954f2`) |
| 0x100 | can still be driven when one-way and at the end (`0x6b86be`) |
| 0x200 | the blowup goes off at every part, not at the centre (`0x794b74`) |
| 0x400 | the player's +0x6ec must not be 0 (`0x719ba0`); one record, `ob_DetectBarellRide` |
| 0x800 | a player's action marks it hit; kinds 0, 3, 10 and 11 then run (`0x7957af`) |
| 0x1000 | a player's action destroys it at once (`0x7957f3`) |
| 0x2000 | every player must be in range (`0x719f53`) |
| 0x8000 | the weight grows with closeness to the centre (`0x719e34`) |
| 0x10000, 0x20000 | the camera shakes at the start, at the end; with neither, on every moving frame (`0x795415`, `0x795432`) |
| 0x80000 | the camera's position also triggers kinds 1 and 5 (`0x719902`) |
| 0x200000 | at the end, waits on a timer, blinking, then goes back (`0x79555c`) |
| 0x800000 | no logic: every output is true, only a loop is started again (`0x6dbe2a`); 165 records, scenery mostly |
| 0x2000000 | the players are not tested at all (`0x719a5e`) |
| 0x4000000 | the centre and the radius are worked out again on every moving frame (`0x79528e`) |
| 0x40000000 | a cylinder of the player's radius and height is tested in place of a sphere (`0x719c8c`) |
| 0x80000000 | turning it on does not rewind the animation (`0x74a470`) |
| 0x40, 0x40000, 0x100000, 0x8000000 | tested (`0x71acf1`, `0x794f2a`, `0x71a08b`, `0x770a17`), effect not read |

`kind` (+0x3e9): 0 plays as soon as it is on, or when hit with flag 0x800 (2,732 records; `0x74abd0`); 1 someone
in range, a sphere (`0x71a300`); 2 the same and the player stands on a part (`0x719c22`); 5 and 6 the same two with
the box (`0x6b84a0`, `0x719c26`); 3, 10 and 11 only once hit or already moving (`0x71a5d0`: doors); 4 driven from
outside (`0x6dcdd0`: cogs, winches); 7 found by a player's action (`0x82cebb`: handles to push or pull); 8 a stud
machine: starts when the payer's studs reach `studs` (`0x6dce80`); 12 as 1; 13 a counter (`0x6dbe4a`); 9 (the
three taps) and 14 (one record) have no handler.

`move_mode` (+0x3e8): 0 one way, stays at the end (`0x71a329`); 1 goes back when released (`0x7951e9`); 2 a loop
(`0x794e5f`); 3 back to the start on reaching the end (`0x7955b1`); 4 goes back after `hold_time` (`0x71a034`);
6 and 7 swing around the parent gizmo (`0x794f8c`; in no file); 5 (15 records) and 8 (31) are not read.

The outputs of an obstacle (`0x6dbe10`): `AtEnd` state 2 (for kind 13, the counter is full), `NotAtStart` state
not 0, `AtStart` state 0, `PlayingForward` state 1, `Proximity` bit 0x80 of +0x404, `Destroyed` bit 0x80 of
+0x3f0, `WithinActiveFrames` the frame between the two `active_frame`.

**The flags of a blowup** (`flags`, +0x30 of its block), with the number of records that have the bit:

| Bit | Meaning |
| --- | --- |
| 0x1 (244) | no decal (`0x71c29a`) |
| 0x2 (246), 0x8 (152), 0x40000 (25) | only a blowup with one of these is tested against the characters that touch it (`0x6de6ee`) |
| 0x20 (1) | no default sound (`0x71c780`) |
| 0x40 (993), 0x800 (910), 0x200000 (99) | what can hit it: one way of hitting needs 0x800, another 0x800 or 0x40 and not 0x200000 (`0x6bc2a0`); which way is which is not read |
| 0x100 (124) | only an attacker of a type with bit 0x20000000 passes (`0x6bc2ed`); on the silver objects, so likely "needs an explosive" (inferred) |
| 0x200 (24), 0x10000 (55) | that test always refuses (`0x6bc325`) |
| 0x40000000 (7) | stops or scales the speed of the character that touches it (`0x6de8e4`) |
| 0x4, 0x80000 | tested (`0x6dde8f`, `0x6de6d3`), effect not read |
| 0x10, 0x1000 (892), 0x20000 (152), 0x4000 | no test found |

**A door** (`doors.tsv`; reader `0x731c50`, class table `0xbebbb4`):

| Field | Type | What the game does with it |
| --- | --- | --- |
| `box_size` | vec3 | +0xd8: the half sizes of the trigger box (`0x6f1832`) |
| `box_shape` | u8 | +0x235: 0 or 1, which sizes make the corners of the box (`0x6f182e`) |
| `heading` | u16 | +0x62: turns the box (`0x6f1992`); `heading_degrees` in the table |
| `tilt` | u16 | +0xe4: turns the four corners before the heading (`0x6f188e`) |
| path | list, u32 count | per point: a u16 (not named), the point, its angle (used when `use_point_angle` is 1, `0x7a5679`) |
| `target`, `target_b`, `target_c` | text, 32 bytes each | the level it leads to, looked up by name (`0x731da3`); the second is taken in story mode once the first was visited, the third outside story mode (`0x7320f0`, [levels.md](levels.md#doors)) |
| `use_point_angle` | u8 | +0x234 (`0x7a566b`) |
| `at_236` | u8 | copied to the level manager when the door is taken (`0x7a5a31`) |
| `flags` | u32 | +0x23c: 0x8 the level's default door (`0x769ba6`), 0x20 each player takes his own path point (`0x7a5543`), 0x40 the target comes from the save (`0x7320f3`), 0x4 and 0x4000 the door is skipped (`0x732620`); 0x2, 0x10, 0x1000, 0x10000, 0x20000 tested, not named |
| `cutscene` | text, 32 bytes | looked up in the cutscene player's list (`0x731ec8`); `None` mostly |
| `characters` | list, u16 count | the characters it asks for, each matched against the 64 character types of `0xf6b234` (`0x731f61`) |
| `arrive` | vec3 | +0x2a0: where the player comes out; (0, 0, 0) is the gizmo's position (`0x769a64`) |
| `arrive_heading`, `arrive_tilt` | u16 | +0x298, +0x29c: turn the arrival; 65535 for the door's own (`0x769abb`) |
| `at_2f4` | text | kept at +0x2f4 (`0x732023`); not named |

## `.led`

Read by `tools/led.py` (the format is in its header). The 787 files come out by field and are written back
byte for byte: 54,684 objects, children included (25,718 edges and 10,311 nodes of the walk graphs, 3,454 locators,
1,384 links, 821 particle holders, 659 lights, 539 sounds, 607 creatures). `objects.tsv` gives the class, the name,
the position when the object has one, and its other fields as JSON (a list of more than 16 values is given by its
length).

- **A base class or a member object is named by its number.** A field whose flags carry `0x80000000` holds another
  class inline, and its type is then that class's place in the class list, not a type: the field's name is often the
  class's name (`Placeable`), but not always (`Track`, `PositionX`... of a `KeyframeTrack Matrix` are each a
  `KeyframeTrack`; `Convex Edge` is a `ConvexEdge`).
- **The components of an inline class follow its fields.** A `KeyframeTrack Matrix` is ten tracks in a row, each
  followed by the list of its keys.
- **29 files have a `FileInfo` chunk** between `StreamInfo` and `Editors`.
- **Animations** (`_anim.led`, 352 `Animation 2.0` objects): a name, an end frame and tracks; a track names what it
  drives (`EdRef name`) and holds keys (2,259): frame, value, transition type, spline in and out. A matrix track is
  nine of them (position, rotation, scale), a colour track three.
- **Flows** (`_flow.led`, 19 `GizFlow`): the graph that wires the gizmos of a level: 1,320 `FlowObjectGizmo` boxes,
  each naming its gizmo (type and name, e.g. `Blowup` `fuseEND_Bl`), with its place on the editor's sheet, its
  inputs and what it does when they are true. Laid out with the `.git` files in the `logic_*` tables:
  [logic.md](logic.md).
- **Lights and post effects** (`_lighting.led`, 659 `DeferredLight` and 432 `PostEffect`): field by field, with the
  lights of the scenes, in [lights.md](lights.md) and the tables of `tools/lights.py`.

One file is of an older layout: `levels/2-deadmanschest/2-3dutchmankey/2-3dutchmankey_d/tech/2-3dutchmankey_a_tech.led`,
a stray copy of Tortuga's tech file that no level asks for. In its class list a field has no last number (the list
marker: 12 bytes after the name instead of 16, which the size of the `Types` chunk tells), and a `PRM` starts with a
u32 where the others have a u8. Its two objects are the two scene resources of Tortuga's tech file.

## `.sfx`

Version 5, little-endian: version, number of objects, number of sounds (3 u32); then each object (u16 length, its name
without a zero, u16 number of its sounds); then the sounds in the same order (u16 length, the name, a u8 kind, two
floats). 2,623 sounds in 95 files. The kind is 4 for 1,959 of them (a sound played once: the first float looks like a
frame of the object's animation) and 6 for 361 (a loop, `_Lp`); the floats are given as they are.

## Rooms the game no longer has

The 81 `.pak` and `.fpk` packs hold copies of archive files: 3,170 of their 3,179 entries are a loose file, byte for
byte. The 9 others are in `levels/levelstxt.pak` and are the settings of three rooms with no scene, no collision
and no other file in the archives: `1-1PortRoyal_D` (4 texts, its cameras named `DOCKFREEPLAY`), `3-4ShipwreckCove_C`
(2) and `4-1London_E` (2), plus `null/null.txt`. `levels/levels.txt` still names the last two.
`python -B tools/extract_all.py paks` writes them next to the others in `extracted/game/`.

## `.dno`

The physics of a scene, of a character or of a vehicle: named objects, each with a place and its shapes, and the
joints between two objects. `tools/dno.py` reads the whole file, `python tools/dno.py <archive path>` lists what it
holds. The layout is the game's own reader (0x9a03b0, found from the `SERIALISED` string it checks), run on the 321
files in an emulator (`python tools/re/emu_dno.py`): `tools/dno.py` makes the very same reads as the game, same
offsets and sizes in the same order, and both end on the last byte of every file. So the sizes and the order of
the fields are read from the code; what a field means is inferred from its values unless said otherwise.

Big-endian: u32 size of the rest, `SERIALISED` and a zero, u32 version (20), then twelve lists, each a u16 count, a
u32 version and its items:

| # | List | In the game | Item |
| --- | --- | --- | --- |
| 0 | names | 10,561 | u32 length with the zero, the text: the names of the objects and of the joints (`collision_names.tsv`) |
| 1 | matrices | 20,889 | 16 f32: rows, the place in the last one |
| 2 | objects | 10,541 | 3 f32, u16 its name, u16 its matrix, 8 u8, 3 f32, u8 count and that many u16, 2 u8; from version 2 a u8 and 3 f32, from 3 a u32, from 4 two u32, from 6 a u16 (versions 2 to 6 are in the files, 6 in 288) |
| 4 | joints | 249 in 26 files | 23 f32 (anchors and axes, then limits: 45 and -45 are degrees, 3.4e38 is none), 2 u16 the two objects, u8 kind, 3 u8, u16 its name, 3 f32, 2 u32 |
| 5 | shapes | 13,160 | vec3 size, f32 radius, u16 its object, u16 its matrix, u16 its number in the list its kind uses, u16, 3 u8, u8 kind, 2 u8; from version 2 an f32 |
| 6 | ropes | 34 in 5 files | u16 count, 3 u8, that many points (vec3) |
| 7 | | 12 in 8 files | 4 u8, 2 u16, u8: not understood (Davy Jones, the Kraken...) |
| 9 | hulls | 1,069 in 89 files | a convex solid: 16 f32, 5 u16 counts (n, n, faces, corners, n: n is twice the number of edges), the corners (vec3, u16 count, u16 first), a plane per face (unit normal and a zero), a (count, first) pair of u16 per face, three lists of n u16 |
| 10 | meshes | 504 in 234 files | the ground and the walls ([seamless-harbor.md](seamless-harbor.md), `tools/terr.py`): 256,365 vertices and 232,528 faces; after the tree, one (u8, u8, u16, u8) per surface type |

Lists 3, 8 and 11 are empty in every file. 65535 stands for "none" in every u16 that names another item.

- **An object** is what the physics knows of a scene object: its name is the scene's (`Raft1`, `GoldGate1a`). The
  first of its 8 u8 is 0 for the 1,184 that never move (`Chrome1`, `TightRopeBaseA`), 1 for the 1,307 left to the
  physics (the rafts and their ropes, the limbs of a creature), 2 for the 8,050 the game moves (gates, planks,
  doors): `motion` in the table, named from these examples.
- **A shape** belongs to one object (120 have none). Its matrix is its place on the object, not in the level: the
  place in the level is that matrix times the object's (`dno.matrix`). `collision_shapes.tsv` gives that place, the
  size and the kind of each. The kinds, each built by its own case of the game's function 0x9a04b0, which shows
  what it takes from the size:

  | Kind | | In the game | Size |
  | --- | --- | --- | --- |
  | 1 | sphere | 135 | the radius first (cannonballs) |
  | 2 | capsule | 1,523 | the radius, then half the height with its round ends |
  | 3 | box | 8,358 | the three half sizes |
  | 4 | hull | 1,114 | 1, 1, 1; its number in the hulls |
  | 5 | mesh | 513 | 1, 1, 1; its number in the meshes |
  | 6 | rope | 34 | 1, 1, 1; its number in the ropes; the only kind with a radius, its thickness (0.01) |
  | 7 | "ellipsoid" | 329 | three different sizes, all given to its builder (skulls, fish, sand castles): the name is a guess |
  | 10 | cylinder | 1,154 | the radius, then half the height (the chrome studs) |

  8 and 9 have a case in the code and no shape in the files. That a capsule and a cylinder stand along y is
  inferred (`Chrome1`: its centre is half its height above the ground).
- **A mesh in a ground file** (`*_terr.dno`) has an object at the origin, but one: its vertices are in the level's
  space, which is what `collision.tsv` gives. In the other files 296 of 430 mesh shapes sit on an object that is
  moved or turned: their vertices are in the object's space.
- **A hull**: the first of its three lists gives the corners around each face (checked on the 1,069: they lie in
  one plane with the face's normal). The two others are taken by a corner's count and first and hold face numbers
  and corner numbers, likely the faces and the corners around it. Its 16 f32 are not understood.
- **A joint** (`collision_joints.tsv`) holds two objects together: the four rafts of the harbor are tied by five
  ropes with ten joints (`|RaftRope1|DynoConstraintNode`: `RaftRope1` to `Raft1`). Five kinds (1, 2, 4, 5, 7), not
  named.
- In Blender the `dyno` overlay draws every shape that is not a mesh at its place and size
  ([blender-editor.md](blender-editor.md#logic-overlays---logic)).

## `.por`

Eighteen levels are cut into rooms: the game draws a room only when the camera is in it or sees it through an
opening. The file is **big-endian**, unlike every other file here, and is read as the game does (0x4cec90):

| Part | Content |
| --- | --- |
| header | u32 size of the rest, u32 1, `TROP`, u32 2 |
| openings | u32 count; each 23 bytes: u32 first corner, u16 corner count (always 4), plane (4 f32), the two rooms it joins (2 u16), u8 0, u32 1 |
| rooms | u32 count; each 86 bytes: a 4x4 matrix (the box: half sizes on the three axes, centre in the last row), u32 first face, u32 first entry of its opening list, f32 radius (the half diagonal of the box), f32 1, 3 zero bytes, u8 face count (always 6), u8 opening count, u8 0 |
| faces | u32 count, a plane (4 f32) each: six per room |
| corners | u32 count, 3 f32 each: four per opening; a file without an opening still holds one zero corner |
| opening lists | u32 count, u16 each: the openings of each room, one room after the other |
| room order | u32 count, u16 each: 0, 1, 2... |
| end | u32 opening count, u32 name length, then the name again as a string (u32 length, characters, a zero): the level, e.g. `1-2Tortuga_A`. `1-3pearlvinter_a` has no name: length 0 and an empty string |

Over the 18 files: 76 rooms and 86 openings, every file read to its last byte. Each opening has four corners that
lie on its plane, joins two existing rooms, and is listed by exactly those two rooms. Six files have rooms and no
opening (`1-1portroyal_a`, `2-3dutchmankey_introb`, `3-4shipwreckcove_b`, `4-2queenann_c`, `hub_b`, `hub_b_freeplay`).

## `.anm`

One file, `levels/builder/buildercore/buildercore.anm`: the particle effects that play on twelve objects of the
shared scene (the nine firework rockets, the fuse of the barrel, the sparkle of a finished build), the same names
its `.giz` and its scene carry. Little-endian: u32 version (6), u32 object count; an object is a 20-byte name, u32
effect count, 20 zero bytes, its effects, then 12 zero bytes; an effect is a 16-byte name (`SPARK1`, `BULLET_SPARK`,
`CRUSADE_FOUNT3`), u32 number (the same for one name), u32 1, its place on the object (3 f32) and 4 bytes.

## Animation projects and tags

`python tools/apj.py table extracted/animations` writes `projects.tsv`, the 682 entries of the six `chars/pirates_*.apj`
that hold some (`pirates_builder.apj` holds none): which animation sets (291) and character definitions (391) each
project gathers, and whether a set loads by itself; and `tags.tsv`, the 562 names of `cctags.tgd` with their hash.
The layouts are in the header of `tools/apj.py`.

## Not done

- In a gizmo record: the fields called `at_...` (107 of 393, a third of them in `GizHint`, `GizTurret`, `Blowup` and
  `GizSpellIt`) and most bits of the `flags` fields. No name was checked in the running game.
- In a `.dno`: the numbers of an object, of a joint and of a hull that are not named above, and list 7.
