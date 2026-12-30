"""The game's content laid out in extracted/, to browse and work on: files, textures, packs, and a README of it all.

    python -B tools/extract_all.py [files] [textures] [packs] [paks] [readme] [--out <folder>]   (no step: all)

- files      game/<archive path>             every file of the GAME*.DAT archives, as it is (decompressed)
- textures   textures/<archive path>.png     the texture files (.tex, which are DDS), and
             textures/<scene>/<n> <name>.png  the textures held inside each scene (.gsc) and character (.ghg)
- packs      packs/<pack>/<file>             what a character's .pac holds (clips, sounds, scripts); a clip (.an3)
                                             is also written inflated (.ani9, docs/an3.md)
- paks       game/<pack's folder>/<file>     the few files only a .pak or .fpk holds (the texts of three cut rooms)
- readme     README.md                       what each folder holds, with counts, and how each was made

The FBX files (fbx/) are made by tools/extract_fbx.py. A file already there with the same size is kept. extracted/
is the game's content: never committed.
"""
import guard; guard.limit(gb=60, space=60, minutes=360)  # noqa: E702 (the archives are several GB once laid out)

import io
import pathlib
import struct
import sys
import time

import dat

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "extracted"


def write(file, data):
    if file.exists() and file.stat().st_size == len(data):
        return False
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_name(file.name + ".part")
    part.write_bytes(data)
    part.replace(file)
    return True


def safe(name):
    return "".join(c if c.isalnum() or c in "._- " else "_" for c in name)


def png(dds):
    """A DDS as PNG bytes, or None when Pillow does not read that pixel format (the .dds is then kept instead)."""
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(dds))
        im.load()
        out = io.BytesIO()
        im.save(out, "PNG")
        return out.getvalue()
    except Exception:  # noqa: BLE001 (any format Pillow refuses)
        return None


def picture(target, dds):
    """Writes target.png, or target.dds when it cannot be converted. True when converted."""
    if target.with_suffix(".png").exists() or target.with_suffix(".dds").exists():
        return target.with_suffix(".png").exists()
    data = png(dds)
    write(target.with_suffix(".png" if data else ".dds"), data or dds)
    return data is not None


def files():
    done = size = 0
    for n, path in enumerate(sorted(dat.A), 1):
        data = dat.load(path)
        done += write(OUT / "game" / path, data)
        size += len(data)
        if n % 1000 == 0:
            print("files", n, "/", len(dat.A), flush=True)
    print("files:", len(dat.A), "in the archives,", done, "written,", size >> 20, "MB")


def textures():
    import nu20
    counts = {"files": 0, "inside": 0, "kept as dds": 0, "scenes not read": 0}
    paths = sorted(dat.A)
    for path in (p for p in paths if p.endswith(".tex")):
        counts["files"] += 1
        counts["kept as dds"] += not picture(OUT / "textures" / path[:-4], dat.load(path))
    models = [p for p in paths if p.endswith(("_nxg.gsc", "_nxg.ghg"))]
    # the standard-graphics copy (_lr.gsc) of a scene that has no other: 15 hats and hair (docs/nu20.md)
    models += [p for p in paths if p.endswith("_lr.gsc") and p[:-7] + "_nxg.gsc" not in dat.A]
    for n, path in enumerate(models, 1):
        try:
            inside = nu20.textures(dat.load(path))
        except Exception:  # noqa: BLE001 (an older scene: reported in the count)
            counts["scenes not read"] += 1
            continue
        for k, t in enumerate(inside):
            name = pathlib.PurePosixPath(t["name"].replace("\\", "/")).stem
            counts["inside"] += 1
            counts["kept as dds"] += not picture(OUT / "textures" / path[:path.rindex("_")] / safe(f"{k:03d} {name}"), t["dds"])
        if n % 100 == 0:
            print("textures", n, "/", len(models), counts, flush=True)
    print("textures:", counts)


def pack_entries(pac):
    """[(name, data)] of a character's .pac: a count at 4, then 28-byte entries from 24 (name, data, size)."""
    out = []
    if len(pac) < 24:
        return out
    for k in range(struct.unpack_from("<I", pac, 4)[0]):
        name_at, at, size = struct.unpack_from("<3I", pac, 24 + k * 28)
        out.append((pac[name_at:pac.index(b"\0", name_at)].decode("latin-1"), pac[at:at + size]))
    return out


