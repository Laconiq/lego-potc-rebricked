# Rebricked SDK: adding an effect, a texture or a setting

Read this before adding anything to the mod. It says which tool to use at which step and where the details live. It
does not repeat [README.md](../README.md) (how each feature works) or [AGENTS.md](../AGENTS.md) (the rules: worktree,
isolated game copy, muted game, `guard`, patch notes). This is an internal guide, not a public modding API.

## Before you start

Work in a worktree with an isolated copy of the game, so that neither the player's game nor another session's is
touched. Every command below reads `GAME`:

```bash
export GAME=/s/Git/lego-potc-<id>/build/<task>/game   # renamed exe, hard links to GAME*.DAT
bash tools/dev.sh build                               # builds this worktree, installs the DLL and shaders in $GAME
python tools/game.py start level=Hub_A pads=0 pad=1   # muted; answers once the character can move
```

`pads=0 pad=1` gives the virtual controller even when a real one is plugged in. `tools/showroom.py` shows how a copy is
built (`setup()`): hard links for `GAME*.DAT`, a renamed `LEGOPirates<task>.exe`, `remaster/shaders/` created by hand
the first time. Commands that write files run through `python tools/guard.py <command>`.

## Task, tool, check

| Task | Tool | Check |
|---|---|---|
| Find the draw call of an object | `bash tools/dev.sh cmd "pick <x> <y>"`, or F8 with `inspect=1` | `pick tint` paints the picked draw pink |
| List every draw of a frame | `bash tools/dev.sh cmd trace`, then `$GAME/remaster/trace.txt` | the shader hash hides the object: `cache <hash>` |
| Get the game's shader sources | `tools/dev.sh clean`, then `start dump=1`: `remaster/dump/` | `.src.hlsl` per entry point, `.txt` per variant |
| Replace or wrap a shader | a `REPLACE` rule of `shaders/effects.def`, or `shaders/<entry>.post.hlsl` | `bash tools/dev.sh fx` prints compile errors |
| Give a game shader a known treatment | a rule of `shaders/effects.def` | `bash tools/dev.sh fx`, then `cmd rules`: what each rule caught |
| Tune a value by eye | `bash tools/dev.sh tune <name> <value>` (a parameter of `shaders/tune.hlsl`) | visible in under a second; `tune save`, then a capture |
| Change a shader | edit it, `bash tools/dev.sh fx` | `bash tools/ab.sh <name>`, open `captures/<name>_ab.jpg` |
| Measure the cost | `bash tools/dev.sh cmd "bench <name> 10"` | `bash tools/dev.sh log` |
| Add or replace a texture | generator in `tools/`, then `python -B tools/ui_pack.py` | `python -B tools/pack_check.py [folder]`, `tools\test_ui.bat` |
| Print on a model | [print lab](print-lab.md) | `tools/print_game.py`, both in-game angles |
| Render a character's portrait | `python -B tools/portrait_shot.py <name>` ([portrait studio](characters.md#portrait-studio)) | `captures/portraits/shots/index.html` |
| Add a setting | row of `g_opts` (`src/menu.h`), texts in `src/texts.h` | `tools\test_texts.bat`, then the menu in game |
| Read the game's memory | `python tools/game.py peek <name>` | compare before and after one action in game |
| Read the game's code | `python tools/re/exe.py dump`, then `dis`, `strings`, `xref` | add the address to `docs/memory/symbols.tsv` |
| Lay out the tables compiled into the exe (Red Hats and their prices, extras, cheat codes, stud values, abilities, items, text numbers, name tables) | `python -B tools/exetables.py table <folder>`, `python -B tools/exetables.py list` | [exe-tables.md](exe-tables.md) |
| Search the game's text files | `python -B tools/dat.py grep <word>` | |
| List what a level places (gizmos, doors, locators, sounds, lights), as tables | `python -B tools/level_tables.py table <folder>` | [level-files.md](level-files.md) |
| Read the particle effects (`.ptl`) and brick debris (`.par`), as tables | `python -B tools/ptl.py show <effect>`, `python -B tools/ptl.py table <folder>` | [particles.md](particles.md) |
| Read the fonts (`.ft2`): picture, glyph boxes, kerning | `python -B tools/ft2.py list`, `python -B tools/ft2.py table <folder>` | [fonts.md](fonts.md) |
| Read the videos (`.fmv`) and write them as MP4 | `python -B tools/fmv.py list`, `python -B tools/fmv.py table <folder>` | [video.md](video.md) |
| Lay out the small files (frame budgets, texture scripts, lists of opened files, builder base maps) | `python -B tools/smallfiles.py table <folder>` | [small-files.md](small-files.md) |
| Say what the loose files beside the exe are, and list what the exe embeds (resources, shader sources and compiled shaders) | `python -B tools/gamefolder.py table <folder>` | [game-folder.md](game-folder.md) |
| Lay out the game's definition lists (projectile, rope and access panel types, ground surfaces and game settings, paired attacks, vehicle setups, beams, film maps, anim indexes, locators, the sound mixer), with the words each reader knows | `python -B tools/definitions.py table <folder>`, `python -B tools/definitions.py words` | [definitions.md](definitions.md) |
| List every text of the game in the 16 language variants, with where each is used, what is missing, untranslated, or lacks a glyph; lay out the credits and the forbidden words | `python -B tools/texts.py list`, `python -B tools/texts.py table <folder>` | [texts.md](texts.md) |
| See which files of the archives a tool reads, file by file, and what is left | `python -B tools/coverage.py table extracted` | [coverage.md](coverage.md) |
| Lay every character out side by side (sheet, parts, abilities, weapons, price, completion, names, uses), and the definitions outside the character list | `python -B tools/character_tables.py table <folder>` | [characters.md](characters.md#the-character-tables) |
| Read a save: header, checksums, progress per category (read only, on a copy of the save) | `python -B tools/savefile.py list <save>`, `python -B tools/savefile.py table <save> <folder>` | [save.md](save.md) |
| List the collectibles of every level (ships in a bottle, compass treasures, red hats, gold bricks), with totals | `python -B tools/collectibles.py list`, `python -B tools/collectibles.py table <folder>` | [collectibles.md](collectibles.md) |
| List the paths of every level (camera rails and zones, AI routes, splines, door paths), as tables | `python -B tools/paths.py table <folder>`, `python -B tools/paths.py splines <scene>` | [paths.md](paths.md) |
| List the walk graph of every level (the ground characters find their way on: nodes, edges, links, zones, groups) | `python -B tools/walkgraph.py list`, `python -B tools/walkgraph.py table <folder>` | [paths.md](paths.md#the-walk-graph) |
| List the lights of every level (lighting files and scene lights), its fog, bloom and exposure | `python -B tools/lights.py list`, `python -B tools/lights.py table <folder>` | [lights.md](lights.md) |
| List every material of the game field by field, with its textures and shader defines | `python -B tools/materials.py list`, `python -B tools/materials.py table <folder>` | [materials.md](materials.md) |
| List the settings of every level (its text files line by line, sound overrides, shared sets), and the words the game's readers know | `python -B tools/leveltext.py table <folder>`, `python -B tools/leveltext.py words` | [level-text.md](level-text.md) |
| Read the cutscenes (`.cu2`) and the lists that play them: cast, placements, cameras, cuts, focus points, particle effects and effect scenes, texture animations, every line of the lists, the words the game knows | `python -B tools/cu2.py list`, `python -B tools/cu2.py table <folder>` | [cutscenes.md](cutscenes.md) |
| Follow the map of the game: films, areas, levels, the links between them, the story chain of each film | `python -B tools/levelmap.py list`, `python -B tools/levelmap.py table <folder>` | [levels.md](levels.md) |
| Read the interface pages (`.gix`, `.gil`, `.gip`): objects, texts, textures, event functions | `python -B tools/gui.py list`, `python -B tools/gui.py table <folder>` | [gui.md](gui.md) |
| Compare the two copies of every scene, enhanced (`_nxg.gsc`) and standard graphics (`_lr.gsc`) | `python -B tools/scene_pairs.py list`, `python -B tools/scene_pairs.py table <folder>` | [nu20.md](nu20.md#standard-graphics-the-_lr-scenes) |
| Read the models of a scene (`.gsc`) | `python -B tools/nu20.py stats <archive path>`, `nu20.meshes()` | [nu20.md](nu20.md) |
| Open a scene or the whole harbor in Blender, render it headless | `tools/blender_editor.py` (add-on and command line) | [blender-editor.md](blender-editor.md) |
| Open a character in Blender with its skeleton and its animations | `tools/blender_editor.py import <.cd or .ghg> --anims <.pac>`, `python -B tools/chardef.py <.cd>`, `python -B tools/an3.py list <.pac>` | [blender-editor.md](blender-editor.md#characters-ghg), [an3.md](an3.md) |
| Know which blend shape animation (`.cbs`) plays with a clip and which part of the model it moves | `python -B tools/cbs.py table extracted/animations` (`blend_shapes.tsv`), `python -B tools/cbs.py dump <.pac> <name>` | [an3.md](an3.md#blend-shape-animations-cbs) |
| Add a model made in Blender to a scene of the game, and its collision to a ground, in a PATCH.DAT | `tools/blender_editor.py export`, `tools/props.py`, `tools/terr.py` | [blender-editor.md](blender-editor.md#export-a-new-model-in-a-scene-of-the-game) |
| Make a new level in Blender (a room, its ground, camera and door), reached from the harbor | `tools/blender_editor.py level`, `tools/level.py`, `tools/props.py` | [blender-editor.md](blender-editor.md#a-level-of-its-own) |
| Replace or add a file of the game's archives | `python -B tools/patchdat.py remaster/PATCH.DAT <archive path>=<file>...`: the game reads it before `GAME*.DAT` | `[dev] files=1` lists every file the game opens in `remaster.log` |
| Reach a place or a state | `python tools/game.py goto`, `tp`, `give`, `var` | `python tools/game.py state` |
| Before / after image | `bash tools/ab.sh <name>`; by hand, F11 stops the scene and F9 switches | open the image |
| Before any delivery | `python tools/check.py` (`--fast` while iterating) | every line `ok` or `skipped` with a reason |

## Recipe: a new rendering effect

1. **Point at the object.** `bash tools/dev.sh cmd "pick 0.5 0.47"` picks what is drawn at that point of the image
   (fractions from the top left corner; `pick` alone uses the mouse, or the center when the mouse is outside the
   window). With `inspect=1` in the `[dev]` section (`python tools/game.py start inspect=1`), F8 does the same. A panel
   on screen and `remaster.log` give the draw number, its target, the pixel and vertex shader hashes and whether we
   replace them, the textures the shader reads (size, format, start of the SHA-256, HD pack file) and the print key
   `<base> <vertices> <primitives>` with its rows in the print indexes. An object is often drawn twice: the "earlier
   pass" lines are the same vertices with another shader, usually the one that reads the color texture; "behind it"
   is what the object covers. `pick tint` (or F8 again without moving the mouse) paints the picked draw pink to confirm
   it, `pick off` clears. The camera drifts: `still on` (or F11) first for a still view. The inspector is `src/inspect.h`.

   It works in 16:9 and wider formats, where the HUD is re-centered, and in original mode, where the HUD keeps its
   original size and place. Limits: while the game is paused it does not draw the scene again, so only the menu and
   the HUD can be picked ("nothing but whole-image passes here" elsewhere). In split screen (`python tools/game.py join`,
   then move one player away), a point of the final image picks the figure drawn there: tried in the harbor with player 2
   in the upper view, `pick tint` painted only that figure. A test stands in for the hand with `pick mouse <x> <y>` (pixels of
   the window; `pick mouse` gives the real mouse back) and `pick key` (what F8 does).
2. **Read the whole frame.** A pick also traces its frame, with the same draw numbers. Alone,
   `bash tools/dev.sh cmd trace` writes the next frame to
   `remaster/trace.txt`: one line per draw, copy or clear, with the render targets, the viewport, the blend state, the
   pixel shader hash (`ps=`) and the bound textures (`s0=<pointer>:<width>x<height>/<format>`, `*` for a render
   target). Draws of 64 primitives or fewer, and water, also list their pixel shader constants.
   `grep -o "ps=[0-9a-f]*" trace.txt | sort | uniq -c` gives the shaders of the frame. The trace is `TraceDraw` in
   `src/dev.h`; the draw hooks it installs stay in place for the session.
3. **Confirm the hash.** `bash tools/dev.sh cmd "cache <hash>"` stops drawing that shader: the object disappears.
   `cache 0` draws everything again.
4. **Read the original.** `[dev] dump=1` writes each compiled shader to `remaster/dump/<hash>.pso`. The game only
   compiles what its cache lacks: run `bash tools/dev.sh clean` first to also get `<entry>.src.hlsl` and, per variant,
   `<hash>.txt` with its `#define` list.
5. **Write the replacement.** Three ways, from the lightest:
   - `shaders/<entry>.post.hlsl` wraps a game ubershader: the original entry point is renamed `original_<entry>` and
     ours takes its name, for every variant (`H_Compile` in `src/d3d9.cpp`, see `fragmentProgram.post.hlsl`).
   - A `REPLACE(<hash>, <file>)` rule of `shaders/effects.def` replaces one precompiled shader, identified by the
     FNV-1a hash of its bytecode, with `shaders/<file>.hlsl` (see "a rule in `effects.def`" below).
   - A header in `src/` when the effect needs its own pass, render target, vertex data or game memory. Follow a small
     one: `src/dive.h` (a pass), `src/lod.h` (a memory patch). Give it an `on`/`off` command under `#ifndef RELEASE`
     to isolate it in captures, as `dive`, `ambient` and `clouds` do in `Command` (`src/d3d9.cpp`).
6. **Iterate.** After a shader-only change, `bash tools/dev.sh fx` copies the shaders and reloads them in the running
   game; it prints nothing when they compile. After a C++ change, `python tools/game.py stop`, `bash tools/dev.sh build`
   and start again.
7. **Look.** `bash tools/ab.sh <name>` captures original and remaster at the same instant, then **open**
   `captures/<name>_ab.jpg`. For a refactor, capture before and after with the scene stopped (`still on`) and
   `stillcamera=1`: the two images must be identical.
8. **Measure** with `bench <name> <seconds>` when the effect adds a pass: the line in `remaster.log` gives frames per
   second, GPU time and memory.
9. **Deliver.** A line in `CHANGELOG.md` under "In progress", moved up once the capture was looked at; the "Features"
   list of the README if a player would look for it first. Rules in `AGENTS.md`.

A character is about 0.3 units tall: distances in shaders are in hundredths.

## Recipe: tune a value by eye

A number that will be tuned by eye is declared once in `shaders/tune.hlsl` instead of being written in the shader:

```hlsl
TUNE(bloom_strength, 0.8, 0.0, 2.0, 0.05)	// name, default, minimum, maximum, step
```

The shader includes `tune.hlsl` and uses the name as a constant. The default is compiled in, exactly as a literal
was: the release build reads no tuning file.

```bash
bash tools/dev.sh tune                      # every parameter, with the value being tried (*)
bash tools/dev.sh tune bloom_strength 1.2   # the running game shows it in under a second
bash tools/dev.sh tune reset                # back to the defaults; "reset <name>" for one
bash tools/dev.sh tune save                 # the tried values become the defaults in shaders/tune.hlsl
```

The values being tried live in `$GAME/remaster/tune.ini`, which the game watches (`src/tune.h`); `tune <name>
<value>` in `cmd.txt` does the same from inside. Only our shaders that include `tune.hlsl` are compiled again,
those named by a `REPLACE` rule included. A wrapper compiled with the game's own shaders (`.post.hlsl`) takes a new
value at the next launch.
After `tune save`, capture with `tools/ab.sh` and commit `shaders/tune.hlsl`.

The C++ reads the same lines as `Tuned::<name>` (`Tuned::wind_strength` in `src/wind.h`): a constant in the release
build, a value that follows `tune` in a development build.

What is live: our own passes, the water and sea shaders, the shaders named by a `REPLACE` rule, and `Tuned::`
values. The wrapper of the game's shaders (`fragmentProgram.post.hlsl`) is not: it would mean compiling every
variant of the game again, and it only holds two clamps. The lighting itself is `sun.hlsl`, one of our passes.

To make an existing number tunable, move it to `tune.hlsl` with its current value, then prove the move changed
nothing. `remaster.log` gives the hash of each compiled shader (`shader bloom_down ok (4096 bytes, 73e0…)`): the
same hash before and after is the proof when the number was already a named constant. A literal that becomes a
named constant makes the compiler store its constants in another order, and the hash changes although the
computation does not. Then start the game with `dump=1`, keep `remaster/dump/fx_<name>.cso` before and after, and
compare them:

```bash
python tools/shader_diff.py before/fx_sun.cso after/fx_sun.cso   # exit 0: same instructions
```

When instructions differ, the compiler arranged the computation differently: judge the lines it prints, or leave
that number where it is. `python tools/check.py tune` checks the declarations.

## Recipe: a rule in `effects.def`

An effect that only says "this shader of the game gets this treatment" is one line of `shaders/effects.def`, not
code. The shader is named by the hash of its bytecode, as the inspector and `trace.txt` print it.

| Rule | Effect |
|---|---|
| `REPLACE(<pixel shader>, <file>)` | the shader is replaced by `shaders/<file>.hlsl`, compiled as `ps_2_0`; the file may include `tune.hlsl` |
| `THIN(<pixel shader>)` | material of HD leaves and sails: its draws are tagged so that light passes through them |
| `WIND(<vertex shader>, <uv>, <stage>)` | foliage that bends in the wind: input register of the leaf UV (`v<uv>`), stage of the leaf texture |
| `MIST(<water shader>, <r>, <g>, <b>, <height>, <density>)` | mist over the water of a level, told by its water shader and its sun colour; height of the water plane, density |
| `NAME(<shader>, <name>)` | a shader the code handles itself: the code asks for `Rules::<name>`, the hash is written once, the inspector prints the name |

1. Find the hash: `pick <x> <y>` on the object, or `trace.txt`.
2. Add the line, with a comment saying what the shader draws. `bash tools/dev.sh fx` reads the file again in the
   running game and prints the line it cannot read. `REPLACE` and `THIN` apply at once; `WIND` patches a shader when
   the game creates it, so it applies from the next level loaded.
3. `bash tools/dev.sh cmd rules`, then `bash tools/dev.sh log 30`: each rule with the draws it caught in the last
   frame and since the level started. When a level ends, `remaster.log` lists the rules that caught nothing in it
   (`rules: 3 of 21 caught nothing in Hub_A`): expected for a shader of another level, a warning for one you thought
   was there.
4. `python tools/check.py effects`, then a capture as for any effect.

A new `NAME` needs a build, since the code must ask for it; the hash behind an existing name can change live. Never
compare a shader hash in the code: add a `NAME` rule and ask for `Rules::NameOf(hash) == Rules::<name>`.

The file is compiled into the DLL (`src/rules.h`): rebuild before delivering, and the release build reads no rules
file. Only a pure mapping belongs there. An effect that needs its own pass, a render target, vertex data or game
memory stays a header in `src/`. A new kind of rule is a macro and its use in `src/rules.h`, a line in its parser
and in `tools/check.py`.

To move an existing table of hashes into the file, count first: `rules` gives the draws caught per frame, and with
`[dev] stillcamera=1` and `clock 0` those counts are the same from one launch to the next. The same counts before
and after prove the move. In a level with moving
characters or particles a few counts vary by one or two from one launch to the next: run each side twice.

## Recipe: a new or replaced texture

The HD pack replaces a texture **by content**, never by name: each line of an index (`index.txt`, `scenery.txt`,
`foliage.txt`, `sails.txt` in `remaster/ui/`) gives width, height, DXT format, the SHA-256 of the first mip level and
the replacement file. The internal name only appears in the file name, for us. Loading is in `src/ui.h`.

1. Find the texture: its size and format in the trace, its internal name with `python -B tools/ui_inventory.py` or the
   gallery (`extracted/ui/index.html`), its archive in the table "Where the pack's textures come from" of the README.
2. Add it to the generator of its group (`tools/ui_hd.py`, `scenery.py`, `foliage.py`, `sails.py`, `seabed.py`,
   `skies.py`, `particles.py`, `minifigs.py`). Approved hand-made textures live in `assets/`.
3. `python -B tools/ui_pack.py` prepares `build/ui/`. When a generator deliberately changes a count, update it in
   `tools/pack_check.py`, then run `python -B tools/pack_check.py`: it must end with "HD pack complete".
4. `tools\test_ui.bat` checks the pack against a real Direct3D 9 device, without the game.
5. Copy `build/ui/` to `$GAME/remaster/ui/`, start, and compare with `ui off` / `ui on` in `cmd.txt`.
   `remaster.log` lists the replacements made.

A print on a model (animal, hat, prop, outfit) is not a texture replacement: start with [the print lab](print-lab.md),
and capture both in-game angles with `tools/print_game.py` before rebuilding the gallery.

## Recipe: a new setting

1. Add an `OptId` and its row in `g_opts` (`src/menu.h`): `{key, label, default, min, max, step, value names,
   needs restart}`. The key is the name in `remaster.ini`: keep it stable. Read it with `Opt(O_...)`.
2. Put the row in a category of `kPages` (five rows at most, the last one is `RESET`).
3. Write every text in `src/texts.h`: a `Tx` takes the 13 languages in the order of `Lang`, then the regional variants
   that word it differently (16 variants in all). English fallback is not a translation.
4. `tools\test_texts.bat` checks that every variant is filled in and that every glyph exists in the game's font for
   that language. It must end with `<n> texts, 16 variants`.
5. Look at the menu in game in at least one Latin and one Cyrillic language: `python tools/game.py start language=1049`
   (Russian), pause, Options, effects page. `set <key> <value>` in `cmd.txt` changes a setting without the menu.
6. Patch notes and README in the same commit.

A development switch is not a setting: use a `cmd.txt` command or a `[dev]` key, under `#ifndef RELEASE`.

## Recipe: read or patch the game's memory

Start with [docs/memory](memory/README.md): known addresses, structures, script actions and conditions.

1. **Read.** `python tools/game.py peek level.name` reads a value by its name in `docs/memory/symbols.tsv`;
   `peek player1.x f32 3` reads three floats.
2. **Find.** `python tools/re/exe.py dump` takes an image of the running game (the exe on disk is encrypted), then
   `strings <regex>`, `xref <name|address>` and `dis <name>:<length>`. The game kept its identifiers: search by name
   first. `python -B tools/dat.py grep <word>` searches the text files of the archives.
3. **Compare.** Read a structure, do one thing with `tools/game.py`, read it again.
4. **Patch only after checking the bytes.** `Menu::Same(address, bytes, n)` compares the code at an address with what
   we read in the Steam version; without a match the feature stays off and the game is untouched. See `Lod`,
   `GameConfig` and `Ambient::Level` (`src/d3d9.cpp`).
5. **Record.** Add the address to `symbols.tsv` in the same commit, with what was observed. `peek` can use it at once.

Game functions must be called from the game's own thread: `src/drive.h` does it when the game reads the controllers.

## Recipe: change a level

No game file is modified on disk. In order of preference:

- **Script variables and progress**: `python tools/game.py var`, `give`, `goto` for a test; a memory patch for a
  delivered change.
- **Replace a file as the game reads it**: `H_ReadFile` in `src/dev.h` moves `start_level` in `levels.txt`
  (`[dev] level=`), and `Studio::Replace` swaps three tables of Jack's Island after checking their full hash
  (`tools/studio.py`). `tools/showroom.py` stages actors through a private copy of one archive.
- **`PATCH.DAT`**: a whole level rebuilt and read by the game in place of the original. The seamless harbor does this
  (`tools/seamless_patch.py`, `docs/seamless-harbor.md`); `tools/package.py` ships it built from the installed game.
  Read that document before touching a level format, and add every format finding to it. Its sections "Finding what
  is wrong" (tools in `tools/seamless/`, live `seam` commands, method) and "Doing it again" (the steps for another
  set of zones) are the starting point for any other level.

Lessons from the harbor that apply to any level merged or edited the same way (details and formats in
`docs/seamless-harbor.md`):

- **Compare with the original zone at the same spot**, player put there with `tools/game.py tp` (twice) and the game's
  camera, not only from a free camera: what one zone shows may come from another. A level without
  `no_background_levels` in `levels.txt` draws its neighbor as background level (no collision, no gizmos).
- **Each zone's ground (`*_tech_terr.dno`) holds rough copies of its neighbors.** Merged, the player walks on the
  highest one; `seamless_patch.cut_ground()` removes faces by area. A collision face reduced to a point is a wall.
  A ground file can hold several meshes (Hub_B's has a second one of invisible walls), and a zone's walls and stand-in
  floors reach far into its neighbors: after a merge, walk the same straight lines in the original and in the merged
  level, both ways, and look for the stops that line up.
- **Prefab objects come from `levels\builder\*` sets** listed in the zone's `tech/legosets.txt`: a gizmo whose set is
  not loaded is not built.
- **Live checks in game** (development build): `seam off|on` (the cut is on by itself), `seam noclip <zone> 1` (a zone drawn uncut),
  `seam lift <zone> <dy>`, `seam overlap <d>`, `seam cam x y z yaw pitch` / `seam cam off`, `seam why` (each draw's
  zone and position in `remaster.log`), `seam hide <tag>` (one family of draws not drawn), `seam whole 0|1` and
  `seam inside <bits>`, `seam sea <zone>` (one zone's sea drawn over the whole harbor). `tools/walkto.py` walks through waypoints, steering from the camera read in memory, and says where the player is stuck.

- **A scene added to a level is drawn after the level's own, water included.** An effect that captures the frame "once,
  at the first water draw" then misses everything drawn later: capture again when the scene changes.
- **Placed objects must not be cut by a clip plane**: test the instance's position and draw it whole or not at all.
- **AI is text**: the game reads `ai/*.scp` and `<zone>_ai.led` (`python tools/led.py objects <file.led> [class]`);
  names collide between zones and must be suffixed in both.

The file formats known so far are listed in "Files in the archives" of [docs/memory](memory/README.md).
