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
