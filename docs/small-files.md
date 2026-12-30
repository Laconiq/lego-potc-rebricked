# The small files nothing else reads

A handful of files of the archives belong to no format of the other pages. `python -B tools/smallfiles.py table
extracted/misc` lays four families out as tables; the rest is described here. The interface's five Lua scripts are in
[gui.md](gui.md).

| Table | Rows | What |
|---|---|---|
| `frame_budgets.tsv` | 415 | the studio's frame budget sheet, one row per level and discipline |
| `texture_scripts.tsv` | 21 | the two texture scripts, one row per line |
| `opened_files.tsv` | 7,639 | the files the studio's own runs opened, and whether the PC archives hold each |
| `builder_parts.tsv` | 406 | the base maps of the level builder's parts, one row per part; the PC game does not read them |

## Texture scripts (`stuff/ats/*.ats`)

`stuff/ats/ats.txt` lists two scripts, `coin.ats` and `coin_pause.ats`. A script is text: a `Scriptname`, an optional
`ScriptMask`, labels (`name:`) and one command a line, comments after `;`. Both scripts do the same thing: wait a
random time of up to 30, then step a texture from picture 0 to picture 31 and start again, which is the turning coin.

    Scriptname "coin"
    Start:
        Rate    2,0
        wait    0,30
    coin:
        Repeat
        TexAdj  1,0,31
        UntilTex = 31
        Tex     0
        Goto    coin

**Read in the exe**: the parser's table of words is at `0xd1bc78`, 21 rows of {name, function}: `scriptmask`, `tex`,
`texr`, `texadj`, `texadjr`, `wait`, `rate`, `on`, `off`, `label`, `goto`, `btex`, `gosub`, `ret`, `repeat`,
`repend`, `untiltex`, `end`, `scriptname`, `xdef`, `xref` (functions `0x4e2f30` to `0x4e36d0`). Each function reads
its arguments from the text and writes 16-bit words into the script being built (`texadj` writes 2 and three
arguments, `0x4e2ff0`): a script is compiled once and then run. The update of the texture animations (`0x4e45b0`,
the one that advances the `TANB` entries of the scenes, see [nu20.md](nu20.md)) runs every live script each frame
(`0x4e3920`), which is how a script reaches the entries that carry its id.

**Not traced**: what loads `ats.txt`. The exe image holds no text naming the folder or the extension, and the lists
of opened files below do not name the scripts either, so whether the PC game runs these two at all is not known.
The meaning of each word's arguments is read from the two scripts only (`TexAdj step, first, last`; `Rate` and
`wait` take a value and a random part).

## The frame budget sheet (`levels/frameanalyser.csv`)

A spreadsheet of the studio: for the whole game (`*`) and for each of 68 levels, the share of a frame each
discipline may spend (`gameengine`, `finishing`, `technical`, `character`, `vehicle`, `vfx`), with the person
responsible. The whole game's line gives the target: 25 ms a frame, 1,200,000 triangles and 5,000 draw calls (24 ms,
500,000 and 3,000 on the Wii). Only the milliseconds are filled in for the levels. `stuff/frameanalyser_nxg.gsc` is
the scene of the on-screen display that went with it. The exe image names neither file: a development tool, not
used by the released game (**inferred** from the absence of the names).

## The lists of opened files (`nufilestat-opened*.txt`)

Four lists at the root of the archives, written by the studio's file system while the game ran: every file it
opened, one path a line, `__DISC__` first. `nufilestat-opened.txt` is the union (7,593 paths), `_pakfilecontents`
the files inside packs (5,557), `_qagen` a shorter run (577), `_manual` two paths added by hand.

They come from a console build: 951 `.xma` sounds, 1,959 `.cbs` and 1,078 loose `.an3` that the PC archives do not
hold. Of the 7,639 paths, 3,600 are in the PC archives, and 5,965 of the 9,574 PC files are in no list (every
`.wav`, most scenes). So a file missing from the lists is **not** an unused file; the lists only say what a console
run touched.

## The builder base maps (`levels/builder/builderbasemap/*.txt`)

406 text files (CRLF, no byte order mark), one per part of a level builder: `brick1x1.txt`, `plate2x4.txt`,
`arch1x4x2.txt`, `baseplate32x32.txt`, and props (`aragogbuilder`, `timeturner`, `boggartchest`: names of LEGO Harry
Potter).

    TYOffset 2
    carry 0 0 0
    mapx 4
    mapz 1
    mapoffx 2
    mapoffz 0
    heightmap
    3 3 3 3
    basemap
    0 T2 T2 0

