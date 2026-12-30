# The map of the game: films, areas, levels and the links between them

`tools/levelmap.py` reads the lists that declare the films, the areas and the levels, and everything that sends the
player from a level to another, and lays the whole out as tables under `extracted/levels/`.

    python -B tools/levelmap.py list                      # counts, the story chain of each film, what no link reaches
    python -B tools/levelmap.py table extracted/levels    # the tables

Marks used below: **code** means read in the game's code (the address is given; Steam version, see
[memory/README.md](memory/README.md)), **inferred** means deduced from the files and not checked in the code. Nothing
here was checked in a running game.

## Tables

| Table | Rows | One row per |
| --- | --- | --- |
| `films.tsv` | 4 | film (`episode_start` block): its areas, the levels that end it, its story chain |
| `areas.tsv` | 38 | `area_start` block: number, film, kind, coins, characters given in story mode, start, status screen, cutscenes, chain |
| `area_levels.tsv` | 260 | `level` line of an area, in the order of the file, with whether the game counts it |
| `area_characters.tsv` | 663 | `character` line of the text file of an area or of a level: players and residents |
| `levels.tsv` | 481 | `level_start` block: number, kind, area, text, common scene, words, music, cutscenes, links in and out, `reached` |
| `level_links.tsv` | 578 | way from a level to another (kinds below) |
| `level_folders.tsv` | 498 | folder under `levels/` in the archives or named by a list: what names it, or `unused` |

The level tables of the save ([save.md](save.md)) index a level by `number` of `levels.tsv` and an area by `number`
of `areas.tsv`.

## Source files

### `levels/levels.txt`: the levels

Parser `0x7f4740` (**code**), called by the loader at `0x942421` with a maximum of 600 rows. One block per level
between `level_start` and `level_end`; a line outside a block is ignored (`ART SLICE`, `TEST`), and so is a
`level_start` inside a block. Words are compared without case. The record is `0x98` bytes:

