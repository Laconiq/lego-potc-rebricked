# Seamless harbor: one level for Hub_A, Hub_B and Hub_C

Goal: the harbor becomes a single map. Everything is loaded at once, there is no door, fade or load between the pier
(`Hub_A`), the governor's mansion (`Hub_B`) and the fort (`Hub_C`), and the camera never cuts. `Hub_D` (interior, opens
from B) keeps its door. Work branch: `feature/seamless-harbor`.

Bastien allowed replacing game files for this (2026-12-18). The mod does it without touching `GAME*.DAT`: see
[Replacing game files](#replacing-game-files).

## Plan and status

| Step | What | Status |
|---|---|---|
| 0 | Replace any game file from the mod (`remaster/PATCH.DAT`) | done, checked in game |
| 1 | Geometry: B and C loaded inside A's level, each cut to its own ground | done: A's tech `.led` lists B's and C's scenes |
| 2 | Collision: one ground (`*_terr.dno`) | done: B's and C's ground scenes are listed too, the player stands on both |
| 3 | Logic objects (`.giz`, `.git`): doors, bricks, obstacles; drop the A-B and A-C doors | done |
| 3b | Camera: one rail set for the three zones | done |
| 4 | Scripts, AI, characters (`.scp`, `*_ai.led`) | characters, creatures and rooms of B and C merged; done |
| 5 | The same for the Freeplay variants (the night harbor) | done |
| 6 | Release: clipping and lift in every build; `PATCH.DAT` in the zip and the installer | done |

Each step is checked in game before the next one. Record every finding here as it comes, and dead ends too.

**Left to do** (issues of `Laconiq/lego-potc-rebricked`):
- #147: the collision of B's moving objects (the drawbridge over the crocodile pond) is not lowered with B: the player
  stands 0.14 above its planks. See "Not lowered yet" below.
- Seen only with the free camera: a thin blue sliver and the hill's dead-end path south of the mansion's gate, and C's
  ground collision north of its gate, which keeps the straight cut while the drawing leans west (no one walks there).

**Where to start** when something looks wrong in the harbor: [Finding what is wrong](#finding-what-is-wrong) (the
tools and the method), then the section of the matter (ground, water, AI, doors...). For another level, read
[Doing it again](#doing-it-again) first.

## How a harbor zone is made

`levels/levels.txt` declares each zone with two folders:

```
level_start
name HUB
dir "Hub\Hub_A"              scene: geometry, scripts, AI, lighting
file "Hub_A"
common_dir "Hub\Hub_A\TECH"  tech: ground, logic objects, tech geometry
common_file "Hub_A_TECH"
loadgame_level
hub_level
unlit
has_goldbrick
level_end
```

The level parser (`0x7f494f`) knows no keyword for a third folder. Rows in `levels.txt` order: 0 Loading, 1 LoadingNight,
2 Hub_A, 3 Hub_A_Freeplay, 4 Hub_B, 5 Hub_B_Freeplay, 6 Hub_C, 7 Hub_C_Freeplay, 8 Hub_D, 9 Hub_Sunrise, 10 Hub_Sunset.

Files of `Hub_A` (sizes in bytes; B and C have the same set, B also a `.por`):

| File | Size | Content |
|---|---|---|
| `hub_a/hub_a_nxg.gsc` | 46,822,128 | geometry, enhanced graphics (NU20, see below) |
| `hub_a/hub_a_lr.gsc` | 14,635,648 | geometry, standard graphics |
| `hub_a/hub_a.txt` | 589 | settings: far clip, sky colors, sea level (`seacut_y`), ripples |
| `hub_a/hub_a.led`, `_ai.led`, `_ai_graph.led`, `_lighting.led`, `_audio.led` | | editor data: objects, creatures, AI paths, lights, sounds |
| `hub_a/ai/ai.pak`, `ai/*.scp`, `ai/script.txt` | | character behaviors |
| `hub_a/tech/hub_a_tech.txt` | 1,298 | AI messages, camera settings (`area_split_settings`, `sock`) |
| `hub_a/tech/hub_a_tech.giz` | 22,185 | logic objects: obstacles, doors, pickups |
| `hub_a/tech/hub_a_tech.git` | 32,958 | level logic: boxes linked by parent and child |
| `hub_a/tech/hub_a_tech_terr.dno` | 91,642 | ground collision (`SERIALISED`, `pDynoEntity`, `TERRAIN`) |
| `hub_a/tech/hub_a_tech_nxg.gsc` | 13,165,185 | tech geometry |
| `hub_a/tech/hub_a_tech_cam_nxg.gsc`, `_terr_nxg.gsc` | ~1,200 / ~700 | camera and ground scenes, nearly empty |
| `hub_a/tech/hub_a_tech.dno`, `.sfx`, `legosets.txt`, `spellitcontrollers.txt` | | |
| `hub_a/freeplay/...` | | the Freeplay variant: its own scene, AI and scripts, same tech |

The three zones share one coordinate system: drawn together, B fits west of the pier and C east (see the
[prototype](#prototype-two-worlds-drawn-together)).

## Replacing game files

The game opens `upd:\PATCH.DAT`, then `upd:\PATCH0.DAT`, `PATCH1.DAT`... until one is missing, before `GAME.DAT` and
`GAME0.DAT` to `GAME8.DAT` (`0x45e030`). `upd:\` is no real folder: the mod maps it to `remaster\`
(`src/profile.h`, `H_Create`). A file found in `remaster\PATCH.DAT` replaces the game's. Checked in game: a `hub_a.txt`
with `farclip=6` in the patch takes effect.

`tools/patchdat.py out.dat <archive path>=<file> ...` builds such an archive. Format of a `GAME*.DAT` index (version -4):

- header: u32 offset of the index, u32 size of the index (offset with the top bit set: `((o ^ 0xffffffff) << 8) + 256`);
- index: i32 -4, u32 n, then n entries of 4 u32: offset >> 8, packed size, size, flags (offset & 0xff in the top byte,
  low byte 2 when packed with LZ2K);
- u32 m, then m name nodes (i16, i16, i32 offset of the name): a directory's first child follows it, the i16 pair is
  "last child" (or -entry for a file) and "previous sibling" (0 for a first child);
- u32 size of the names, the names (each ending with a zero byte, the first one empty for the root);
- n hashes, sorted, then two u32 0. **Entry i is the file of hash i**: the game finds a file by binary search on the hash.

Hash of a path (`0x472400`): FNV-1a with `0x199933` as the multiplier (not FNV's `0x1000193`), over the path in upper case
with backslashes, each character sign-extended: `LEVELS\HUB\HUB_A\HUB_A.TXT`. Checked on all 358 files of `GAME1.DAT`.

[dev] `files=1` logs every file the game opens (`open <path>` in `remaster.log`).

## Geometry: NU20 scenes

`*.gsc` starts with a big-endian u32 (size?), u32 1, then `02UN` (NU20 read backward) and `0x12` (version 18?), `OFNI`
(INFO), `LBTN` (NTBL, names: `default_string`...), author and date (`ukewhittak`, `Mon Apr 04 18:46:42 2011`).
BrickBench (github.com/BrickBench/BrickBench) reads NU20 of LEGO Star Wars: The Complete Saga, an older version.
Decoded so far: [nu20.md](nu20.md).

## Loading B and C inside A's level

Rewriting a `.gsc` is a long job (see below). Instead, A's level is made to load B's and C's scenes as extra scenes.
While loading a level, the game looks up these scene files (`[dev] files=1`, or `seam file` lines in the log), in order:

| File looked up for `Hub_A` | Exists | Loaded by, kept in the world | Role |
|---|---|---|---|
| `tech\hub_a_tech_tex_nxg.gsc` | no | `0x493930`, world `+0x44` | textures; **not drawn** |
| `hub_a_nxg.gsc`, `hub_a.dno` | gsc only | resources, world `+0x560` | the zone's scene |
| `tech\hub_a_tech_nxg.gsc`, `.dno` | yes | resources, world `+0x34` / `+0x40` | tech geometry |
| `tech\hub_a_tech_terr_nxg.gsc`, `.dno` | yes, the gsc is **empty** | | gsc: drawn; dno: ground collision |
| `tech\hub_a_tech_cam_nxg.gsc`, `.dno` | gsc only | `0x493930`, world `+0x38` | **camera rails** (`Sock_A_01`...); drawn |
| `hub_a_cam_nxg.gsc` | no | | a camera scene too |
| `hub_a.giz`, `tech\hub_a_tech.giz` | tech only | | logic objects |

Results, all through `remaster/PATCH.DAT`:

- C's `hub_c_nxg.gsc` as `hub_a_tech_terr_nxg.gsc`: **C is drawn in place**, nothing else breaks. Kept.
- B's `hub_b_nxg.gsc` as `hub_a_tech_cam_nxg.gsc`: B is drawn, but A loses its camera rails: the follow camera
  ends at water level under the pier. Rejected.
- B as `hub_a_cam_nxg.gsc`: the same camera problem, and B badly drawn. Rejected.
- B as `hub_a_tech_tex_nxg.gsc`: loaded, the camera is fine, but B is not drawn. Current state.
- B loaded by the mod with `0x493930("levels\hub\hub_b\hub_b.gsc")` (265 ms, synchronous): loaded but not drawn,
  and adding the object it returns to `scenes.drawn` crashes the game: it is not a zone scene (vtable 0).

Each zone's scene also holds stand-ins of its neighbors (B's scene has a green hill over A's pier). The mod tags every
geometry buffer with the scene file being read when it is created (hook on `0x472400`, the archive lookup) and cuts each
zone to its own ground with clip planes (on by itself; `seam off` shows the zones uncut): B inside its area, C east of x 3.4, A outside both.

## The answer: the tech `.led` lists the level's scenes

None of the slots above is needed. Logging the return addresses on the stack at each lookup shows that the tech, ground
and camera scenes are not loaded by a fixed path: `hub_a_tech.led` (the level editor file of the tech folder) holds
**scene resources**, one object per `.gsc` to load with the level:

```
Hub_A_TECH                  levels\Hub\Hub_A\TECH\Hub_A_TECH.led
  Hub_A_TECH_scene          levels\Hub\Hub_A\TECH\Hub_A_TECH_nxg.gsc
  HUB_A_TECH_TERR_NXG_scene Levels\Hub\Hub_A\Tech\HUB_A_TECH_TERR_nxg.gsc
  HUB_A_TECH_CAM_NXG_scene  Levels\Hub\Hub_A\Tech\HUB_A_TECH_CAM_nxg.gsc
```

Each `.gsc` loaded this way also loads its `.dno` beside it (the `_terr.dno` is the ground collision) and is drawn and
updated like A's own. So adding objects to that list is the merge, with no code in the mod: `tools/led.py` writes them
(`.led` format in its docstring; a rebuilt object is byte for byte the game's own), `tools/seamless_patch.py` builds the
`PATCH.DAT`:

```
python tools/seamless_patch.py "<game>/remaster/PATCH.DAT"   # stop the game first: the file is locked while it runs
```

It adds `Hub_B_nxg.gsc`, `Hub_B_TECH_nxg.gsc`, `HUB_B_TECH_TERR_nxg.gsc` and the same three for C. Checked in game: B and
C drawn in place, A's camera rails kept, the player lands on B's plaza (y 0.66) and on C's path (y 0.72, 1.72).

**Background levels must go.** With the extra scenes, the game crashed (`0x6e036a`, called from the level loader
`0x7ca2ba`) when the player came near C: it was loading C's level again in its second world, the one that streams
the zone behind a door. `levels.txt` has a `no_background_levels` flag: the patch puts it on `Hub_A` and
`Hub_A_Freeplay`, and the crash is gone. A side effect to keep in mind: the doors of A no longer have their next zone
ready, so walking through one now loads it the slow way. Those doors are removed in step 3.

Still to do in this step: the stand-ins (each zone's scene draws its neighbors roughly) are cut by `seam on` in the
development build only; the release needs them removed from the data or cut the same way.

## Walking between the zones

Checked by walking (`tools/walkto.py`, which steers the virtual pad toward waypoints; with `pads=0` in the copy's
`dev.ini`, or a real controller masks it).

**Steering.** The stick is relative to the camera, which turns along its rails. Before each short press `walkto.py` reads
the camera (`camera` in `docs/memory/symbols.tsv`: position at +0xf0, point looked at +0x130): for a camera looking
along (fx, fz), stick right moves the player along (fz, -fx). Measured from standstill, a pure-axis press lands within
1 degree; while walking the player drifts 7 to 12 degrees, in the original game too. The first version learned the
angle from the motion and was fooled: a player rubbing a wall moves along the wall. To find a wall, compare the same
straight lines in the merged level and in the original zone, in both directions (a wall can be one-sided), and plot
where the tracks end: stops that line up draw the wall.

**The doors.** With B and C in A's level, the gate to B still loaded `Hub_B` the old way (a full loading screen). The doors
are records of the `Door` section of `hub_a_tech.giz` (u32 4, `Door`, u32 size, u32 9, u32 count 9). Layout of one record,
as far as needed:

| Field | Bytes |
|---|---|
| 3 floats (the trigger's size: width, height, 0.5 deep), a u8 flag, u16 heading, two u16 (small, tilts perhaps) | 17 |
| path: u8 count, 5 zero bytes, per point x y z (LE floats), u16, u16 next index (not after the last) | |
| target level, zero-terminated (`Hub_B`, `Hub_C`, `Hub_B_Freeplay`, `Hub_C_Freeplay`; empty for the map table's doors), in a 16-byte field padded with leftovers when there is one | 1 or 16 |
| three (level, character) pairs, `None` | |
| 29 bytes, a position, -2.0, a u8 | 46 |
| the door's name: u8 length with the zero, text (`BSTART_Day`, `CTOA_Day`, `Bstart_Night`, `CtoA_Night`) | |
| a position (the trigger), 10 zero bytes | 22 |

How it was found: the target `Hub_B` changed to `Hub_D` made the gate load Hub_D. Moving the path alone (down 50, then
1000 along x) changed nothing; moving the two positions too stopped the door. The second position is in the gate's
middle: it is the trigger. The first position is where a player leaving walks to, beyond the trigger; a player coming
in lands on the first point of the path of the door **of the same name** in the level he comes to (`BSTART_Day` is in
both Hub_A and Hub_B; checked with a new level, [blender-editor.md](blender-editor.md#a-level-of-its-own)). With 10
zero bytes at the end, `tools/level.py` rebuilds the Door sections of Hub_A, Hub_B and Hub_D byte for byte.
`seamless_patch.py` lifts only the trigger, 1000 up, for the four doors to B and C. Moving the whole door 1000 away, as a
first version did, also moved the arrival: a player coming from the old `Hub_B` level landed at x 987 and fell.
The level logic (`hub_a_tech.git`) names `BSTART_Day` and `Bstart_Night`, which it switches on by day and night.

Two fields found with the new level of [blender-editor.md](blender-editor.md#a-level-of-its-own):

- **The heading** (u16, 65536 a turn) turns the trigger. The player passes the door walking the way it faces: a door with
  heading 0x4000 opens to a player walking towards +x, not towards -x, and a player standing in the trigger does not
  pass it. `tools/level.py` sets it to atan2(x, z) of the way out: the A side of the gate to B has 0xc000 (towards -x),
  the gate to C 0x4000. Both sides of one gate do not always agree (B's own `BSTART_Day` also has 0xc000).
- **The target's field** is 16 bytes when there is a target. A door copied with a target of another length
  (`Hub_B_Freeplay` made `Hub_R`, the rest written straight after it) put the record out of step, and the level holding
  it closed the game on loading (crash at 0x921d7a).

**The ground edges.** Each zone's ground was made for that zone alone: where two meet, the player can be stuck.

- **A to B**: passes; B's ground rises by 4 cm steps. The gate to B is 0.56 wide (pillars at z -4.16 and -3.60).
- **A to C**: the passage between the pillars (x 3.24 to 3.46) is 0.59 wide, z -4.06 to -3.47. A's bridge deck is flat at
  y 0.44 and A's floor behind the gate at 0.42. C's ground there is a slab at 0.607 whose rim drops to 0.52 over 5 cm
  (a 45 degree kerb the player cannot climb; from C to A he walks down it freely), in front of C's own copy of the
  bridge, at 0.50 with bumps up to 0.59. Merged, that made a slab floating 17 cm over A's floor (seen from A, where the
  original shows flat ground through the gate) and a player standing on C's copy of the bridge. Now:
  - C's faces west of the gate are cut (`west_of_gate`), so the player stays on A's deck;
  - between the pillars the slab becomes a slope, from A's floor at x 3.24 up to the slab's height at x 3.82 (19
    degrees), in the collision (`slope_ground`) and in the drawing (`slope_scene`, which edits `hub_c_nxg.gsc`). Only
    the y of existing vertices changes. An earlier fix moved the two vertices at the kerb's foot onto the deck (x 2.9):
    walkable, but the player climbed an invisible ramp in front of the floating slab.

**Three kinds of leftovers blocked or lifted the player at the gates**, none of them visible:

1. **B's invisible walls reach C's gate.** `hub_b_tech_terr.dno` holds a second mesh, `TERRAIN_WALL`: 125 vertical
   faces from y -5.16 to 10.08. Eight of them fence a corridor along A's pier, as B saw it: one runs from
   (-1.34, -4.61) to (3.66, -3.60), across the bridge to C. It is one-sided: walking east on the north half of the
   bridge the player slid along it into the north pillar and stopped at (3.30, -3.57); walking west he passed.
   `cut_ground(walls=...)` removes the walls that stand wholly outside B's area (29 faces).
2. **A's stand-in floor and funnel behind each gate.** Behind the gate of C, A has a flat floor at y 0.43 from x 3.25
   to 7.03 and z -22.6 to 2.1, and two walls from the pillars to (5.80, -3.20) and (5.59, -4.43) that funnel the player
   to the door. Behind B's gate the same: a flat floor at 0.43 (x -12.89 to -16.55), walls to (-17.30, -3.99) and
   (-16.77, -5.71), then a floor rising like B's road, 0.13 above B's real ground. `cut_ground(faces=reaching(...))`
   removes from A the faces that start at a gate and reach into the neighbor's area; the pillars and the beam stay.
3. **C's copy of A's bridge** (above).

What was ruled out for the block at C's gate, each by a test in game: the open leaves of the golden gate (dyno
objects `GoldGate1a` / `GoldGate1b` of `hub_a_tech.dno`: moving their matrices or shrinking their boxes in the file
changes nothing, neither the drawing nor the collision), the gizmos near the gate (`iGoldGate_pop`,
`iCannonPopBase_Ob1`, `iGoldCannon_Build1`, each moved 50 down), the merged `.giz` as a whole, A's closed doors, and
the unsorted vertices of the first ramp fix. The method that found it: the same straight lines walked in the original
(free) and in the merge (blocked), then scenes dropped from the `.led` one at a time until the block went (without
`HUB_B_TECH_TERR_NXG` it did).

**Ground collision format** (`*_tech_terr.dno`, a `SERIALISED` stream, big-endian). The file names its entities
(`pDynoEntity`, `TERRAIN`; B also `TERRAIN_WALL`) and holds one mesh per terrain entity. A mesh:

| Part | Size |
|---|---|
| five u32 counts: vertices, tree nodes, faces, leaves, surface types | 20 |
| vertices: x y z floats, sorted by x | 12 each |
| faces: four u16 vertex indices, a u16 of flags; a triangle repeats an index | 10 each |
| leaves: min x y z, u32 number of faces, max x y z, u32 first face; they cover every face once, in order | 32 each |
| per face, two u16 with the top bit set (not understood) | 4 per face |
| per face, a u8: its surface type, below the fifth count | 1 per face |
| tree nodes, 2 x leaves - 1 of them: two floats along the node's axis, a u16, a u8 axis (0 x, 1 y, 2 z; 3 marks a leaf, whose u16 is its number) | 11 each |
| per surface type (the fifth count): u8, u8, u16, u8, not understood; the whole file: [level-files.md](level-files.md#dno) | 5 each |

Found while adding faces from Blender (`tools/terr.py`, [blender-editor.md](blender-editor.md)):

- **Tree**: stored depth first. An inner node's first child is the next node, its second the node its u16 names.
  Along its axis, the first float is at least the greatest value of the second child's leaves and the second float at
  most the smallest of the first child's: the first child holds the greater side. The bounds are loose (often one value
  for both, a split plane); every node of the three harbor grounds keeps them. A leaf's floats are not used for
  bounds: 3n and 3n + 1 as integers in the small grounds, other values in the harbor's.
- **Winding**: cross(b - a, c - a) points into the solid: down on a floor.
- **The u32 at offset 0** is the file size minus 4. Nothing else counts bytes or items, so a mesh can grow in place:
  more vertices (kept sorted by x), faces at the end of their leaf's range, leaf boxes and split values widened.
- **Per face**: the u16 after the four indices is not a flag set but a 12-bit value that neighbouring coplanar faces
  often share; the two u16 that follow the leaves are one per triangle (a triangle's second is 0), a top bit and three
  5-bit fields. Neither is decoded. In memory the game keeps, per triangle it builds, its three corners, its index
  (face, or face + face count for a quad's second triangle), its u16 and a type word (`0x18000302` floors,
  `0x08000302` slopes, `0x302` walls).
- **Quads**: a new quad held the player or not depending on which corner came first and on those values; cut into
  two triangles (`a b c c`) it always held. `terr.add_faces` therefore writes triangles.

A: 2897 vertices, 707 nodes, 2489 faces, 354 leaves, 7 surface types, at 0x18d. B: 6442, 1535, 5268, 768, 11, then the
walls at 0x30632: 206, 31, 125, 16, 2. C: 6168, 1465, 5154, 733, 9. `seamless_patch.meshes()` finds every mesh of a
file. A cut face keeps its leaf and takes the indices of the mesh's lowest face, so nothing else needs rebuilding;
`lift_ground()` moves the vertices, the leaves' boxes and the tree nodes split along y.

**Scene vertices by value.** A NU20 scene (`hub_c_nxg.gsc`) holds each vertex position as three big-endian floats, at
any byte alignment, and twice: once in a list of bare positions (12 bytes a vertex) and once in the vertex buffer that
is drawn (56 bytes a vertex for the ground). Scanning the file for float triples inside a small box finds both, with
no knowledge of the format; changing a y in both moves the drawn ground. That is how the slope at C's gate is drawn.
The patch then carries the whole scene (33 MB).

## Camera

A level has **one** camera scene (world `+0x38`, passed to `0x69e290`). Declaring B's and C's `_tech_cam` scenes in
the `.led` as well makes the game keep the last one: the camera then works in C and breaks in A and B. So the rails are
merged into A's camera scene.

The rails are splines named `Sock_<role>_<NN>` (roles `A`, `B`, `Cam`, `Mid`, and in B also `a`-`d`, `left`, `right`);
`NN` is the sock, whose settings are the `sock_start NN` ... `sock_end` block of the zone's `_tech.txt`. A uses sock 01, B
01, 02, 03, 05, 10 and 11, C 01 and 02. `seamless_patch.merge_cams()` adds B's splines as 21-31 and C's as 41-42 to A's
camera scene, and `merge_socks()` appends their settings blocks to A's `_tech.txt` with the same numbers.

Camera scene format (`*_tech_cam_nxg.gsc`, big-endian): the file's first u32 is its size minus the 132 bytes of the
META trailer (whose last 8 bytes are the export date, twice); `LBTN`, u32 version, u32 table size, the zero-terminated
names (first `default_string`); u32 1; `HGXT`, u32 7, the three arrays of `TXGH` (three u32 0 here: empty), u32 spline
count, then per spline u32 offset of its name in the table, u32 point count, the points (x y z floats). Rebuilding each
of the three files gives back the same bytes. The three arrays are empty in 120 of the 146 camera scenes of the
archives and hold one texture in the 26 others (`theride_b_cam`...): `seamless_patch.splines` reads past them as the
game does, and the list is the one [paths.md](paths.md) describes for every scene.

Checked in game: the camera follows the player in A, B and C, and continuously from the pier through the gate into
B's plaza (no cut, no fade).

## Heights: B sits 12 cm too high

Bastien noticed, walking with a controller, that A looked a little lower than the others. Measured with
`tools/ground_offset.py`: it samples A's real ground near each gate every 10 cm and compares it with the copy of the
same ground in B's and C's collision (each zone holds rough copies of its neighbors).

| Zone | Its copy of A's ground, relative to A | Median | 10-90 % |
|---|---|---|---|
| B | higher | +0.123 | +0.05 to +0.25 |
| C | about the same | +0.028 | -0.004 to +0.058 |

The other way round agrees: A's flat copy of B's plaza is at y 0.43 where B's real plaza is at 0.55-0.60. All three
zones share the sea level (`seacut_y` / `sealevel_y` -0.1671 in each `hub_x.txt`), so the frame is common and the
difference is in B: **B is about 0.12-0.16 too high** (0.12 near A's pier, 0.16 on the cut line). B goes down by 0.14. The fix is to lower everything of B by that amount: its ground
collision and camera rails in the data, its geometry where it is drawn (the scene file holds no simple table of
instance matrices: only ~650 4x4 matrices in `hub_b_nxg.gsc` against 1147 instances in memory).

How B is lowered:

- **Ground and rails, in the data** (`seamless_patch.py`, `B_LIFT = -0.14`): `lift_ground()` moves the vertices of
  `hub_b_tech_terr.dno` and the y of both corners of its face boxes (after the faces: `nb` boxes of 32 bytes; what
  follows them is per-face bytes, not coordinates); `lift_cam()` moves B's camera rails before they are merged.
- **Drawing, in the mod** (`src/seamless.h`, `lift`): the world matrix is in vertex shader registers c48-c51, rows, with
  the translation in the last row. For a draw of B's scene or B's tech scene (tagged 101 and 211 when their file is
  read), its y goes down by 0.14 for the draw and is put back after (`Seam::Done`). `seam lift <zone> <dy>` changes it
  live, for the drawing only.
- Not lowered yet: the collision of B's dyno objects, which are drawn lowered. On the drawbridge over the crocodile
  pond the player stands at y 2.103 at (-31.5, 3.9), in the original `Hub_B` and in the merge alike: 0.14 above the
  planks drawn. `hub_b_tech.dno` is read (log `seam file`), and it holds each object's world matrix (big-endian 4x4,
  translation last, followed by small local offsets: 194 matrices from 0x98f); lowering all of them by 0.14 changed
  nothing (2026-12-19), as moving A's `GoldGate1a` matrices did not. The collision follows another copy, probably the
  instance matrices of `hub_b_tech_nxg.gsc`, which the mod lowers only when drawing: next to try is lowering B's tech
  scene in the data instead.

Choosing the value by eye at the gate (`seam lift`): seen from A, the light-blue line along the cut gets thinner as B
goes down and is gone at -0.16; seen from B, it is thinnest at -0.12 and widens below. No single offset closes it from
both sides: the two grounds are not parallel at the cut. **Overlap** closes it: each zone is drawn 0.15 past the cut
(`overlap` in `src/seamless.h`, `seam overlap <d>`), so the higher surface covers the gap. At 0.30 too much of A's copy
of B's plaza shows in B. The partitions of A between themselves stay exact (no double drawing).

Checked by walking A to B to A (ground y 0.44, 0.45, 0.51, 0.55: no step) and through C's gate both ways, on every
lane from z -3.58 to -3.96.

## Gizmos: one .giz for the three zones

`hub_a_tech.giz` gets B's and C's gizmos (`merge_giz` in `tools/seamless_patch.py`). The format, as far as the merge needs
it (little-endian):

| Part | Layout |
|---|---|
| header | u32 17, u32 0 |
| section, repeated | u32 length of the name, the name (a gizmo type), u32 size, payload: version and count (u32 and u32; u8 and u16 for `GizObstacle`, `GizSpellIt`, `GizDig`), then the records |
| instance list | u32 0, then records to the end of the file: u8 length and instance name, u8 length and type, u8 length and template, x y z, type-specific bytes |

What the game needs, each found by a crash or a missing object:

- **`GizmoPickup` starts with 28 bytes of settings** (floats 0, 10, 1, 100, 5, -6, -6) before its records, the same in
  every zone. Copied twice, the level crashes on load. Only the base file's are kept (`PREAMBLE`).
- **Instances are read in groups by type**, in the order `GizObstacle`, `Blowup`, `GizSpellIt`, `ComplexGizmo`, `GizItem`,
  `GizSwitch`, `GizDig`. Appended after A's list, B's second `ComplexGizmo` group was ignored: no palm, cage or poletree
  of B was built. The merge keeps one group per type (`INSTANCE_TYPES`).
- **One zero byte ends the instance list.** A record ends with 10 bytes, a u32 size and that many bytes (the first four
  are the type's version: 19 for `GizSwitch`, 24 for `GizDig`); after the last record of the file comes a single zero
  byte. Kept in the middle of a merged list, A's end byte hid every `GizSwitch` and `GizDig` of B and C: B's two
  cannons, C's spyglass and dig spots, the toggle switches.
- **A `GizSwitch` cannon also needs its line in the tech `.txt`** (`Cannon "iCANNON1_"`), and C's spyglass its
  `Spyglass "iSpyGlass" camera ... aitarget ...` line: `merge_socks()` copies B's and C's single-line settings, and
  `spellitcontrollers.txt` (how many gold bricks each gold build costs) is merged line by line.
- **Names the editor generates** (`ledge12`, `ladder`, `grapple1`, `g_pup`, `techno1`, `door3`...) repeat between zones,
  and ledges name their neighbours with them: B's and C's get a `_B` / `_C` suffix (`GENERATED`). Instance names that
  A already uses get the suffix too. Names with capitals (`TwirlChain1_Ledge`, `Winch`, `Clock_Cut`) point to scene
  objects, animations or cutscenes and are kept.
- **Positions in the sections**: most records give a world position right after their name (u8 length, name, zero,
  x y z). B's are lowered with its ground (`move_placed`), in the sections listed in `PLACED`. Not `GizSpellIt`: its
  pieces are placed relative to the build (C's `CraneBuild_*` at 1, 2, 0). Bytes that only read as floats (around 1e-36,
  after `DefaultDecal` in a `Blowup`) crashed the level once lowered: a position must be 0 or between 0.001 and 200.
- **Gizmos are not drawn as their zone's scene**: lowering B's drawing (`seam lift 1 -0.5`) moves its buildings, not its
  ledge poles or studs. So their positions are lowered in the data, never in the drawing.
- **Doors**: B's and C's doors are kept (B's lead to Hub_D's rooms and to `Hub_Sunrise`); the ones back to `Hub_A` are
  closed like A's to B and C (trigger lifted). A target can have several doors: `close_doors` checks each match by the path before it.

Still missing in B after the merge (draws counted against the original `Hub_B`, `seam why`): obstacles whose template
is not a section record (`BPost1pc_` posts of the flower bed, `Torch_Clip_Ob`), two cages and a poletree, B's cannons,
the dyno bridge, and the characters. Their template names appear nowhere else than in the `.giz` and B's AI script.

`seam why` logs, for the next frame, every draw with its zone tag, stride, world translation and `draw=start+count`:
with the instance's position, a key that stays the same from one load to the next, to compare a level with the merge.
`level=4` (B's level id) marks objects the game builds at level start rather than read from a scene: dyno objects and
complex gizmos.

## What the original draws in B and C: A, as their background level

In the original `levels.txt` the rows of `Hub_B` and `Hub_C` have no `no_background_levels`: when the player is in B or C
the game also loads **Hub_A as background level**: drawn whole, with no collision and no gizmos. A's scene was made for
that. It holds a flat copy of B's plaza, and on it the flower beds, bushes, trees and crates of B's gardens. It also
holds the bushes, crates and the sand mound of C's hill. B's and C's own scenes do not have them.

Found by comparing the original zone with the merge at the same spots (player put there, game camera): B's plaza and C's
hill were bare in the merge. `seam noclip <zone> 1` (that zone drawn whole) brought nothing back; drawing A whole
brought everything back, as in the original; `seam lift 1 0.5` moved B's cobbles but not the plants. The buffers are
tagged right (the log `seam file ... (N buffers made before, as Z)` shows each zone's scene creating its own when its
`_REF_NXG.TEX` is read).

**That first reading was wrong, and cost a detour.** Drawing A inside B's and C's areas as well (one more pass per
zone) brought the plants back, but also A's stand-in of each zone: its paths, its flat ground and its trees, standing
in the middle of B's plaza and on C's islet. Side by side with the original at the same spots (player put there, game
camera, then a free camera), the merge **without** A inside those areas is the one that matches: what the first
comparison had missed came from objects not merged yet, not from A. So:

- A's scene is drawn outside B's and C's areas only (`seam inside <bits>` draws it inside again, to compare: 2 for B,
  4 for C);
- **a placed object is drawn whole or not at all.** The clip planes cut a tree in two at the border and left crowns
  floating. A draw of a scene whose world matrix has a translation is an instance (a tree, a crate, a bush): the mod
  tests its position against the areas and draws it uncut, or skips it. Only the baked geometry (world at the origin:
  ground, cliffs, sea) is cut by the planes. `seam whole 0` goes back to cutting everything. **Where it stands is the
  middle of its vertices** (box of the positions it draws, read once per mesh from the buffer, through its world
  matrix), not its translation: the posts and the low wall under the barrels of the mansion's terrace (x -22.7 to -18)
  are modelled 18 units from their origin and have their translation on the pier (x -4.1 to 0.5, y -1.43), so they were
  skipped and the terrace had gaps, barrels and table feet in the air. `seam why` logs both (`at` and `middle`).
  `seam ainside <bits>` draws A's placed objects inside B's (2) or C's (4) area too, lowered with B, to compare: it does
  not match the original;
- B's area follows its real shore: a second, diagonal plane keeps A's wooded hill south of the mansion as the backdrop
  it is in the original. With the single straight plane the sea there is flat and empty and B's interior rooms float.
  Where that plane meets B's hedge a thin blue sliver of sea shows, and the hill's path ends at the cut: seen only
  with the free camera from above the pier (`tools/seamless/gates.sh`, views `pierSW` and `beachW`). The game's camera, walking B's gate both
  ways by day and by night, never looks there, and shows no fire or anything else the original does not.
- C's area is the union of its planes (B's is their intersection): east of x 3.4, or east of a line through the gate
  (3.4, -3.8) leaning west to (2.2, 4). The straight cut alone went through the rock north of the gate and left it
  hollow: an arch with the sea showing through, from the pier by film board 4. The leaning line alone, south of the
  gate, brought A's rough copy of the fort's bushes onto the bay's east wall. A placed object belongs to C when it
  stands inside either plane. The ground collision (`tools/seamless_patch.py`, `C_AREA`) keeps the straight cut.
- C's sea has its own area (`areas[3]`, `seam area 3 ...`): through the gate to (-0.5, 10). A's sea gets lighter toward
  its rough copy of the fort's rock, a bright band along the cut seen from the pier; from further west only a soft
  change of tint remains (C's water is a little lighter than A's over the same sea bed), which the game's camera
  hardly shows. Without the 0.15 overlap a crack opens along the cut and flickers with the camera.

`seam hide <tag>` stops drawing one family of draws (100-102 the scenes of A, B, C; 201, 202 the tech scenes of B, C;
2, 4, 6 what the game builds at level start), to find where something on screen comes from.

**The game's own clip plane.** The game enables clip plane 0 itself for some draws (water reflection). The mod's
planes go after the ones already enabled (it reads `D3DRS_CLIPPLANEENABLE` on the first pass and restores it): writing
them at index 0 replaced the game's plane and painted cyan bands across the sea.

**Collision follows the same rule**, the other way round: each zone's ground holds rough copies of its neighbors
(`*_tech_terr.dno`), and a background level adds none. With the three grounds loaded, the player stood on A's copy of
C's hill (y 1.56 at (9.4, -3.4), where C's ground is at 0.14). `seamless_patch.cut_ground()` removes from A's ground the
faces lying wholly inside B's or C's area, and from B's and C's grounds the faces lying wholly outside their own, with a
margin of 0.5 so that both grounds stay at the gates. Each removed face takes the
indices of the lowest face of its file (a duplicate, deep under the sea and far from that face's box). Collapsing a
face to a point (four times the same index) makes it a wall: the player could not walk back from C to A.

Checked in game after the cut: the heights match the original zones (C at (8.5, -2.5): 0.995 in both; B at (-20, -3):
0.757, B's ground lowered by 0.14); A to B and back, C to A and back walk through. The cut by area is not enough at
the gates: see "Three kinds of leftovers" in "Walking between the zones".

The gizmos are a separate matter: the prefab sets of B and C (`levels\builder\*`: balance posts, cannons, fire)
come from their own `legosets.txt`, which A's did not list (`legosets()` in `tools/seamless_patch.py`).

A teleport right after arriving can show sand where the sea is (the water appears a moment later); wait before
judging water in a capture.

## Water: three seas drawn one after the other

Each zone's scene has its own sea mesh, at the same level (`seacut_y -0.1671` in `hub_a.txt` and `hub_c.txt`,
`sealevel_y -0.1671` in `hub_b.txt`), and the three are drawn in the merged level, each cut to its area. The game's
draws were all there, with the same shaders as in the original (`seam why` of the same view in both: no draw of A
missing), and yet the bay south of the pier and the sea around C's islet showed a dry sea bed.

The cause was in the mod, not in the level. The remaster's water replaces the game's water shader and reads a copy of
the scene and of the depth for refraction and depth color. That copy was taken once per view, at the first water draw.
In a normal level all the water comes last. In the merged level the scenes come one after the other: A's water is drawn
before B's and C's ground, so the copy lacked their sea bed, and their water, drawn later, showed the stale copy: sea
bed with no water where the copy had none, patches shaped like whatever stood there. The copy is now taken again when
the water of another scene comes (`Seam::WaterZone` gives the scene a draw belongs to; three copies per frame in the
harbor, one elsewhere).

What ruled out the rest, to save the next reader the same tests: the patch without the merged `tech.txt`, without the
AI files or without the `levels.txt` change stays dry; hiding B's or C's scenes or tech scenes stays dry; leaving every
zone uncut stays dry. Only the merged `.led` (three scenes) mattered, which pointed at the draw order.

**The crocodile pond** of B's garden (y 1.4, around (-31, 4)) is drawn by its own water shader (`c0675de2`, found
with `cache <hash>`, which stops drawing one shader); B's sea uses others. It is listed as calm water (`g_calmWater` in
`src/fx.h`) for `Hub_A`, `Hub_B` and their nights, so that it does not roll waves onto its bank.

**The three sheets must meet exactly.** Elsewhere each zone is drawn a little past its cut (`overlap`) and B is
lowered by 0.14. For the sea both showed: a lighter band along every cut, where two sheets of transparent water were
drawn one over the other, and a step at B's. A draw with a water shader is now cut with no overlap and never lowered.

One sheet for the whole harbor does not work (`seam sea <zone>` draws that zone's sea uncut and hides the others, to
see it): C's leaves the bay south of the pier dry, A's has no shore line around C's islet and is drawn before C's sea
bed.

**The seam at C's gate (#159).** From the pier by film board 4 a bright line ran from the gate post out to the
horizon. It was not where two seas meet: it stays with one sea drawn everywhere (`seam sea 0` or `2`), and goes with a
wider ground overlap (`seam overlap 0.6`). It is the meeting of the two sea beds. C's bed is shallower than A's, the
step between them at the cut has no face, and through the water the eye went under C's edge into nothing.

The fix (`bedMode`, `seam bed <mode> <y>`): inside C's area A's meshes lying under the water (middle below y -0.2) are
drawn too, clipped below y. C's bed, higher, still covers them where it exists, so its shallows and the foam along
the fort's rock stay; under the step the eye now finds A's bed. Mode 2 (C's ground only above y, A's bed alone under
the sea) removes the line too, but also C's shallows: the water east of the fort turns flat and dark and loses its foam
(the foam and the shallow tint come from the depth of the bed under the water, not from the sea sheet).

What was tried for "one sea for the whole harbor", and why it is not kept:
- The draw order is no obstacle any more: the three seas are drawn together after every scene's ground (B's, C's,
  then A's; `seam why`), so a single sheet would be drawn over every sea bed.
- A's sea sheet does not cover C's area: it has holes under its rough copy of the fort's pier fingers (a dry strip
  north of the long pier), north-west of the islet, and it ends before the corner south of C's long pier (east of x
  3.4, south of z -3.9). C's sheet leaves the bay south of the pier dry. So both sheets stay, each in its area.
- Hub_A's sea alone over A's bed (mode 2 above, and C's sea only in that corner) gave the most even water from the
  pier, but the holes above and the loss of the fort's foam rule it out.
- Moving C's sea cut onto its ground cut (`seam area 3 1 0 -3.4 7.8 1.2 -21.96`) only moves the remaining soft step
  of tint.

Those changes left a soft slanted wedge of lighter water from the horizon to the pier (#159), and a dark patch north-west
of the islet where neither sheet nor bed was. One sea and one floor of our own, below, removed both.
Two traps met: `bash tools/dev.sh cmd` keeps only the last command if several come within the same frame (wait a
second between them), and an extra clip plane cut by mistake makes the water vanish (a "dry" bay): when water looks
dry, check the passes before anything else.

**One sea of our own, built by the DLL.** Replacing a sheet in the scene file means writing NU20 geometry, which no
tool here reads or writes yet. The DLL builds it in memory from the game's own buffers instead, so nothing is shipped,
generated or written to the game's files.
- The big sheet of each scene is the stride-32 draw with no world translation: A 624 vertices and 1146 triangles, B 112
  and 175, C 530 and 908 by day (the night sheets are a little smaller). Each runs out to a half circle 200 units
  away. They are drawn B, C, then A.
- Vertex format: position float3, normal UBYTE4N (its w differs per scene: A 190, B 190, C 254), colour D3DCOLOR grey
  127 whose alpha is the sheet's opacity (A and B 95, C 127; A fades to 0 on its southern beach, z -12 to -9), tangent
  UBYTE4N, wave coordinates FLOAT16x4 planar in x and z. A's scale is 0.06858 per unit, B's and C's 0.07182: the wave
  pattern did not match across the cuts.
- `Seam::Passes()` (`src/seamless.h`) reads each sheet's vertices and indices back the first time it is drawn
  (`ReadDraw`; again if its buffer changes, for instance at night) and, once the three are read, `BuildSea` keeps
  each sheet's triangles that touch its own zone, plus another sheet's where the zone's own sheet has a hole, all with
  A's wave coordinates, opacity and normal w. It uploads them to buffers of its own and draws them at A's sea draw
  (A's shader `b685478bfc86db6a`, its textures and constants, no clip plane); B's and C's sheets are skipped.
  `remaster.log` says `seam sea: one sheet of 1266 vertices, 1761 triangles in their zone, 73 filling holes` by day.
- The sheets' own edges are kept: a regular grid over the union of the sheets could not follow A's fade and the shore
  lines, and drew a dark band over the wet sand of the bay.
- One sheet gives no hole, one wave pattern and one tint of the surface. The tint line from the pier stayed: it comes
  from the sea beds, hence the floor below.

**One sea floor too.** The tint of the water is the floor seen through it, and the depth of that floor: the deeper,
the darker. What each scene has under its water (found with `seam why` and `cache <shader>`):
- C: a shelf of sand with its light pattern around the fort (shader `779016e45dcd82d3`, stride 40, light-mapped; two
  pieces, the western one 377 vertices, x -9.3 to 26.8, flat at y -0.76 and sloping to -1.3 at its edges), and deep
  floors further out (`8e5aa83352357cb1`, down to -2.3). The shelf gives the fort's water its darker tint. Its edge,
  cut at C's sea line, was the #159 wedge.
- A: one deep floor (`8e5aa83352357cb1`, x -26.8 to 15.4, z -11.8 to 7.2) that rises to the southern beaches, and
  almost nothing under the harbor north of the pier: the light water there was water over no floor at all.
- Drawing C's floors whole only moves the edges further into A's harbor; drawing none leaves C's other bits as dark
  patches. Neither gives one tint.

When C's shelf is drawn, `BuildFloor` reads its western piece and builds a grid 1 apart over x -70..70, z -16..70 in
its vertex format, with its median normal and colours, its light-map texel and the plane fitted on its sand
coordinates (`seam floor: 141 x 87 grid under the harbor` in the log). Flat at y -0.80 (just under the shelf, which
stays on top around the fort, so the two meet without a step), deeper toward the southern beaches (to -1.25 between
z -5 and -8) and down to -3 beyond 45 units, into the open sea. It is drawn right after the shelf's western piece,
with the shelf's shader, textures and constants. The shelf is drawn whole, and the deep floors are left out except
A's south of z -6.
- Result (`captures/seabed_*.jpg` and `final_*.jpg`, by day, by night and under water): one tint from the harbor to
  the fort, no line from the pier by board 4, around the islet or from above. The fort's shelf and the foam along its
  rocks are C's own and unchanged. Under water, the harbor north of the pier now has a sandy floor.
- The foam of the southern beaches and of the bay comes from A's deep floor rising to the shore, and from the drop
  toward it. Left at -0.80 all the way, our floor made the drop too small and the foam thin; that is why it is
  deeper there. A's deep floor kept further north showed as pale patches on ours.
- The harbor's water is now the fort's darker, sandy water everywhere: A's light water is gone. The depth of the
  floor is the knob for the tint (-1.25 everywhere brought the wedge back along the edge of C's shelf).
- Left: a small sandy patch north-west of the islet (there before too), and the foam of the bay is a little thinner
  than before.
- Both are on in every build. `seam ownsea 0` and `seam ownbed 0` (development build) bring back the three sheets and
  the game's floors, for a before / after. `seam seadump [shader]` writes the next frame's water draws (or that
  shader's) to `remaster/shots/sea_<level>_<n>.bin`, the declaration in `remaster.log`.
- If a sheet or the shelf cannot be read (another index format, a buffer that cannot be locked), nothing is replaced:
  the game's own sheets and floors are drawn as before.

## AI: characters, creatures and their rooms

**The game reads the text scripts.** `ai\script.txt` lists script names; for each the game looks up `<name>.sf`, then
`<name>.scp` (text) in the level's `ai\` folder; scripts shared by several levels are in `scripts\` (`hubcrocodile`,
`hubpig`, `hubdonkey`, `hubparty`, `generalparty`). `ai.pak` holds
compiled copies and is not needed: with the `CreateCreatures` lines removed from A's `level.scp` alone, the Black Pearl
disappears. So the merge is done on text (`merge_ai()` in `tools/seamless_patch.py`):

- `level.scp` runs `Base`, then `SetupCharacters` (`#HubCollection`, `#ModCharacterPurchaser`, `#ModHubCharacters`,
  in C also `#HubMiniKit` and a `CreateCreatures ... type=FisherMan ... script=Island`), `CreateSets` (the character
  sets, shared: `levels\hub\hubsets.scp`) and `CreateRooms`. A room is one line group `AddToModule #Create=#Room ...
  #AddOffScreenSpawnPos="set" #SetWander="wander" #AddArea=area #SetScriptName=... #EndCreate`; the list ends with
  `AddToModule #Global` and `EndAddToModule`. Room ids can repeat (A has two `#HubBeach`). The merged script has A's
  25 rooms plus B's and C's, and their extra `Base` and `SetupCharacters` actions;
- a zone's own scripts are copied next to A's (`galleon`, `parrot`, `fly`, `hubdancing`, `hubblackbeard`, `barrel`,
  `feederchicken`, `island`, `minikit`);
- `party.scp` and `playercontrol.scp` exist in the three zones with different states: A's is kept and receives C's
  `MovePlayerOutTheWayBonus` state with its `Level.StartBoard == 5` test (C's bonus board; 1-4 are A's film boards) and
  B's `Init`, `HelpWithTriggers` and `BeenTagged` states with their `CONST` lines;
- **names collide.** The three zones name their own locators, sets, areas and wanders alike (`CrocodileAttack`,
  `wander1`...). B's and C's colliding names get `_B` / `_C`, in the `.led` and in the scripts that name them. A common
  script that names a renamed object (`scripts\hubcrocodile.scp` names the area `CrocodileAttack`) is copied under a
  new name for that zone (`hubcrocodileb.scp`). `NoTagArea` is matched by the game as a substring, so a suffixed
  name still works.
- **No-tag areas stay home.** Inside an `Area` whose name has `NoTagArea` nobody can take over another character
  (the "tag" of the engine). Each zone puts some at its gates, reaching past the gate into its neighbor, where the
  original could not go. Merged, C's covered the pier by the film boards 2 to 4, B's the pier by board 1, and A's
  B's plaza and C's hill. `gate_no_tag` drops every one outside its own zone; B's two in its rooms stay. Checked by
  walking on the pier (`tools/seamless/tagwalk.py`): Y swapped 0 times in 5 before, 4 in 4 after, as in the original.

**`<zone>_ai.led`** holds the objects the scripts name, in the generic `.led` format (`tools/led.py` reads and writes
it; `python tools/led.py objects <file.led> [class]` lists them and checks the bytes written back are the same):

- after the `StreamInfo` chunk: `Editors` (u32 1), `Class Editor`, a `TypeList` (u32 count, then `Type`: name and
  size) and a `ClassList` (u32 count, then `Class`: name, `Version`, `Types` = the fields, each a u32 type index, a
  name, three u32 and an i32 that is 0 or more for a list; `Components` = (name, class index));
- then a u32 count of lists, each an `OLST` chunk: u16 class index, u16 object count, and one `MOBJ` per object: 5
  bytes, then the fields in the class's order. A String is u32 length, text, a zero; a list is u16 count then its
  elements; an empty class object is one byte; components are nested `OLST`;
- AI classes: `Locator` (position, scale and rotation matrices with the translation at 12-14, angle, radius, height,
  flags, `SaveID` = its index), `Locator Set` (position, flags, the indices of its locators), `Area` (position, size,
  angle, shape), `CreatureAI` (only B: parrots and the ride barrel; indices of its locator, respawn locator and set),
  `Link` (`FromSaveID`, `ToSaveID`), `Wander` (spline points with a radius).

Appending B's and C's objects to A's lists means shifting every index by the number of objects A already has
(`SaveID`, set indices, link ends, creature locators) and lowering B's y by 0.14. Merged: 373 locators, 32 sets, 21
areas, 7 creatures, 97 links, 15 wanders.

**`<zone>_ai_graph.led`, the walking graph, is needed too**: without its zone's graph a room spawns nobody (B's
plaza stayed empty with every room and locator merged). The file holds one `ConvexGraph` object: `Vertices`, then
`Nodes` (`V2Verts` = its corners as vertex indices, `Save Index` = its place in the list, `Edges` with `MinIndex` /
`MaxIndex` as vertex indices and `Destination Save Index` as the neighbor node, `Links`, empty in the three harbor
files). `merge_ai_graph()` appends B's and C's vertices and nodes with every index shifted (2379 vertices, 969 nodes).

**The companion through the gates.** Appended as they are, the three graphs do not touch, and each holds a stand-in of
its neighbors: A has nodes on its floor behind each gate, B and C on their copies of A's pier. The second character
followed the player within A, then stopped at a gate, or stood on a stand-in (an island of the graph) and never moved
again, even when the player came back. The merge now:

- drops every stand-in node (its middle in another zone's area: 215 of 969 by day), numbering the others again
  (`drop_nodes`);
- adds one bridge node at each gate (`bridge_gate`, `GATE_SIDES`), a quad between the side where A's graph ends and a
  side of the neighbor's: B's at x -12.4 (B reaches past its gate), C's between the pillars (x 3.32 to 3.42), with an
  edge each way. A first bridge to C's node along the south pillar, and C's nodes of the passage kept beside it, left
  the companion pressed against that pillar or wavering in the passage.

Checked in game (wait until the companion is near, walk with `tools/walkto.py`, then read both characters, slots 0 and
1 of `players`): A to B, deeper into B
and back, A to C, deeper into C and back; the companion ends 0.4 to 0.9 behind the player each time. The walkers of
the rooms keep to their own area, as in the original.

Walkers come and go: judge a room after a minute in its place, not on one capture. Counted rather than judged by eye
(objects with the player's vtable in the game's writable memory, within 12 units of the player, after 30 s): pier 15-18
merged against 15-20 in `Hub_A`, B's plaza 21-24 against 22-25, C's hill 8-11 against 8-10. The merged level keeps
more characters alive in all (the other zones' rooms: 24 to 35), not fewer around the player.

**Level settings (`hub_x.txt`)**: `character "<type>" resident` lines load a character type with the level. C lists
the shark, the fisherman of the far island and the 21 bottle ships of its minikit shelf; `level_settings()` adds them
to A's file with B's and C's `animset` and `surface` lines.

**Sounds and lights** (`merge_placed`): A's `hub_a_audio.led` gets B's 13 and C's 12 placed sounds (birds, gulls,
wind in the trees, water lapping, C's `Sea_Lp`), B's lowered by 0.14. The night level has no `_audio.led` in any zone.
`hub_a_lighting.led` (day) and `hub_a_freeplay_lighting.led` (night) get B's lights but its sun: the lamps of its two
rooms and the sun of each room, kept to the room by its shadow box (`Bounding Box 1`). A's sun lights the rest, C only
has a sun. Post effects (bloom, fog, exposure: 40 to 300 units wide; bloom and exposure hold the same values in the
three zones, the fog differs by its lower colour, height and multiplier: [lights.md](lights.md)) stay A's.
`tools/led.py` reads these files since 2026-12-19: an object whose class has a `Params` chunk starts with a `PRM`
chunk (a light's name), kept as it is, and a field whose flags have the top bit is a base class whose fields follow
inline (`Placeable`: attributes, name, platform, matrix, layer). Every hub `.led` but `hub_x.led` reads and writes back
byte for byte. C's `Placeable` has another number in its editor data for `Attributes` (12 against 8), the fields are
the same: classes are compared by their fields.

**B's two rooms.** The extras bar and the film room are inside `Hub_B`'s scene, far west of its plaza (x -80 to
-41.5, z -8 to 7, `B_ROOMS`), outside B's area: the merge cut their floor and their walls, and a player who went
through `DootToExtras` or `DoorToClips` (doors inside the level, no target) fell and came back to the pier. Their
ground and their 156 walking-graph nodes stay now, and `src/seamless.h` draws B whole and A and C not at all while a
player stands in that box (log `seam: B's rooms entered`): inside, the rooms look as in the original, windows
included. Checked 2026-12-19, by day: both doors in from the plaza, the companion follows, the bar's door back out.

**Critters** (`merge_crawlies`): `hub_a.led` gets B's 3 bat splines and spawners and C's 10 splines, 16 spawners
(gulls around the tower and the dock, crabs, fish, bats) and 2 placement planes; `hub_a_freeplay.led` gets B's night
bats (C's night file has none). Their scene resource is left out: A's level loads B's and C's scenes already. A spline
knot holds its position and both handles twice, as fields and in its `PRM` (9 floats after the 12-byte header): both
go down with B. Names A already has take `_B` or `_C`, and so does the spline a spawner names (`Crawly Spline Name`);
no script names a spawner. The render object (0 crab, 27 fish, 30 gull, 33 bat) is a critter type that the three zones
number the same, whatever collections their `legosets.txt` load. Checked 2026-12-19: gulls over C's tower and fish at
its foot, missing before. `tools/led.py` reads `hub_x.led` too since the same day (a component named as its class,
`SceneResource`, made the writer put its class number in the wrong place): 701 of the game's 787 `.led` files read and
write back byte for byte.

**Ships are creatures that walk.** The galleon of room `#Galleon` (C) spawns at (42.6, -0.17, 22.6) and walks to
(-30, -0.17, 26.9) with `GoToLocator walk`; A's ground has a flat lane at -0.17 out there (its faces beyond z 20,
which `cut_ground` keeps), B's and C's only their deep floor at -0.99.

A board of the pier (film boards, level map) opens when the player is put next to it with `game.py tp`, and stays
open in every later capture: keep test points away from them, and look at each capture.

## Coming back to the harbor

- **The game arrives through the door that leads back.** Leaving `Hub_D` (the custom character room) by its door to
  `Hub_B`, the player appears in `Hub_B` at B's door to `Hub_D`. The doors of `hub_d`, `hub_sunrise` and `hub_sunset`
  that led to `Hub_B` / `Hub_B_Freeplay` now lead to `Hub_A` / `Hub_A_Freeplay` (`retarget_doors`: the names have the
  same length, replaced inside the `Door` section), and B's own door to `Hub_D`, now in A's `.giz`, is the arrival
  point: checked in game, the player comes out in front of the hut at (-34.4, 2.1, 4.9), in the merged harbor.
  `door_list()` gives each door's name and positions. A door can be several steps up: the player must walk into it.
- **Nothing else leads to `Hub_B` or `Hub_C`**: of the game's 153 `.giz`, only those three and the harbor's own name
  them. The levels end with `status_exit_level "Hub_A"`.
- **The old `Hub_B` and `Hub_C` levels stay**, for a save made there. They get `no_background_levels` too: with
  `Hub_A`, which now holds their scenes, loaded behind them, going from `Hub_B` to `Hub_A` crashed the game (at
  0x98e9ba, or in data). Their gate still leads to `Hub_A`, where the player arrives at the gate.

## The night harbor: the Freeplay levels

`Hub_A_Freeplay`, `Hub_B_Freeplay` and `Hub_C_Freeplay` are the harbor by night, not a free-play mode: the clock
rooms `Hub_Sunrise` and `Hub_Sunset` lead to one or the other. A night level has its own folder (`hub_a\freeplay\`:
main scene, lighting, AI files and scripts, settings) and shares the day level's tech files, through `common_dir` and
`common_file` of its row in `levels.txt`.

- **Only a tech `.led` loads scenes.** `SceneResource` objects added to the level's own `.led` (`hub_a.led`, next to
  `Hub_A_scene`) load nothing: the main scene is read by the level's name before that file is even looked up. And the
  tech `.led` is shared, so it cannot name B's day scene for the day and its night scene for the night.
- **So the night level gets its own tech set.** Its row in `levels.txt` gets `common_file "hub_a_nite"` (same folder;
  the name is as long as `hub_a_tech`, so it can be swapped inside a file). `night_files()` puts under that name what
  the game finds by the common name: `.dno`, `.git`, `.giz`, `.sfx`, `.txt`, `_lighting.led`, and also the tech scene
  and the camera scene (`_nxg.gsc`, `_cam_nxg.gsc`, with their `_lr` twins), which the game reads by name whatever
  the `.led` says. Without the last two the night level had no pier objects and no camera rails, and a teleport
  anywhere brought the player back to the start. The night `.led` names those copies and B's and C's night scenes.
  The ground scenes and collision are shared with the day. The patch grows by 17 MB (the tech scene's copy).
- **Characters and settings**: `merge_ai(night=True)` does for `hub_x\freeplay\` what it does for the day. A zone
  can have scripts it does not list in `script.txt` (B's night `hubsleeping`, `sleepingpiggies`): every `.scp` of the
  zone's folder that A lacks is copied.
- **In the mod**: the merged drawing is on for level 2 (`Hub_A`) and 3 (`Hub_A_Freeplay`), and the buffers of the
  Freeplay scenes are tagged like the day ones.

Checked in game: day and night, the pier, B's plaza and C's hill at the same points, with their walkers.

**Day and night are a script variable.** `CurrentDayNight` (1 at night) picks which level a door opens; `goto` does
not set it. The clock rooms do: `Hub_Sunset` sets it to 1 and brings the player to `Hub_A_Freeplay`. Leaving a story
level started at night (film board 1, then "Return to the harbor") comes back to the day `Hub_A` at the board, with
`CurrentDayNight` 0: the original does the same (checked from its own night harbor, reached through `Hub_Sunset` and
B's gate). In the original, a `goto Hub_A_Freeplay` from a loaded save closes the game (also with the DLL of `dev`,
which has no seamless code): use the clock rooms or `start level=Hub_A_Freeplay`.

## In the released mod

The drawing half lives in `src/seamless.h` and is in every build; only the `seam ...` commands, the free camera, the
file log and the two-world prototype are development code.

- **It turns itself on.** At the first device the mod hooks the game's path hash (`0x472400`, checked by signature:
  another exe is left alone). A buffer created while B's or C's scene file is read is tagged with its zone, **only
  when the level being loaded (`0xf76548`) is 2 or 3**, `Hub_A` or its night: in a game without the archive those
  files are the levels `Hub_B` and `Hub_C`, and tagging them would cut holes in the pier once back in `Hub_A`.
  The merge is on when the level played is 2 or 3 and B has tagged buffers; it is checked once a frame.
- **Without `remaster\PATCH.DAT` nothing changes**: nothing is tagged, no draw is touched. Checked in game by
  visiting the original `Hub_B` then `Hub_A`.
- **The one sea and the one floor need no file.** The DLL builds them from the game's buffers at the first frame of the
  harbor (see "Water"), so the package has nothing to add for them and `tools/check.py` has nothing more to check.
- **The archive ships with the mod.** `tools/package.py` builds `remaster\PATCH.DAT` from the installed game with
  `tools/seamless_patch.py` and puts it in the zip and the installer (52 MB, 28 MB for the whole zipped mod; 17 MB
  of it a plain copy of the pier's tech scene for the night level). Nothing to run on the player's machine; the
  uninstaller removes it with the rest of `remaster\`.

## Level logic: `<zone>_tech.git`

Five red flowers stood in C's gate in the merge and not in the original, and pushed the player into a pillar. They are
C's own gizmos (`iFLOWER_SLAM1..5`, grown where Jack's compass ends), and what hides them is C's level logic, which
the merged level did not have.

`tech\<zone>_tech.git` is the logic editor's file, in text: `GitOptions { }`, then boxes. A `FlowBox { }` has a
`BoxID` (from 0), `Parent <box> <slot>` and `Child <box>` lines, a `Name`, then its gizmos (`Gizmo { Type "Blowup"
Name "iFlower1_Bl1" [StartInvisible] }`), actions (`SetGizmoVisibility "name=..." "TRUE"`, `SetAIMessage`,
`PlayObstacle`, `TurnOnFlowBox "name=<box name>"`) and conditions. A `Collapse { }` is an editor group, numbered from
-1 down. `merge_git()` appends B's and C's boxes with their numbers moved past A's (617 boxes and 86 groups in all),
gives their gizmos the names the gizmo merge gave them (`merge_giz` returns the renames), and suffixes a box name
already in use along with the `TurnOnFlowBox` lines of its zone.

Checked in game: the flowers are hidden again, C's and B's points match the original.

Walked after that, both ways: pier to B's plaza through the gate (opening around z -3.9, between two pillars), back,
along the pier to C's hill (opening z -3.8 to -4.4) and back. The stops met on the way were the pillars and A's own
large crate on the pier at (1.3, -3.7), as in the original.

## What a level looks up

`seam file` lines in the log (development build) list every harbor file the game looks up, in order. For `Hub_A`,
besides the scenes: `hub.txt` and every zone's `.txt`, `script/hub.sf`, `legosets.txt`, `compass.txt`; then for the zone
(`hub_a\hub_a`) and its tech folder (`hub_a\tech\hub_a_tech`) the same list of `.por`, `.led`, `_audio.led`, `_flow.led`,
`_physics.led`, `_lighting.led`, `_ai.led`, `_ai_graph.led`, `_anim.led`, `_instance.led`, `__ptl.led`, `_giz.led`;
`tech.ptl`, `tech.par`, `vfx_placed.cfg`; `hub_a.giz` then `tech\hub_a_tech.giz`; `spellitcontrollers.txt`; the AI
(`ai\script.txt`, `.sf` and `.scp` files, `ai.pak`, `hub\ai\ai.pak`); `tech\hub_a_tech.git`, `.sfx`. Most of these do not
exist and are skipped. Not merged yet, per zone B and C:

| What | Files | Plan |
|---|---|---|
| placed objects | `hub_b.led`, `tech\*_anim.led`, `_flow.led` | append their objects to A's (`tools/led.py`), adding class definitions A lacks; `_lighting.led`, `_audio.led`, `_ai.led` merged |
| characters and their paths | `hub_b_ai.led`, `hub_b_ai_graph.led`, `ai\*.scp`, `ai\script.txt` | merged (see "AI") |
| gizmos | `tech\hub_b_tech.giz`: obstacles, blowups, spell-it, ledges, teleport, ladders, pickups, doors | merge section by section (each: u32 name length, name, u32 size, payload starting with version and count) |
| level logic | `tech\hub_b_tech.git` | merged (see "Level logic") |
| settings | `tech\hub_b_tech.txt` (B's cannons, C's spyglass), `legosets.txt`, `spellitcontrollers.txt`: and `hub_b.txt`, `hub_c.txt` (residents, surfaces) | merged |

B and C have their geometry, ground, camera, dyno objects (`*_tech.dno`), gizmos, cannons, spyglass and characters.

## Finding what is wrong

Everything below runs on an isolated copy of the game (`GAME=<folder>`, renamed exe, separate saves) with a
development build: the `seam` commands do not exist in the released DLL.

**Tools** (`tools/seamless/`, each says its arguments in its first lines):

| Tool | What for |
|---|---|
| `loop.sh [nobuild]` | rebuild `PATCH.DAT` (and the DLL), start with the virtual pad, load the saved game |
| `orig.sh [level]` | the same copy without the archive: the original zones, to compare |
| `pts.sh <prefix> a b c` + `grid.py` | nine game-camera captures at fixed points, before / after: the regression check |
| `view.sh` | one free-camera capture from a given pose |
| `gates.sh <prefix>` | the gates, C's rock and sea, south of B's gate, from above: run merged and with `orig.sh` |
| `sheet.py`, `diff.py` | images side by side; pixels that differ, in red |
| `zfight.sh`, `flicker.py` | surfaces fighting for depth or cracks along a cut; frames that flicker (`seam film <n>`) |
| `tagwalk.py` | whether Y takes over a character at a spot (no-tag areas) |
| `crowd.py` | characters alive and near the player (walker counts against the original) |

Also: `tools/game.py` (start, load, tp, goto, press, shot, vars), `tools/walkto.py` (walks the virtual pad to
waypoints), `tools/dat.py` (the game's files), `tools/led.py` (reads and rewrites `.led`), `tools/re/live.py`
(memory).

**Live commands** (`bash tools/dev.sh cmd "<command>"`, or `remaster/cmd.txt`): `seam cam x y z yaw pitch` / `seam cam
off` (free camera), `seam hide <tag>` (100-102 the scenes of A, B, C; 201, 202 the tech scenes of B, C; 2-7 the level
numbers), `seam noclip <zone> 1` (a zone drawn uncut), `seam sea <zone>` (one zone's sea everywhere), `seam area
<1|2|3> a c d ...` (move a cut, live), `seam overlap <d>`, `seam lift <zone> <dy>`, `seam why` (the next frame's cut
draws in the log), `seam film <n>` (n frames to `remaster/shots`), `cache <hash>` (stop drawing one shader).

**Method, as it worked every time.**
1. Reproduce with the game's camera, where Bastien saw it. Read the camera's pose (`camera` in
   `docs/memory/symbols.tsv`: position at +0xf0, point looked at +0x130) to reuse it with `seam cam`.
2. Same pose on the original zone (`orig.sh`, then `goto Hub_B` / `Hub_C`): is it ours or the game's? The original
   level of the pier never shows the other zones for real (only a rough copy), so "not in the original" often means
   "never seen in the original", like the fort's rock cut into an arch.
3. `seam hide <tag>` one family at a time: which scene draws the fault. Then `seam noclip`, `seam sea`, `seam area` to
   try a fix live before writing it.
4. A flicker: `zfight.sh` (still camera, two poses 1 mm apart), `seam film` + `flicker.py`.
5. Before committing: `pts.sh` + `grid.py` against the last good run, day and night.

**Traps met.**
- `goto` does not set the time of day (`CurrentDayNight`): reach the night through `Hub_Sunset`. In the original a
  `goto Hub_A_Freeplay` from a loaded save closes the game.
- `game.py tp` can leave the player under the pier or stuck, with the companion far away: walk (`walkto.py`) for
  anything involving the companion or the ground.
- A real controller masks the virtual pad: tests run with `pads=0 pad=1`; `game.py load` cannot get past the title
  screen with `pads=1`. Give the game back to Bastien with `game.py start level= pads=1 pad=0`.
- The log must start with `separate saves` before any save.

## Doing it again

What the harbor taught, in the order to do it for another set of zones (another hub, or two levels to join):

1. **Look up what each level loads** (`seam file` in the log, [What a level looks up](#what-a-level-looks-up)).
   Every file is replaced through `remaster/PATCH.DAT` (`tools/patchdat.py`), never in `GAME*.DAT`.
2. **Scenes**: list the neighbors' scenes, tech scenes and ground scenes in the host level's tech `.led`; set
   `no_background_levels` in `levels.txt` or the game streams the neighbor a second time and crashes.
3. **Ground**: cut each zone's collision (`*_tech_terr.dno`) to its area, with a margin, and remove each zone's
   invisible walls outside it; at each gate check the two grounds meet (a 17 cm slab had to become a slope).
4. **Heights**: measure each zone against the host (B was 0.12-0.16 too high) and lower it everywhere: ground and
   camera rails in the data, drawing in the DLL, placed things (`merge_placed`, `merge_crawlies`) and AI by the same dy.
5. **Doors**: lift only the trigger of the doors between merged zones (moving the whole door moved the arrival point
   and the player fell); retarget the doors of other levels that led to a merged zone.
6. **Logic**: gizmos (`.giz`), level logic (`.git`), camera rails (renumbered), `legosets.txt`, the zone `.txt` lines.
7. **AI**: merge `*_ai.led` with suffixed colliding names, the walking graphs (drop the stand-in nodes, bridge the
   gates), the text scripts. Drop what a zone placed outside itself: stand-ins, and `NoTagArea`s at its gates.
8. **Far-away rooms**: a zone can model rooms far from its area (B's bar and film room near x -50 and -74). Keep
   their ground, walls, nodes and drawing, or the door drops the player into the void.
9. **Sounds, lights, critters**: `.led` files round-trip byte for byte with `tools/led.py` (701 of 787); merge the
   placed objects, not the scene resources.
10. **Night or other variants**: a level row has one tech set; a variant needs its own copy (`common_file`).
11. **Drawing** (`src/seamless.h`): each zone inside its area, the host outside. A convex area is an intersection of
    planes (B), a union works too (C). Overlap 0.15 on the ground (no cracks), none on water; water may need its own
    area; a placed object is drawn whole by where its mesh's middle stands, never cut.
12. **Check list in game**: every door both ways, day and night; the companion through each gate; rooms; walker
    counts (`crowd.py`); taking over characters (`tagwalk.py`); story levels entered and left; water seen from the
    host's pier; flicker along each cut; `pts.sh` for regressions.
13. **Ship**: `tools/package.py` builds the archive from the installed game and puts it in the zip and installer.

## Prototype: two worlds drawn together

Before the merge, a development prototype (`src/seamless.h`, dev builds only) drew the neighbor zone in place:

- the game keeps two worlds; in `Hub_A` the second already holds `Hub_B` (loaded in the background) or `Hub_C`;
- adding that world's scene to the list of drawn scenes (`[0xf67a14]+0x10`, `0x66cf90` adds, `0x66ac70` removes)
  draws it; its scene must stay out of the game's update, or walking through a door crashes the game at `0x62df58`:
  clear its `+0x31` and set `+0x14` on each of its 256 parts (`+0x44`);
- `Hub_A` holds stand-ins of B's and C's shores: each zone is cut to its own ground with clip planes, B and C inside a
  convex area, A outside it, in several passes;
- the driver takes new clip planes only when a vertex shader is bound: bind the current one again before each pass and
  after the last one, otherwise the planes of the previous draw stay;
- buffers are tagged with the level being loaded (`0xf76548`) when created; characters loaded with A keep A's tag, so
  their faces got cut while standing in B: a limit of tagging by buffer.

It showed the zones fit together, but the logic still changes level at each door, with a fade (`fadetype_areachange
blackcrossfade` in `stuff/game.txt`) and a camera reset. Kept as a tool to compare.
