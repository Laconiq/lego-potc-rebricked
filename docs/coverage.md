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

`extracted/game/` holds nine more files than the archives list: level texts that only `levels/levelstxt.pak` holds
(`tools/extract_all.py paks`). They are not in the table.

## Summary on 2026-12-30

| Extension | Files | Read | In part | In progress | Raw only |
|---|---|---|---|---|---|
| `.gsc` | 2,112 | 73 | 1,003 | 0 | 1,036 |
| `.txt` | 1,488 | 523 | 396 | 0 | 569 |
| `.wav` | 950 | 950 | 0 | 0 | 0 |
| `.tex` | 948 | 948 | 0 | 0 | 0 |
| `.led` | 787 | 707 | 0 | 0 | 80 |
| `.scp` | 781 | 781 | 0 | 0 | 0 |
| `.cd` | 428 | 390 | 37 | 0 | 1 |
| `.dno` | 321 | 321 | 0 | 0 | 0 |
| `.as` | 308 | 308 | 0 | 0 | 0 |
| `.pac` | 254 | 129 | 125 | 0 | 0 |
| `.cu2` | 228 | 0 | 228 | 0 | 0 |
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
| `.cfg` | 6 | 3 | 0 | 0 | 3 |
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
| all | 9,565 | 5,897 | 1,978 | 0 | 1,690 |

The 1,690 raw files are 2.3 GB of the 11.9 GB, nearly all of it the `_lr` scenes.

## What is not read

Read in part, by the bytes left out:

| Family | Files | Laid out | Left out | Issue |
|---|---|---|---|---|
| scenes `_nxg.gsc` | 1,003 | meshes, textures, object and vertex animations (FBX, PNG) | materials, shaders, the display list | #174, #175 |
| character models `.ghg` | 189 | meshes, skeleton, textures | materials, shaders | #174 |
| cutscenes `.cu2` | 228 | cast, placements, clips, cameras, cuts | the rest of the camera block, the last block | #215, #235 |
| character packs `.pac` | 125 | the files of the pack, its clips as FBX takes | the blend shape clips (`.cbs`): `tools/cbs.py` opens them, no output holds them | #206 |
| level text files | 152 | characters, messages, track bank, collectible lines | every other setting | #257 |
| `legosets.txt` | 110 | followed to find a level's gizmos | no table lists the sets of a level | #257 |
| `<level>_audio.txt` | 102 | the track bank | sample overrides | #257 |
| cutscene lists `cut/**.txt` | 30 | level, next cutscene, name tag, track bank, props | 21 other words (blur, fades, what not to draw) | #259 |
| definitions outside the character list `.cd` | 37 | their animation sets | their parts | #263 |
| `chars/hgopathnames.txt`, `chars/chardata.txt` | 2 | the names, to tell a character in a script | the model path beside each name (`.hgo`, a kind of file the PC archives do not hold) and the `validate` / `remap` lines | none |

Read by nothing. Every one is text but the scenes; "named at" is where the exe image uses the file's name
(`tools/re/exe.py strings`), which says the released game opens it:

| Family | Files | What it is | Issue |
|---|---|---|---|
| walk graphs `*_graph.led` | 80 | the ground characters walk on, as convex nodes and their edges (class `ConvexGraph`); `tools/led.py` reads the file, no table lays it out | #267 |
| scenes `_lr.gsc` | 1,036 | the standard-graphics twin of each scene, same NU20 format (`02UN`, version 0x12), named at `0x4541f3`; `tools/nu20.py` opens them; 15 have no `_nxg` twin | #261 |
| `levels/builder/builderbasemap/*.txt` | 406 | a LEGO part by its size in studs: `mapx`, `mapz`, a `heightmap` grid and a `basemap` grid of codes; neither the folder nor the words are in the exe image | #260 |
| level text files no table reaches | 111 | the same format as the others: intro and status rooms, `tech` files, builder sets (some define items: `item_type`, `pickup`, `act_idle`) | #257 |
| `levels/krawlies/*.txt` | 19 | the scenes of a crowd figure by level of detail (`Level "Krawly_Crab_Hi" NXG_only`) | #257 |
| `tech/spellitcontrollers.txt` | 3 | the gold bricks each harbor build asks for, named at `0x75d86a` | #257 |
| game definitions | 14 | `stuff/bolttypes.txt` (projectiles, `0x941a47`), `stuff/ropes.txt` (rope types, not named), `stuff/securitydoortypes.txt` (`0x941a57`), `stuff/game.txt` (surfaces and their sounds, `0x94266b`), `chars/specialmoves.txt` (paired attacks, `0x942019`) and its `_ref`, five `stuff/vehicles/setups/*.txt`, `stuff/interactivedisplay/interactivedisplay.txt` (`0x941c89`), `chars/animindexes.txt` (`0x941c9d`), `chars/defined_locators.txt` (`0x941a07`) | #258 |
| `stuff/vfx/vfx.cfg`, `audio/busses.cfg`, `audio/settings.cfg` | 3 | beam effects in `BEAM_BEGIN` blocks (`0x78a35c`); the mixer's busses (`0x6624b8`) and crossfade times (`0x8a168b`) | #258 |
| `cut/cutscenes_main.txt`, `frateoverrides.txt`, `startcutscene.txt` | 3 | the list of the cutscene lists (`0x942654`); frame rate overrides per cutscene (not named); comments only | #259 |
| `chars/minifigs/genericpirates/pirate1.cd` | 1 | a definition no table names | #263 |
| studio leftovers | 9 | four build logs (`builds/**/changelog*.txt`, 5.4 MB of closed bug titles), two version numbers, two test texts, `chars/commonhgos.txt` | none: nothing to lay out |
| `stuff/ats/ats.txt`, `stuff/ps3.png` | 2 | the names of the two texture scripts; a console menu picture ([small-files.md](small-files.md)) | none |

The credits and the forbidden words (`stuff/text/english_credits.txt`, `american_credits.txt`, `badwords.txt`) are
read: every line is in `texts/credits.tsv` or `texts/bad_words.tsv` ([texts.md](texts.md)).

Laid out since the first audit: `stuff/text/text.csv` ([texts.md](texts.md)), the 166 `_lighting.led`
([lights.md](lights.md)) and the 73 camera scenes `_cam_nxg.gsc` ([paths.md](paths.md)). A family an open issue is
laying out gets a rule in `IN_PROGRESS`, which goes when its tables exist.

## What the issue expected and is read

`.as` (animation sets: `animations/actions.tsv`), `.sfx`, `.por` and `.anm` (`levels/object_sounds.tsv`,
`rooms.tsv`, `object_effects.tsv`), `.tgd` (`animations/tags.tsv`) and the `.pak` and `.fpk` packs are read. A pack
holds copies of archive files: 3,170 of its 3,179 entries by content, the nine others written beside it.
