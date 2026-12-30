# The game's definition lists

Seventeen text files say what the game's objects are: projectile types, rope types, the access panel, the ground
surfaces, the paired attacks, the physics of five vehicles, the beam effects, the film maps, two short lists of the
characters and the sound mixer. `python -B tools/definitions.py table extracted` lays them out, the audio ones under
`extracted/audio/`, the others under `extracted/misc/`. Run `tools/character_tables.py`, `tools/level_tables.py` and
`tools/exetables.py` first: the "who names it" columns come from their tables, and stay empty without them.

| Table | Rows | What |
|---|---|---|
| `misc/definition_lines.tsv` | 2,551 | every line of the seventeen files: its block, word and arguments, whether the game's reader knows the word and where |
| `misc/bolt_types.tsv` | 10 | `stuff/bolttypes.txt`, one row per projectile type, with the items, characters, gizmos and level texts that name it |
| `misc/rope_types.tsv` | 12 | `stuff/ropes.txt`, one row per rope type |
| `misc/security_door_types.tsv` | 1 | `stuff/securitydoortypes.txt`, with the door, the characters with access and the guard |
| `misc/special_moves.tsv` | 78 | `chars/specialmoves.txt` (63) and `chars/specialmoves_ref.txt` (15), one row per paired attack |
| `misc/beams.tsv` | 6 | `stuff/vfx/vfx.cfg`, one row per beam, with the projectile types that name it |
| `misc/vehicle_setups.tsv` | 5 | `stuff/vehicles/setups/*.txt`, one row per vehicle |
| `misc/vehicle_setup_blocks.tsv` | 19 | their inner blocks: 4 wheels, 4 emitters, 4 sounds, 1 light, 6 damage stages |
| `misc/surfaces.tsv` | 32 | the ground surfaces the exe knows, with what `stuff/game.txt` sets on eight of them |
| `misc/game_settings.tsv` | 57 | the other lines of `stuff/game.txt` |
| `misc/interactive_displays.tsv` | 5 | `stuff/interactivedisplay/interactivedisplay.txt` |
| `misc/anim_indexes.tsv` | 5 | `chars/animindexes.txt` |
| `misc/defined_locators.tsv` | 11 | `chars/defined_locators.txt` |
| `audio/busses.tsv` | 7 | `audio/busses.cfg`: six busses with their link and speaker levels, and the `ReportErrors` line |
| `audio/mixer_settings.tsv` | 7 | `audio/settings.cfg` |

In the block tables a column is a word of the file, in the order the words first appear; a word given twice in a
block has its values joined by ` | `, a word with nothing after it reads `yes`, and a line whose word the reader does
not know goes to `unknown_words`. A "who names it" cell is a count and up to twelve names.

Each statement below is marked: (code) read in the exe image, (files) counted in the archives, (inferred) deduced
and not checked in the running game.

## How the game reads these files

All of them go through the same line reader (`file.next_line` `0x458e90`, `file.next_word` `0x455ea0`): a `;`
outside quotes starts a comment, space, tab and comma separate the words, quotes group a word and are dropped.
**`//` is not a comment**: the reader has no test for it, so a `// **** GENERAL` line is a line whose first word is
`//`, which no list knows and which is skipped. (code) `tools/definitions.py` cuts the lines the same way, and
`definition_lines.tsv` keeps those lines, with `known_word` 0.

A reader finds a word in one of two ways: a table of {name, function} rows handed to the file reader (bolt types,
security doors, vehicles, beams), or a chain of comparisons in its own code (the game settings, the special moves,
the mixer). `docs/memory/definition-words.tsv` lists the 768 words found, each with the table row or the
instruction that holds it; `python -B tools/definitions.py words` rewrites it from the exe image
(`build/exe_mem.bin`, `tools/re/exe.py dump`). `known_word` and `read_at` of the tables come from that file.

