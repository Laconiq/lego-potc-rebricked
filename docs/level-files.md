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
  the game's reader is 0x731c50). Version 9, after the u32 version and the u32 count: a vec3, u8, two u16 angles
  (65536 a turn), u32 number of path points, the points (u16, vec3, u16 each), three level names of 32 bytes (the
  first is where the door usually leads; 183 doors have one), u8, u8, u32 flags, a text of 32 bytes (`None`), u16
  number of characters, their names (32 bytes each: `PIG`, `BONEYBALL`, the character the door asks for; 7 doors),
  the arrival point, 2 u16, u8, then the "gizmo" part below, whose position is the trigger.
- **An obstacle record is read field by field** (`obstacles.tsv`, 3,614 records in the 131 files that have some).
  The layout comes from the game's own reader (0x6db7d0), run on every file in an emulator
  (`tools/re/emu_giz.py`), which ends on the last byte of every section. Version 35, after the u8 version and the
  u16 count:

  | Part | Content |
  | --- | --- |
  | box | vec3 centre, 2 f32, vec3 size |
  | numbers | u16, u32, u32, u8, u8, 5 f32, u8 |
  | objects | u8 3 (the list's version), u8 count; each: text, 2 f32 (1 and 64 mostly), u32, u16: the scene objects the obstacle is made of |
  | numbers | 3 f32, u8, u32, u16, u16, vec3, f32, u16 |
  | texts | three texts (two sounds, then a name), u16, u16, a text (a scene object or a dyno), u8 x 3, a text (debris or effect) |
  | gizmo | text (its name, the template the instances use), vec3 position, u8 flags, u16, u8, u32, then u8: 1 when it rides a scene object (then a text, the object, and a vec3, its place on it), 3 when it rides a character (then its name and a u8: three plugs, on a monkey, a fishman and a piranha), u8 |

  A text is a u8 length with the zero, then the characters; 0 for none. Every type's record ends with the same
  "gizmo" part; what comes before is the type's own. The numbers are not named yet.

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
  `tools/level_tables.py`, with `T` a text, `U` a text with a u32 length, `{ }` a list after its u8 count and `L` a
  list of scene objects as in an obstacle):

  | Type | Version | Record, before the "gizmo" part |
  | --- | --- | --- |
  | `Ladder` | 5 | 16 bytes, u16, u8, u8 |
  | `Zipup` | 12 | 9 f32, 2 u16, 10 u8, 3 u16, 2 u8 |
  | `Tube` | 13 | u16, vec3, 6 u8, f32, u8 |
  | `Pole` | 2, 3 | u16, vec3, u8, T, u8, vec3, u8; version 3 adds a vec3 |
  | `TightRope` | 9 | T, 12 f32, 4 u16, 4 u8, T, T, 2 u16 |
  | `Techno` | 11 | u16, T (its kind: `Winch`, `BarrelRunner`), u8, U (the obstacle it turns), u8, 4 f32 |
  | `Ledge` | 9 | u16 angle, u8, T and T (the ledges before and after it), 2 u16, T (a scene object it hangs from; when there is one, a vec3 and a u16 angle follow) |
  | `GizmoPickup` | 13 | u8 its kind, a letter: `g` (4,493), `s` (3,035), `b` (633), `m` (291: the minikits, `m_pup` on a `KitCube`), `p` (56), `r` (21: the red hats, `Cheat_...`); the first three and `p` are likely the gold, silver, blue and purple studs; then u8, u8, u16, f32; 28 bytes come before the first record (7 f32, the same in every file) |
  | `Blowup` | 12, 14, 16, 17 | T (its name), T (the scene object that breaks), vec3, 2 f32, u8, 7 T (the explosion effects: `EXPLO_ORAN_1A`), 2 T (the debris: `PAR_ANVIL`, `CHROME_3`), 3 u32 (the first is flags; before version 14 the first two are the two halves of the flags), 2 u8, T (`DefaultDecal`), u8, 2 f32, 2 u8, u16, 3 T (sounds: `B_WoodMed`, `FoliageMed`), 2 f32, u8, 2 f32. The end changes with the version, by the reader's own tests: one sound before 17; version 16 ends 2 f32, u8, 2 f32; version 14 ends 2 f32, u8, f32, T; version 12 ends 2 f32, u8 |
  | `MiniCut` | 4 | T, u8, 5 f32, { T, 4 f32, 3 u16, 2 f32 } (its camera shots: a place, two angles, times), u8 |
  | `GizSwitch` | 18, 19 | u16, L, T, 6 f32 (7 in version 19), 12 u8 (13), T, T, u8, vec3, u8, u8 |
  | `GizDig` | 23, 24 | 5 f32, L, f32, T, u8, 3 u16, 4 f32, 2 u8, u16, T (not in version 23); its section starts with a u8 version and a u16 count, like the obstacles |
  | `GizSpellIt` | 7 | 12 f32, u8, { T, vec3 } (the letters to collect, each with its place), u16, u8, 7 f32, 2 u16, 5 f32, u8, u16, u8; small header |
  | `GizItem` | 7 | 3 u16, T, T (the item and its scene object), u16, u8 |
  | `Plug` | 17 | 5 u16, 3 f32, 3 u8 |
  | `Teleport` | 4 | u16, u8, T (the ability asked for), { T } |
  | `GizTurret` | 9, 10 | T, u8, { T, 2 f32, u32, u8, u8 } (its scene objects), 12 f32, 7 u32, { vec3 }, 6 f32, 3 u16, 4 f32, 2 u8, u16, T (what it fires), 3 u8, T, u16; small header |
  | `GizHint` | 7 | 10 f32, 4 T (the last one the hint's text id), 5 f32; small header |
  | `GizCutscene` | 2 | { T, T } (folder and name of each cutscene it plays), u8, then eight events: T, u32 (which cutscene, or none), u32 (frame); 2 u8 |
  | `LightBeam` | 14 | 7 u16, 4 f32, u16 |
  | `PushBlocks2` | 2 | T, u8, u16 |
  | `GizmoGroup` | 2 | u16, 2 f32, then three times T, u32; small header |
  | `SecurityDoor` | 6 | u16, T (the character type it opens for), u8 |
  | `Socket` | 2 | u8 |
  | `Grapple` | 15 | T, vec3, u16, f32, u8, f32, u16, u8, T, u8, u8, T, u8, u8 |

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
  placed ones (456, in `gizmo_records.tsv`): a u16 of flags, the template, a u32 (from version 4; the game's reader
  is 0x71dc70), and the shared end. The templates are read by eye.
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

- What each number of a record means: the layouts give the type of every field, few are named.
- In a `.dno`: the numbers of an object, of a joint and of a hull that are not named above, and list 7.
