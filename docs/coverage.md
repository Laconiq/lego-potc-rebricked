# Which files of the archives a tool reads

The archives hold 9,565 files (`dat.A`). `tools/coverage.py` says, file by file, whether a tool lays out what the
file holds, from the tables and folders the other tools wrote under `extracted/`:

    python tools/coverage.py table extracted      # coverage.tsv, coverage_summary.tsv
    python tools/coverage.py summary extracted    # the same, and the two tables of this page printed

| Table | Rows | What |
|---|---|---|
| `coverage.tsv` | 9,565 | one row per file: extension, bytes, family, status, the tool and the table (or folder) that lay it out, a note |
| `coverage_summary.tsv` | 36 | per extension: files, read, in part, in progress, raw only, bytes |

| Status | Meaning |
|---|---|
| `read` | a tool lays out what the file holds: a table with its rows, or the file in a common format (PNG, FBX, MP4, WAV) |
| `in part` | some of it is laid out; `note` says what is left |
| `in progress` | an open issue is laying the family out; `note` gives its number |
| `raw only` | copied under `extracted/game/` and nothing more, even when a tool opens the file on the way to something else |

The tool opens no file of the archives. A file counts when a table names it in a column (`levels/files.tsv`,
`characters/character_sheet_fields.tsv`, `fbx/report.tsv`...), when the output that stands for it exists (a PNG
under `textures/`, a folder under `packs/`), or by a rule on its name written in `decide`, which holds only while
the table it names exists. A missing table is printed and its files fall back to `raw only`. After a new tool, add
its rule there and run the tool again. A field a reader sizes without naming does not make a file `in part`: the
note gives the issue (`.giz` #213, `.dno` #226, `.ptl` and `.par` #210).

The files of the game folder outside the archives (the exe's resources and shaders, the loose files beside it)
are not counted here: [game-folder.md](game-folder.md) names each.

`extracted/game/` holds nine more files than the archives list: level texts that only `levels/levelstxt.pak` holds
(`tools/extract_all.py paks`). They are not in the table.

## Summary on 2026-12-30

| Extension | Files | Read | In part | In progress | Raw only |
|---|---|---|---|---|---|
| `.gsc` | 2,112 | 73 | 2,039 | 0 | 0 |
| `.txt` | 1,488 | 1,475 | 2 | 0 | 11 |
| `.wav` | 950 | 950 | 0 | 0 | 0 |
| `.tex` | 948 | 948 | 0 | 0 | 0 |
| `.led` | 787 | 787 | 0 | 0 | 0 |
| `.scp` | 781 | 781 | 0 | 0 | 0 |
| `.cd` | 428 | 428 | 0 | 0 | 0 |
| `.dno` | 321 | 321 | 0 | 0 | 0 |
| `.as` | 308 | 308 | 0 | 0 | 0 |
| `.pac` | 254 | 129 | 125 | 0 | 0 |
| `.cu2` | 228 | 228 | 0 | 0 | 0 |
| `.ghg` | 189 | 0 | 189 | 0 | 0 |
| `.ogg` | 161 | 161 | 0 | 0 | 0 |
| `.giz` | 153 | 153 | 0 | 0 | 0 |
| `.git` | 99 | 99 | 0 | 0 | 0 |
| `.sfx` | 95 | 95 | 0 | 0 | 0 |
| `.pak` | 80 | 80 | 0 | 0 | 0 |
| `.par` | 60 | 60 | 0 | 0 | 0 |
| `.gip` | 40 | 40 | 0 | 0 | 0 |
| `.ptl` | 21 | 21 | 0 | 0 | 0 |
| `.por` | 18 | 18 | 0 | 0 | 0 |
| `.apj` | 7 | 7 | 0 | 0 | 0 |
| `.ft2` | 7 | 7 | 0 | 0 | 0 |
| `.cfg` | 6 | 6 | 0 | 0 | 0 |
| `.gix` | 6 | 6 | 0 | 0 | 0 |
| `.lua` | 5 | 5 | 0 | 0 | 0 |
| `.fmv` | 3 | 3 | 0 | 0 | 0 |
| `.ats` | 2 | 2 | 0 | 0 | 0 |
| `.csv` | 2 | 2 | 0 | 0 | 0 |
| `.anm` | 1 | 1 | 0 | 0 | 0 |
| `.fnt` | 1 | 1 | 0 | 0 | 0 |
| `.fpk` | 1 | 1 | 0 | 0 | 0 |
| `.gil` | 1 | 1 | 0 | 0 | 0 |
| `.png` | 1 | 0 | 0 | 0 | 1 |
| `.tgd` | 1 | 1 | 0 | 0 | 0 |
| all | 9,565 | 6,970 | 2,583 | 0 | 12 |

The 12 raw files are 5.4 MB of the 11.9 GB: nine studio leftovers and three files with nothing to lay out.

## What is not read

Read in part, by the bytes left out:

| Family | Files | Laid out | Left out | Issue |
|---|---|---|---|---|
| scenes `_nxg.gsc` | 1,003 | meshes, textures, object and vertex animations (FBX, PNG) | the display list; the materials are laid out (`materials/materials.tsv`, [materials.md](materials.md)) with 35 fields unnamed in the harbor, and a render checked against the game is missing | #174, #175 |
| scenes `_lr.gsc` | 1,036 | the standard-graphics copy of each scene, counted and compared with its `_nxg` twin (`misc/scene_pairs.tsv`, one row per texture in `scene_pair_textures.tsv`); the 15 without a twin also as FBX and PNG ([nu20.md](nu20.md#standard-graphics-the-_lr-scenes)) | the 1,021 with a twin are not written as FBX or PNG (the twin is); the display list (the materials are in `materials/materials.tsv`) | #174, #175 |
| character models `.ghg` | 189 | meshes, skeleton, textures; the materials in `materials/materials.tsv` ([materials.md](materials.md)) | the unnamed material fields, a render checked against the game | #174 |
| character packs `.pac` | 125 | the files of the pack, its clips as FBX takes | the blend shape clips (`.cbs`): `tools/cbs.py` opens them, no output holds them | #206 |
| `chars/hgopathnames.txt`, `chars/chardata.txt` | 2 | the names, to tell a character in a script | the model path beside each name (`.hgo`, a kind of file the PC archives do not hold) and the `validate` / `remap` lines | none |

Read by nothing. Every one is text but the scenes; "named at" is where the exe image uses the file's name
(`tools/re/exe.py strings`), which says the released game opens it:

| Family | Files | What it is | Issue |
|---|---|---|---|
| `cut/startcutscene.txt` | 1 | comments only, left from an earlier game | none: nothing to lay out |
| studio leftovers | 9 | four build logs (`builds/**/changelog*.txt`, 5.4 MB of closed bug titles), two version numbers, two test texts, `chars/commonhgos.txt` | none: nothing to lay out |
| `stuff/ats/ats.txt`, `stuff/ps3.png` | 2 | the names of the two texture scripts; a console menu picture ([small-files.md](small-files.md)) | none |

The credits and the forbidden words (`stuff/text/english_credits.txt`, `american_credits.txt`, `badwords.txt`) are
read: every line is in `texts/credits.tsv` or `texts/bad_words.tsv` ([texts.md](texts.md)).

The 406 builder base maps (`levels/builder/builderbasemap/*.txt`) are studio leftovers: no reader of them is in the
PC exe, and `misc/builder_parts.tsv` lays them out all the same ([small-files.md](small-files.md)).

The 14 game definition files (`stuff/bolttypes.txt`, `ropes.txt`, `securitydoortypes.txt`, `game.txt`,
`chars/specialmoves.txt` and its `_ref`, the five vehicle setups, `interactivedisplay.txt`, `animindexes.txt`,
`defined_locators.txt`) and the three `.cfg` left (`stuff/vfx/vfx.cfg`, `audio/busses.cfg`, `audio/settings.cfg`)
are laid out line by line by `tools/definitions.py` ([definitions.md](definitions.md)): 17 files read. The PC
game does not open `ropes.txt` and `specialmoves_ref.txt`; their tables exist all the same.

Laid out since the first audit: `stuff/text/text.csv` ([texts.md](texts.md)), the 166 `_lighting.led`
([lights.md](lights.md)), the 80 walk graphs `_ai_graph.led` ([paths.md](paths.md#the-walk-graph)) and the 73 camera scenes `_cam_nxg.gsc` ([paths.md](paths.md)). The 497 text files of the levels (263 settings files, 110 `legosets.txt`,
102 `<level>_audio.txt`, 19 `levels/krawlies/*.txt`, 3 `spellitcontrollers.txt`) are read line by line
([level-text.md](level-text.md)). A family an open issue is
laying out gets a rule in `IN_PROGRESS`, which goes when its tables exist.

## What the issue expected and is read

`.as` (animation sets: `animations/actions.tsv`), `.sfx`, `.por` and `.anm` (`levels/object_sounds.tsv`,
`rooms.tsv`, `object_effects.tsv`), `.tgd` (`animations/tags.tsv`) and the `.pak` and `.fpk` packs are read. A pack
holds copies of archive files: 3,170 of its 3,179 entries by content, the nine others written beside it.