Of the 2,551 lines, 2,292 start with a word the reader of their file knows, 92 do not, and 167 are in the two files
that have no word list (`ropes.txt` 156, `defined_locators.txt` 11). (files) The 92:

| File | Lines | Words |
|---|---|---|
| the five vehicle setups | 50 | 48 `//` title lines; in `jeepgunner.txt` a second `LIGHTEND` outside any block (line 187) and `ARMOUR` in a damage stage (line 263) |
| `stuff/bolttypes.txt` | 26 | 17 `//` lines between the blocks, and `deflected_bolttype` in nine of the ten blocks (always `none`) |
| `chars/specialmoves_ref.txt` | 7 | sentences of the designer's notes left without `;` |
| `stuff/game.txt` | 6 | four `//` title lines and the two `builder` lines |
| `stuff/securitydoortypes.txt` | 2 | `layerbit`, `effects` |
| `chars/specialmoves.txt` | 1 | `side_view!` (line 774: the flag is `side_view`) |

A word the reader does not know is skipped without an error. (inferred: none of these readers reports one; the
table-driven ones go through `0x456450`, not read)

## Projectile types (`stuff/bolttypes.txt`)

Read at start (`0x941a47`) by `0x6d4270`. Outside a block only `bolttype_start` counts; inside, each line goes to
the table at `0xe0c6c8` until `bolttype_end`: 69 words, also listed in `docs/memory/config-words.tsv`. (code) The
file uses 27 of them. `flags` takes any number of names from the table at `0xe0c398` (50 names, each a bit of a
64-bit mask; `tables.bolt_flags`), read by `0x778f60`. (code) What each word does was not read past its name.

Ten types. Who names one (files, from the tables of the other tools):

| Type | Named by |
|---|---|
| `Bullet` | five items of `stuff/items.txt` (the pistols and rifles, word `bolttype`), the `projectile?` field of five gizmos, `playeritemtypes.txt` |
| `BulletBig` | two items (`PistolBig`), `playeritemtypes.txt` |
| `BlowDart` | the item `BlowPipe`, `playeritemtypes.txt` |
| `CannonBallFast` | the `Cannon ... bolt` lines of two level texts (`3-3dutchmanescape_b_tech.txt`, `3-5maelstrom_b_tech.txt`); the exe also holds the name (`0xa7590c`, used at `0x42627a`) |
| `CannonBall3` | four gizmos of `4-2queenann_a_tech.giz` |
| `MiniCannonBall` | the `bolt_type` word of 24 character sheets (the minikit ships) |
| `cannonBullet` | `bolt_type` of 9 sheets (the big ships and `TURNCANNON`) |
| `BlackBeardBolt` | the item `TritonSword`, `playeritemtypes.txt`; it names the beam `VoodooTrace` |
| `CannonBall`, `CannonBall2` | nothing in the tables |

`name "CannonBall" //This is to be used...`: the name is the first word after `name`; the rest of the line is the
`//` text, which the table keeps in the cell. (inferred from the reader taking one word; `0x778470` not read)

## Rope types (`stuff/ropes.txt`)

Twelve `RopeType_Start "<name>"` blocks of eleven words each (`Mode`, `Shadow`, `Material2DTexture`, `Scene`,
`Material3DSpecial`, `Perspective`, `TexRepeat`, `WidthStart`, `WidthEnd`, `PhysicsRadius`, `DecorationSpecial`).
(files) The file's header says the first ten are used by number in the code. **The PC exe holds neither the file's
name nor any of these words** (`RopeType_Start`, `Material2DTexture`, `PhysicsRadius`...: `tools/re/exe.py
strings`), so the released PC game does not read the file and its rope looks are in the code or the scenes
(`stuff\ropes.gsc` is loaded at `0x6b1eba`). (code for the absence, inferred for the conclusion) `number` in the
table is the block's rank from 0.

