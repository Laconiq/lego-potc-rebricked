# The small files nothing else reads

A handful of files of the archives belong to no format of the other pages. `python -B tools/smallfiles.py table
extracted/misc` lays three of them out as tables; the rest is described here. The interface's five Lua scripts are in
[gui.md](gui.md).

| Table | Rows | What |
|---|---|---|
| `frame_budgets.tsv` | 415 | the studio's frame budget sheet, one row per level and discipline |
| `texture_scripts.tsv` | 21 | the two texture scripts, one row per line |
| `opened_files.tsv` | 7,639 | the files the studio's own runs opened, and whether the PC archives hold each |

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

## Others

- `stuff/ps3.png` (320 x 176): the game's picture for the PlayStation 3 system menu, left in the PC archives.
- `stuff/version.txt`, `stuff/game.txt` and the other `.txt` files are read as they are (level and character
  definitions: [level-files.md](level-files.md), [characters.md](characters.md)).
