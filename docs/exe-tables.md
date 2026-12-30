# The tables compiled into the exe

Some of the game's data is in no file of the archives: it is compiled into `LEGOPirates.exe`. `python -B
tools/exetables.py table extracted/exe` lays it out; `list` prints one line per table with its address and whether
the image agrees with the exe on disk. Addresses are those of the Steam version (`docs/memory/README.md`), and every
one below is in `docs/memory/symbols.tsv`.

Each fact is marked **code** (the function was disassembled with `tools/re/exe.py`), **data** (read in the table
itself) or **inferred**.

| Table | Rows | From | What |
|---|---|---|---|
| `red_hats.tsv` | 20 | exe `0xc8e948` | the Red Hats: save variable, definition, English name, price, code, effect bits |
| `red_hats_engine_default.tsv` | 20 | exe `0xe0be28` | the engine's own list, another game's: not used |
| `extras.tsv` | 69 | exe `0xe1b148` | every extra the engine knows by name, and which of them the game sells |
| `cheat_codes.tsv` | 21 | exe and `chars/collection.txt` | every code the code screen accepts |
| `pickups.tsv` | 12 | exe `0xc8ef50` | the pickup kinds: letter, stud value |
| `abilities.tsv` | 4 | exe, code at `0x42e960` | the abilities a character sheet can name |
| `items.tsv` | 132 | `levels/builder/builderdefault/playeritemtypes.txt` | the weapons and items: a file, not an exe table |
| `text_ids.tsv` | 288 | exe `0xe177c0`, `0xc0e058` | the texts the exe asks for by number |
| `name_tables.tsv` | 3,090 | exe, 31 tables | the other name tables, one row per name |
| `tables.tsv` | 53 | | the list of all of them: address, row size, rows, compared with the exe on disk |

## The image and the exe on disk

The tables are read in `build/exe_mem.bin`, the image `tools/re/exe.py dump` takes from the running game. On disk
only the code section of the exe is encrypted: `.rdata` and the initialised part of `.data` (up to `0xe39800`) are
in clear, 602 pages of 603 and 395 of 429 identical to the image (measured on the image of 2026-12-20). So
`exetables.py` compares each table with the file, and `tables.tsv` says `same`, `<n> bytes differ` or `not in the
file`.

- **No table of this page is changed by the mod.** Two differ, both written by the game itself (inferred: the new
  values stay inside the exe): the six first labels of the text numbers, null in the file, and the third word of
  four rows of `item_names_in_code`.
- **The mod's hooks show in `config-words.tsv`** (issue #248): 68 bytes of the `pcconfig.txt` table (`0xdb6508`)
  differ and 17 of its functions point out of the exe, into the DLL. The script action tables differ too (227, 6
  and 276 bytes) but point nowhere outside the exe: written by the running game (inferred).

## Red Hats

The list is asked from the game object, slot `0x29c` of its table, at `0x942408`: the game's class answers
`0xc8e948` (`0x40d050`), the engine's class `0xe0be28` (`0x6adc40`), a list with other extras and a code on every
row that this game never reads. `hats.setup` (`0x821b20`) keeps the pointer, counts the rows up to the one without a
definition and clears the area, level, "on" and order of each. (code)

A row is 24 bytes (code, through the functions named in `symbols.tsv`):

| Offset | Type | Content |
|---|---|---|
| `+0x00` | pointer | its definition, a row of `extras.tsv` |
| `+0x04` | i32 | price in studs (`0x43d183`, `0x41ac99`) |
| `+0x08` | char[7] | code, compared with what the code screen holds (`0x821cd5`); `------` on all 20 |
| `+0x0f` | i8 | area tied to the hat, -1 for none: set by a `redbrick_cheat` or `redbrick_extra` line of an area (`0x821890`, called at `0x6ada36`) |
| `+0x10` | i16 | level tied to the hat, -1 for none: the same words in a level's lines (`0x8218e0`, called at `0x7f5cc7`) |
| `+0x12` | u8 | 1 on all 20: the level file's word is ignored for such a hat (`0x7f59af`) and the shop numbers it by a running count (`0x82296f`). Not "already given", as `symbols.tsv` said of `hats` |
| `+0x13` | u8 | switched on in the Extras menu (`0x821605`) |
| `+0x14` | u8 | order among the hats tied to an area or a level |

- The 20 rows are in the order of the 20 variables the save keeps (`vars.saved_names`, `0xc8f468`): the definition
  `CHEAT_SCOREX2` is the variable `cheat_scorex2`. (data: the 20 names match, case aside) `number` starts at 0, as in
  `collectibles.tsv` and as the game counts them (`hats.buy`).
- No area or level file of the archives has a `redbrick_cheat` or `redbrick_extra` line (the second is only named
  in the studio's build changelogs), so no hat is tied to an area or a level. (files)
- Prices run from 25,000 (Disguises) to 2,500,000 (Treasure x10): 11,750,000 studs for the 20. (data)
- `name_en` is the text of the definition's label in `stuff/text/text.csv`: at start the game looks each definition
  name up among the texts and keeps the name itself when there is none (`0x821490`). (code)

### What a definition's bits do

A definition is 16 bytes: name, text (filled at start), 64 bits of flags. The flags of the hats that are on are
combined into one word at `+0x10` of the hat list (`0x8214f0`), which the rest of the game tests (`0x821580`).
Read in the code:

| Bits | Effect |
|---|---|
| `0x4`, `0x8`, `0x10`, `0x20`, `0x40`, `0x80` | the stud multiplier (`hats.multiplier`, `0x8216b0`): x2, x3, x4, x6, x8, x10, each applied in turn, so the five the game sells give x3840 together. x3 (`CHEAT_SCOREX3`) is not sold |
| `0x2000000` | usable without being bought (`0x822697`); only `CHEAT_ADAPTIVE_DIFFICULTY`, which the game does not list |
| `0x8000000` | left out of the Extras menu (`0x822630`); on no definition |
| `0x400000` | switched off by `0x8217d0` when it is called with 1, and not switchable in some levels (`0x8226f9`). Which levels: not read |
| `0x20000`, `0x40000` | counted as on without being switched on while two globals allow it (`0x821537`). Not understood |

The other bits (`0x200`, `0x400`, `0x4000`, `0x8000`, `0x10000`, `0x80000`...) are tested one extra at a time
across the game through `0x821580` and were not followed. The `effect` column only says what the table above
covers.

## Codes

The code screen holds six characters, each an index into `ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789` (`0xe18854`), and
calls `codes.check` (`0x821c70`) with the text. In order (code):

1. `N0CUT5`: when the byte at `+0xa0` of the cutscene player is 0, sets it to 1. What that byte does was not
   followed (inferred from the code's spelling: no cutscenes).
2. The code of each Red Hat that is not bought yet: buys it. All 20 codes are `------`, which the screen cannot
   spell, so **no Red Hat has a code**.
3. The code of each roster line (`+0xe` of a collection entry): unlocks the character.
4. Two callbacks at `0xf7bda0` and `0xf7bda4`, both null in the image and never written by the exe.

The comparison ignores case (`0x473770`). The characters' codes are in `chars/collection.txt`, a file: 44 lines
carry a `cheat_code` word, 20 of them a real code, the same 20 as `extracted/characters/characters.tsv` (checked:
same characters, same codes). `cheat_codes.tsv` holds those and `N0CUT5`.

## Pickups and stud values

`pickups.kinds` points to a block at `0xc8f340`: the rows (`0xc8ef50`), the count (12, u16 at `+8`), then the kind
that is the minikit (`+0xb`: 4), the red hat (`+0xd`: 6) and the gold brick (`+0xf`: 7). A row is `0x54` bytes:
name, two texts (an appearing animation and an object name, inferred), flags at `+0xc`, the letter of the level
files at `+0x14`, three floats at `+0x20` (inferred: two sizes and a time), the function called when it is taken at
`+0x34`, the stud value (u16) at `+0x3c`.

- **Silver 10, gold 100, blue 1,000, purple 10,000** (data); the value is read at `0x752a2d` and multiplied by
  `hats.multiplier`. (code)
- The eight other kinds are worth nothing: `Minikit` (m), `Heart` (h), `Red Brick` (r), `Gold Brick` (G) and the
  four map pieces `MapNW`, `MapNE`, `MapSE`, `MapSW` (w, x, y, z).

Other prices are in files, not in the exe: the characters' in `chars/collection.txt` (`characters.tsv`), the
studs an area asks for "true pirate" in the `story_coins` and `freeplay_coins` words of its text file
(`levels/<film>/<area>/<area>.txt`; that these are the true pirate amounts is inferred from the names).

## Abilities, weapons and items

- **Abilities**: the character list keeps up to 16 name hashes (`+0x74`, count at `+0xb4`). The game registers four
  at start (`0x42e960`), in this order, which is the bit of each in a definition's byte `+0x4c`:
  `RebuildableAfterDeath`, `CanRebuildDeadChars`, `IsCursed`, `CanUseSlurpTeleports`. (code) They are the only four
  the sheets use (`characters.tsv`).
- **Weapons and items** are not an exe table: `default_item` looks a name up among the item types loaded from
  `levels/builder/builderdefault/playeritemtypes.txt` (`0x6e1a00`, rows of `0x168` bytes). `items.tsv` has one row
  per `item_type` block, 132, with its object, damage, kind and flag words, and the count of `act_*` and `sfx_*`
  lines. `kinds` and `flags` are the words found in the exe's two tables `item_kinds` (`0xbe2940`, 51) and
  `item_flags` (`0xbe2c80`, 59). That those two tables are the reader's is inferred from the names. The 37 item
  names the character sheets use are all in the file but `LEGO_Parrot`.
- One brace of that file is never closed (312 `{`, 311 `}`); the tool starts a new item at each `item_type`.

## Achievements

**None found.** The image holds no text with "achiev" or "trophy" but the script action `SetAreaAchievement`
(`0x953130`), which sets bit `0x80` of an area's record `+9` for the word `superkit_built` and that no script of the
archives calls; the import table names no Steam or Games for Windows library (14 DLLs: Direct3D, input, sound and
Windows). The texts about achievements in `text.csv` are the Xbox 360's. (code and data; that the PC game has no
achievement at all is inferred from that)

## Text numbers

The exe asks for a text by number (`0x81a650`, on the object at `0xe177a0`). Two lists of {number, label} give the
numbers: the engine's 211 (1 to 211, `0xe177c0`) and the game's 77 (212 to 288, `0xc0e058`). `text_ids.tsv` adds the
English text of each label; 74 labels have none in `text.csv` (texts of other games, and the six error texts).

## The other name tables

`name_tables.tsv` has one row per name of 31 more tables, with the other words of its row as text, address or
number. `tables.tsv` gives the address, row size, count and a one-line description of each. Row boundaries are the
addresses the code uses; **what each table is for is inferred from its names**, nothing more was read:

- items: `item_kinds`, `item_flags`, `item_animations` (52 `act_*`), `item_sounds` (16 `sfx_*`),
  `item_names_in_code` (8), `grab_flags` (50), `bolt_flags` (50);
- characters: `character_names_in_code` (45), `character_classes` (7), `character_classes_engine` (27, another
  game's), `crowd_creatures` (13), `customiser_parts` (24), `test_definitions` (12), `animations` (1,743),
  `animation_flags` (20), `character_sounds` (32);
- levels: `level_code` (51 levels with functions of their own), `hints` (29), `area_modes` (13), `title_levels`
  (9), `cutscene_words` (55), `camera_words` (54);
- pictures and effects: `glows` (56), `particles` (148), `vehicle_particles` (74), `pickup_colours` (9),
  `scene_objects` (107), `icons` (90), `batman_objects` (154, another game's);
- languages: `languages` (21), `text_languages` (11).

**Found and not laid out**: the shader constant tables (one copy per shader, about 50), the key and button names per
language (`keys.words`), the vehicle and particle text words (`0xe19318`, `0xe06068`, `0xe190a0`...), the gizmo
editor's labels (`0xdf9530` to `0xe02ad4`) and the C runtime's own tables. The word tables already in
`docs/memory/` (script actions, conditions, config words) are only compared with the disk here.