Nothing in the tables names a rope type. The `rope_style?` byte of a `TightRope` gizmo
([level-files.md](level-files.md)) takes the values 0, 1, 4, 5, 7, 10 and 12 over 24 records; whether it is a rope
number was not read. The `has_whip` word of a character sheet names a model and a texture (`char "whip" tex
"vine"`), not a rope type.

## Access panels (`stuff/securitydoortypes.txt`)

Read at start (`0x941a57`) by `0x768e40`: `securitydoortype_start`, then the 14 words of the table at `0xe0d310`
until `securitydoortype_end`. `flags` takes names from the table at `0xe0c2c0` (9 names with their bit: `none`,
`always_draw_character` 1, `redbrick` 2, `no_guard` 4, `check_access` 8, `knock_first` 0x10, `stick_on_fail` 0x100,
`turn_180` 0x400, `kill_guard_at_end` 0x800). (code)

One type, `Pirate`. Its `flags` line ends with `//"turn_180" //"knock_first"`: since `//` is not a comment, these are
two more words, `//turn_180` and `//knock_first`, which match no flag; so only `check_access` and
`always_draw_character` are set. (inferred from the reader; `unknown_arguments` of `definition_lines.tsv`) The words
`layerbit` and `effects` are not in the table.

Named by the one `SecurityDoor` gizmo of the game (`1-1portroyal_c_tech.giz`, field `door_type`), by the
`security_access` word of 94 character sheets and by `security_guard` of one (`PIRATEACCESS`). (files)

## Ground surfaces and game settings (`stuff/game.txt`)

Read at start (`0x94266b`) by `0x7debb0`, which has that one caller: it reads this file only (a level's own text
has other readers, [level-text.md](level-text.md)). It tries 54 first words in a
chain of comparisons; a line none of them takes goes to the game object (virtual `+0x2cc`), then to a list of
managers until one takes it (`0x6cb440`, their virtual `+0x58`). (code) Four such readers were found from the words
the file uses: `0x6b3a60` (`shoot_tapandrelease`, `shooting`), `0x6c9e20` (six `whip_*` words), `0x6b3c10`
(`punch_gap`, `punch_gap_characters`, `fight_minspeed`, `punch_always_stun`, `stun_time`) and `0x6b62b0` (four
`sfx_lego_*` words). The list of managers is built while the game runs: other words may exist that this file does
not use. (code for the four, inferred for the rest)

