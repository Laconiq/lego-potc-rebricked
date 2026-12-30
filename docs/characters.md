# Characters: adding one to the roster, and its outfits

How the mod adds playable characters and groups outfits behind one slot of the selection grid. The game's own
structures (character list, roster, save, grid) are in [docs/memory](memory/README.md#the-character-list-and-the-roster);
this page is the recipe. The `new-character` skill (`.claude/skills/new-character/`) walks through it.

## Three cases

| The character | What it takes | Example |
|---|---|---|
| Has a definition the game never sells | a row of `ROSTER` in `tools/characters.py`, its name if missing, its group | the cursed crew, Scarlett, the prologue's children (#154) |
| Is an outfit of an existing model | a brand new definition: copies of a close one's files, then as above | Will as captain of the Flying Dutchman (#155), Davy Jones before the curse (#158) |
| Has files but no definition | a row of `NEW_DEFS` and of `ROSTER`: the record, sheet and icon are added | Captain Teague (#156) |
| Needs a new model | a brand new definition with its own `.cd` and textures: not done yet | |

List the definitions with `python tools/characters.py list [<regex>]` while the game runs (number, roster or not,
definition name, shown name, folder): about a hundred minifigs are in the list and not in `chars/collection.txt`. Look at each one in
game before choosing it: some are unfinished (test slots, `Skeleton_Setup*`, two definitions with no sheet).
Without the game running, [the character tables](#the-character-tables) lay all of them out side by side.

## Captain Teague

Install `npm install --prefix build/teague --no-save @napi-rs/canvas@1.2.1` before building the roster.
The base patch draws Teague's plates and native DXT5 icon in `build/teague/art/` with `tools/teague_art.py`.
`tools/teague.py` gives him a separate face with Gibbs's expression clips, a feathered hat, an independent
hair attachment and four outfit textures. The normal build needs no lab shots. `study=True` retains the old
stand-in for the Port Royal comparisons only.

The HD pack adds the projected leather print and the temporary E4 portrait approved in #162. Rebuild with
`node tools/prop_art.cjs`, `python tools/animals.py` and `python tools/ui_pack.py` after preparing the batch
as described in the README. For the dedicated gallery and the private hub comparisons, see
`tools/teague_lineup.py`. Use the same `--teague` option after the vote file when approving that gallery.
A real render of him can replace it: see the portrait studio below.

## Portrait studio

`python -B tools/portrait_shot.py <name>...` renders HUD and selection portraits in game instead of upscaling the old
ones: each character alone in the Port Royal courtyard of the `showroom.py` copy, facing the camera, under the same
frozen light, with the same camera preset (`PRESET` in the script). A name is a spawn name (`showroom.py --list`) or a
character the mod adds (`NEW_DEFS`). It needs the development DLL (`build.bat`), and Teague's art build for him (above).

What the development DLL does for it (`src/portrait.h`, commands in its header):

- **Alone**: only the draws whose middle stands near the character; the sky, the sea, the studs and every other object
  are left out. The character casts no shadow (`portrait shadows off`), so no hat brim darkens the face.
- **No animation**: the skinned body is drawn with its bone palettes (vertex constants 92-145, the previous frame's in
  146-199) as identity, its bind pose: arms down, facing ahead. Head, hat, hair and torso are rigid parts carrying the
  idle lean in their own matrix: their rotation is dropped. The face is skinned on the head's matrix with its own
  expression bones, which put the eyes and mouth on the head: kept, with the head upright.
- **The expression**: the clock is stopped (`still on`, which also stops the motion blur that would smear the moved
  parts) and stepped a fixed amount between twelve samples (`clock step <seconds>`). The tool keeps the sample whose
  face lines (a high-pass of the grey levels) are closest to today's portrait, or to the samples' median for a new
  character: no blink, no grimace.
- **Flat background**: `portrait key r g b z` paints everything farther than `z` from the camera in one colour before
  grading and anti-aliasing. Each instant is taken on black and on white; the difference against the two backgrounds
  alone gives the exact coverage of every edge, hair and feathers included, and the colour under it.

The tool then crops the square fitted on Jack, Barbossa and Gibbs's original portraits around the head's pivot, cuts the
game's lower circle (centre 256, 255, radius 189 in 512 px: everything below the centre; hats and hair go past it above)
and writes, in `captures/portraits/shots/`: `<name>.png` (512 px, for the HD pack), `<name>.dds` and `<name>-128.png`
(the game's own 128 px icon, block compressed as DXT5 as it ships, and how it decodes), `<name>-shot.png` (the whole
frame), `<name>-samples.png` (the expression samples, the one kept outlined), `<name>.json` (preset, camera, hashes) and
`index.html`, which compares today's portrait, the render and the render as the game shows it, plus `<name>.pose`. They
are game content: never commit them. `--gallery` rebuilds only the page.

`<name>.pose` is the kept pose as drawn, per draw of the character and per pass (shadow map, scene, outline): its world
matrix, its bone palettes, the constants after the world matrices (56-61), its pixel shader constants (0-63: the light
the game eases toward where the character stands, and the shader's clock), and the positions of the face, which the
game morphs on the CPU into a dynamic buffer (stream 1: the mouth's shape lives there, not in the bones). `--again
<name>` draws it again (`portrait pose load`) with the camera placed as last time, instead of choosing. While a
portrait is shot, the sky's light holds still and no cloud shades the character. The 512 px PNG and the DDS then come
back byte for byte; the whole frame differs only by a level or two on a few hundred pixels of the legs, outside the
portrait. Using a render in
the pack goes through [portrait-sync](../.claude/skills/portrait-sync/SKILL.md) and Bastien's vote like any portrait.

## Completion

Every character the game sells counts in the completion: one point of `points.total` per roster line with
`buy_in_shop`, and one more for each such character owned ([docs/memory](memory/README.md), "Completion counts them by
itself"). 497 points in the original game, 520 with the 23 added characters. So each added one must be buyable, or no
save can reach 100% again: sold in the shop, walking in a hub set that a room of the port spawns, and on sale in a save
that finished its level before the line existed (`src/outfits.h` asks the game again with `area.put_on_sale(-1)`).

`python tools/check.py roster` (also `tools/characters.py check`, and run by `tools/package.py` before building the
release) fails when one of these is missing, and says what to do. Adding or removing a sold character changes the
total: set `EXPECTED_TOTAL` in `tools/characters.py`, and the figures of `CHANGELOG.md` (what a 100% save shows) and
`docs/memory/README.md`, in the same commit. Anything else that would count (a minikit, a red brick, a level) goes
through the same total: measure `points.total` in game and extend `problems()` before shipping it.

## An unused definition

All in `tools/characters.py`; the archive is `remaster/PATCH.DAT`, built by `tools/package.py` together with the
seamless harbor's (one archive: the game reads a single `PATCH.DAT`).

1. **Roster.** A row of `ROSTER`: definition name, the level whose completion puts it on sale, its price, and the hub
   set it walks in (`levels\hub\hubsets.scp`): it is bought by catching it in the port, so without a set it is never sold. Take the price
   of the game's own characters of the same level (`tools/dat.py cat chars/collection.txt`). The line goes before
   `custom_1`; a character the save already knows keeps its number, so existing saves are untouched.
2. **Name.** The grid shows the sheet's `name` label, looked up in `stuff/text/text.csv`. A missing label shows
   `***TEXT STRING ERROR***`; a label shared with another character shows the same name twice. Add the label in
   `names()`, in the 16 columns (English, American, French, German, Spanish, Italian, Danish, Russian, Czech, Polish,
   French Canadian, Latin American Spanish, Swedish, Norwegian, Brazilian, Dutch). Build a variant's name from the
   game's own words: its base name per column plus a suffix of the game (`CURSED` is `JACKSPARROWUNDEAD`'s), never
   English in a column. A shared label: give the sheet its own in `RENAME`. Where each word comes from: "Names in
   every language" below.
3. **Sheet.** A definition without a sheet in `chars/charstxt.fpk` has no name and default moves: `NEW_SHEETS` copies a
   close one's under its own label.
4. **Group.** Put it in its character's row of `kGroups` (`src/outfits.h`), in the order LB / RB should go. A
   definition that looks like the first of its group and has the same name (Hector_Barbossa and Hector_Brethren) stays
   out: two identical outfits in one slot read as a bug.
5. **Icon.** The grid and the HUD show `stuff\icons\<definition name>_NXG.tex`; the unused ones mostly have theirs.
   Check it at HUD size next to its group: the prologue's children are paler than the rest. A changed portrait goes
   through the `portrait-sync` skill and Bastien's vote.

Check in an isolated copy, on the 100% save (`tools/saves.sh load 100pourcent`, then `game.py start level=` and
`game.py load`; a direct `level=Hub_A` start loads no save, so nothing is owned):

- the name of each new character, in French and in Russian at least (`[dev] language=1049`): `characters.py list` reads them
  all from memory, a capture shows the font;
- the port sells it: it walks with its set's room, Y next to it then B shows its price, A buys it (characters in the hub are
  objects 0x1540 apart from player 1's, `0xf772f0`, number at `+0xe08`, position at `+0x24`: `game.py tp` next to one); the grid shows it locked until then;
- bought (`game.py give character <name>`), LB / RB reach it on its group's slot, and the count above the portrait
  counts it.

## A brand new definition

`NEW_DEFS` in `tools/characters.py` does it for a folder already in `chars/animprojects.pac` (Teague's `.cd`,
animations and combo were left in the game with no record). Proven first with `Rebricked_Test`, a copy of Scarlett (results in
[docs/memory](memory/README.md#the-character-list-and-the-roster)). In the same `PATCH.DAT`:

- `chars/pirates_minifig.apj`: a record in the "Char Def Files" list, at the end (numbers are places in the list and
  the save stores characters by number). Grow the blocks that contain it and the count, but not the last entry's
  `MOBJ`, which also ends at the end of the file: growing it swallows the new record, which then loads empty.
- `chars/animprojects.pac`: its `.cd` and `_default.as`, and `chars/charstxt.fpk`: its sheet. Packs are sorted by name
  within each extension's run (`insert_sorted`), the game searches them by halves: `charstxt.fpk` compares names as
  they are, `animprojects.pac` and `icons_tex.pak` in upper case.
- `icons_tex.pak`: `stuff\icons\<name>_NXG.tex` (DDS DXT5 128 × 128); the sheet's `icon` line plays no part.
- its name in `stuff/text/text.csv` and its roster line, as above.

The save has room for 704 characters, so about 300 new numbers. Without the patch, a save that owns a new character
loads normally.

## Names in every language

Every word of a name, in each of the 16 columns, comes from the first of these sources that has it:

1. **The game's own text** (`python tools/dat.py cat stuff/text/text.csv`): the same word on another character, in
   that column, with its capital or small letter. The game writes the suffix with a capital in French, German, Spanish,
   Italian, Swedish and Brazilian, in small letters in Danish, Russian, Czech, Polish, Norwegian and Dutch.
2. **The films' official name in that language**, for a proper name the game never uses: the dub's spelling, as the
   film's Wikipedia page or the franchise wiki in that language gives it. Note the source next to the name in
   `names()`. Most languages keep the English spelling; Russian transliterates.
3. **The ordinary word of that language**, for a common noun the game never uses, in the same form as the game's
   suffixes (a noun in brackets after the name).

Never English in a non-English column, never a word guessed without one of these sources. State of the names the
mod adds (audit of 2026-12-20, `characters.py names()`):

| Word | Source |
|---|---|
| Cursed (9 of the cursed crew, Barbossa) | the game: `JACKSPARROWUNDEAD` |
| Young (Weatherby) | the game: `WILLTURNERCHILD`, `ELIZABETHCHILD` |
| Lieutenant (Norrington) | the game: `LIEUTENANTGROVES`, `LIEUTENANTGILLETTE`, except Polish: the game writes *Pułkownik* (colonel) there, the mod the right rank, *Porucznik* |
| Gold, Gown (Elizabeth) | the game: `GOLDBRICK` for gold, `PINTELLDRESS` for the dress |
| Captain (Teague) | the game: `HECTORBRETHREN` |
| Teague | the films: unchanged in every Latin alphabet; *Тиг* in the Russian dub |
| Skeleton (Jack Sparrow) | not in the game: the ordinary word of each language |
| King Ferdinand | the game: `KINGFERDINAND` (the sheet asks for `KINGFERDINARD`) |

In Norwegian the game itself names several of Jack's outfits *Imaginær Jack* (Imaginary Jack) instead of *Jack
Sparrow*: do not copy that into a name built on his.

## The character tables

`python -B tools/character_tables.py table extracted/characters` writes six tables from the original game's archives
(nothing of `remaster/PATCH.DAT`; what the mod adds is only named, in `mod_roster`). They are game content: never
committed.

| Table | One row per | Rows |
|---|---|---|
| `characters.tsv` | definition of the character list, in the game's order | 391 |
| `character_names.tsv` | definition: its name label and the name in the 16 language columns | 391 |
| `character_unlisted.tsv` | definition (`.cd`) of the pack that no project lists: [outside the character list](#the-definitions-outside-the-character-list) | 38 |
| `character_sheet_fields.tsv` | line of a sheet, base sheet included, plus the sheets no definition reads | 19 900 |
| `character_parts.tsv` | object of a definition (`.cd`), listed or not: animation set, texture, attachment, layer, sound, rag doll | 27 885 |
| `character_uses.tsv` | character and place that names it: area file, script, cutscene | 3 646 |

The tool prints the counts and fails when they disagree with `tools/characters.py` (what `check.py roster` uses):
391 definitions, as [docs/memory](memory/README.md#the-character-list-and-the-roster) says; 91 roster lines, all kept
by the game; 43 counted in the completion (`ORIGINAL_SOLD`); with the 23 lines of `ROSTER`, `points.total` 520
(`EXPECTED_TOTAL`). 22 of the 23 have a row here (`mod_roster`): `Teague_Brethren` is a definition the mod creates.
18 definitions have no sheet and one (`MONKEY`) no `.cd`; 43 sheets are read by no definition of the list (the 13 base
sheets all belong to one): 34 are the sheets of definitions outside the list, 9 have no `.cd` at all. The tool also
fails when the `.cd` of the pack are not exactly those of the list plus those outside it (390 + 38 = 428).

### What is read in the game's code, and what is only copied

"Read in the code" means the function was disassembled (`tools/re/exe.py`, addresses in `docs/memory/symbols.tsv`)
and the tool does what it does. "Copied" means the value is written as the file gives it and its meaning is the
file's word for it. "Inferred" is said where a rule comes from the data and not from the code.

| Column of `characters.tsv` | From | Status |
|---|---|---|
| `number`, `project`, `folder`, `name` | "Char Def Files" of `chars/pirates_*.apj` | the order of the projects is read in the code: the suffix list at `0xc8eb40` (vehicles, creatures, faces, misc, small, skirt, minifig, builder; no `skirt` file exists). That a number is the place in that order is inferred, and agrees with what was seen in game (a definition added at the end of the minifig project got 391) |
| `sheet`, `base_sheet` | `chars/charstxt.fpk` | read in the code (`0x80af19`, `0x8010a0`): the sheet is `chars\<folder><name>.txt`; its first `txt_file "<x>"` line names `<x>.txt` of the same folder, read first, then the sheet itself when it holds other lines. The tool reads the base then the sheet in every case |
| `definition`, `model`, `animation_sets` | the `.cd` of `chars/animprojects.pac` | copied (`tools/chardef.py`); the path `<folder><name>.cd` is the one of docs/memory, not read again here |
| `face`, `hat`, `hair` | attachments of the `.cd` named `Face`, `Hat`, `Hair`; for hair also the layers named `Hair*_Mesh` or `Beard*_Mesh` | inferred from the names |
| `body`, `legs` | textures of the `.cd` in the folders `Body`, and `Hips`, `Leg`, `Skirts`: its `Character Texture` objects, and the texture files of its `Character Material Mapping` objects (the older class: 29 of the 38 definitions outside the list, one of the list) | inferred from the folder names |
| `name_label`, `name_en` | sheet word `name` or `name_char`, then `stuff/text/text.csv` | read in the code (`0x801210`): the label is looked up among the texts of type `Char` only (`0x46b3b0`, `0x4738f0`). That the lookup ignores case is inferred. 83 labels have no such text (vehicles, animals, townspeople the game never names on screen) |
| `weapons` | sheet words `default_item`, `clear_default_items` | read in the code (`0x804e20`): five slots, a sixth item is not kept, `always_got` sets a flag of the slot. That `clear_default_items` empties them is inferred from its name. The item names are not checked against the game's item list |
| `abilities` | sheet word `ability <name> [off]` | read in the code (`0x747760`): one bit per ability, `off` clears it. The names are not checked against the game's ability list |
| `flags` | every sheet word given alone, or with `on` / `off` | copied. Which words the game knows is in `character_sheet_fields.tsv` |
| `security_access`, `crew`, `side` (`baddie`, `neutral`), `hit_points`, `icon` | sheet words | copied. docs/memory: the `icon` line plays no part in the portrait shown |
| `roster_line`, `unlock`, `area`, `price`, `cheat_code`, `roster_flags` | `chars/collection.txt` | read in the code (`0x7d1462`): the words of a `collect` line, the last unlock word wins, a code is kept only when six characters long, a name that is not in the character list is skipped. That `------` means no code is inferred |
| `counts_for_completion` | the same line | read in the code (`0x7d1916`): an unlock word or `buy_in_shop`, a price above zero, no `no_progress`, and not `100_percent` nor `cheat_code_only` |
| `playable` | roster line, and no `can_not_be_a_player` in the sheet | inferred. The roster feeds the selection grid (docs/memory, seen in game); `can_not_be_a_player` sets bit `0x400` at `+0x104` of the character's data (read, `0x808d80`), what that bit forbids was not traced. It only removes `MINIKIT_BLACKPEARL` |
| `mod_roster` | `ROSTER` of `tools/characters.py` | the mod's own line: area, price, hub set |
| `level_areas`, `cutscenes` | `character_uses.tsv` | copied: the areas of its area files and scripts, and the number of cutscenes |

`character_names.tsv` names its columns after the locale keys of `tools/guides.json`, in the order of the columns of
`text.csv` (ENGLISH `en`, AMERICAN `en-us`, FRENCH `fr`, GERMAN `de`, SPANISH `es`, ITALIAN `it`, DANISH `da`,
RUSSIAN `ru`, CZECH `cs`, POLISH `pl`, FRENCH CANADIAN `fr-ca`, LA SPANISH `es-la`, SWEDISH `sv`, NORWEGIAN `nb`,
BRAZILIAN `pt-br`, DUTCH `nl`): the pairing is inferred from the language names, which column the game shows for a
`LanguageVal` was not read.

`character_sheet_fields.tsv` keeps every line: `reader` is the function the game runs for the word, `column` the
column of `characters.tsv` that carries it. The sheet reader (`0x80a780`) walks two word tables, read in the code:
the engine's 583 words at `0xe15f58` and this game's four at `0xc91190` (`skeleton`, `crew`, `piratelord`,
`AnimalRideon`); both are rows of `docs/memory/config-words.tsv`. `0x7e5ed0` is an empty function: the word is known
and does nothing on PC (the `layers_*` lines, `anim_start`). `icon` and `txt_file` are read by code outside the
tables. An empty `reader` (40 words and three stray marks, 1 345 lines) means the word is in neither table: 30 of them, such as
`water_gravity`, `head_joint`, `hat_layer_index`, `builder_ability`, `slam_gravity`, appear nowhere in the exe, so
the game cannot read them (read in the code: a string search); the ten others (`action`, `fpsec`, `cycle`, `anim_end`,
`force2d`, `moving_icon_end`...) exist as strings used by other code, probably the readers of the `anim_start` and
`moving_icon_start` blocks: not traced. How a line is cut into a word and a value (comments after `;` and `//`, the
word ends at a space or `=`) is inferred from the sheets, not read in the game's tokenizer.

`character_uses.tsv`: `area file` rows are the `character "<name>" player|resident|cutscene` lines of the `.txt`
files under `levels/`, read from the archives; `script` rows are the character types of
`extracted/levels/script_refs.tsv` (`tools/scripts.py`), `cutscene` rows the actors of
`extracted/cutscenes/cast.tsv` (`tools/cu2.py`): run those two first, the tool says when one is missing. All copied:
the game's readers of these lines were not traced. A name that is no definition keeps its row, with an empty number
(131 rows: mostly the face rigs and stand-ins of the cutscenes, and typos such as `MalloCVt`).

### The definitions outside the character list

`chars/animprojects.pac` holds 428 `.cd`. 390 belong to the character list (`MONKEY` has none); the 38 others are an
entry of no "Char Def Files" list of the `chars/pirates_*.apj` (read in the files), so they have no number.
`character_unlisted.tsv` lays them out with the columns of `characters.tsv` (`number`, `project` and the roster
columns stay empty), their objects are rows of `character_parts.tsv` and their sheet lines rows of
`character_sheet_fields.tsv`, both with an empty `number` and their name. They are not in `character_names.tsv`.

That the game cannot use a definition without an entry is inferred: the character list is built from the projects
([docs/memory](memory/README.md#the-character-list-and-the-roster)), and Captain Teague's files only became a
character once a record was added. `chars/hgopathnames.txt` (391 lines, one per listed definition; the game never
opens it) has no line for them either: the three names of `Builder\` it holds are those of their listed twins.
What the game does with an area file or a cutscene that names one of them was not traced.

| Column | What | Status |
|---|---|---|
| `model_in_archives`, `missing_files` | whether the model, and every other file the definition names (fields whose name holds `File`), is in the archives | read in the files. The lookup (under `chars/` or `chars/minifigs/`, as `_nxg.ghg`, `.tex`, `_nxg.tex` or `_nxg.gsc`) is inferred; on the listed definitions it finds 1 875 of the 1 878 files named |
| `missing_animation_sets` | its animation sets with no `.as` of that name in the pack | read in the files; not a sign of an unused definition: 86 listed ones name such a set too (`Ability_Switches`, `Combo_Pintell`...) |
| `sets_in_projects` | its animation sets that a project lists in its own folder, with the project | read in the files: the animations are loaded, the definition is not |
| `icon_file` | `stuff/icons/<name>_nxg.tex`, when the archives hold it | read in the files |
| `listed_same_name`, `listed_in_folder` | the number of the listed definition of the same name, and the listed definitions of its folder | read in the files |
| `mod_roster` | as in `characters.tsv`; `Teague_Brethren` is the one the mod gives a record (`NEW_DEFS`) | the mod's own line |
| `why` | the facts above as one line, plus `not dressed` for a minifig with a face and no body print, hat or hair | read in the files. The kinds below are inferred from them |

Why each one is out of the list, by kind (inferred from the files; no note of the developers says it):

| Kind | Definitions | What the files show |
|---|---|---|
| An older copy of a listed definition | `Builder\LEGO_BASEPLATE`, `LEGO_CREATURES`, `LEGO_PROPS` | the list has the same three names in `MiniFigs\LEGO_*\` (335, 337, 336). These name a model that is not in the archives (`SUPER_GENERIC`) and 7 to 9 textures and parts that are not either (`Body_MolaRam`, `Hair_Indy_Black`: another game's) |
| A minifig never dressed | `Bailiff`, `Barmaid`, `Blunt`, `Chaplain`, `Ezekiel`, `Father`, `Foreman`, `Highwayman`, `Jailor`, `Lejon`, `Morey`, `OldBill`, `PaintedLady`, `PrimeMinister`, `Purser`, `TwoHead`, `Urchin`, and `Andrew_Lieutenant`, `Groves_Lieutenant` | the same blank 19 times: the face `FACE_MALE` (the women too), the plain colours `LEGO_LIGHTNOUGAT` and `LEGO_RED`, red legs, no body print, hat or hair. Model, sheet and every file named are there. 17 still have their animation set in `pirates_minifig.apj` (not `Father` nor `Groves_Lieutenant`: `sets_in_projects`). Eight have a name in the 16 language columns (`Chaplain`, `Ezekiel`, `Lejon`, `Morey`, `PrimeMinister`, `Purser`, `TwoHead`, `Urchin`); `Lejon`, `Urchin` and `Andrew_Lieutenant` have an icon. `Ezekiel` and `Purser` are residents in area files of the fourth film, `Urchin` an actor of one cutscene. The two lieutenants are in the list under other names (`LieutenantGillette`, `LieutenantGroves`: inferred from the names) |
| A soldier whose files are gone | `BritishSoldier` | its two body textures and its hat are not in the archives, its animation set has no `.as`, its name has no text |
| An earlier name or variant of a listed character | `PintellDress` (listed: `Pintell_Dress`), `QUEENEANN_MAINSAIL` (`QUEENANN_MAINSAIL`), `FACE_ELIZABETH` (`FACE_ElizabethSwann`, same model), `ElizabethSwann` and `Elizabeth_WhiteGown` (`Elizabeth_RedGown`, their base sheet and name), `JackSparrow_Zombie` (`JackSparrow_Undead`), `SyrenaLegs` (`SyrenaMermaid`, `SyrenaMermaid_B`), `QuartermasterZombie` (`Quartermaster`, same name), `SniperDummyChar` (`DUMMYCHAR`, same model), `LEGOBuilder` (`LEGO_Props`, same name label) | the first three have no sheet and `QUEENEANN_MAINSAIL` no model; the others are complete and dressed (model, sheet, body, every file named). `JACKSPARROWZOMBIE` has no text. `ElizabethSwann` and `Elizabeth_WhiteGown` wear the same white gown; the second has an icon. Which listed definition replaced each is inferred from the names |
| A rig or a stand-in | `SUPER_MINIFIG` (the shared minifig model alone), `FACE_GENERICMALE`, `Pirate1`, `KRAKEN_TENTACLETEMP` | `FACE_GENERICMALE` and `Pirate1` name a model that is not in the archives (`SUPER_MINIFIG_V2` for `Pirate1`, which has no sheet and no animation set either). `KRAKEN_TENTACLETEMP` is complete, its sheet is named `BASSILISK`, and one cutscene still names it as an actor (`2-5kraken_introb`) |
| Complete, without an entry | `Teague_Brethren` | model, sheet, body, hat, animation set in the project, every file named; its name label `TEAGUE` has no text. The mod adds its record ([above](#a-brand-new-definition)) |

For #154: the outfits that only need an entry, a name and an icon are the rows of `character_unlisted.tsv` with
`model_in_archives` 1, an empty `missing_files`, a `sheet`, a `body` and an empty `listed_same_name`: `ElizabethSwann`,
`Elizabeth_WhiteGown`, `JackSparrow_Zombie`, `LEGOBuilder`, `QuartermasterZombie`, `SyrenaLegs` and `Teague_Brethren`.
The 19 blanks would need a whole outfit first. Whether their animations hold in play was not checked: none of them
was loaded in game.
