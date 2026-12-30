# The text files of a level

Every level has small text files beside its scenes: its settings, its sound overrides, the sets it shares with other
levels. `tools/leveltext.py` lays out every line of them and says, word by word, whether a reader of the game knows it
and whether that reader is handed the file the line is in.

    python -B tools/leveltext.py table extracted/levels   the tables
    python -B tools/leveltext.py words                    rewrites docs/memory/level-words.tsv from build/exe_mem.bin

Marks: **code** is read in the game's code (address given), **files** is counted in the game's files, **inferred**
is a reading of names or of the files that the code was not read for. Nothing here was checked in a running game,
except the one line quoted from [seamless-harbor.md](seamless-harbor.md).

## The tables

| Table | Rows | One row per |
| --- | --- | --- |
| `level_text_files.tsv` | 497 | text file: `roles` (what names it), `used_by`, its lines, those whose word a reader knows, those no reader receives |
| `level_text_lines.tsv` | 13,893 | line of every one of these files: `block`, `word`, `arguments`, `readers` (the readers that know the word there), `known_word`, `received` |
| `level_settings.tsv` | 467 | level kept from `levels.txt`: each setting word its own text sets as a column, the count of its camera zones, split areas, ripples, backdrops, sequences, surfaces, pickups, messages, and `lines_not_received` |
| `sample_overrides.tsv` | 331 | line of a `<level>_audio.txt`: `word`, `sample`, `settings`, the `platform` block it is in, `in_samples` (1 when `audio/samples.tsv` has the sample) |
| `level_sets.tsv` | 982 | line of a set list: `list`, the levels that load it, `word`, `name`, `flags`, and `through` when the line comes from a list a `Collection` line includes |
| `spellit_controllers.tsv` | 7 | `GoldBrickController` line: the build and the gold bricks it asks for |

The 497 files (**files**): 180 own texts of a level, 46 common texts (`tech/<level>_tech.txt`), 22 area texts, 102
sound texts, 110 `legosets.txt`, 19 lists under `levels/krawlies/`, 3 `spellitcontrollers.txt`,
`levels/builder/builderdefault/playeritemtypes.txt`, `stuff/status_screen/status_screen.txt`, and 13 files no kept
row of `levels.txt` or `areas.txt` names (`roles` = `none`: nine builder lists, three effect scenes, `wastage.txt`).

`known_word` is 1 when at least one reader knows the first word of the line where it stands (inside or outside a
block). `received` is 1 when a reader that knows the word is handed this file, 0 when none is, empty when the word
is unknown or when it was not read which text the reader gets (the `characters` reader, the status screen).

Counts (**files**): 12,686 lines start with a known word, 1,207 with a word no reader knows (92 different words out
of 355); 349 lines hold a known word in a file its reader is not handed.

## How the game reads a level's text

- **Three texts per level** (`0x7f3f80`, called at `0x7c8b58`, `0x7c8b96`, `0x7c8ba8`, **code**): the own text
  `levels\<dir>\<file>.txt`, the common text `levels\<common_dir>\<common_file>.txt` when `levels.txt` names one, and
  `levels\<dir>\<file>_audio.txt`. Each is loaded into a 64 KB buffer (`0x10000`) and goes through `0x823160`.
- **`0x823160` cleans the text before any reader** (**code**): a `;`, a `#` or a `//` drops the rest of the line; a
  lone `/` is dropped; `=`, `,` and `"` become spaces. So `farclip=55` is the word `farclip` and the argument `55`,
  and a quoted name cannot hold a space. The area text, the set lists and the item types do not go through it: there,
  `file.next_line` and `file.next_word` (`0x458e90`, `0x455ea0`) only know `;` as a comment and split on space, tab
  and comma outside quotes.
- **A reader is a pass over a whole text** (**code**): it opens the buffer (`0x459350`, which gives the pass a name:
  `levelbeforeload`, `socks`, `rippleeffects`...), registers word tables (`0x4563b0`, rows `{name, function}` ended
  by a null name) and offers the first word of each line to them (`0x456450`, compared without case by
  `0x473770`). A line whose word is in no table of the pass is skipped. The same text goes through many passes, so
  a line can be read by several, and a pass does not know the blocks of another: `side_view` inside a camera zone
  is also a word of the `after_load` table.