def packs():
    import an3
    counts = {"packs": 0, "files": 0, "clips": 0, "sounds": 0, "not read": 0}
    for path in (p for p in sorted(dat.A) if p.endswith(".pac")):
        try:
            entries = pack_entries(dat.load(path))
        except (struct.error, ValueError):
            counts["not read"] += 1
            continue
        counts["packs"] += 1
        for name, data in entries:
            target = OUT / "packs" / path[:-4] / safe(name)
            write(target, data)
            counts["files"] += 1
            counts["sounds"] += name.lower().endswith(".wav")
            if name.lower().endswith(".an3"):
                counts["clips"] += 1
                try:
                    write(target.with_suffix(".ani9"), an3.inflate(data))
                except ValueError:
                    pass
    print("packs:", counts)


def paks():
    """The files only a .pak or .fpk holds, next to the others: every other entry of these packs is a copy of an
    archive file (3,170 of 3,179, by content), so only the missing ones are written."""
    seen = {p.lower() for p in dat.A}
    counts = {"packs": 0, "entries": 0, "only in a pack": 0}
    for path in (p for p in sorted(dat.A) if p.endswith((".pak", ".fpk"))):
        counts["packs"] += 1
        folder = pathlib.PurePosixPath(path).parent
        for name, data in pack_entries(dat.load(path)):
            counts["entries"] += 1
            inside = name.replace("\\", "/").lower()
            # An entry is named from the root (chars/, stuff/) or from the pack's own folder.
            if inside in seen or str(folder / inside) in seen:
                continue
            counts["only in a pack"] += 1
            write(OUT / "game" / folder / inside, data)
            print("only in", path + ":", inside)
    print("paks:", counts)


