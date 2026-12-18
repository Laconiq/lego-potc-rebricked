# What is known of the game's memory and files

Reference for anyone, human or agent, who reads or changes the running game. Everything here was read in
`LEGOPirates.exe`, Steam version, timestamp `0x4ddf74fd`, always loaded at `0x400000` (no relocation). Another version has
other addresses: the mod checks the bytes at an address before using it (`Menu::Same`), do the same.

| File | Content |
|---|---|
| `symbols.tsv` | addresses we understood: name, address, type, note. Read by the tools, so a line added there is usable at once |
| `script-actions.tsv` | the 605 actions of the level scripts, with the function of each |
| `script-conditions.tsv` | the 412 conditions of the level scripts, same format |
| `config-words.tsv` | the 787 words read in the game's text files (`pcconfig.txt`, levels, physics), with the function that reads each |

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
records then call it. Reaching a total triggers the Steam achievement, which is why `game.py give bricks` stops at 84.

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
| `chars/collection.txt` | text: characters, what unlocks them, price, code |
| `levels/hub/hub.txt` | text: variables and residents of the harbor |
| `<level>/tech/*.git` | text: the level's logic, boxes linked by parent and child, with their actions and conditions |
| `<level>/tech/*.giz` | objects of the logic: name, then position (3 floats one byte after the name) |
| `<level>/ai/*.scp` | text: behavior of the characters, states, conditions and actions |
| `<level>/*_ai.led` | `LZ2K`: creatures and their positions |
| `*_nxg.gsc`, `*_lr.gsc` | models of the level, enhanced and standard graphics |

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
