# The save file

What a save slot's file holds, read in the game's own save and load code (addresses of the Steam exe, names in
[memory/symbols.tsv](memory/symbols.tsv)), and checked on copies of the 100% save and of the development saves.
`python -B tools/savefile.py list <save>` prints a save's header, checksums and progress; `table <save> <folder>` writes
one TSV per category. The tool only reads: it has no write mode.

Marks: **code** (read in the exe), **seen** (observed in the saves, not followed in the code), **guess**.

**Never work on the player's save.** Copy `backup/saves/2026-12-16_100pourcent/` to `build/<task>/` and read the copy
([AGENTS.md](../AGENTS.md), "Good to know").

## Files of a profile

`%APPDATA%\DisneyInteractiveStudios\LEGOPirates\` (the folder comes from `SHGetFolderPath`, `0x52ecc0`; with a `[dev]`
option the mod moves it to `remaster/profile/`):

| File | Content |
|---|---|
| `SavedGames\Slot<1-4>\GAME1.LEGOPiratesSaveGameData` | one save per slot, 315,448 bytes, described below. Path built at `0x46c590` (`%s\Slot%d`) and `0x46c610` (`GAME` + number + `.` + game name + `SaveGameData`, spaces dropped); the game looks at four slots (`0x4816a0`) (code) |
| `SavedGames\steam_autocloud.vdf` | written by Steam, holds the Steam account id: personal, never commit or print it (seen) |
| `pcconfig.txt` | the display and sound settings of the launcher, one `Name value` per line (`ScreenWidth`, `SFXVolume`...), opened at `0x5320b2` (seen) |
| `Mappings.dat` | the key and pad bindings: `VPAM`, a count, then named devices (`Keyboard1`...), opened at `0x52fe21` (seen) |

## Layout of a save file

```
0x00000  header, 0x2028 bytes
0x02028  block, 0xdd50 bytes        <- the only one the game reads
0x0fd78  the same block again, four times, then its first 0x5d80 bytes: padding up to 315,448 bytes
```

The writer (`0x481550`) writes the header (`0x46c7a0`), then the block again and again until the slot's fixed size is
reached (`0x46c4c0`: whole copies while they fit, then the start of one). The reader (`0x46c3f0`) reads the header,
skips the bytes its `+0x14` announces, and reads one block. The copies are not a backup the game falls back on. (code)

### Header (`HMGR`)

| Offset | Size | Content | |
|---|---|---|---|
| `0x00` | 4 | `HMGR` | code |
| `0x04` | 4 | version, 1 | code |
| `0x08` | 4 | header size, `0x2028` | code |
| `0x0c` | 8 | zero | code |
| `0x14` | 4 | size of an extra buffer written right after the header (`0xf457c0`): 0 in every save seen | code |
| `0x18` | 16 | four words copied from `0xf45ba4`: 0 in every save seen | code |
| `0x28` | `0x800` | title, UTF-16: `LEGO® Pirates` | code |
| `0x828` | `0x800` | the file's own name, UTF-16 | code |
| `0x1028` | `0x800` | empty | code |
| `0x1828` | `0x800` | date and time of the save in the user's format (`GetDateFormat`, `GetTimeFormat`), UTF-16 | code |

Each string is converted with a fixed length of `0x400` characters instead of its own, so **what follows the final zero
is whatever lay after the source in memory**: strings of the exe after the title, pieces of the stack after the two
others. Read the strings up to their zero and never print or commit the rest (it can hold paths of the machine).

### Block

| Offset | Size | Content | |
|---|---|---|---|
| `0x00` | 4 | version, 1. A higher one raises the "later version" error (`0x480fed`) | code |
| `0x04` | 4 | float: the percentage shown on the load screen, points x 100 / `points.total` when saved (`0x75f8d8`) | code |
| `0x08` | 4 | checksum of the four bytes of that float (`0x480b5a`, checked for the slot list at `0x474181`) | code |
| `0x0c` | 4 | checksum of the `0xdd40` bytes that follow (`0x480ab0`, checked at load at `0x480f30`: a wrong one marks the save corrupt) | code |
| `0x10` | `0xb140` | the save being played, copied as is (`0x75f8a7`): next section | code |
| `0xb150` | 4 | zero | code |
| `0xb154` | 4 | version of the game's own part: 7 | code |
| `0xb158` | 1 + 27 | a count, then the 27 script variables (`vars.saved_names`: 20 Red Hats, 7 harbor doors), one byte each, value x 16 (`0x42e6a0`). A Red Hat is 0 absent, 1 on sale, 2 bought; a door 0 closed, 1 open | code |
| `0xb174` | 4 | end mark `0x075bcd15` (`0x825331`) | code |
| `0xb178` | | zero up to `0xdd50`: the common part is `0xb540` long and the game adds `0x2800` (`0x8252a0`) | code |

**Checksum** (code, and both recomputed on every save read): start at `0xffffffff`; for each byte, multiply by
`0x01000193` then xor the byte; complement at the end. `savefile.checksum()` is that function.

## The save being played (`0xb140` bytes)

Offsets from the start of this part (file offset `0x2038`); in memory it is the block `save` (`0xf7db84`) and the game
keeps a pointer on most parts (`0x89e96b`). A new game clears it and writes the defaults below (`0x89d120`).

| Offset | Size | Content | |
|---|---|---|---|
| `+0x00` | 1 | 0 | seen |
| `+0x01` | 1 | 5 in a new game (`0x89d1ea`), unknown meaning | code |
| `+0x04` | `0x14` | options: bytes `+0` to `+9` (defaults 0, 0, flags 2, 1, 7, 7, 10, 1, 0, 0), a float (10.0) at `+0xc`, a word at `+0x10` (setters at `0x822f40`; defaults at `0x89bd80`). Which byte is which setting is not read | code |
| `+0x18` | 600 x `0x34` | one record per level, by level number: see below | code |
| `+0x79f8` | 72 x `0x14` | one record per area, by area number: see below | code |
| `+0x7f98` | 8 x `0x18` | one record per film (`episodes.txt`): float 3600.0, word 100000 at `+8`, 0 at `+0xc` in a new game; a byte at `+0x10` that the recount counts with a weight of 0. Unchanged in the 100% save | code, meaning unknown |
| `+0x8070` | 8 | bits, each one a gold brick worth 2 points; the game's count of them is 0 | code |
| `+0x8078` | 8 | Red Hats found (shown in the shop), one bit each | code |
| `+0x8080` | 8 | Red Hats bought, one bit each (`hats.is_bought`) | code |
| `+0x808c` | 4 | a float (0.187 in the 100% save) | seen |
| `+0x80a0` | 8 | studs owned | code |
| `+0x80a8` | 2 | completion points | code |
| `+0x80aa` | 1 | gold bricks | code |
| `+0x80ab` | 1 | bit 1: the points total was reached, bit 2: the gold brick total was reached | code |
| `+0x80ae` | 2 | a count: 20 in the 100% save | seen |
| `+0x80b0` | 2 | two counters of true pirate areas by area flag (`0x4000`, `0x8000`), rebuilt by the recount: 0 | code |
| `+0x80b5` | 1 | 1 in the 100% save | seen |
| `+0x80b8` | 4 | a float that grows (51,813 in the 100% save): probably seconds played | guess |
| `+0x80bc` | 10 x `0x46c` | the customiser's ten characters; name at `+0x454`, set to a text of the game plus a letter in a new game (`0x7d85e0`). The rest is not read. **The name can be typed by the player: the tool only says it is there** | code |
| `+0xacf4` | `0x50` | not read (zero in the saves seen) | |
| `+0xad44` | `0x14` | one byte each, a gold brick each for as many as the table at `0xf7d264` holds: none set in the saves seen | code |
| `+0xad58` | 88 | characters on sale, one bit per character number (`area.put_on_sale`) | code |
| `+0xadb0` | 704 | characters owned, one byte per character number (`characters.own`) | code |
| `+0xb070` | | not read; from `+0xb0fc` about 170 bits are set in the 100% save | seen |

A character's number is its place in the game's character list, not in the roster
([memory/README.md](memory/README.md#the-character-list-and-the-roster)). The save does not say which characters count
in the completion: that is the roster's `buy_in_shop` ([characters.md](characters.md#completion)).

### One level (`0x34` bytes)

Number = place of the level among the kept rows of `levels.txt` ([fifth-film.md](fifth-film.md)). 467 are used.

| Offset | Content | |
|---|---|---|
| `+0x00` | 10 x `u32`: one hash per ship in a bottle found in this level, in the order found: the hash of the pickup's name (`names.hash`, `0x46bab0`), compared when the level loads (`0x772824`); `m_pup` is `a2414c7c`. The pickups of one supercounter are one ship: [collectibles.md](collectibles.md#ships-in-a-bottle) | code |
| `+0x28` | how many of them: the levels of an area add up to its ten | code |
| `+0x29`, `+0x2a` | two bytes the recount counts, weight 0 in this game | code |
| `+0x2b` bit `0x01` | completed in story: set on the 20 `_Status` levels, on `TheRide_Status` and on one more | seen |
| `+0x2b` bit `0x02` | set on the 20 `_Status` levels only: probably completed in free play | guess |
| `+0x2b` bit `0x04` | set on 162 levels: visited | guess |
| `+0x2b` bit `0x10` | the Red Hat tied to this level was found (`0x822e50`): no hat uses it in the 100% save | code |
| `+0x2b` bit `0x20` | the gold brick of a `has_goldbrick` level was taken (`0x89ceed`): `Hub_A` to `Hub_D` | code |
| `+0x2b` bit `0x40` | counted with a weight of 0 (`0x89cfeb`) | code |
| `+0x30`, `+0x32` | two `i16`, -1 in a new game (`0x89d290`) and in every save seen | code |

Slot 599 has `0x10` at `+0x2a` in the saves seen, though only 467 levels exist. Unexplained.

### One area (`0x14` bytes)

Number = place among the kept blocks of `areas.txt`: `HUB` 0, the 20 story areas 1 to 20, `THERIDE` 21.

| Offset | Content | |
|---|---|---|
| `+0x04`, `+0x05` | true pirate reached, in story and in free play; either one counts (`0x89cb9b`) | code |
| `+0x06` | order in which the areas were completed (0 to 19) | seen |
| `+0x07` | ships in a bottle found (10) | seen |
| `+0x09` bit `0x01` | all ten ships in a bottle found (`0x89cab6`) | code |
| `+0x09` bit `0x02` | the Red Hat tied to this area was found (`0x822e31`): unused in the 100% save | code |
| `+0x09` bit `0x10` | counted with a weight of 0 | code |
| `+0x09` bit `0x40` | set on every area of the 100% save, `HUB` included | seen |
| `+0x0a` low 4 bits | four items of areas flagged for them, weight 0 (`0x89cc46`) | code |
| `+0x0a` bit `0x10` | story completed | seen |
| `+0x0a` bit `0x20` | the bit the recount takes for "area completed" (`0x89ca5a`): free play opened | code |
| `+0x0a` bit `0x80` | counted with a weight of 0 | code |
| `+0x0e` | compass treasures, one bit each (`0x89ccc6`) | code |
| `+0x10` | float, set in a new game to a number of the area's definition (`0x89d250`, 600.0 for the story areas) and compared with it for bonus areas; lower in some areas of the 100% save: probably a best time | code, meaning a guess |

## What counts, and for how much

`points.total` is built at startup from the game's tables (`0x89c1c0`) and the points are counted again from the
records at every load (`progress.recount`, body at `0x89c7a0`), with the weights the game sets at `0x40cd60`. Every
other weight is 0. (code)

| Thing | Points | Gold brick | In the original game |
|---|---|---|---|
| Area completed (`+0x0a` bit `0x20`); not `HUB` (`hub_area`, `no_completion_points`) | 6 | 1 | 21 areas: 126 points |
| True pirate in an area | 2 | 1 | 20: 40 |
| All ten ships in a bottle of an area | 3 | 1 | 20: 60 |
| Compass treasure | 1 each | 1 for the eight of an area | 160: 160 |
| Red Hat found (`0x822dc0`) | 2 | | 20: 40 |
| Red Hat bought | 1 | | 20: 20 |
| Gold brick of a harbor level | 2 | 1 | 4: 8 |
| Character of the roster that counts, owned | 1 | | 43: 43 |
| | **497** | **85** | |

These are the game's own totals: 497 points and 85 gold bricks ([memory/symbols.tsv](memory/symbols.tsv)), 43 counted
characters (`ORIGINAL_SOLD` in `tools/characters.py`, checked by `python tools/check.py roster`). On the 100% save the
tool finds 454 points in the records, which leaves 43 of the stored 497 for the characters, and 85 gold bricks.

The tool counts every record that is set, without the game's tables: right for the original 22 areas, to be checked
again if areas with other flags are added (a fifth film). Characters that count cannot be told apart from the save, so
their figure is derived from the stored points: it is only as fresh as the last save, and a save made with the mod's
23 extra characters stores points out of 520.

## Not read yet

- The options at `+0x04`: which byte is which setting.
- The film records at `+0x7f98`, `+0xacf4`, and everything from `+0xb070` (about 170 bits set at `+0xb0fc`).
- The customiser records beyond their name.
- The other bytes of a level record (`+0x2c` to `+0x2f`) and of an area record (`+0x00` to `+0x03`, `+0x08`,
  `+0x0b` to `+0x0d`, `+0x0f`): zero in the saves seen.
- `pcconfig.txt` and `Mappings.dat` beyond their outline.
- A save made by a new game: none was at hand without launching the game. The development saves read so far are the
  100% save and states derived from it.
