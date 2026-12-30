# The paths of a level

A level holds paths besides its scenery: the rails its camera follows, the routes characters and small creatures
take, the splines of ropes and moving things. `python -B tools/paths.py table extracted/levels` lays them out as four
tables. Every fact below is marked **(code)** when it was read in the game's code (`tools/re/exe.py`), **(files)**
when it is a count or a check made on the files of the archives, and **(inferred)** otherwise. Nothing here was
checked in the running game.

| Table | Rows | What |
|---|---|---|
| `paths.tsv` | 4,970 | one row per path: `level`, `file`, `kind`, `path` (its place among the paths of the file: two paths of one file can share a name), `name`, `points`, `length`, `closed`, `used_by`, `values` (what the file holds for the whole path, as JSON) |
| `path_points.tsv` | 31,261 | one row per point: `file`, `kind`, `path`, `name`, `point` (from 0), `x`, `y`, `z`, `values` (what the file holds for that point, as JSON) |
| `camera_socks.tsv` | 2,222 | one row per setting of a camera zone: `level`, `file`, `sock`, `setting`, `value`, `known_word` (1 when the game's table has the word), `rails` (the roles of the rails found for that zone) |
| `path_kinds.tsv` | 23 | every kind of path found: counts, `laid out`, `by reference`, `not laid out` or `not decoded`, where it is read |

`length` is the sum of the straight lines through the points, closing line included when `closed` is 1: the game's
own curve through the points is not computed. `level` is the folder of the level (the one above `tech`, `ai` or
`freeplay`). The paths come from 528 files of 127 folders; no file failed to read (`path_kinds.tsv` would list it
as `not decoded`).

## Kinds

| Kind | Paths | Points | Files | Source | Per-point values |
|---|---|---|---|---|---|
| `camera_rail` | 1,778 | 15,764 | 148 scenes | spline list of a scene, name `sock_<role>_<NN>` | none |
| `scene_spline` | 747 | 8,908 | 194 scenes | spline list of a scene, any other name | none |
| `crawly_spline` | 63 | 1,014 | 21 `.led` | class `CrawlySpline` | `in`, `out`: the two handles of the knot |
| `led_spline` | 1 | 11 | 1 `.led` | class `Spline` (`FogConstraintSpline`, 4-5Fountain_E) | `in`, `out` |
| `wander` | 46 | 615 | 14 `.led` | class `Wander` | `radius` |
| `ai_link` | 1,384 | 2,768 | 67 `.led` | class `Link` | `locator`: the name of the locator at that end |
| `locator_set` | 187 | 774 | 37 `.led` | class `Locator Set` | `locator`, `save_id` |
| `door_path` | 348 | 996 | 87 `.giz` | section `Door` | `angle_degrees`, `unnamed` (a u16) |
| `minicut` | 196 | 303 | 61 `.giz` | section `MiniCut` | `target_object`, `distance`, `angle_1`, `angle_2`, `at_40`, `move_time`, `shot_time` |
| `tightrope` | 24 | 48 | 16 `.giz` | section `TightRope` | `end`, `object` |
| `zipup` | 20 | 60 | 16 `.giz` | section `Zipup` | `role`: `end_a`, `hook`, `end_b` |
| `compass_trail` | 176 | 261 | 22 `compass.txt` | by reference | none: see below |

Not laid out, counted in `path_kinds.tsv` with the table that holds each:

- **The walk graph** (`*_ai_graph.led`, class `ConvexGraph`, 75 files, 10,311 nodes): the ground characters can
  walk on, as convex polygons and their edges. It is a mesh and not a path. `tools/led.py` reads it whole.
- **Keyframe animations of editor objects** (class `Animation 2.0`, 352 in 102 files): tracks of keys, not points.
- **Cameras placed in a level** (class `Camera`, 13): one position and a field of view each, in `objects.tsv`.
- **Animation curves of scene objects** (`ANI9` in `ALA3`, [nu20.md](nu20.md)) and **cutscene cameras**
  ([cutscenes.md](cutscenes.md), `tools/cu2.py`): keys over time, in their own tables. Not counted here.
- **Ledges** (940), **ladders** (56), **poles** (19), **tubes** (47) and **grapples** (87): one gizmo each, with a
  position, a heading and a size, in `gizmo_records.tsv` ([level-files.md](level-files.md)). A ledge names its two
  neighbours, which makes chains; the chains are not followed here. `GizFlock` is a section of 4 files with no record.
- The game has no `.ai2` file: its AI data is in the `_ai.led` and `_ai_graph.led` files. (files)

## Splines of a scene (`.gsc`)

Every scene has a spline list right after its textures (`TXGH`, [nu20.md](nu20.md#txgh-the-textures)).

- **Layout** (code): the list is read by `0x4d18f0` and an item by `0x4ce290`. An item is 0x14 bytes in memory: a
  key, then an array of float3 points (`0x4ccc20`). The key is a u32 from `NU20` version 12 and a u16 before; every
  scene of the game is version 15 to 18, so it is always a u32. Arrays have the serializer's usual header (a count).
  Values are big-endian.
- **The key is the offset of the spline's name in the scene's name table** (`NTBL`). (files: it gives a readable
  name for all 2,525 splines; the code that turns the key into a name was not read.)
- **Where the list is** (code and files): after the three arrays of `TXGH`; a u16 array and `BNDS` follow it.
  `paths.scene_splines` reads the three arrays and the list and then checks that `BNDS` is there: it is, in all
  2,112 scenes of the archives. `seamless_patch.splines`, the older reader, finds the list by its place in a camera
  scene without textures; it gives the same splines in the 120 camera scenes it can read and fails on 26 others.
- **A spline is found by name** (code): `0xa01760(scene, name)` walks the list (at `+0x4f0` of the loaded scene)
  and compares names without case (`0x473770`). 34 calls.
- 330 scenes hold splines (2,525), 168 `_nxg` and 162 `_lr`: the low resolution scene of a level carries a copy of
  the same splines, and both are in the tables. Four scenes are outside `levels/` (`stuff/status_screen/`). (files)
- `closed` is 1 when the first and the last point are the same (68 splines). (inferred: the file has no such flag)

### Camera rails

- **Names** (code): the camera builds `<prefix><NN>` with `%s%.2i` from a list of 12 prefixes at `0xe09fdc`:
  `sock_cam_`, `sock_a_`, `sock_b_`, `sock_c_`, `sock_d_`, `sock_mid_`, `sock_left_`, `sock_right_`, `sock_look_`,
  `sock_lateral_`, `sock_trackin_`, `sock_limit_`. The setup (`0x69d510`) looks each name up through `0x574c60` first
  (on the object at `0xe3a0e8`, not read: likely the splines of the level editor), then in the camera scene
  (`0xa01760`). What each rail does to the camera was not read.
- **In the files**: 396 `cam`, 396 `b`, 394 `a`, 194 `c`, 192 `d`, 120 `mid`, 44 `left`, 42 `right`; no `look`,
  `lateral`, `trackin` or `limit`. All are in `_cam` scenes but 6 (`builderpelegosto`). Names that do not fit
  (`sockcc_mid_01`, `__sock_cam_01`, `custom_cam_left`) are listed as `scene_spline`. (files)
- **The zone** `NN` is a `sock_start NN` ... `sock_end` block of a text file of the level. `used_by` names the text
  files of the level's folder that have the block. 54 rails have no block (12 in each scene of `1-1PortRoyal_C`),
  and 44 of the 238 blocks have no rail. (files) Whether the game uses a rail without a block was not read.

### Camera zones (`camera_socks.tsv`)

- **The reader** (code, `0x69a590`): it goes through the file line by line. Outside a block it only looks for
  `sock_start`, whose argument names the zone (`0x69a1d0`). Inside a block, `sock_end` closes it and any other
  line is looked up in a table of 96 words at `0xe0a010` ({name, function}): `cam_x_offset`, `campos_seek`,
  `cam_pullback_ratio`, `cam_blend_time`, `y_limits`, `ignore_socks`, `name`... The functions were not read one
  by one, so the table gives each setting as text.
- 238 blocks in 78 files, 2,222 settings. (files)
- `known_word` is 0 for a word the table does not have (compared without case): `split_cam_lateral_ratio` (6),
  `ignore_sock` (2), `no_hidden_icons` (2, a value of `game` left on a line of its own), `split_cam_lateral_ratio_xz`
  (1). The tool takes the words from `docs/memory/level-words.tsv`, which `tools/leveltext.py words` reads in the exe.
  (files) That the game drops such a line is inferred from the reader finding no function for it.
- One block has no `sock_end` before the next `sock_start` (a `sock_start` row with `known_word` 0): the reader
  then takes the next block's lines as settings of the first zone. (code for the rule, files for the case)

### The other splines of a scene

- **The game's own names** (code): a list at `0xe1b5a8`, given to `0x7f29e0` when a level is set up, holds 30
  names, 16 bytes a row ({u32, name, u32, i32 -1}): `start`, `start_cam`, `point_cam`, `finish_line`, `cam_start`,
  `split`, `map_cam`, `map_look`, `e1_entrance` to `e6_entrance`, `jabba_entrance1`, `custom_cam`,
  `turn_around_flying_outer`, `turn_around_flying_inner`, `turn_around_water_outer`, `turn_around_water_inner`,
  `turn_around_swim`, `custard`, `bonus_zone_1` to `bonus_zone_5`, `mission_cam`, `campos`, `camlook`. What the
  u32 after each name means and what the game does with each spline was not read.
- 127 splines have one of these names: `start` 85, `point_cam` 24, `turn_around_water_outer` 10, `bonus_zone_1`
  4, `custard` 4. `used_by` says "the game's list of level splines". (files)
- `customiser_spline%i` (8, the character customiser, `0x7dc750`) and `MapSpline_Film%i` (8, the map, `0x955e70`)
  are built by the game too. (code for the two formats, files for the counts)
- **The 604 others** (`curve3_curve3`, `Plat1_rope5_Plat1_rope5`, `group825_PDHTemp_0_curve4`, `nurbsCircle1`...)
  have an empty `used_by`: no text, script, logic, gizmo or editor file of their level holds their name as a
  word. (files) They look like the curves of ropes, chains and animated groups left by the export. (inferred)

## Paths of the level editor files (`.led`)

`tools/led.py` reads every `.led` by field ([level-files.md](level-files.md#led)); the field names below are the
file's own. Positions are world positions.

- **`CrawlySpline`** (63 in 21 files): where the small creatures of a level run (crabs, fish, bats, birds, rats).
  A `Placeable` (name, matrix), 28 settings (`Closed`, `Height`, `ActiveZMax`, `ObstacleSpline`, `Tint`...), all in
  `values`, and a list of `Knots`. A knot has `Pos`, `In` and `Out`, four floats each; the fourth is not a value
  (often an unset float). `closed` is the file's `Closed`. (files) That `In` and `Out` are the handles of a Bezier
  curve is inferred from their names and from their lying on either side of `Pos`. That knots are world positions
  and not offsets from the object is inferred: in all 64 splines the middle of the knots is nearer the object's
  own position than the origin.
- **Who uses it**: a `CrawlySpawner` of the same file names one in `Crawly Spline Name` (32 of the 63 are named by
  a spawner). The others are mostly called `No_Name`; a spawner with an empty name likely takes the nearest or the
  only spline. (inferred)
- **`Spline`** (1): the same without the creature settings.
- **`Wander`** (46 in 14 files): a name, `Render Flags` and a list of `AISplinePoint` (`Pos`, `Radius`). The class
  the game makes from it is `AISpline` (`0x605ac7`). (code for the name only)
- **Who uses a wander**: a script line `Wander <name> walk`, `Wander wander=<name>`, `HubFollowSpline ...
  spline=<name>` or `FollowSpline SetSplineFromArea=<start of the name>` (`scripts/hero.scp` with `JackPanic`, for
  `JackPanic1` to `JackPanic4`). `used_by` lists the scripts of the level's folder and of `scripts/` that do: 16 of
  46. (files) The match on the start of a name is inferred. The 30 others, most of them in the harbor, are named
  by no script; `scripts/hubpirate.scp` and `hubroom.scp` ask the game for one (`#ModHubCharacters #SetSpline`).
- **`Link`** (1,384 in 67 files): an edge between two `Locator` objects, `FromSaveID` and `ToSaveID` being their
  `SaveID`. `Width`, `Cost`, `Capability Flags`, `Edge Group` are in `values`. 40 links have -1 at one end or both
  (named `Link_NULL_NULL`): their point has no position and they have no length. (files) What the flags allow was
  not read.
- **`Locator Set`** (187 in 37 files): a name, a position and a list of numbers, taken as `SaveID`s: all 774
  resolve that way, 772 as places in the list. (inferred from that count) No length is given: a set is an order
  of points, not a line. `used_by` is a search of the name in the level's files (164 found).

## Paths of the gizmo files (`.giz`)

The records are read by `tools/level_tables.py`, field by field ([level-files.md](level-files.md)). This table
only lays their points out.

- **`door_path`**: the points a character walks through a door (reader `0x731c50`): per point a u16 that is not
  named, the position and an angle, used when the door's `use_point_angle` is 1 (`0x7a5679`). With the door flag
  0x20 each player takes his own point (`0x7a5543`). (code, from level-files.md) 225 of the 348 doors have 2
  points, one has none.
- **`minicut`**: the shots of a small cutscene. The point is the shot's `target`; `distance`, `angle_1`,
  `angle_2`, `move_time` and `shot_time` are the per-point values, the names being those of `level_tables.py`.
  113 have one shot, 62 two, 18 three, 3 four. (files)
- **`tightrope`** (`end_a`, `end_b`) and **`zipup`** (`end_a`, `hook`, `end_b`).

## Compass trails

A trail of an area's `compass.txt` is a list of waypoints, each a gizmo of a level by name. `paths.tsv` has one row
per trail (176) with its waypoint names in `values`; the positions and everything else are in `collectibles.tsv`
([collectibles.md](collectibles.md)). No row in `path_points.tsv`.

## Not done

- What each camera rail role does, and the 96 settings of a camera zone, one by one.
- What the game does with the splines of its own list (`start`, `point_cam`, `turn_around_*`).
- Who uses the 604 scene splines no file names, and the 30 wanders no script names.
- The game's reader of the `.led` paths (`CrawlySpline`, `Wander`, `Link`): only the files were read.