`game_settings.tsv` has the 57 lines that are not surfaces: 51 with a known word. `builder lifthover_lift off` and
`builder player1 ...` have none: `builder` is only known as an argument (of `levelname`, of a bolt's `scene`), and
the image does not hold `lifthover_lift`. (code) `fadetype_ingame` and `fadetype_areachange` are given twice, with
the same values. (files)

**Surfaces.** The exe holds 32 surfaces of 36 bytes each at `0xe18140`: a name, a friction (`+0x10`), flags
(`+0x14`), then what `surface` lines fill: debris (`+0x18`), footstep sound (`+0x1a`), landing sound (`+0x1c`), an
action (`+0x1e`), a phobia mask (`+0x20`). `surface <name> <word> <value>...` finds the row by name (`0x81f4b0`)
and reads the pairs (`0x820120`): `turn_on` and `turn_off` a flag by name (`0x81f530`: 34 names, bits in
`definition-words.tsv`), `phobia_on`, `phobia_off`, `friction`, `debris`, `sfx_footstep`, `sfx_land`, `action`;
`wii_only` ends the line. (code) A level's own text may hold `surface` lines too: `0x8203e0` reads them
with the same `0x820120` ([level-text.md](level-text.md)).

`surfaces.tsv` lists the 32 with the flags and friction compiled in the exe and what `game.txt` adds to eight of
them. The footsteps: `misc1` grass, `misc2` dirt, `misc3` wood, `endhover` sand, `unused` stone; the other 27 have no
footstep line in this file. (files)

`collision_meshes` and `collision_files` count the surface records of the collision meshes (`.dno`, list 10: one
(u8, u8, u16, u8) per surface type, [level-files.md](level-files.md)) whose **second byte** is the surface's number.
That it is the number is inferred: over the 1,004 records of 234 files it stays below 32 and its most used values
are `default` (521), `misc3`, the wood (98), `slippy` (79), `phobiakill` (68), `unused`, the stone (64) and
`unsafe` (52). The exe's use of that byte was not read.

## Paired attacks (`chars/specialmoves.txt`)

Read at start (`0x942019`) by `0x878190`. After `specialmove_start`, each line is tried as a flag (`0x870d70`: the
50 names of the table at `0xbfc4a0`, each a bit of a 64-bit mask; the table `extracted/exe/name_tables.tsv` calls
it `grab_flags`), then as `not <flag>`, then against 56 words compared one after the other, until
`specialmove_end`. (code) `attacker` and `victim` lines are read by `0x871d70`: `character`, `type`, `variant`,
`item`, `itemflag`, `all`, `all_superchars`, `All_Girls`, `All_Boys`, `All_Small`, `weapons`, `except`, `include`,
`exclude`, then `action`, `moveaction`, `throwaction`, `launchaction` with an animation name. (code) `button` knows
`special` and `auto`. (code; `action` and `attack`, which the file also gives, are compared nowhere in that
function)

63 moves in the file; the table gathers the flags of a move in `flags` and the `not` ones in `not`. A move belongs
to whoever its `attacker` lines say: 36 lines name a character (`attacker_characters`), 46 an item. Six of the
characters named are not in the character list (`attackers_not_listed`: `Temp_Gen`, `Harry`, `Quirrell`,
`CornishPixie`, `Devilsnare`, `Devilsnare_wall`, left from other games). (files) No script names a move: a script's
`StartSpecialMove` gives a button, an opponent and a phase ([scripts.md](scripts.md)). (files)

`chars/specialmoves_ref.txt` has the same format (15 moves, chess pieces and plants of another game). The exe does
not hold its name: the game does not open it. (code for the absence)

## Vehicle setups (`stuff/vehicles/setups/*.txt`)

A setup is opened by name (`Stuff\Vehicles\Setups\%s.txt`, `0x8305d0` and `0x850740`) and read with the table at
`0xe19318`: 101 words, of which seven open an inner block read with a table of its own, up to its closing word:

| Opens | Table | Words | In the files |
|---|---|---|---|
| `WHEELSTART <name>` | `0xe18fd0` | 25 | 4, all in `jeepgunner.txt` |
| `EMITTERSTART <name>` | `0xe190a0` | 20 | 4 (`wave_motor`, the boats) |
| `ATTACHSPECIAL` | `0xe19148` | 4 | 0 |
| `STREAKSTART` | `0xe19170` | 8 | 0 |
| `SFXSTART <name>` | `0xe191b8` | 27 | 4 (`vehicle`, the boats) |
| `DAMAGESTAGESTART <n>` | `0xe19298` | 3 | 6, in `jeepgunner.txt` |
| `LIGHTSTART <name>` | `0xe192b8` | 11 | 1, in `jeepgunner.txt` |

(code for the tables, files for the counts) `VEHICLETYPE` takes one of 16 names (`0xe18f90`: `CAR`, `BOAT`,
`BIKE`, `AMPHIBIOUS`...); the files use `Boat` four times and `Car` once. (code, files) `ADDSHAPE` is given three
times per file: a sphere of the hull each (x, y, z, radius: inferred from the values).

Four setups carry the name of a vehicle of the character list (`CANOE`, `CREWBOAT`, `GONDOLA`, `ROWINGBOAT`:
column `character`); `jeepgunner` matches none and is a leftover of another game. (files) Who passes the name to
the loader was not read.

## Beams (`stuff/vfx/vfx.cfg`)

The file's name is stored in the effect manager at `0x78a35c`; its reader uses the table at `0xe06068` (40 words,
used at `0x64049e`): the words of an effect script (`Begin`, `Particle`, `SFX`, `Wait`, `MoveTo`... `End`) and, from
`0xe060e0`, `BEAM_BEGIN <name>`, 23 `BEAM_*` settings and `BEAM_END`. (code) The file holds beams only: six, each
with all 23 settings; `BEAM_TRACELENGTH` is given twice in four of them. (files)