def readme():
    def count(folder, pattern="*"):
        found = [f for f in (OUT / folder).rglob(pattern) if f.is_file()] if (OUT / folder).exists() else []
        return f"{len(found)} files, {sum(f.stat().st_size for f in found) / 2**30:.1f} GB"

    report = OUT / "fbx" / "report.tsv"
    results = {}
    if report.exists():
        for line in report.read_text(encoding="utf-8").splitlines():
            kind, _, result = line.split("\t")[:3]
            results.setdefault(kind, {}).setdefault(result, 0)
            results[kind][result] += 1
    fbx = "\n".join(f"| `fbx/{k}/` | {', '.join(f'{n} {r}' for r, n in sorted(v.items()))} |" for k, v in sorted(results.items()))
    text = f"""# extracted/: the game's content, laid out

Made from the GAME*.DAT archives of LEGO Pirates of the Caribbean by the tools of this repository, on
{time.strftime('%Y-%m-%d')}. Nothing here is committed: it is the game's content. Everything can be made again; a
tool keeps the files already there.

| Folder | What | Made by |
|---|---|---|
| `game/` | every file of the archives under its archive path, decompressed ({count('game')}) | `python -B tools/extract_all.py files` |
| `textures/` | the texture files (`.tex`) and the textures inside every scene and character, as PNG (`.dds` when the pixel format is not converted) ({count('textures')}) | `python -B tools/extract_all.py textures` |
| `packs/` | what each character pack (`.pac`) holds: animation clips (`.an3`, and inflated as `.ani9`), sounds (`.wav`), scripts ({count('packs')}) | `python -B tools/extract_all.py packs` |
| `fbx/` | characters, animations, models, scenes and cutscenes as FBX, textures inside ({count('fbx', '*.fbx')}) | `python -B tools/extract_fbx.py run` |
| `audio/` | the sounds, voices and music as the game stores them (WAV, Ogg), with `sounds.tsv` ({count('audio')}) | `python -B tools/extract_audio.py` |
| `animations/` | tables: the actions of every animation set, what each triggers (footsteps, sounds, particles) and the sounds of each character | `python -B tools/animset.py table extracted/animations` |
| `animations/blend_shapes.tsv` | every blend shape animation (`.cbs`) of the character packs: the action that names it, its clip and the parts of the models it moves | `python -B tools/cbs.py table extracted/animations` |
| `animations/projects.tsv`, `tags.tsv` | the animation sets and character definitions of each project (`.apj`), and the names of `cctags.tgd` | `python -B tools/apj.py table extracted/animations` |
| `cutscenes/` | tables: every cutscene with its length, its cast with their placements, and the camera of every cut; the focus points, particle effects and effect scenes of each (`locators.tsv`), the row of each actor (`actor_rows.tsv`) and the texture animations a take plays on its set (`texture_animations.tsv`); every line of the lists that play them (`flags.tsv`, `lists.tsv`), the 55 words the game knows in a list (`words.tsv`) and `frame_overrides.tsv`, a file the game does not open | `python -B tools/cu2.py table extracted/cutscenes` |
| `fonts/` | every font: its picture, the box of each character in it, the kerning pairs; `buttons_wii_pc` is the one `.fnt`, the Wii buttons again | `python -B tools/ft2.py table extracted/fonts` |
| `video/` | the videos (`.fmv`, the game's own codec) as MP4 with their sound, and `videos.tsv`: size, frames, length, sound of each | `python -B tools/fmv.py table extracted/video` |
| `exe/` | tables compiled into the exe, not in the archives: the 20 Red Hats (price, effect, save variable), the 69 extras, the cheat codes, the pickup kinds and stud values, the abilities, the items (`playeritemtypes.txt`), the text numbers and 31 name tables | `python -B tools/exetables.py table extracted/exe` (needs `build/exe_mem.bin`) |
| `misc/` | tables of the small files: the studio's frame budget per level, the two texture scripts, the files the studio's runs opened, the base maps of the level builder's parts (read by nothing in the PC game) | `python -B tools/smallfiles.py table extracted/misc` |
| `misc/game_folder.tsv`, `misc/exe_resources.tsv`, `misc/exe_shaders.tsv`, `misc/exe_achievements.tsv` | tables: every file of the game folder outside the archives (bytes, kind, whether the game reads it), the exe's resources, the 12 shader sources and 731 compiled shaders it embeds, and the console achievements left in its resources (`docs/game-folder.md`) | `python -B tools/gamefolder.py table extracted/misc` |
| `misc/definition_lines.tsv`, `misc/bolt_types.tsv`, `rope_types.tsv`, `security_door_types.tsv`, `special_moves.tsv`, `beams.tsv`, `vehicle_setups.tsv`, `vehicle_setup_blocks.tsv`, `surfaces.tsv`, `game_settings.tsv`, `interactive_displays.tsv`, `anim_indexes.tsv`, `defined_locators.tsv`, `audio/busses.tsv`, `audio/mixer_settings.tsv` | tables: the game's definition lists, one row per block or line and one column per word: projectile types, rope types, the access panel, paired attacks, beams, vehicle physics, ground surfaces and the other game settings, the film maps, anim indexes, attachment points, the mixer's busses and fade times; every line of the seventeen files with whether the game's reader knows its word (`docs/definitions.md`) | `python -B tools/definitions.py table extracted` |
| `texts/` | tables: every text of `stuff/text/text.csv` in the 16 language variants, with whether the PC game can return it and what names it (character sheets, areas, cutscenes, hints, interface pages, the exe); the labels named and missing; per variant the cells empty or identical to English and the characters each text font lacks; the `[[tags]]`; the lines of the credits and the forbidden words by language | `python -B tools/texts.py table extracted/texts` |
| `misc/scene_pairs.tsv`, `misc/scene_pair_textures.tsv` | tables: every scene with its enhanced (`_nxg.gsc`) and standard-graphics (`_lr.gsc`) copies side by side: who exported each and when, bytes, draws, triangles, vertices, objects, materials, textures, and what differs; one row per texture with its size on each side | `python -B tools/scene_pairs.py table extracted/misc` |
| `coverage.tsv`, `coverage_summary.tsv` | tables: every file of the archives with the tool and the table that read it, or `raw only`; the count per extension (`docs/coverage.md`) | `python -B tools/coverage.py table extracted` (after every other tool) |
| `characters/` | tables: every character of the character list with its sheet, parts, abilities, weapons, roster line (unlock, price, completion) and where it is used; its name in each language; every sheet line with the function that reads it; every object of its definition; the definitions no project lists, with what the files say about why | `python -B tools/character_tables.py table extracted/characters` (after `scripts.py` and `cu2.py`) |
| `gui/` | tables: the interface projects (`.gix`, `.gil`) and their pages (`.gip`): every page with its objects (name, kind, parent, place, size, texture, text, event function), animation keys, timeline events, the functions the pages call and the `.lua` scripts | `python -B tools/gui.py table extracted/gui` |
| `particles/` | tables: every particle effect with its fields and curves, the emitters placed in the levels, the brick debris types | `python -B tools/ptl.py table extracted/particles` |
| `levels/` | tables: what each level places and wires: gizmos (25 types field by field, obstacles, doors, grouped objects), level editor objects (locators, areas, sounds, lights, AI), sounds on objects, rooms and their openings, effects on objects, collision meshes; `files.tsv` says which files are read | `python -B tools/level_tables.py table extracted/levels` |
| `levels/script_*.tsv` | tables: the scripts of the characters and levels (`.scp`): one row per state, per line and per name a line gives (gizmo, message, character, locator, area, sound, script), who runs each script, the messages of each level, the names that are nowhere in the level, the commands with counts | `python -B tools/scripts.py table extracted/levels` (after `level_tables.py`) |
| `levels/logic_*.tsv` | tables: the gizmo logic of the levels (`.git`, `_flow.led`): one row per box, per wire, per gizmo and per action line, each effect with the gizmo outputs it waits for and the scripts at the far end, and what leads nowhere | `python -B tools/logic.py table extracted/levels` (after `scripts.py`) |
| `levels/collectibles.tsv`, `levels/collectible_totals.tsv` | tables: every ship in a bottle, compass treasure, red hat and gold brick with its film, area, level, position, gizmo and what the level's logic waits for; totals per level, area, film and kind against the game's own counts | `python -B tools/collectibles.py table extracted/levels` (after `logic.py`) |
| `levels/paths.tsv`, `levels/path_points.tsv`, `levels/camera_socks.tsv`, `levels/path_kinds.tsv` | tables: the paths of every level, one row per path (kind, name, point count, length, closed, who uses it) and one per point: camera rails with the settings of their camera zones, scene splines, creature splines, wanders, links between locators, locator sets, door paths, small cutscene shots, tightropes, zip lines, compass trails by reference; the kinds found and not laid out (`docs/paths.md`) | `python -B tools/paths.py table extracted/levels` |
| `levels/walk_graphs.tsv`, `levels/walk_nodes.tsv`, `levels/walk_edges.tsv` | tables: the walk graph of every level (`_ai_graph.led`), the ground characters find their way on: one row per graph (counts, pieces, box, the AI file and ground files beside it), per node (its polygon, centre, area, zones, group, height above the ground collision, the locators on it) and per edge or link (the two nodes, the shared side, capability flags, walls) | `python -B tools/walkgraph.py table extracted/levels` |
| `levels/lights.tsv`, `levels/post_effects.tsv`, `levels/light_settings.tsv`, `levels/scene_lights.tsv` | tables: every light of the lighting files (`_lighting.led`) with its kind, position, direction, colour, intensities, ranges and shadow settings; every post effect (fog, bloom, exposure, depth of field); the sun and the main effects of each level; the lights stored in the scenes (`DLGT`) | `python -B tools/lights.py table extracted/levels` |
| `materials/materials.tsv`, `materials/material_fields.tsv`, `materials/material_shaders.tsv`, `materials/material_shader_programs.tsv` | tables: every material of every scene and character (`UMTL`) with its fields by name, the texture of each slot and the defines its shader is built with; the fields of a material record with how each was named; the shader keys of each material pass; the compiled console programs of the shader caches with the constants they read | `python -B tools/materials.py table extracted/materials` |
| `levels/level_text_lines.tsv`, `levels/level_text_files.tsv`, `levels/level_settings.tsv`, `levels/sample_overrides.tsv`, `levels/level_sets.tsv`, `levels/spellit_controllers.tsv` | tables: the text files of every level line by line (block, word, arguments, the readers of the game that know the word, whether one of them receives the file); one row per level with its settings as columns (clip distances, background colours, sea level, camera, counts of camera zones, ripples, backdrops); the sound overrides of each level; the sets each `legosets.txt` loads; the gold bricks each harbor build asks for | `python -B tools/leveltext.py table extracted/levels` |
| `levels/films.tsv`, `areas.tsv`, `area_levels.tsv`, `area_characters.tsv`, `levels.tsv`, `level_links.tsv`, `level_folders.tsv` | tables: the map of the game: one row per film, per area and per level (number, kind, names, characters given in story mode, music, cutscenes), every link from a level to another (doors, cutscenes, status screens, logic, film boards) with the story chain of each film, the levels no link reaches and the folders no list names | `python -B tools/levelmap.py table extracted/levels` |
| `fbx/review/` | contact sheets: every FBX opened again in Blender and rendered, with `review.tsv` | `python -B tools/review_fbx.py` |
| `blender/` | the importer's texture cache (DDS), by scene | `tools/blender_editor.py` |
| `cache/` | decompressed archive files under hashed names: a shortcut for the tools, not for browsing | `tools/dat.py` |
| `ui/`, `*.hlsl` | the interface textures and the game's shader sources, from earlier work | see `docs/` |

## fbx/

| Folder | Result |
|---|---|
{fbx}

- `fbx/characters/<definition>.fbx`: a character as the game dresses it (model, layers, textures, face, hat), with
  the clips of its own packs as takes. The faces alone are in `fbx/characters/chars/minifigs/super_characters/faces/`.
- `fbx/animations/<pack>.fbx`: a pack shared by several characters, on one of them. The bones have the same names on
  every character of that skeleton (114 joints for every minifig), so the takes play on the others.
- `fbx/models/`: character files no definition uses. `fbx/scenes/`: the levels, props, hats and hair, from the
  enhanced-graphics copy of each scene (`_nxg.gsc`); 15 hats and hair exist only as the standard-graphics copy
  (`_lr.gsc`) and come from it (`misc/scene_pairs.tsv`, `sides` = `lr only`).
- `fbx/report.tsv`: every file with its result; a failure carries the reason (most are scenes and characters in an
  older version of the format, which the reader does not know yet).

- An FBX of 0.0 MB is a scene or a character the game keeps without geometry, which the review sheets mark
  `empty`: the camera rails of a level (`_cam`: splines), its `_terr` scene (the ground is the `.dno` collision
  file), three effects made of glow sprites and pictures (`vfx_fireworkexplode_a`, `vfx_explosion_a`,
  `cut_lampbeam`; their pictures are in `textures/`), four empty stubs and the skeleton-only dummy characters
  (`dummychar`, `phantom_minifig`). The list is in `docs/nu20.md`, "Scenes without geometry".
- A scene whose objects move, appear or fade (243: doors, the bricks of what is built, lightning) holds them as one
  animation, each object from frame 1 at 30 frames a second; a hidden object has a scale of zero, and the first
  frame is what the file shows at rest. The game starts most of them on an event (`docs/nu20.md`, "ALA3").
- The crowd figures and small animals (`fbx/scenes/levels/krawlies/`), and the seaweed, nets and shock waves of a
  few levels, are animated by their vertices: one shape key per pose (`pose 000` onwards) and one take per clip
  (`Idle`, `Walk`, `Fly`...).

Sizes are the game's: a minifig is 0.4 unit tall. Guide and limits: `docs/blender-editor.md`, `docs/an3.md`,
`docs/nu20.md`, `docs/audio.md`, `docs/cutscenes.md`, `docs/particles.md`, `docs/fonts.md`, `docs/video.md`,
`docs/small-files.md`, `docs/level-files.md`, `docs/scripts.md`, `docs/logic.md`, `docs/gui.md` in the repository.

## Where things are in game/

| Path | What |
|---|---|
| `chars/minifigs/<character>/` | definitions (`.cd`), sheets (`.txt`), animation packs (`.pac`), scripts (`.as`) |
| `chars/minifigs/super_characters/` | the shared minifig model, and the faces, hats, hair, bodies, legs, colours |
| `chars/creatures/`, `chars/vehicles/` | animals, boats, carts |
| `levels/<film>/<level>/` | scenes (`.gsc`), level editor files (`.led`), scripts (`.scp`), gizmos (`.giz`), text |
| `audio/`, `*.wav`, `*.ogg` | sounds and music |
| `stuff/` | icons, fonts, interface |
"""
    write(OUT / "README.md", text.encode("utf-8"))
    print("readme:", OUT / "README.md")


def main():
    global OUT
    args = sys.argv[1:]
    if "--out" in args:
        OUT = pathlib.Path(args[args.index("--out") + 1]).resolve()
        del args[args.index("--out"):args.index("--out") + 2]
    dat.load(next(p for p in dat.A if p.endswith(".txt")))
    for step in args or ["files", "textures", "packs", "paks", "readme"]:
        {"files": files, "textures": textures, "packs": packs, "paks": paks, "readme": readme}[step]()


if __name__ == "__main__":
    main()