| Word | Record | Mark |
| --- | --- | --- |
| `dir`, `file` | +0x44, +0x48: the folder under `levels\` and the name of the level; the last line wins | code |
| `common_dir`, `common_file` | +0x4c, +0x50: a second scene loaded with the level (its `tech` folder, or `StatusScreen`) | code |
| `name`, `name_char` | +0x54: a text label of `stuff/text/text.csv`, looked up with `0x4738f0` (11 rows: `Loading`, `HUB`...) | code |
| `text_char` | +0x58: a second text | code |
| `intro_level`, `midtro_level` or `cutscene_level`, `outro_level` | bits `0x20`, `0x40`, `0x80` of the flags at +0x88 | code |
| `status_level` | bit `0x400` (and clears `0xa`), sets bit `0x4` of +0x8c | code |
| `hub_level`, `shop_level`, `customiser_level`, `minikit_level` | bits `0x1000000`, `0x8000000`, `0x4000000`, `0x2000000` of +0x88 | code |
| `newgame_level`, `loadgame_level`, `start_level`, `titles_level` | bits `0x10000`, `0x20000`, `0x20000000`, `0x40000000` of +0x88; after the file is read the rows are kept at `0xf79194`, `0xf79198` and `0xf79190` (`0x7f5cd9`) | code |
| `test_level` | bit `0x200` of +0x88: the row is dropped at `level_end` | code |
| `lego_set` | bit `0x1` of +0x8c: a set of objects, not a place (293 rows: icons, builder pieces, effects, minikits, ships in bottles) | code for the bit, inferred for the meaning |
| `unlit`, `no_stats`, `draw_borders`, `streamed` | bits `0x800`, `0x4`, `0x1000`, `0x400` of +0x90 | code |
| `has_goldbrick`, `has_peril`, `builder_gold_brick` | one bit each (`0x10`, `0x8`, `0x20`), read with `0x7ddee0`; the field they go to was not followed | code |
| `dont_keep_progress`, `no_background_levels` | clears `0x20000` of +0x8c; sets `0x10000` of +0x8c | code |
| `continue_to_level`, `status_continue_to_level`, `status_next_level`, `next_area_start_level` | +0x64: a level name, the first line wins | code |
| `exit_to_level`, `status_exit_level`, `status_exit_to_level`, `story_hub_level` | +0x6c: a level name, the first line wins | code |
| `exit_to_level_door`, `story_hub_door`, `builder_doorexitname` | +0x70: a door name | code |
| `story_coins`, `freeplay_coins`, `minikit` | +0x78, +0x7c; bit `0x100` of +0x90 | code |

The parser knows 86 words; the 59 that only set a bit are listed in `LEVEL_FLAGS` of the tool, in the parser's order.
`levels.tsv` puts the words of each row in `words`, and any word the parser does not know in `unknown_words` (none in
the original file).

At `level_end` a row without `dir`, without `file` or with `test_level` is removed (`0x7f482c`). **481 blocks, 14
dropped, 467 kept**; `number` is the place among the kept rows (+0x5c). What uses +0x64 and +0x6c was not read: that
a status screen goes on to its `status_continue_to_level` is inferred.

### `levels/areas.txt`: the areas

Parser `0x6ac280` (**code**), maximum 72. One block between `area_start` and `area_end`, record `0x1458` bytes:

| Word | Record | Mark |
| --- | --- | --- |
| `dir`, `file` | +0, +0x40 | code |
| `level "<file>"` | +0x60: a list of level numbers, at most 45 (`0xe0be00`), count at +0xf1. The name is looked up among the kept levels (`0x7f1bd0`); a name that is not found, or already in the list, is skipped. Modifiers on the line: `sub_area`, `guest`, `bonus_level` | code |
| `name`, `text...` | text labels | code |
| `minikit "<model>"` | bit `0x10` of the flags at +0xc0 | code |
| `test_area`, `hub_area`, `bonus_area`, `no_completion_points`, `never_add_coins`, `can_use_builder`, `pickups_to_panel` | bits `0x20`, `0x40`, `0x4`, `0x2000`, `0x40000`, `0x1000000`, `0x200000` of +0xc0 | code |
| `episode_ending`, `has_chooser`, `dont_lose_coins` | one bit each: `0x10` of the byte at +0x51f for `episode_ending`; `0x40` and `0x8` for the two others, the byte they go to was not followed | code |
| `story_coins`, `freeplay_coins`, `coin_total` | +0xfc, +0x100 (each fills the other when it is 0), +0x118 | code |
| `true_hero` | read, effect not followed | code for the word |

At `area_end` an area without `dir`, without `file`, without a level that counts, or with `test_area`, is removed
(`0x6ac322`). **38 blocks, 22 kept**: `HUB` 0, the 20 story areas 1 to 20, `THERIDE` 21. The 16 others are 14 test
areas and two whose levels do not exist (`Bonus`, `BuilderTest`): `kind` is `test` or `dropped`.

- **Where an area starts.** The first level of its list, then the first one from there that is not a cutscene level
  (bits `0xe0`): `0x8187aa` with `0x6aa930`, and the free play start at `0x91dc04` (**code**). That story mode starts
  at the first level of the list without skipping is **inferred** (a comment of the file says so: `1-MainIntro` was
  "moved down here because if listed first it affects replaying the level"). Columns `first_level` and
  `first_playable_level`.
- **Its status screen.** The first level of the list with `status_level`, else the level named `<file>_status`
  (`0x6aa830`, **code**).
- **A level's area.** A level row keeps an area number at +0x5f and its place in that area's list at +0x60
  (`0x6aa930` reads them, **code**). Which area wins when several list the same level was not read: `levels.tsv` takes
  the first kept one (**inferred**) and lists the others in `other_areas`.

### `levels/episodes.txt`: the films

Parser `0x814b00`, maximum 8; the words and the record are in [fifth-film.md](fifth-film.md#tables-episodestxt-areastxt-levelstxt)
(**code**, read for that page). Four blocks: `name` (a text label), five `area "<file>"`, `finishstory_level`,
`postcredits_level`. The film of an area exists only here. What the game does with the two levels was not read:
the links `finish_story` and `post_credits` are **inferred**.

### The text file of an area and of a level

`levels/<dir>/<file>.txt`. The `character` lines are read by the parser around `0x7c66b9` (**code**):

| Line | Record | Mark |
| --- | --- | --- |
| `character "<name>" player` | the next of 16 party slots, in the order of the file; `InFreeplayParty` sets bit `0x80` of the slot | code |
| `character "<name>" resident` | the next resident slot; `expendable` and `boss` set bits `0x1` and `0x10` | code |
| `replay_character ... player/resident`, `animset`, `load_animset`, `include` | read by the same parser, not laid out | code for the words |
| `includesBigParty ActivePartySize <n>` | read at `0x6ab7fc` | code for the words, meaning inferred |

**The characters given in story mode are the `player` lines of the area's file** (`story_characters` of `areas.tsv`,
in the order of the file): that this party is the one of story mode, and that `InFreeplayParty` keeps a character in
the free play party, is **inferred** from the words. `area_characters.tsv` has every line, with `scope` `area` or
`level` (the level files mostly add residents). Which of the two files the game reads when, was not read.

### `levels/<area dir>/Compass.txt`

Read by `0x80b900`; its `LevelLinks_Start` block by `0x80c990` (**code**): `Link <from> <to> <door>`, two letters A
to E and a door name. That a letter stands for the level `<area file>_<letter>`, and that the block is the compass's
route from a level to another, is **inferred**: the 38 lines are the `route` rows of `level_links.tsv`, never
followed when computing what is reached. The `Trail_Start` blocks of the same file belong to the collectibles.

### The other lines

Every line of the level and area text files, the sets of `legosets.txt` and the sound overrides are laid out by
`tools/leveltext.py`: [level-text.md](level-text.md) says which reader of the game knows each word and which of a
level's texts it is handed. `levels/levelstxt.pak` holds the same lists for a build that reads paks
([fifth-film.md](fifth-film.md)).

### Music

`music` of `levels.tsv` is the `Trackbank "<bank>"` line of `levels/<dir>/<file>_audio.txt`, else of the level's own
text file (102 levels have one). `music_tracks` gives the bank's tracks from `audio/tracks.cfg` (`Class=file`). The
word is in the exe's table at `0xe156b0`, which only the pass over the sound text uses (`0x7f2960`, **code**,
[level-text.md](level-text.md)): a `Trackbank` line in a level's own text is not read. The nine levels that have one
also have a sound text, so the fallback is never taken. A cutscene list can name a bank of
its own (`TrackBank`, see `extracted/cutscenes/cutscenes.tsv`), and the logic can change it (`SetTrackBank`).

### Cutscenes

The lists under `cut/` ([cutscenes.md](cutscenes.md#the-lists-that-play-them)) give each take the level it plays in
(`level`), and what follows (`next_playcutscene`, `next_playlevel`). `levels.tsv` lists the takes of each level in
`cutscenes`; `areas.tsv` splits those of the area's list into `intro_cutscenes`, `midtro_cutscenes` and
`outro_cutscenes` by the word in the file name (**inferred** from the name).

## Links

`level_links.tsv`: `from`, `to`, `kind`, `via` (the door, the cutscene, the word), `mode`, `source`, `basis`,
`follows` (1 when the link counts for `reached` and for the story chains), `to_is_a_level`.

| Kind | Rows | From | Basis |
| --- | --- | --- | --- |
| `door` | 193 | the first target of a door of the level's `.giz` | code |
| `door_c` | 16 | its third target | code |
| `door_b` | 139 | its second target; 10 can be taken (`follows`) | code |
| `door_cutscene` | 10 | the cutscene a door names, when it plays in another level | code |
| `cutscene_next` | 45 | a take whose `next_playcutscene` plays in another level | code |
| `cutscene_end` | 48 | the `next_playlevel` of a take | code for the change of level, inferred for the field |
| `cutscene_set` | 2 | a level without a folder, to the level its cutscene plays in | inferred |
| `logic` | 7 | `GoToNewLevel` and `CompleteLevel` in the gizmo logic | code |
| `logic_cutscene` | 2 | `PlayCutscene` (logic and scripts) and `CompleteLevel cutscene=`, when the take plays in another level | inferred |
| `status_continue`, `status_exit` | 5, 21 | `status_continue_to_level`; `status_exit_level` (1 row), else back to `Hub_A` (20 rows) | inferred |
| `finish_story`, `post_credits` | 4, 4 | the film's `finishstory_level` after its last status screen; its `postcredits_level` after `credits` | inferred |
| `board` | 42 | the harbor's film boards to each area: `first_level` in story mode, `first_playable_level` in free play | inferred, code |
| `new_game`, `load_game` | 1, 1 | from the `titles_level` to the `newgame_level` and the `loadgame_level` | code (`0x7c8593`), inferred |
| `route` | 38 | `Link` lines of `Compass.txt` | inferred, not followed |

### Doors

The door record is in [level-files.md](level-files.md#the-fields-of-the-gizmo-records). A `.giz` belongs to every
level whose `common_dir` and `common_file` name it: the doors of `hub_a_tech.giz` are those of `Hub_A` and of
`Hub_A_Freeplay`. The three targets, all **code**:

- The record keeps them as level numbers at +0x2fe, +0x300 and +0x302; no first target means the door's own level
  (`0x6ff400`), and a second or third target equal to the first or to the door's own level is dropped (`0x6ff440`,
  `0x6ff510`).
- `0x7320f0` chooses. In plain story mode (`0x7dd980`: not free play `0xf7765c`, and two more tests not named): the
  **second** target when the first one's level was already visited (bit `0x4` at +0x2b of its save record) and both
  are in the same area, else the **first**. Outside story mode: the **third** target, else the first.
- With flag `0x40`: the third target when the first one's level is completed (bit `0x1` of its save record), else
  the first.
- `0x7323b0` then changes level. In free play, a target that is an `outro_level` is replaced by the area's status
  screen.
- A door that names a cutscene plays it first (`0x7a59c2`), unless `0x6ff1b0` says no (not read).

So `mode` is `story`, `free_play`, `story, target visited`, `any` (both modes lead to the same level), or `target
completed` / `target not completed` for flag `0x40`. 129 `door_b` rows cannot be taken (the two levels are in
different areas: `Hub_A`, `Loading` or `1-1PortRoyal_A` as second target of doors all over the game, leftovers of
the editor): they stay in the table with `follows` 0.

### Cutscenes

When a take ends, the player goes to the level the take asks for, or changes level (`0x7b3542` to `0x7b3597`,
**code**); that the level asked is `next_playlevel` is inferred from the lists. A take that plays in a level other
than the one the player is in loads that level as its set: the intro, midtro and outro levels are such sets, and one
set serves several moments (`2-1Pelegosto_IntroA` holds the intro, a midtro and the first outro take of Pelegosto).
One door names a take no list has: `3-3DutchmanEscape_Intro` (`to` empty in the table).

### Scripts and logic

`GoToNewLevel level=` (6) and `CompleteLevel` (2) of the `.git` and `_flow.led` files, `PlayCutscene` of the logic
(8) and `playcutscene` of the `.scp` scripts (5). `CompleteLevel` goes to the area's status screen (`0x7f2f90`
calls `0x6aa830`, **code**) and sets bit `0x1` of the level's save record. Only the takes that play in another
level make a row.

## The story chains

`story_chain` of `films.tsv` and of `areas.tsv`: through each area, the longest way along the story links from its
first level to its status screen (no link twice, no level twice but the sets of the cutscenes), then on to the
film's post-credits level and back to the harbor. It is **one way the links allow, not a record of the order
played**: a side room can come before the main one.

All four films read from start to end (`chain_complete` 1): 41, 37, 37 and 38 levels. Film 4 ends on
`4-PostCredits`, a row of `levels.txt` whose folder is not in the archives; its take plays in `4-MainOutro` and leads
to `Hub_A` (the `cutscene_set` link). `1-4JacksIsland_Midtro1B` is the other level without a folder that the story
passes.

Between two areas the chain goes through the harbor: a status screen leads back to `Hub_A`, and the film boards
(`Film1_Door` to `Film4_Door`, [fifth-film.md](fifth-film.md#the-harbors-film-boards)) lead to each area. Both are
inferred rows.

## What no link reaches

`reached` of `levels.tsv`: 1 when the links lead there from the `start_level` (`1-MainIntro`), 0 when not, empty for
object sets and dropped rows. Six kept levels are not reached:

| Level | What it is |
| --- | --- |
| `Loading`, `LoadingNight` | the loading screens: shown by the game itself, not through a link (inferred) |
| `2-2Upriver_MidtroA` | a set no take plays in; the midtro of the area plays in `2-2Upriver_Midtro1` |
| `3-4ShipwreckCove_C`, `4-1London_E` | rows whose folder is not in the archives ([level-files.md](level-files.md#rooms-the-game-no-longer-has)) |
| `Custard` | a `customiser_level` row whose folder is not in the archives; `Hub_D` is the other `customiser_level` |

`level_folders.tsv` gives each folder its role: `level`, `common scene of`, `area`, `part of <level>` (its `ai`
folder), or `unused`. 22 folders hold files and are named by no list: nine `builder/` sets, six `krawlies/` crowds
(five named after crowds of another game: `krawly_battledroid`, `krawly_clonetrooper`...), three `vfx/` sets, `2-bookends/2-mainintro_b`,
`3-bookends`, and the shared folders `krawlies` and `minikits`. 44 folders are named by a list and absent (`files`
0): the test levels and their areas, `Custard`, `Ropes`, `Bonus`, `ArtSlice`, `BuilderTest`, two builder sets, the
four levels without a folder above and the `tech` folders of four rows.