`VoodooTrace` is named by the projectile type `BlackBeardBolt` (`vfx_beam`). The five others are named by no table
and no text file of the archives; `SnowyTest` says so itself (`//Just a test beam not specifically used in game`).
(files) Whether the code or a level script starts the others by name was not searched in the exe.

## The three short lists

- **`stuff/interactivedisplay/interactivedisplay.txt`** (`0x941c89`, reader `0x891c40`): `MaxDisplays 4`, then four
  `AddDisplayOfType "LevelSelectMap" config "Map_Film<n>"`, the four film maps of the harbor. The reader knows these
  two words and `config`. (code) `Map_Film1` to `4` are scene objects of the harbor (`levels/obstacles.tsv`; the
  exe builds `Map_Film%i_Level%i` names from them at `0x955d12`). (files, code)
- **`chars/animindexes.txt`** (`0x941c9d`, reader `0x7b74e0`): `index <n> "<name>"`. The reader keeps a line only
  when its number is above zero (`0x7b759a`), so `index 0 "reserved"` is dropped and four remain: `idle` 1,
  `tiptoe` 2, `walk` 3, `run` 4. (code) What the numbers are used for was not read.
- **`chars/defined_locators.txt`** (`0x941a07`, reader `0x800ee0`): eleven names, one a line, with no word of their
  own: `right_hand`, `left_hand`, `backpack`, `hide_lefthand`, `hide_righthand`, `hip`, `Sheathe`, `Sheathe2`, `hat`,
  `head`, `Attach`. They are the attachment points a character model may hold. (files; the reader was not read past
  its address, and `number`, the rank from 0, is not known to be what `default_tiedup_locator 14` of `game.txt`
  counts)

## The mixer (`audio/busses.cfg`, `audio/settings.cfg`)

`busses.cfg` (`0x6624b8`) is read by `0x5cb310`: three line words, `ReportErrors`, `Bus` (`0x5c89b0`) and `Connect`
(`0x5c8c50`). A `Bus` line is `Name <name>` then either `AllChannels <level>` or a level per speaker (`FL`, `FC`,
`FR`, `LFE`, `RL`, `RR`, `BL`, `BR`). The code names three busses itself (`Master`, `SoundEffects`, `Music`). (code)
The file: `SoundEffects` and `Music` feed `Master`; `UI`, `FrontOnly` and `Counter` feed `SoundEffects` and keep the
sound in the front speakers. `Bus "FrontOnly"` is on 8 samples of `audio/samples.cfg` and `Bus "Counter"` on one
(column `samples`; a ninth `FrontOnly` is in a commented line); no sample names `UI`. (files)

`settings.cfg` (`0x8a168b`) is read by `0x7478f0`, which knows eight words; the file sets seven
(`CutsceneCrossfadeTime` is not in it): the four fade times of the music, the crossfade when the track bank
changes, the volume of the videos and `StatusScreenBank "StatusScreen"`. (code, files) The track banks of
`audio/tracks.tsv` whose name starts that way are `StatusScreen1` to `StatusScreen4`; how the number is added was
not read. The values end with a `;`, which starts a comment.

## Not read

- What each word does past its name: the tables give the function of each (`definition-words.tsv`,
  `config-words.tsv`), none was followed, except the surface words above.
- The game object's own reader of `game.txt` lines (virtual `+0x2cc`) and the full list of managers.
- Who asks for a vehicle setup, a beam or an anim index by name.
