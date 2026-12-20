# A fifth film: what the game allows

Findings of the probe for #167 (Dead Men Tell No Tales as a fifth film), 2026-12-20. Data only, no decision. New 3D
models are tracked in #168 and its sub-issues (#169 to #177). Marks: **verified** (read in the exe or the archives, or
run), **guess**. Throwaway scripts and dumps: `build/167-*/` (not committed).

Decided by Bastien: the fifth film **counts in the completion percentage**. 100% requires finishing it, and everything
it adds must stay reachable from a save finished before it existed (AGENTS.md, Completion).

## Summary

| Question | Answer |
|---|---|
| Can the text tables hold a fifth film? | Yes: up to 8 films, 72 areas, 600 levels (verified) |
| Can the save hold it? | Yes, without a format change: 600 level and 72 area slots, 467 and 22 used (verified) |
| Does it count in 100% by itself? | Probably: totals are computed from the tables at startup (verified), not tested with a new area |
| Can the harbor show a fifth film board? | Not from data: the board code is written for 4 films of 5 levels, and the board is geometry in the harbor's tech scene (verified) |
| Can new scenery be built? | Not yet: scenes and collision are edited in place only (#168) |
| Can a level be made from existing scenery? | Yes for a whole existing level reused as is; mixing scenes costs harbor-sized work (guess, by analogy) |

## Tables: `episodes.txt`, `areas.txt`, `levels.txt`

Loader at `0x942421`: `levels.txt` with a maximum of 600 rows (parser `0x7f4740`, count `0xf79178`), `areas.txt` 72
(`0x6ac280`, `0xf6b1dc`), `episodes.txt` 8 (`0x814b00`, `0xf7aef4`, count `0xf7aef8`). Each parser builds a list, stops
at its maximum and compacts it to an array. No 4, 20, 22 or 467 in the parsers (verified).

**`episodes.txt`** (41 lines): one `episode_start` ... `episode_end` block per film. Keywords: `name` (hash at +0),
`text` / `text_char` (+4), `area "<file>"` up to 12 (u16 at +8+2i, matched on the area's `file`), `hero_episode`,
`villain_episode` (bits at +0x23), `intro_area` (+0x68), `finishstory_level` and `postcredits_level` (u16 at +0x6c,
+0x6e). Record 0x70 bytes; +0x22 film index, +0x20 area count. The film-to-area link exists only here.

```
episode_start
name EPISODE1
area "1-1PortRoyal" ;"PortRoyal"
area "1-2Tortuga" ;"Tortuga"
area "1-3PearlvInter" ;"The Black pearl Attacks"
area "1-4JacksIsland" ;"Black Sam's Spit"
area "1-5IslaDeMuerta" ;"Isla De Muerta"
finishstory_level "1-MainOutro"
postcredits_level "1-PostCredits"
episode_end
```

**`areas.txt`** (575 lines, 38 blocks): record 0x1458 bytes. `dir` (+0), `file` (+0x40), `level "<file>"` up to 45
(u16 at +0x60, modifiers `sub_area`, `guest`, `bonus_level`), flags at +0xc0: `bonus_area` 4, `minikit` 0x10,
`test_area` 0x20, `hub_area` 0x40, `no_completion_points` 0x2000; `episode_ending` sets +0x51f bit 0x10; index at +0xf0.
An area is dropped when it has no `dir`, no `file`, no level that resolves, or `test_area`: 22 are kept, HUB = 0, the
20 story areas 1 to 20, THERIDE = 21. A story area (all 20 follow it):

```
area_start
name PORTROYAL
dir "1-TheBlackPearl\1-1PortRoyal"
file "1-1PortRoyal"
level ... (11 lines)
minikit "Minikit_JollyMon"
true_hero
has_chooser
story_coins 100000
freeplay_coins 120000
area_end
```

**`levels.txt`**: 481 `level_start` rows, 14 `test_level` dropped, 467 kept (= `levels.count`). A level's number is its
position among kept rows. Playable sub-levels have no keyword; each `_Status` row chains with `status_continue_to_level`
and `status_exit_level`.

**Rows must be appended**, never inserted: the save indexes levels and areas by number. Areas can also come from
`levels\LEVELSTXT.pak` when the flag at `0xe5927c` is set; the dev DLL hides that pak only with `[dev] level=`. Whether
a `PATCH.DAT` table wins over the pak in the released mod is a guess (the seamless harbor's `levels.txt` change works).

A fifth film needs: an `EPISODE5` block, 5 areas appended after THERIDE (22 to 26), their level rows appended (467 on),
`finishstory_level` and `postcredits_level` rows, text IDs in every language, `collection.txt` `area_complete` rows
(92 rows, areas by file name).

## Save and completion

Verified on copies of the 100% save; the save itself was not touched.

- File: 315,448 bytes. Header `0x2028` (`HMGR`, version 1, UTF-16 strings), then blocks of `0xdd50` (five full
  identical copies, a sixth cut short). Block: u32 1, float percentage shown on the load screen, 8 unknown bytes
  (not CRC32, FNV, MD5 or a byte sum), then the save block.
- In memory the save block has a fixed size `0xb140` (`0x89bd52`). Levels at +0x18 (600 slots of 0x34), areas at
  +0x79f8 (72 slots of 0x14), a table at +0x7f98 (0xe0 bytes, probably 8 film records of 0x1c), progress at +0x80a8,
  characters at +0xad58. In the 100% save, level slots 467 to 598 and area slots 22 to 71 are zero.
- Totals are built at startup (`0x89c1c0`): `points.total` (`0xf776cc`) adds weights over roster, areas, levels, hats
  and minikits; `bricks.total` (`0xf776e4`) one per category that gives a gold brick. Default weights (`0x89c1e6`):
  story 6, character 1, true pirate 2. Areas with flag bits `0x62` or `0x2000` are skipped. A story area counts its
  story, true pirate, 10 ships in a bottle and compass treasures. The 23 characters already added raised the points
  total from 497 to 520.
- **A fifth-film area written like a story area should add its points and gold bricks by itself** (guess, to measure
  in game; avoid `no_completion_points`).
- `points.add` caps points at the total, the brick count is capped at `bricks.total`: the pause menu never shows more
  than 100%. A 100% save shows less after the change (recount at load) until the new content is done; the load screen
  keeps its stored 100.0 until the next save. The "total reached" bits at +0x80ab stay set; recount clears only
  +0x80a8, +0x80aa, +0x80b0 and +0x80b1.
- The callbacks called when a total is reached (`0xf77728`, `0xf77730`) are both an empty `ret` (`0x7e5ed0`) in a live
  image, and the exe has no "steam" or "achievement" string. Whether reaching a total unlocks a Steam achievement is
  unverified.
- No load-time size or version check was found beyond the header (guess).

## The harbor's film boards

A board is a `Door` record of `hub_a_tech.giz` (`Film1_Door` to `Film4_Door`, empty target; layout in
[seamless-harbor.md](seamless-harbor.md#walking-between-the-zones)), plus `FilmNMap_Ob` and `FilmNStats` gizmos,
`FaceGizmo name="FilmNMap_Ob"` lines in `hub_a/ai/party.scp`, `playercontrol.scp` and their Freeplay copies, and
`Map_FilmN_LevelMIcon` entries in `hub_b_tech.giz` and `hub_c_tech.giz`. The board itself is geometry in
`hub_a_tech_nxg.gsc`: `Map_Film1..4`, `Map_FilmN_Level1..5`, `MapSpline_Film1..4`, `MapPointer`, the
`Flim{N}Level{M}Set{k}` pieces, textures `hub_maps/{black_pearl, dead_man's_chest, world's_end, on_stranger_tides}`.
Hub_A's `level.scp` places one ship per board (`CreateCreatures ... type=Black_Pearl` ...).

Places in the exe written for 4 films (verified):

| Address | What |
|---|---|
| `0xc8e180` (pointer pushed at `0x449941`) | static table of the 20 story areas and `Bonus`, rows of 0x4c, ended by a null row |
| `0xc8e808` (`0x44994d`) | 4 film stats rows `{0x10000+i, "Film{i+1}Stats"}`, ended by 0xffff |
| `0x955ed5` | boards registered in `0xe27348[4]`: a fifth is ignored |
| `0xe272c0` | `Map_Film1..4` to `Hub_A`, four entries of 0x18 |
| `0x955d3e`-`0x955e4e` | each board loops over exactly 5 levels |
| `0x9574a3` | jump table of 4 cases, `Film1SnapLoc` to `Film4SnapLoc` |
| `0x4314ea` | coming back to the harbor at `Film%i_Door` only for a film index under 4 |
| `0x955680`, `0x955f10` | a board's film number is the last character of its object name (1 to 9) |

Only `EPISODE2..4_UNLOCKED` exist as strings. The bonus board 5 in Hub_C has no door; its map uses
`Map_Film%i_Level%iIcon_Ob` (`0x861e56`) and the scripts test `Level.StartBoard == 5`.

**So a fifth board needs DLL patches at these places** (copy the tables, widen the tests) **and a board model**
(a new model, #172 / #176, or an existing board or the bonus board reused).

## In-game test: not run yet

`build/167-ingame/build_patch.py <out> [--start] [--no-board]` builds a `PATCH.DAT` with `EPISODE5`, an area
`SAINTMARTIN` (index 22) and a level `5-1SaintMartin_A` that reuses `1-1PortRoyal_A`, and a `Film5_Door` cloned from
`Film4_Door` 3.6 further along x. It could not run: the probe had no display (the game crashes at `0x4edc76` when the
desktop has no display mode, and `CreateDevice` fails full screen with `0x8876086c`). Run it from a session with a
display on.

`[dev] level=` direct start rewrites only the `levels.txt` read from `GAME0.DAT`, not one from `PATCH.DAT`: probably
the cause of #161 (guess).

## Scenery to reuse

Scene sizes are the enhanced-graphics `.gsc` per part, in MB (verified with `tools/dat.py`).

| Place of the film | Candidates | Missing |
|---|---|---|
| Saint Martin: town, bank robbery, guillotine | 1-1 Port Royal C (colonial harbor streets, 75), 4-1 London B/C (streets, courtyard, rooftops), Port Royal B (jail), 1-2 Tortuga | No guillotine, bank or safe model in the archives |
| British ship, Devil's Triangle | Interceptor decks (1-3 A/D), Endeavour deck (3-3 C), stormy seas and skies (2-3, 3-5) | Dark red sea and fog: sky, fog and texture work (guess) |
| Silent Mary | Flying Dutchman decks (2-3, 3-3 B, 3-5 B), hull `FLYING_DUTCHMAN` | The ribbed ruined ship: retextured Dutchman decks without a scene writer |
| Black Pearl in a bottle, Dying Gull | `commonobjects/cut_shipbottle`, the 20 `ShipsInBottles_*`, `Render_BlackPearl` | No Dying Gull; small ships exist as `Minikit_*` |
| Carina's island, the star map | 1-4 Jack's Island, 4-3 White Cap (night beach, lighthouse), 1-5 Isla de Muerta, 2-4 Isla Cruces | Star map props (map props exist: `cut_piratemap`, `cut_worldendmap`, `cut_piratelordsmap`) |
| Poseidon's tomb, the parted sea | 3-2 Locker A (salt flat), 4-5 Fountain C-E (temple stairs, water tunnel), 1-5 Isla de Muerta | Walls of water: needs new geometry (#168) |

Ships as models (`chars/vehicles`, characters a script can place): `BLACK_PEARL`, `FLYING_DUTCHMAN`,
`QUEENANNESREVENGE`, `EMPRESS`, `HMS_ENDEAVOUR`, `HMS_INTERCEPTOR`, `HMS_DAUNTLESS`, `HAI_PENG`, `EDINBURGH_TRADER`,
boats, about 22 `Minikit_*` miniatures.

A level is: `_nxg.gsc`, `_lr.gsc`, `.dno`, `_terr.dno`, `_cam_nxg.gsc`, `.led`, `_ai.led`, `_ai_graph.led`,
`_lighting.led`, `_audio.led`, `_anim.led`, `.txt`, `ai/*.scp`, and in `tech/` `_tech.giz`, `_tech.git` (or the older
`_tech_flow.led`, 29 levels), `_tech_nxg.gsc`, `_tech.dno`, `_tech.txt`, `legosets.txt`. Reusing a whole level keeps
all of it consistent; only logic, scripts and textures change. Mixing scenes of several levels means cutting grounds,
matching heights and merging rails and gizmos, as for the harbor.

**Characters that fit:** Jack, Barbossa (`Hector_Navy` with the peg leg is the closest), Will, `WillTurner_Child` (a
base for Henry), Gibbs, Scrum, Marty, Cotton, Pintel and Ragetti, British soldiers and officers, cursed and Dutchman
crews, `SHARK` (ghost sharks by retexturing), `JackTheMonkey`. **Missing:** Salazar, Henry, Carina, Shansa, through
the `new-character` skill (Teague's pipeline).

## New geometry

See #168. In short: scenes (`.gsc`, NU20 version 18) and ground collision (`_terr.dno`) are read and edited in place at
the same size; nothing is written from scratch or grown. Chunk order of every scene: `NU20, INFO, NTBL, TXGH, BNDS,
MESH, UMTL, BCSH, LMDT, CPUS, DISP, DLGT, TANB, ALA3, PORT, BSCB, IVOL, IVL5, (IVL4, DLGT), META`, then the DDS
textures. Chunks have no size field. `BCSH` holds compiled vs_3_0 / ps_3_0 shaders; `DISP` holds every instance
matrix. The format as decoded so far: [nu20.md](nu20.md). No community tool writes this version; BrickBench (Java, no license, reading reference only) writes the older
one of The Complete Saga.
