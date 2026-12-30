# What is known of the game's memory and files

Reference for anyone, human or agent, who reads or changes the running game. Everything here was read in
`LEGOPirates.exe`, Steam version, timestamp `0x4ddf74fd`, always loaded at `0x400000` (no relocation). Another version has
other addresses: the mod checks the bytes at an address before using it (`Menu::Same`), do the same.

| File | Content |
|---|---|
| `symbols.tsv` | addresses we understood: name, address, type, note. Read by the tools, so a line added there is usable at once |
| `script-actions.tsv` | the 715 actions of the level scripts, with the function of each ([scripts.md](../scripts.md): the ones the game's scripts use) |
| `script-conditions.tsv` | the 424 conditions of the level scripts, same format |
| `config-words.tsv` | the 791 words read in the game's text files (`pcconfig.txt`, levels, physics, character sheets), with the function that reads each |
| `level-words.tsv` | the 626 words the 22 readers of the level text files know (settings, camera zones, split screen, ripples, sound overrides, set lists, item types), each with its table row or the instruction that compares it; written by `tools/leveltext.py words` ([level-text.md](../level-text.md)) |
| `definition-words.tsv` | the 768 words the readers of the definition lists know (bolt types, security doors, special moves, vehicle setups, beams, `game.txt`, surfaces, the mixer), with the table row or the instruction that holds each ([definitions.md](../definitions.md)); written by `python tools/definitions.py words`, never by hand |

The last three are written by `python tools/re/exe.py tables` from the game's own tables: never edit them by hand.

**When you understand an address, add it to `symbols.tsv` in the same commit.** Say what was observed, not what is
supposed; write "probably" when it was not checked in game.

## Tools

- `python tools/game.py peek level.name`: one value of the running game, by name. `peek player1.x f32 3` reads three floats,
  `peek players+906 i16` follows a pointer (value at `players`, plus `0x906`).
- `python tools/re/exe.py dis hats.buy:0x60`: disassembly annotated with the names above and with the strings.
- `python tools/re/exe.py strings <regex>` and `xref <name|address>`: where a text or a function is used.
- `python tools/re/exe.py dump`: takes the image these three commands read, `build/exe_mem.bin`, from the running game. The
  exe on disk is encrypted by Steam and cannot be disassembled. The image is game content: never commit it.

## How to find something new

1. **From a name.** The game kept its identifiers. `exe.py strings <word>` gives the text and where it is used; a row of a
   table `{name, function}` leads straight to the code. Level scripts are readable text: `tools/dat.py grep <word>`.
2. **From the code to the variable.** `exe.py dis` on that function: the globals it reads are the `0xe.....` and `0xf.....`
   operands.
3. **From a change.** Read a structure, do one thing in game with `tools/game.py`, read it again, compare. This is how the
   barrel link (`+0x6ec`) was found. Loading the 100% save and a new game gives the two extremes of any progress value.
4. **Check in game**, with `peek` then a capture, before writing the line.

A position written directly is put back on the next frame: the physics body holds the real one. Call the game's function
(`char.set_position`) from its own thread; `src/drive.h` does it when the game reads the controllers.

## Characters

`players` holds 8 pointers. Offsets in the object: `+0x24` position, `+0x50` flags (`0x400` controlled by a player), `+0x570`
pointer to the studs picked up
in the level (those owned are at `studs`), `+0x6ec` mount or rider, `+0x906` character number, `+0xe25` and `+0xe26` hearts (maximum, left). When
a player rides something (barrel, animal), **the mount takes the player's slot** and its `+0x6ec` is the rider.

### The character list and the roster

Two lists, not one (checked in game on 2026-12-19, #149):

- **The character list** (`characters.list`): 391 definitions, vehicles and creatures included, built at launch from the
  "Char Def Files" of the seven `chars/pirates_*.apj`, in file order (vehicles first, minifigs last). A character's
  **number** is its place in this list; the save stores characters by number (`+0xad58`), so the list must only grow
  at the end. Each definition loads its `.cd` from `chars/animprojects.pac` and its sheet (`.txt`) from
  `chars/charstxt.fpk`. `chars/hgopathnames.txt` is a leftover: the game never opens it.
- **The roster** (`collection`): the lines of `chars/collection.txt`, in the order of the selection grid. A line whose
  name is not in the character list is skipped. Unlocks are kept per character number, so adding a line moves nothing
  in an existing save.

114 minifig definitions (103 of the minifig project, 11 small ones) are in the list but not in the roster: townspeople, soldiers, the cursed variants, Scarlett,
Giselle, Greenbeard, Elizabeth's gold gown, and unused test slots (`Test_Mocap1`, `Test_Mocap2`, `TestFaces_Poly`,
`TestFaces_Tex`, `Skeleton_Setup1` to `5`). What was tried through `remaster/PATCH.DAT`, on the 100% save:

| Change | Result |
|---|---|
| A `collection.txt` line for Scarlett | in the grid after Blackbeard, with her portrait and name; playable, HUD portrait right; still owned after saving and restarting, 85 gold bricks kept. The grid grows a sixth row by itself |
| `Test_Mocap1` given Koehler's `.cd` and sheet, plus a roster line | in the grid under the name of the sheet's `name` label, playable with that model. Its icon is empty: icons are looked up by definition name (below) |
| A brand new definition `Rebricked_Test`, a copy of Scarlett: `.cd` and `.as` in `animprojects.pac`, sheet in `charstxt.fpk`, a record in `pirates_minifig.apj`, `stuff\icons\Rebricked_Test_NXG.tex` in `icons_tex.pak`, a roster line | number 391, in the grid after Scarlett with the icon given, playable with Scarlett's model, HUD portrait right. Still owned after saving and restarting. Without the patch, the same save loads with its 91 characters and 85 gold bricks |
| A line for a name that is not in the list | skipped, the roster count does not change |

A character's icon, in the grid and the HUD, is `stuff\icons\<definition name>_NXG.tex` from `icons_tex.pak` (same pack
format, sorted by name, aligned to 4); the sheet's `icon` line plays no part. Its displayed name comes from the sheet's
`name` label. The save has room for 704 characters (`+0xad58`, 88 bytes of "for sale" bits; the "owned" bytes run up to
at least `+0xb070`), so about 300 new numbers.

