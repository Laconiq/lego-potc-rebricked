# The collectibles of the levels

Where each ship in a bottle, compass treasure, red hat and gold brick is, and how the game's files and save store
it. `python -B tools/collectibles.py table extracted/levels` writes the tables; `list` prints the totals against the
game's own counts. Run `tools/level_tables.py` and `tools/logic.py` first: the positions and the `waits_for` column
come from their tables ([level-files.md](level-files.md), [logic.md](logic.md)).

Marks: **code** (read in the exe, addresses of the Steam version, names in
[memory/symbols.tsv](memory/symbols.tsv)), **files** (read in the game's files), **inferred**.

## Totals

| Kind | Found in the files | Places | The game's count ([save.md](save.md)) |
|---|---|---|---|
| Ship in a bottle | 200, ten per story area | 289 pickups | 200 |
| Compass treasure | 160, eight per story area | 160 trails (and 16 the game does not count) | 160 |
| Red hat | 20, all in the harbor | 20 pickups | 20 |
| Gold brick | 85 | 4 pickups, 81 given by the game | 85 |

Every total agrees with the game's. Checked on a copy of the 100% save: its level records hold 200 hashes of ships
in a bottle, and each of the 200 ships of the table has exactly one of its places among them.

Not in the tables: one ship pickup and one gold brick pickup of `levels/builder/buildercore`, and the sample pickups
of `levels/builder/builderdefault` (one per letter, a red hat and a gold brick among them). They are shared sets of
the builder, not levels of an area. (files)

## The tables

`collectibles.tsv`, one row per place a collectible can be taken (570 rows):

| Column | Content |
|---|---|
| `kind` | `ship_in_bottle`, `compass_treasure`, `red_hat`, `gold_brick` |
| `film`, `area`, `level`, `zone` | the film (1 to 4, from `episodes.txt`; empty for the harbor and The Ride), the area's file name (`areas.txt`), the level (`levels.txt`) and the part of its name after the area's (`a`, `b`...) |
| `number` | ships: 1 to 10 in the area, shared by the pickups of one supercounter. Trails: 1 to 8, the order of `compass.txt`. Red hats: the place of the hat among the 20 variables the save keeps. Gold bricks: 1 to 85, an order of this table only |
| `name` | the pickup's name, the trail's name, or for a gold brick the rule that gives it |
| `alternatives` | for a ship of a supercounter: which one, and how many pickups share the ship |
| `counts` | `yes` when the game's totals count it; `no` for the trails of the harbor and of The Ride |
| `x`, `y`, `z` | the pickup's place, or the place of a trail's last waypoint |
| `holder` | the gizmo: `GizmoPickup <name>`, or the waypoint's `ComplexGizmo` with its template |
| `drawn_at` | ships: the gizmo a supercounter draws its counter at, the object the pickup rides, or the object of a `specialminikit` line. Trails: the waypoints before the last |
| `icon` | a trail's icon (a scene of `levels/compassicons/`) |
| `starts` | `hidden` when the pickup's flag `0x1` is set, `shown` otherwise |
| `needs` | what the files say in so many words: see each kind |
| `waits_for` | what the level's logic waits for before it shows the pickup, completes the trail or sets the hat's variable (`logic_chains.tsv`); several chains are separated by ` \| ` |
| `file` | the `.giz` the gizmo is in |

`collectible_totals.tsv`: one row per `scope` (`level`, `area`, `film`, `game`) and kind, with `count` (collectibles),
`places` (rows of the first table) and, for the game rows, `game_count`. A ship whose supercounter spans several
levels is counted under the level `several`.

### What `needs` does not say

The files name a need in so many words only for compass trails (`FreePlay` and the three other keywords below). No
pickup record, supercounter or logic box of a ship, a hat or a gold brick says "free play" or names an ability: the
box flags `NotStoryMode` and `NotFreeplay` ([logic.md](logic.md)) are on none of the boxes that hold these pickups.
What a ship needs is in what its `waits_for` gizmos need (a dig spot, a silver object, a strength handle), which is
not worked out here.

## Ships in a bottle

- **A ship is a `GizmoPickup` record of letter `m`** in the level's `_tech.giz` ([level-files.md](level-files.md)).
  (files) The letter is looked up in the table of pickup kinds (`pickups.kinds`), whose header keeps the number of
  the kind that is the minikit at `+0xb`, the red hat at `+0xd` and the gold brick at `+0xf`. (code, `0x7727f8`,
  `0x7728bc`, `0x772949`) The table itself is built at run time and was not read: that `m`, `r` and `G` are those
  three kinds is inferred from the names and counts of the records.
- **The save keeps a hash of the pickup's name.** A level's record holds up to ten u32 and their count
  ([save.md](save.md#one-level-0x34-bytes)). When a level loads, each minikit pickup is marked as taken (bit `0x20`
  of its `+0xac`) when the hash of its name is among those of the level's record. (code, `0x772824`) The hash is
  `names.hash` (`0x46bab0`): start at `0x1505`; for each character, upper case, `hash * 0x4f + character`; then the
  same with a space for each missing character up to the next length among 4, 8, 12, 16, then every 8 up to 128.
  (code) `m_pup` gives `0xa2414c7c`, the value most levels of the 100% save hold. Where the hash is written when the
  pickup is taken was not read.
- **A supercounter makes one ship out of several pickups.** The area's text file
  (`levels/<film>/<area>/<area>.txt`) holds blocks:

  ```
  supercounter_start
  pickup "MK_SKEL1" in_level "1-1PortRoyal_B" draw_at_gizmo "spell_SKEL"
  pickup "MK_SKEL2" in_level "1-1PortRoyal_B" draw_at_gizmo "spell_SKEL1"
  colour 255 255 255
  supercounter_end
  ```

  The reader is `supercounter.read` (`0x865060`): `pickup` with `in_level`, `in_area`, `draw_at_gizmo` or
  `character`, then `colour`, `all_together`, `no_save`; 25 pickups at most, `0x54` bytes each (name at `+0`, level
  number at `+0x40`) in a record of `0x840` (count at `+0x834`). (code) The game's files use `pickup`, `in_level`,
  `draw_at_gizmo` and `colour` only: 25 supercounters, 117 pickups. (files)
  At load, a minikit pickup that belongs to a supercounter is also marked as taken when **any** pickup of that
  supercounter has its hash in its own level's record (`supercounter.done`, `0x866190`). (code) So the pickups of
  one supercounter are one ship, taken once, at whichever of its places the player finished the count: 289 pickups,
  200 ships. That each task of the count shows the counter at its `draw_at_gizmo` and that the last one shows the
  pickup is inferred from the logic (each pickup waits for its own task) and from the save (one hash per
  supercounter).
- Two supercounters are not what they seem. The second of `2-2Upriver` counts three gold stud pickups (`g_Croc1` to
  `3`, letter `g`): no ship. `MK_GF_pup` of `4-2QueenAnn_B` is named twice in its supercounter, drawn at two
  gizmos. (files)
- A supercounter can span levels: the clams of `3-3DutchmanEscape` (A, B, C), the clams and the barrels of
  `3-5Maelstrom` (A, B, D), the silver objects of `4-5Fountain` (B, D). (files)
- **`specialminikit`** in a level's own text file draws a pickup on a scene object
  (`specialminikit at_object "Cage" pickup "MK_CAGE" draw_at_start draw_while_animating draw_at_end`, the only one,
  in `3-2Locker_C`); its reader is at `0x6c0040`. (code for the keywords, files for the use)
- **Ten per area, and what the ten build.** An area's record counts its ships at `+0x07`; the ten give 3 points and a
  gold brick ([save.md](save.md)). An area counts when its block of `areas.txt` has `minikit "<model>"` (flag `0x10`
  at `+0xc0`, `0x6acb93`), the model being the ship the ten build (`Minikit_JollyMon` for Port Royal). (code) The 20
  story areas have it; the harbor and The Ride do not. (files)

## Compass treasures

- **A treasure is a trail of the area's `compass.txt`** (`levels/<film>/<area>/compass.txt`, opened by
  `compass.read`, `0x80b900`):

  ```
  Trail_Start
  name "FindTheSausage"
  icon "Icon_po8_Weiner"
  level "1-1PortRoyal_A"
  waypoint "iCompassNULL_Sausage"
  CheckRouteAvailability
  Trail_End
  ```

  The reader of a block is `compass.trail` (`0x80f060`): `name` (`+0xc`), `icon` (`+0x10`), `level` (`+0x14`),
  `waypoint` (one more each time), `off_at_start` (clears `+0x3a`), `only_in_current_level` (`+0x25`),
  `CheckRouteAvailability` (`+0x27`), `FreePlay` (`+0x28`). (code) What the game does with these four bytes was not
  read; the `needs` column words them from the keywords and from the studio's own comment in the file
  ("will show as unavailable in other levels"). (inferred)
- A waypoint is a gizmo of the level by name: for 168 of the 176 trails the last one is a `ComplexGizmo` placed from
  a shared template (`CompassNULL_END`, `CompassWind_END`; `gizmo_instances.tsv`), for the 8 others the gizmo the
  treasure is itself (a `GizItem`, a `GizDig`, a `Blowup`, a `GizSwitch`, a `Teleport`). The last waypoint is where
  the X is: the row's position. (files;
  that the last one is the treasure is the studio's comment in `hub/compass.txt`: "which level the x marks the spot
  is in", "the name of the compass gizmo")
- The file can start with a `LevelLinks_Start` block (`Link A B 2Jail`): the doors the trail follows from one level
  of the area to another (reader `0x80c990`); ten areas have one. Not laid out in the tables.
- **The save keeps one bit per trail** in the area's record (`+0x0e`), eight at most; each is a point, and the eight
  of an area a gold brick. (code, [save.md](save.md)) That the bit's number is the trail's place in the file is
  inferred: the tables number the trails in that order.
- **Which areas count.** The game's total adds eight treasures and a gold brick for each area with bit `0x40` at
  `+0x51f` (`0x89c413`). (code) What sets that bit was not found. Every area has a `compass.txt` with eight trails
  (176 trails); the game's count of 160 fits the 20 story areas, and the harbor is left out of every total
  (`hub_area`, `no_completion_points`). The tables count the areas that have `minikit`: that this is the rule for
  The Ride is inferred from the total.
- **What completes a trail.** 83 of the 160 trails are completed by an action of the level's logic,
  `SetCompassTrailComplete "name=<trail>"` (the `waits_for` column gives what it waits for); `ActivateCompassTrail`
  turns a trail on and off and `SetCompassWaypointComplete` passes one waypoint ([logic.md](logic.md)). The 77
  others have no such action: most likely the game completes them when the last waypoint is reached. (files for the
  actions, inferred for the rest)
- The 14 trails with `FreePlay` are in `needs` as "free play"; 5 have `CheckRouteAvailability`, one
  `only_in_current_level`, one `off_at_start`. (files)

## Red hats

- **A red hat is a `GizmoPickup` of letter `r`** in a level of the harbor: 6 in `Hub_A`, 7 in `Hub_B`, 5 in `Hub_C`,
  2 in `Hub_D`. (files) Its name is one of the 20 variables the save keeps (`vars.saved_names`,
  `Cheat_scorex2` = `cheat_scorex2`). (code for the list; the match by name is seen for all 20)
- **Two things are saved**: the variable (0 nothing done, 1 the task is done and the hat is there, 2 and 3 set by
  the harbor's logic once it is taken; a byte each, [save.md](save.md)) and the "found" bit of the hat, which shows
  it in the shop and gives 2 points; buying it gives 1 more. (code for the bits, files for the values the logic
  sets)
- At load a red hat pickup is marked as already found (bit `0x40` of `+0xac`) when the hat of its number (`+0xda`)
  is shown in the shop (`hats.is_shown`), or, for a pickup without a number, when the area's or the level's record
  has its hat bit. (code, `0x7728bc`) No hat of the game uses the second way (those bits are clear in the 100%
  save).
- **What a hat needs** is the harbor's logic: the action `SetAIMessage Name=<variable> Val=1` and what it waits for
  (`waits_for`), then the pickup is shown while the variable is 1. (files)

## Gold bricks

The game's 85 ([save.md](save.md), built at `points.total_build`, `0x89c1c0`):

| Rule | Bricks | Stored as |
|---|---|---|
| Area completed: every kept area but the harbor | 21 | area record `+0x0a` bit `0x20` |
| True pirate: areas with `true_hero` (flag `0x80000000`) | 20 | area record `+0x04`, `+0x05` |
| All ten ships in a bottle: areas with `minikit` | 20 | area record `+0x09` bit `0x01` |
| All eight compass treasures | 20 | area record `+0x0e` |
| Gold brick of a harbor level | 4 | level record `+0x2b` bit `0x20` |

The first four are given by the game when the rule is met: they have no gizmo and no place, and their rows have none.
(code)

**The four of the harbor are pickups**: `GizmoPickup` records of letter `G` named `Hub_A`, `Hub_B`, `Hub_C` and
`Hub_D`, all four in `Hub_C` (the row of four at x 11.9 to 20.1). (files)

- Taking one sets bit `0x20` of a level's record (`pickups.take_gold`, `0x72abe0`), and at load the pickup is marked
  as taken (bit `0x80`) from the same bit (`0x772949`). In a level whose definition has flag `0x1000000` at `+0x88`,
  and when the byte at `0xf6d188` is set, the level is not the one being played but **the one the pickup is named
  after** (`level.find` on the pickup's name). (code) Which keyword of `levels.txt` sets that flag was not read; the
  names of the four pickups say the harbor uses it. (inferred)
- The four levels have `has_goldbrick` in `levels.txt`: the total counts 2 points and a brick for each. (code)
- **What each needs**: the logic of `Hub_C` shows `Hub_A` when the message `MiniKitComplete1` is 1, and so on up to
  `Hub_D` and `MiniKitComplete4`. (files) The game sets `MiniKitComplete<n>` to 1 when the five areas of film `n`
  (the areas named `<n>-1` to `<n>-5`) have 50 ships in a bottle found between them (`0x41cfe8`). (code) So each
  harbor gold brick is the reward of a film's fifty ships.

## Not read yet

- The table of pickup kinds (which letter is which kind, built at run time) and where a ship's hash is written.
- What sets the area bit that makes its compass treasures count, and what the four flags of a trail do.
- The pickup flags `0x2`, `0x4` and `0x20` ([level-files.md](level-files.md)).
- The abilities a collectible needs: they are those of the gizmos its logic waits for.
- The `LevelLinks` of `compass.txt`.
