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

- **The walk graph** (`*_ai_graph.led`, class `ConvexGraph`, 75 graphs in 80 files, 10,311 nodes): the ground
  characters can walk on, as convex polygons and their edges. It is a mesh and not a path: it has its own tables,
  `walk_graphs.tsv`, `walk_nodes.tsv` and `walk_edges.tsv` ([below](#the-walk-graph)).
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

## The walk graph

`python -B tools/walkgraph.py table extracted/levels` writes three tables; `python -B tools/walkgraph.py list`
prints the counts per graph.

| Table | Rows | One row per |
|---|---|---|
| `walk_graphs.tsv` | 80 | file `*_ai_graph.led`: 75 hold one graph, 5 hold no object |
| `walk_nodes.tsv` | 10,311 | node: a convex polygon |
| `walk_edges.tsv` | 25,744 | edge (25,718) or link (26) of a node |

Totals (files): 35,101 vertices, 10,311 nodes, 25,718 edges, 26 links. An edge is stored once in each of the two
nodes it joins: the 25,718 edges join 12,853 pairs of nodes by a side. 16 of the 26 links join two nodes that
share a side as well, so 12,863 pairs of nodes are joined in all (`passages`). The largest graphs are `hub_c` and its free play copy (449 nodes each) and `hub_b`
(362); the smallest `2-4islacruces_d` (2 nodes, no edge). The five files without a graph are
`global/gameglobal_ai_graph.led`, three `tech/*_tech_ai_graph.led` and `1-5islademuerta_c_ai_graph.led`. One file
of a `tech` folder holds a graph; no level folder holds two.

### The file

A `.led` names its own classes and fields ([level-files.md](level-files.md#led), `tools/led.py`), and lists only
the classes it uses. The game registers the same classes (code): `led.class_new` is called with `ConvexGraph` at
`0x60db87`, `ConvexNode` at `0x5d8461`, `ConvexEdge` at `0x5d6f0e`, `ConvexLink` at `0x5d7b8e` and
`ConvexDynamicLink` at `0x5d57ce` (no object in any file), then one `led.field_new` per field as for the lights ([lights.md](lights.md)). "Place" is the offset in the
game's object, or the number handed to the class's getter and setter. The registration also holds fields the file
does not store (flag `0x10000000`): `NodeCount`, `LEDFile`, `Position` for a graph; `Vertices`, `Position`,
`Index`, `Edge Count`, `Name` for a node; `Min`, `Max`, `Destination Node ID`, `Min Extent`, `Max Extent` for an
edge; `Root Position`, `Dest Position`, `Position` for a link.

| Class | Field | Type | Place | Column | In the files |
|---|---|---|---|---|---|
| `ConvexGraph` | `Vertices Count`, `Vertices` | Short, Vec3 list | getters 4, 5 | `vertices` | one list for the whole graph; 14,479 of the 35,101 are used by no node |
| | `UniqueID` | Int | `+0x8c` | `unique_id` | 0 in every graph |
| | `TwoDimensional` | Char | `+0x14c` | `two_dimensional` | 0 in every graph |
| | `HasSplitPassages` | Char | `+0x90` | `has_split_passages` | 1 in 68 graphs, 0 in 3; the class of 4 files does not have the field |
| | `Nodes` | list of `ConvexNode` | | | |
| `ConvexNode` | `Vertices Count`, `V2Verts` | Short, Short list | getters 9, 8 | `vertices`, `polygon` | the corners as numbers in the graph's vertices: 3 to 14, most often 4 |
| | `Zones` | Int | `+0x2c` | `zones`, `zone_names` | bits named by the table at `0xe02018`: 1 Base, 2 Zone A, 4 Zone B ... `0x100` Zone H, `0x200` Recovery Zone |
| | `Save Index` | Short | getter 6 | `node` | the node's place in the list, in every node |
| | `Attributes` | Int | `+0x14` | `attributes` | 0 in every node |
| | `NodeGroupName` | String | getter 0xb | `group` | 178 nodes, 78 groups in 23 files |
| | `Edges`, `Links` | lists of `ConvexEdge`, `ConvexLink` | | `edges`, `links` | the registration has a third list, `Dynamic Links`, in no file |
| `ConvexEdge` | `MinIndex`, `MaxIndex` | Short | getters 0xa, 0xb | `min_vertex`, `max_vertex` | the two ends of the shared side, as numbers in the graph's vertices |
| | `Cost` | Float | getter 3 | `cost` | 0 in every edge |
| | `Destination Save Index` | Short | getter 5 | `to_node` | the node on the other side, always of the same graph |
| | `Flags` | Int | `+0x3c` | `flags`, `flag_names` | 0 in every edge; `0x11` (Jump, NoDestCheck) in 25 of the 26 links |
| | `Min Wall`, `Max Wall` | Char | getters 8, 9 | `min_wall`, `max_wall` | 0 or 1: both 0 in 20,426 edges, both 1 in 3,146, one of them in 2,146 |
| | `Attributes` | Int | `+0x20` | `attributes` | 0; its one named bit is `0x10000000` "Don't Save" (`0xe02178`) |
| | `Data` | Int | `+0x1c` | `data` | 0 in every edge |
| `ConvexLink` | `Convex Edge` | a `ConvexEdge` | base | | its `MinIndex` and `MaxIndex` are the two ends of the jump, vertices no node uses |
| | `Root Radius`, `Dest Radius` | Float | `+0x48`, `+0x4c` | `root_radius`, `dest_radius` | 0.15 (16 links) or 0.1 (10) |
| | `Root Height`, `Dest Height` | Float | `+0x50`, `+0x54` | `root_height`, `dest_height` | 0 |

Every field has a name: none is left as a number. The **meaning** of `Min Wall` and `Max Wall` was not read; that
an end marked 1 touches a wall is inferred from the name, and a check on the files did not settle it (an end
marked 1 is a vertex touching a side without edge in 6,228 of 8,438 cases, an end marked 0 in 24,312 of 42,998).

**The names of the flags** (code). An edge's `Flags` and the `Capability Flags` of an AI link (`ai_link` above) use
one table of names, at `0xf58c38`, empty in the exe and filled when the game starts by `0x5f5660(long name, short
name, bit)`: the AI code adds `0x40000000` Permanent Block (`PermBlock`) and `0x80000000` Temporary Block (`Block`)
at `0x626f89`, and the game 22 capabilities at `0x40abb3` to `0x40adde`: 1 Jump, 2 DoubleJump, 4 BigJump, 8 Climb,
`0x10` NoDestCheck, `0x20` JumpNow, `0x40` DontJumpNow, `0x80` LedgeMove, `0x100` Door, `0x200` ForGoodies, `0x400`
ForBaddies, `0x800` TightRope, `0x1000` Zipup, `0x2000` PoleClimb, `0x4000` RopeSwing, `0x8000` Grapple, `0x10000`
Compass, `0x20000` Swim, `0x40000` SmallAccess, `0x80000` SlurpAccess, `0x100000` CompassBlocked, `0x200000`
HighJump. `values` of an `ai_link` row in `paths.tsv` still gives `Capability Flags` as a number: these are its
bits.

### What the tables add (files, computed by the tool)

- **Node**: `x`, `y`, `z` is the mean of its corners, `area` its area seen from above. Seen from above, 10,238 of
  the 10,311 polygons are convex and 10,306 turn the same way.
- **`side`** of an edge: which side of the node's polygon it is (0: between corners 0 and 1). 25,689 edges are a
  whole side. 29 are not (24 in `1-1portroyal_a`, 2 in `1-1portroyal_b`, one in `hub_b`, `hub_c` and its free play
  copy): for 25 of them both ends lie on the node's outline, so the passage is part of a side. That this is what
  `HasSplitPassages` allows is inferred.
- **`returns`** is 1 when the node on the other side has an edge back, **`same_ends`** when that edge joins the same
  two vertices: 25,692 edges have both, 8 come back through other vertices, 18 do not come back (all in
  `1-1portroyal_a`). No link has a link back: the 26 links are one way.
- **Pieces**: a graph is rarely in one piece. Only 3 graphs are; the 75 graphs are 669 pieces, the largest piece of
  each holding 6,184 of the 10,311 nodes together. 233 nodes have no edge and no link. What joins the pieces is
  outside the file: the AI links below.
- **`ground_dy`**: the node's centre height minus the height of the ground collision under it (`*_terr.dno` of the
  level's folder and of its `tech` folder, `tools/terr.py`; the nearest face in height). 8,475 nodes have ground
  under their centre, 7,851 within 0.1 and 6,177 within 0.02: the graph lies on the ground collision. 10 graphs
  have no `_terr.dno` in their folders (the five of `4-5fountain`, `4-1london_c`, `2-4islacruces_d`, three free
  play folders). Of the 178 nodes of a group, 36 are within 0.1 of the ground: a group is mostly a walkable thing
  that is not ground (a bridge, a plank, a lift). (inferred from that count and from the names)
- **`locators`**: the locators of the level's `_ai.led` standing over the node, each given to the node nearest in
  height.

### What links a graph to the AI links and locators

- **Nothing in the files names a node.** A `Locator`, a `Link`, a `Locator Set`, a `CreatureAI` hold positions and
  `SaveID`s of locators, never a node number; a node holds no locator. The link is the position. (files)
- 74 of the 75 graphs have a `<level>_ai.led` beside them (`3-3dutchmanescape_d` has none). Of their 3,450
  locators, 3,222 stand over a node of the graph; 2,070 nodes carry at least one. (files)
- **The AI links are the jumps of the graph** (inferred): the classes behind `Locator`, `Link` and `Locator Set`
  are `AIConvexLocator`, `AIConvexLocatorLink` and `AIConvexLocatorSet` (code: the class names in the exe), a link
  carries the same capability flags as an edge, and the graphs are in pieces that only such links can join. The
  1,384 links carry Jump and NoDestCheck (421), nothing (195), Jump (179), BigJump (119)... Only the two Port
  Royal graphs also hold `ConvexLink`s (24 and 2); their ends are not the positions of locators (the nearest
  locator is 0.07 to 3.7 away).
- **Two graphs of a level never connect** (files): no level folder has two graphs, an edge names its destination
  by its place in the same graph, and every `UniqueID` is 0. In the code a character belongs to one graph by a
  number: the script action `SetGraphID [character=|name=] id=<n>` (`0x616dd0`) writes it at `+0x75` of the
  character's AI and drops its current route. No script of the game uses it.

### How the game uses the graph (code, static reading; nothing checked in the running game)

- **The file**: `ConvexGraph` is registered with the text `ai_graph,99`, `Link` with `ai,97` (third argument of
  `led.class_new`). That this is the suffix of the file the class is stored in is inferred from the file names;
  the loader was not followed. A graph is `0x224` bytes in memory (`0x60ded0` makes one, named `Graph_000`), a node
  is named `ConvexNode_%04d` from its index (`0x5e7048`).
- **A node can be switched off.** Bit 0 of the byte at `+0x3b` of a node is "active", bit 1 is a "jump" flag, the
  byte at `+0x39` is its cost in eighths (the code writes 8, a cost of 1.0, at `0x5f3128` and `0x628bec`), `+0x2c` its zones. The script
  action `NodeGroup` (`0x5fa8a0`) finds a group by name (`name=`, the nodes' `NodeGroupName`) and applies to every
  node of it: `activate` / `enable` (`0x5ec930`), `deactivate` / `disable` (`0x5ec9b0`), `zone=<name>` (`0x5ec870`:
  clears the ten zone bits and sets one), `cost=<number>` (`0x5eca30`: times 8, kept between 0 and 255),
  `setflag=jump`, `clearflag=jump`, `delete`. The scripts of the game use it 27 times in 12 files, to open the way
  over a bridge, a plank or a lift once it is built (`nodegroup name=builditplank activate`,
  `script_commands.tsv`). An `AddEvaluator ... nodegroup=<name>` line ties a group to a gizmo's output.
- **The cost of crossing**: `0x5d54a0` returns, for an edge, the cost byte of the node at its `+0x28` divided by 8,
  or 1.0 without a node. That it is the getter of the edge's `Cost` (stored 0 in every file) is inferred.
- **Whether an edge can be taken** (`0x5e4ea0`, which answers 1 as soon as one edge of a node cannot): a virtual
  call of the edge, given twice a float of the character (`+0x64`: its radius, inferred), must answer yes; the
  node behind the edge and the edge's own node must be active (or a global at `0xf5973b` set); and the edge must
  not carry `0x80000000` (Temporary Block) unless a further comparison passes. The functions `0x60d8b0` and
  `0x60d870` set and clear bits of an edge's `Flags` and mark the graph as changed (`0xf5974c`).
- **Capabilities**: when a character follows a route, the flags of the link ahead are tested against the
  character's own capability word with the two block bits left out (`and ...; test 0x3fffffff` at `0x61b43a`,
  `0x622073`, `0x6221bb`). `SetCapability <name> [false]` is the script action that changes that word (one use in
  the game's scripts, `bigjump false`).
- **Blocking a group of links**: `BlockEdgeGroup name=<group> [permanent] [FALSE]` (`0x8d2800`) finds an edge
  group by name (`0x5e9740`) and sets (`0x616590`) or, with `FALSE`, clears (`0x616620`) the bit `0x40000000`
  (Permanent Block) at `+0x3c` of every member, the place of an edge's `Flags`: the members of a group are edges
  in memory. The word `permanent` is read and changes nothing in that function. That a group is made of the AI
  links with that `Edge Group` is inferred from the field's name: no `ConvexEdge` of a file has a group. 12
  uses in 6 scripts (`blockedgegroup name=balcony`, then `FALSE` when the jump opens).
- **Not read**: the search itself (which algorithm, how the cost of a node and the length of a crossing add up),
  how a position is turned into a node, how a locator finds its node when the level loads, what the zones do
  (`Recovery Zone`, 1,103 nodes, is the second most common), `TwoDimensional`, and the reader of `Min Wall` /
  `Max Wall`.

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
- The walk graph's search and everything listed as not read under "How the game uses the graph".