**Nothing in the PC game reads them** (**read in the exe image**, by absence; `build/exe_mem.bin`, 17 MB, searched
as bytes in any case, as 8-bit and as 16-bit text):

- none of the file's words is there: `basemap` (so no path can name the folder), `heightmap` (but for the unrelated
  `s_BlockVehicleUsingKrawlyHeightMap`), `mapoffx`, `mapx`, `tyoffset`, `ignoretiles`, `studsnap`, nor `carry` as a
  word of its own;
- a part is named by the `map` word of a piece line of the builder's lists (`giz TreeFruit_ob icon Icon_Tree_Fruit
  map TreeFruit name BUILDER_FRUITTREE unlock 0 Menu Prop GridPos 0 Cost 0`): 522 such lines in seven text files of
  `levels/builder/` name 149 maps. The words of those lines are not in the image either (`giz`, `map` and `unlock`
  as words of their own, `gridpos`, `itemcontainer`, `yshift`, `wirefrom`), nor is `buildertextfiles`, the name of
  one of the lists: the reader of the piece lists is gone too, so no code can build the path from a part name;
- the `.txt` names the image does hold (`tools/re/exe.py strings "\.txt$"`) are the level, character and stuff
  files of the other pages; the builder folders the game does load (`BuilderDefault`, `BuilderVFX_Gen`) are loaded
  as shared level sets ([level-files.md](level-files.md)).

The studio's lists of opened files (below) name all 406, but only the list of what the packs hold
(`_pakfilecontents`, and the union): the files sit in `levels/levelstxt.pak`. The list of a played run (`_qagen`)
names none. **Inferred**: the data of the level builder of LEGO Harry Potter, kept in the archives with the builder
sets the game does reuse; a studio leftover.

`builder_parts.tsv` lays them out all the same, one row per part. Everything below is **read from the files alone**:
with no reader, what a value does cannot be checked.

| Column | From | Files that have it | What is seen |
|---|---|---|---|
| `map_x`, `map_z` | `mapx`, `mapz` | 405, 406 | the size of the two grids, 1 to 32 |
| `map_off_x`, `map_off_z` | `mapoffx`, `mapoffz` | 406 | an offset inside the grid (**inferred**: the stud the part is held by) |
| `ty_offset` | `TYOffset` | 355 | one number |
| `carry` | `carry` | 370 | three numbers, `0 0 1` most often |
| `other` | `ignoretiles` 15, `global` 13, `studsnap` 12, `flatten` 5, `renderscale` 2, `nowtontop`, `embed`, `global_z` 1 each | 44 | the rarer words, with their values |
| `piece_lines` | the piece lists | 143 above 0 | how many `giz` lines name the part with `map`; 263 parts are named by none, and six maps the lists name have no file (`cacti1`, `cacti2`, `grapple`, `rat`, `roadsign`, `swings`) |
| `heightmap`, `height_values`, `heights_fit` | the lines after `heightmap` | 406 | `map_z` rows of `map_x` cells (`/` between rows): 28,150 cells, 21,004 `T<n>` (up to `T61`), 4,304 numbers (up to 40), 2,835 `x`, and six typing slips (`T` alone, `TT3`, `TT15`, `v`, `b`) |
| `basemap`, `code_values`, `codes_fit` | the lines after `basemap` | 406 | the same grid: 28,136 cells, 13,173 numbers (up to 16), 11,959 `T<n>` (up to `T48`), 3,004 `x` |

`heights_fit` and `codes_fit` are 1 when the grid has exactly `map_z` rows of `map_x` cells: 403 and 404 files. The
others are `fencestraight`, `picnictable` and `temp18x18` (which has no `mapx`). Letters are written in either
case (`T1`, `t1`, `x`, `X`); four files have `basemap` before `heightmap`, and two have a `studsnap` line inside
the height grid. **Inferred** from the shapes (a round part has `x` in its corners): `x` is a cell the part does
not cover, a number a height in plates, `T<n>` a height with a stud on top; what the base grid's codes say apart
from "nothing under here" (`x`) is not known.

## Others

- `stuff/ps3.png` (320 x 176): the game's picture for the PlayStation 3 system menu, left in the PC archives.
- `stuff/version.txt`, `stuff/game.txt` and the other `.txt` files are read as they are (level and character
  definitions: [level-files.md](level-files.md), [characters.md](characters.md)).