The selection grid does not read the roster: it reads its own copy, built at load (`grid.characters`; `grid.withcats`
when `0xe13fe8` is set; an area can give its own, `0x8afa80`). Eight places of the grid class pick one of the two lists
(`mov reg, 0xe1401c` or `0xe1d704`); `src/outfits.h` points them at lists of its own, one slot per character, so the
shop and the completion count still see every outfit. The grid reads its list every frame: changing a slot's character,
and the hovered character (`0xf778a4`), changes the icon, the portrait and the name shown at once.

**The shop is the port.** Characters for sale walk in the hub with the others: `#ModHubCharacters` fills each room of
a hub `level.scp` (`#AddCharacter=<set>`, `#AddArea`, `#SetWander`) from the sets of `levels\hub\hubsets.scp`. Y next to
one catches it (`AllowTagging` in its script), B opens its name, price and Buy / Cancel (`PURCHASE_BUY`), A pays. Every
character the game sells is in a set (all but the cheat-code Jack and the minikit): a roster line alone is never on
sale. The pirate rooms fill near their own area, a few walks away from the pier's start. After a purchase the game
shows a board of the whole roster, every outfit on its own (it does not go through the grid's lists).

**For sale** is the bit of the character at `0xf764e4` (owned is the byte at `+0x58`). `area.put_on_sale` (`0x7cfdf0`)
sets it for the roster lines whose area is completed, when that area is completed: a save finished before a line was
added never gets it. `src/outfits.h` calls it for every area (`-1`) four times a second on the game's thread; checked on
the 100% save: 90 then 113 for sale, four new characters bought, still owned after saving and restarting.

**Completion counts them by itself.** At startup (`0x89c1c0`) `points.total` adds one point per roster line that
counts (flag 2 at `+9` of a collection entry; their number at `0xf76b60`): 497 in the original game, 520 with the 23
added lines. `progress.recount` (`0x89c7a0`) adds a point per such character owned, through `points.add` (`0x7dda30`),
which caps the points at the total and, once on reaching it, sets bit 1 at `save.progress+3` and calls `0xf77728`:
an empty function on PC (`0x7e5ed0`, a bare `ret`), and nothing in the data uses the `100_percent` unlock
condition, so no reward or achievement hangs on 100%. Every percentage shown is points × 100 / total (`%.1f%%`,
four places). Checked on the 100% save: 95.6% in the pause menu, 95.8% after one purchase, 100.0% with all 23. The
load screen shows the figure written in the save file: 100.0% until the next save, then 95.6%. Without the patch the
total is 497 again and the lines the save owns are not counted: back to 100%.

The two packs share one format: `u32 0x1234567a`, count, total size, a checksum (left as is, the game accepts it), two
zeros; then one row of 7 `u32` per file (name offset, data offset, size, `1` or `4`, 0, two dates); the names; the data,
each file followed by two zero bytes (then aligned to 4 in `animprojects.pac`). Rows are sorted: `charstxt.fpk` by
name, `animprojects.pac` by upper-case name, `.cd` files then `.as` files.

A `.apj` is a typed stream of `<u32 size> <u32 5> <tag>\0` blocks whose size includes itself. "Char Def Files" is the
last `OLST` (`u16 4`, `u16` count) of `pirates_minifig.apj`; each entry is a `MOBJ` with five zero bytes, then two
strings (`u32` length with its zero, text): the folder (`MiniFigs\JackSparrow\`) and the name (`JackSparrow_Groovy`).
To add an entry at the end, grow the count and the size of every block that contains the list (the list itself and the
two around it, all ending at the end of the file), but not the list's last entry, which ends there too: grown, it
swallows the new entry, and the new definition comes out empty.

## Levels

The game keeps two worlds loaded and plays one: use `world.current`, never the first of `worlds`. `level.goto` loads the other
world and switches; `titles` and the story levels are accepted too. The word at `0xf79190` still says `titles` in the harbor.

The harbor streams a neighbor (observed 2026-12-18, `level.goto` timed with the character ready): in `Hub_A` the other
world holds `Hub_B` with flags 3, loaded in the background, so `Hub_A` to `Hub_B` takes 0.7 s; `Hub_A` to `Hub_C` loads into
that world and takes 1.7 s, and back in `Hub_A` the game loads `Hub_B` there again by itself. Several `level.goto` in a row
once crashed the game at `0x4a4cf8`.

`Hub_A`, `Hub_B` and `Hub_C` share one coordinate system: the doors face each other (in `*_tech.giz`, A to B near
x -12.5, B to A near x -13.8, A to C near x 2.8, C to A near x 3.9, all at z -4). B lies west of A, C east; `Hub_D` (interior)
opens from B.

## Save being played (`save`)

| Offset | Size | Content |
|---|---|---|
| `+0x18` | 467 x `0x34` | one record per level, flags at `+0x2b` |
| `+0x79f8` | 22 x `0x14` | one record per area, see below |
| `+0x8078` | 8 | Red Hats shown, one bit each |
| `+0x8080` | 8 | Red Hats bought, one bit each |
| `+0x80a8` | 4 | completion points (u16), gold bricks (u8), totals reached (1: points, 2: bricks) |
| `+0xad44` | | one byte each, counted among the gold bricks: probably those of the harbor |
| `+0xad58` | | characters for sale, one bit each; from `+0xadb0`, one byte each, owned |

One area, with the values of a 100% save: `+4` and `+5` true pirate (1), `+6` order of completion, `+7` ships in a bottle found
(10), `+9` bit 1 all ten found, `+0xa` `0x10` story completed and `0x20` free play opened, `+0xe` compass treasures, one bit each
(`0xff`). Each of the 20 story levels is worth 4 gold bricks; the other 5 of the 85 are probably in the harbor.

Points and bricks are **counted again from these records** (`progress.recount`): writing the totals is useless, write the
records then call it. `game.py give bricks` stops at 84 so as not to reach the total: the callbacks called then
(`0xf77728`, `0xf77730`) were found to be an empty `ret` in a live image and the exe has no "steam" string, so whether a
Steam achievement fires there is unverified ([fifth-film.md](../fifth-film.md#save-and-completion)).

## Script variables

Named floats read and written by the level logic. 27 of them are kept in the save (`vars.saved_names`): the 20 Red Hats
(`cheat_<name>`: 0 absent, 1 on sale, 2 bought) and the 7 doors of the harbor (`DoorToCustard`...: 0 closed, 1 open). In the
harbor the game saves by itself when one changes. `vars.find` creates the variable when the name is unknown: walk the list
(`vars.first`) to look one up.

## Files in the archives

`tools/dat.py` lists and reads `GAME*.DAT`; a file starting with `LZ2K` is decompressed by `tools/lz2k.py`.

| File | Content |
|---|---|
| `levels/levels.txt`, `areas.txt`, `episodes.txt` | text: every level, area and film |
| `chars/collection.txt` | text: the roster, in grid order: character, what unlocks it, price, code |
| `chars/pirates_*.apj` | stream: animation sets and character definitions, see [the character list](#the-character-list-and-the-roster) |
| `chars/animprojects.pac`, `chars/charstxt.fpk` | packs: every `.cd` and `.as`, every character sheet (`.txt`) |
| `levels/hub/hub.txt` | text: variables and residents of the harbor |
| `<level>/tech/*.git` | text: the level's logic, boxes linked by parent and child, with their actions and conditions |
| `<level>/tech/*.giz` | objects of the logic: name, then position (3 floats one byte after the name) |
| `<level>/ai/*.scp` | text: behavior of the characters, states, conditions and actions |
| `<level>/*_ai.led` | `LZ2K`: creatures and their positions |
| `*_nxg.gsc`, `*_lr.gsc` | models of the level, enhanced and standard graphics (`UseHires` picks the suffix: [nu20.md](../nu20.md#standard-graphics-the-_lr-scenes)), `tools/nu20.py` |

The archive format, its path hash and how the mod replaces a file (`remaster/PATCH.DAT`): [seamless-harbor.md](../seamless-harbor.md#replacing-game-files).

## Elsewhere

Searched on 2026-12-17: no Cheat Engine table, LiveSplit script or memory map was found for this game. What exists is about the
engine or its other games:

- [BrickBench](https://brickbench.readthedocs.io/en/latest/): map editor for LEGO Star Wars: The Complete Saga, same family of
  `.gsc`, `.giz`, `.ter` and `.ai2` files, an older version of them.
- [Rock Raiders United](https://rockraidersunited.com/topic/9052-tt-console-formats-re-discussion): what each TT Games extension
  is, per console; [TT Games Explorer](https://www.rockraidersunited.com/topic/5644-tt-games-explorer/?page=2): chunks of the
  `.gsc` models and vertex layouts of later games.
- [QuickBMS scripts for TT Games](https://github.com/linterniGamer/Tt-Games-quickbms-scripts): archive extraction, this game included.