- **A block reader** (`socks`, `0x69a590`, **code**) only compares `sock_start` outside a block; inside, it compares
  `sock_end` and hands every other line to its table. A `sock_start` inside an open block is therefore an unknown
  word, and the `sock_end` left over later is one too (4 such lines). The other block readers were given the same
  rule by the tool (**inferred**). `camera_socks.tsv` ([paths.md](paths.md)) has the zones setting by setting with
  their rails; its `known_word` stops at the 70th of the 96 words (#274), this table's does not.

| Reader | Address | Words | Text it is handed |
| --- | --- | --- | --- |
| `before_load` | `0x7f4330` | tables `0xe153ac` (`in_space`, `override_nopickupgravity`), `0xe1d51c` (`max_railcreatures`, `slide_speed`, `lateral_slide_speed`; registered at `0x89f674`) and `0xc92860` (`KrawlieManager`, `BossFountainManager`, `BossCalypsoManager`, `BossKraken`; from the game's virtual function `0x441fd0`). A word in none goes to `0x44ab70` (`roll_axis`, `roll_special`), then to every registered system (`0x6cb480`, virtual `+0x5c`) | own (`0x7c9004`), **code** |
| `mid_load` | `0x7f4410` | table `0xe153c4`: `AIMessage`, `Message`, `load_collection_icons`, `Spyglass`, `Cannon` | the common text when the level names one, else its own (`0x7c99a4`), **code** |
| `after_load` | `0x7f44d0` | table `0xe153f8`, 86 words: clip distances, background colours, sea level, camera, shadows; the two other tables it is given are empty (`0xf7e238`) or null (`0x973e00`) | own (`0x7c9ce3`), **code** |
| `grabbers`, `backdrop`, `special_minikits`, `lightning` | `0x88f920`, `0x82dbc0`, `0x6c0050`, `0x88e010` | their block words and tables | own, right after `after_load` (`0x7c9cea` to `0x7c9cff`), **code** |
| `flowbox` | `0x825700` | `flowbox_start`, `type`, `name`, `flowbox_end`; the words of a sequence and of a group are compared in `0x864720` and `0x864db0` | own (`0x7c9ae3`), **code** |
| `ripples`, `terrain` | `0x88c600`, `0x8203e0` | `rippleeffects_start` block with table `0xe1aad0`; `surface` lines | own (`0x7ca0f7`, `0x7ca0fe`), **code** |
| `socks`, `split_settings`, `coop_override` | `0x69a590`, `0x829fc0`, `0x8285b0` | camera zones (table `0xe0a010`, 96 words; the values of `game` in `0xe15c78`), `area_split_settings_start` blocks (table `0xe18c18`), `Coop_Sub_Mode_Override_Start` blocks | the text beside the camera scene (`0x7c9d66`): the own text, or the common text when `<own>_cam.gsc` is missing and `<common>_cam.gsc` was loaded instead (bit 8 of `+0x28`, set at `0x7c974e`), **code** |
| `audio` | `0x7f2960` | table `0xe156b0`: `trackbank`, `SampleOverride`, `Platform`, `GroupOverride`, `SampleUngroup`, `SampleDisable`, `SampleForceLoad`, `GlobalReverb`, `GlobalLowPassFilter`, `GlobalFarScale`, `GlobalVolumeScale` | the sound text, only when the own text is not empty (`0x7c901c`), **code** |
| `characters` | `0x7c6650` | `character`, `replay_character`, `animset`, `load_animset`, `include` ([levels.md](levels.md)) | called through `0x7c6c10` from `0x6a9f64` and `0x7f360e`; which text each call gets was not read |

Every word of every reader, with the table row or the instruction that compares it and the function a table gives it,
is in [memory/level-words.tsv](memory/level-words.tsv) (626 rows, 22 readers). Its `kind` is `table` (**code**),
`line` (a string the reader's code compares, taken as the first word of a line) or `argument` (a string it compares,
taken as a later word). The split between `line` and `argument` is **code** for `socks`, **inferred** from the files
for the others. What each word does was not read: the columns of `level_settings.tsv` are the game's own names.

### What follows for the files

- **Settings in a common text are not read** (**code** for the passes, **files** for the counts): `after_load`,
  `ripples` and `terrain` only get the own text, and 8 `_tech.txt` files hold a `farclip`, a `nearclip` and six
  background colours, 9 a ripple block, 1 a `surface` line (140 lines in all). They look like a template left in
  place: 3 of the 9 ripple blocks use the words `start_colour_r` ... `end_colour_a`, which no table has.
- **`AIMessage` lines in the own text of a level that has a common text are not read**: 17 lines in 7 levels
  (`1-1PortRoyal_A`, `_B`, `1-5IslaDeMuerta_A`, `_B`, `3-2Locker_A`, `4-1London_C`, `_D`).
- **Camera zones in the own text are not read when the camera scene is in the common folder**: 6 levels
  (`camera_text` = `common` in `level_settings.tsv`), all of the harbor; `Hub_B_Freeplay` and `Hub_C_Freeplay` keep 7
  zones and `Hub_A_Freeplay`, `Hub_B_Freeplay`, `Hub_C`, `Hub_C_Freeplay` a split settings block in their own text.
- **Sound words in the own text are not read**: `Trackbank` (9 lines) and `SampleOverride` (25) are only in the
  table of the `audio` pass, which gets the sound text. The nine levels have a sound text with a `Trackbank` of its
  own, which is the one `levels.tsv` gives as `music`; the fallback of `tools/levelmap.py` to the own text is never
  taken.
- **`giz` is in no reader** (522 lines, in the lists of the level builder's sets: `giz <object> Icon <icon> map <map>
  name <label>`), nor is the string in the exe image: a studio tool's column.
- Checked in game once, for another purpose: a `farclip=6` in the own text `hub_a.txt` takes effect
  ([seamless-harbor.md](seamless-harbor.md)). That agrees with the table; nothing else here was run.

## The other files

- **Area text** `levels/<area dir>/<area file>.txt`: reader `0x6aae40` (**code** for the strings): `character`,
  `AIMessage`, `music`, `story_coins`, `freeplay_coins`, `includesBigParty`, `include`... and the
  `supercounter_start` blocks (`0x865060`, [collectibles.md](collectibles.md)). All 874 lines of the 22 area texts
  start with a word it knows.
- **`<level>_audio.txt`** (102, `sample_overrides.tsv`): 124 `SampleOverride`, 102 `Trackbank`, 80 `SampleDisable`,
  21 `SampleForceLoad`, 2 `Platform` and 2 `EndPlatform` lines (**files**). The `Platform` function (`0x5c86b0`,
  **code**) reads the names on its line; when none is `PC` it pushes a table whose only word is `EndPlatform`
  (`0x459040`, table `0xe01954`), so every line up to it is skipped. After a `Platform PC` block that table is not
  there, and `EndPlatform` is an unknown word, skipped like any other. 14
  `SampleDisable` lines sit in a `Platform wii` block and are never applied on PC (`received` = 0). 17 lines name a
  sample `audio/samples.tsv` does not have (`in_samples` = 0). What the settings after the sample name do
  (`volume`, `near`, `far`, `fallofftype`...) was not read.
- **`legosets.txt`** (110) and the lists of `levels/krawlies/` (19), reader `0x7f1580` (**code** for the strings):
  `level "<set>"` with the flags `NXG_only`, `Wii_only`, `update_tex_anims`, `render_scene`, `process_scene`, and
  `Collection "<path>"`, which includes another list. A level loads the list of its `dir`, then of its `common_dir`
  (`0x7c8d1e`, `0x7c8d8d`, **code**); an area's folder has one too (`0x8ad7aa`), and `levels\LegoSets.txt` is the
  list of every level (`0x7f199e`). That a set is the level of that name in `levels.txt`, and what the flags do, is
  **inferred**. 951 `level` lines, 28 `Collection` lines naming 12 of the 19 lists; 7 lists are named by nothing (`krawly_bats`,
  `krawly_battledroid`, `krawly_battledroidonly`, `krawly_clonetrooper`, `krawly_geonosiancitizen`,
  `krawly_geonosianzombie`, `krawly_wizard_temp`); 2 `legosets.txt` are in a folder no kept level or area has. One
  list holds the three marker lines of an unresolved merge (`<<<<<<<`, `=======`, `>>>>>>>`), which the reader skips.
- **`tech/spellitcontrollers.txt`** (3, harbor zones A, B, C), read at `0x75d7f0` (**code** for the strings): the file
  is `levels\<dir>\SpellItControllers.txt`, a line is `GoldBrickController SpellItName=<build> GoldBricksRequired <n>`
  and `//` starts a comment. 7 lines: 4 in A, 2 in B, 1 in C.
- **`playeritemtypes.txt`** (`levels\%s\PlayerItemTypes.txt`, `0x7f1470`), readers `0x74def0` (an item) and
  `0x6bac40` (a locator block), with the four tables of [memory/symbols.tsv](memory/symbols.tsv) (`tables.item_*`).
  132 `item_type` blocks, 4,849 lines. Neither reader compares `{`: the tool ends an item or a locator block at `}`
  (**inferred**), and the file has 312 `{` for 311 `}`. 169 lines start with a word neither reader has: `pickup_show`
  (101), `nobounce` (17, the table has `no_bounce`), `act_block4`, `act_block5`...
- **`stuff/status_screen/status_screen.txt`**: one line, `music "Status"`. The path is named at `0x93669f`; `music` is
  a word of the area reader, but which reader gets this file was not read.

## Left unread

- What each setting does, and the unit of its value: the functions of the tables were not read one by one.
- The words the registered systems take from `before_load` (`0x6cb480`). The 54 unknown first words of the level
  texts were looked up in the exe image: 47 are compared nowhere outside the readers above; `cost`, `gizmo`, `type`,
  `name`, `game`, `current` and `...` are also compared in functions that were not identified.
- Which text the `characters` reader gets for a level, and the arguments of the block words.
