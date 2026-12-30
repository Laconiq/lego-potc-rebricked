"""Which files of the archives a tool reads, file by file. Notes: docs/coverage.md.

    python tools/coverage.py table <folder>     <folder>/coverage.tsv and coverage_summary.tsv (folder: extracted)
    python tools/coverage.py summary <folder>   the same, and the summary printed as the table of docs/coverage.md

- coverage.tsv: one row per file of the archives (dat.A): extension, size, family, status, and the tool and the
  table (or folder) that lay it out;
- coverage_summary.tsv: per extension, the files read, read in part, being worked on and raw only.

A file is `read` when a tool lays out what it holds: a table with its rows, or the file in a common format (PNG,
FBX, MP4). `in part` says in `note` what is left out. `in progress` is a family an open issue is laying out.
`raw only` is everything else: the file is copied under <folder>/game/ and nothing more, even when a tool opens
it on the way to something else.

Nothing here opens a file of the archives. The answer comes from what the other tools wrote under <folder>: a
table that names the file in one of its columns, an output file that stands for it, or a rule by name below, each
with the table that must exist for it to hold. Run it again after a new tool: a rule to add is a few lines of
`decide`.
"""
import collections
import csv
import sys
from pathlib import Path

import guard

import dat

READ, PART, PROGRESS, RAW = "read", "in part", "in progress", "raw only"
# The families other issues are laying out right now: (test on the path, issue, what the family is).
IN_PROGRESS = ()
# Families decided by their name alone: (test on the path, family, status, tool, tables, note).
BY_NAME = (
    (lambda p: p == "stuff/text/text.csv", "the texts of the game in every language", READ, "texts.py",
     "texts/texts.tsv, text_uses.tsv", ""),
    (lambda p: p.endswith("_lighting.led"), "level lights and post effects", READ, "lights.py",
     "levels/lights.tsv, post_effects.tsv", ""),
    (lambda p: p.endswith("_cam_nxg.gsc"), "camera rails of a level", READ, "paths.py",
     "levels/paths.tsv, path_points.tsv", "what each rail role does is not read (#267)"),
)
# Level text files: the words some tool lays out, and the rest.
LEVEL_TEXT = ("its characters (area_characters.tsv), messages (script_messages.tsv), track bank (levels.tsv) and "
              "collectible lines (collectibles.tsv) are laid out; its other settings (clip distances, background "
              "colours, water, ripples, animation sets) are in no table; run tools/leveltext.py")


def key(path):
    return path.strip().replace("\\", "/").lower()


class Made:
    """What the other tools wrote under a folder: the tables by column, and the output files."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.missing = []
        self.cache = {}
        self.have = {key(p): p for p in dat.A}

    def rows(self, table):
        if table not in self.cache:
            file = self.folder / table
            if not file.exists():
                self.missing.append(table)
                self.cache[table] = []
            else:
                csv.field_size_limit(1 << 30)
                with open(file, encoding="utf-8", errors="replace", newline="") as f:
                    self.cache[table] = list(csv.DictReader(f, delimiter="\t"))
        return self.cache[table]

    def column(self, table, column, prefix=""):
        """The archive paths a column of a table names, in lower case."""
        return {prefix + key(r.get(column) or "") for r in self.rows(table)} & set(self.have)

    def exists(self, *parts):
        return (self.folder.joinpath(*parts)).exists()


class Coverage:
    def __init__(self, folder):
        m = self.m = Made(folder)
        self.files = {key(r["file"]): r["result"] for r in m.rows("levels/files.tsv")}
        self.objects = m.column("levels/objects.tsv", "file")
        self.logic = m.column("levels/logic_boxes.tsv", "file")
        self.graphs = {key(r["file"]): r["graph"] for r in m.rows("levels/walk_graphs.tsv")}
        self.sheets = m.column("characters/character_sheet_fields.tsv", "sheet")
        self.definitions = m.column("characters/characters.tsv", "definition", "chars/")
        self.unlisted = m.column("characters/character_unlisted.tsv", "definition", "chars/")
        self.models = {"chars/" + key(r["model"]) + "_nxg.ghg" for r in m.rows("characters/characters.tsv")}
        self.sets_of = m.column("animations/character_sets.tsv", "character")
        self.cutscenes = m.column("cutscenes/cutscenes.tsv", "cutscene")
        self.cut_lists = m.column("cutscenes/flags.tsv", "list") | m.column("cutscenes/lists.tsv", "list")
        self.fonts = m.column("fonts/fonts.tsv", "file")
        self.videos = m.column("video/videos.tsv", "file")
        self.gui = m.column("gui/properties.tsv", "file")
        self.lua = m.column("gui/scripts.tsv", "file")
        self.ats = m.column("misc/texture_scripts.tsv", "script")
        self.projects = bool(m.rows("animations/projects.tsv"))
        self.tags = bool(m.rows("animations/tags.tsv"))
        self.particles = bool(m.rows("particles/effects.tsv")) and bool(m.rows("particles/parts.tsv"))
        self.events = bool(m.rows("particles/events.tsv"))
        self.budgets = bool(m.rows("misc/frame_budgets.tsv"))
        self.opened = bool(m.rows("misc/opened_files.tsv"))
        self.definition_lines = m.column("misc/definition_lines.tsv", "file")
        self.samples = {r["file"].lower(): r for r in m.rows("audio/samples.tsv")}
        self.tracks = {r["file"].lower().rsplit("/", 1)[-1]: r for r in m.rows("audio/tracks.tsv")}
        self.audio_tables = {"audio/samples.cfg": bool(self.samples), "audio/tracks.cfg": bool(self.tracks),
                             "audio/sfxtypemap.cfg": bool(m.rows("audio/events.tsv"))}
        self.fbx = {}
        report = m.folder / "fbx" / "report.tsv"
        if report.exists():
            for line in report.read_text(encoding="utf-8").splitlines():
                kind, name, result, why = (line.split("\t") + ["", "", ""])[:4]
                self.fbx[kind, key(name)] = (result, why)
        else:
            m.missing.append("fbx/report.tsv")
        self.pairs = {key(r["scene"]): r["sides"] for r in m.rows("misc/scene_pairs.tsv") if r.get("lr_bytes")}
        self.cast = m.column("levels/area_characters.tsv", "file")
        self.script_lists = m.column("levels/script_users.tsv", "where")
        self.declared = {f"{key(r['area'])}/{key(r['declared_in'])}" for r in m.rows("levels/script_messages.tsv")
                         if r.get("declared_in")}
        self.level_text = {r["file"]: r["roles"] for r in m.rows("levels/level_text_files.tsv")}
        self.music, self.compass = set(), set()
        for r in m.rows("levels/levels.tsv"):
            if r.get("music") and r.get("dir"):
                base = f"levels/{key(r['dir'])}/{r['file'].lower()}"
                self.music.add(base + "_audio.txt" if base + "_audio.txt" in m.have else base + ".txt")
        for r in m.rows("levels/areas.tsv"):
            self.compass.add(f"levels/{key(r.get('dir') or '')}/compass.txt")
        self.lists = {"levels/levels.txt": "levels.tsv", "levels/areas.txt": "areas.tsv, area_levels.tsv",
                      "levels/episodes.txt": "films.tsv"}

    def decide(self, path):
        """(family, status, tool, table or folder, note) of an archive path in lower case."""
        m = self.m
        ext = path.rsplit(".", 1)[-1] if "." in path.rsplit("/", 1)[-1] else ""
        for test, issue, what in IN_PROGRESS:
            if test(path):
                return what, PROGRESS, "", "", f"#{issue}"
        for test, *answer in BY_NAME:
            if test(path):
                return tuple(answer)
        side = self.files.get(path, "")
        if ext == "gsc":
            if path.endswith("_lr.gsc"):
                family, sides = "scene (NU20), standard graphics", self.pairs.get(path[:-7], "")
                if not sides:
                    return family, RAW, "", "", "not in misc/scene_pairs.tsv: run tools/scene_pairs.py"
                result = self.fbx.get(("scenes", path[:-7]), ("", ""))[0]
                if sides == "lr only" and result in ("kept", "written"):
                    return (family, PART, "scene_pairs.py, extract_fbx.py, extract_all.py textures",
                            f"misc/scene_pairs.tsv, fbx/scenes/{path[:-7]}.fbx, textures/{path[:-7]}/",
                            "the only copy of the scene: meshes and textures; its materials are in materials/materials.tsv "
                            "(materials.py); the display list is not laid out (#175)")
                return (family, PART, "scene_pairs.py", "misc/scene_pairs.tsv, scene_pair_textures.tsv",
                        "counted and compared with its `_nxg` twin, which is the one written as FBX and PNG"
                        if sides == "both" else "counted; not written as FBX")
            result, why = self.fbx.get(("scenes", path[:-8]), ("", ""))
            if result in ("kept", "written"):
                return ("scene (NU20)", PART, "extract_fbx.py, extract_all.py textures",
                        f"fbx/scenes/{path[:-8]}.fbx, textures/{path[:-8]}/",
                        "meshes, textures, object and vertex animations; its materials are in "
                        "materials/materials.tsv (materials.py), 35 of the fields that change in the harbor still "
                        "unnamed (#174); the display list is not laid out (#175)")
            return "scene (NU20)", RAW, "", "", f"not written as FBX: {why or 'not in fbx/report.tsv'}"
        if ext == "ghg":
            name = path[:-8]
            if ("models", name) in self.fbx and self.fbx["models", name][0] in ("kept", "written"):
                where = f"fbx/models/{name}.fbx"
            elif path in self.models:
                where = "fbx/characters/ (through its definitions)"
            elif m.exists("textures", name):
                return ("character model (NU20)", PART, "extract_all.py textures", f"textures/{name}/",
                        "its textures only: no definition of the character list uses it")
            else:
                return "character model (NU20)", RAW, "", "", ""
            return ("character model (NU20)", PART, "extract_fbx.py, extract_all.py textures", where,
                    "meshes, skeleton, textures; materials and shaders are not laid out (#174)")
        if ext == "tex":
            if m.exists("textures", path[:-4] + ".png") or m.exists("textures", path[:-4] + ".dds"):
                return "texture (DDS)", READ, "extract_all.py textures", f"textures/{path[:-4]}.png", ""
            return "texture (DDS)", RAW, "", "", ""
        if ext == "wav" and path.startswith("audio/samples/"):
            short = path[len("audio/samples/"):]
            row = self.samples.get(("voices/" + short[3:]) if short.startswith("vo/") else "sfx/" + short)
            if row:
                return ("sound sample (WAV)", READ, "extract_audio.py", "audio/samples.tsv",
                        "no line of samples.cfg names it" if "not in samples.cfg" in row["flags"] else "")
            return "sound sample (WAV)", RAW, "", "", ""
        if ext == "ogg":
            row = self.tracks.get(path.rsplit("/", 1)[-1])
            if row:
                return ("music, ambience or cutscene track (Ogg)", READ, "extract_audio.py", "audio/tracks.tsv",
                        "no line of tracks.cfg names it" if "not in tracks.cfg" in row["flags"] else "")
            return "music, ambience or cutscene track (Ogg)", RAW, "", "", ""
        if ext == "led":
            if path.endswith("_graph.led"):
                if path in self.graphs:
                    return ("walk graph of a level", READ, "walkgraph.py",
                            "levels/walk_graphs.tsv, walk_nodes.tsv, walk_edges.tsv",
                            "" if self.graphs[path] == "1" else "holds no object")
                return "walk graph of a level", RAW, "", "", "not in levels/walk_graphs.tsv: run tools/walkgraph.py"
            if path in self.logic:
                return "gizmo logic (_flow.led)", READ, "logic.py", "levels/logic_boxes.tsv, logic_wires.tsv", ""
            if path in self.objects:
                return "level editor objects", READ, "level_tables.py", "levels/objects.tsv", ""
            if side == "read":
                return "level editor objects", READ, "level_tables.py", "levels/files.tsv", "holds no object"
            return "level editor objects", RAW, "", "", side
        if ext == "scp":
            if side.startswith("read"):
                return "AI or level script", READ, "scripts.py", "levels/script_states.tsv, script_lines.tsv", ""
            return "AI or level script", RAW, "", "", side
        if ext == "as":
            if side.startswith("animation set"):
                return "animation set", READ, "animset.py", "animations/actions.tsv, triggers.tsv", ""
            return "animation set", RAW, "", "", side
        if ext == "cd":
            if path in self.definitions:
                return "character definition", READ, "character_tables.py", "characters/character_parts.tsv", ""
            if path in self.unlisted:
                return ("character definition", READ, "character_tables.py",
                        "characters/character_unlisted.tsv, character_parts.tsv",
                        "not in the character list: no project names it, so the game gives it no number")
            if path in self.sets_of:
                return ("character definition", PART, "animset.py", "animations/character_sets.tsv",
                        "its animation sets only: run tools/character_tables.py")
            return "character definition", RAW, "", "", "no table names it: run tools/character_tables.py"
        if ext in ("giz", "git", "sfx", "por", "anm", "dno"):
            family, tool, tables, note = {
                "giz": ("gizmos", "level_tables.py", "levels/gizmo_types.tsv, gizmo_records.tsv, obstacles.tsv, "
                        "doors.tsv", "to the last byte; some fields have no name yet (#213)"),
                "git": ("gizmo logic", "logic.py", "levels/logic_boxes.tsv, logic_wires.tsv", ""),
                "sfx": ("sounds on scene objects", "level_tables.py", "levels/object_sounds.tsv", ""),
                "por": ("rooms and openings", "level_tables.py", "levels/rooms.tsv, room_openings.tsv", ""),
                "anm": ("effects on scene objects", "level_tables.py", "levels/object_effects.tsv", ""),
                "dno": ("collision", "level_tables.py, dno.py", "levels/collision_shapes.tsv, collision.tsv",
                        "to the last byte; some fields are only sized (#226)")}[ext]
            if side in ("read", "text"):
                return family, READ, tool, tables, note
            return family, RAW, "", "", side
        if ext == "pac":
            if dat.A[m.have[path]][1][2] <= 24:
                return "character pack", READ, "extract_all.py packs", "", "an empty pack: a header and no file"
            if not m.exists("packs", path[:-4]):
                return "character pack", RAW, "", "", "not unpacked under packs/"
            if path in ("audio/globalsfx_pc.pac", "audio/restsfx_pc.pac"):
                return "sound pack", READ, "extract_all.py packs", f"packs/{path[:-4]}/", "the samples (.wav) again"
            if path == "chars/animprojects.pac":
                return ("definition pack", READ, "extract_all.py packs", f"packs/{path[:-4]}/",
                        "every .cd and .as again")
            if any((m.folder / "packs" / path[:-4]).glob("*.cbs")):
                return ("character pack", READ, "extract_all.py packs, extract_fbx.py, cbs.py",
                        f"packs/{path[:-4]}/, animations/blend_shapes.tsv",
                        "its clips (.an3) are takes of the FBX files, with the curves of its blend shape clips "
                        "(.cbs): which part each moves is inferred, and those that fit no part are listed")
            return ("character pack", READ, "extract_all.py packs, extract_fbx.py", f"packs/{path[:-4]}/",
                    "its clips (.an3) are takes of the FBX files")
        if ext == "cu2":
            if path in self.cutscenes:
                if not m.rows("cutscenes/locators.tsv"):
                    return ("cutscene", PART, "cu2.py, extract_fbx.py",
                            "cutscenes/cutscenes.tsv, cast.tsv, cameras.tsv",
                            "cast, placements, clips, cameras and cuts; run cu2.py table again for the last block, "
                            "the actor rows and the texture animations")
                return ("cutscene", READ, "cu2.py, extract_fbx.py",
                        "cutscenes/cutscenes.tsv, cast.tsv, cameras.tsv, locators.tsv, actor_rows.tsv, "
                        "texture_animations.tsv",
                        "every block; the clips are in the FBX, the particle effects and texture animations "
                        "only in the tables (#215: not compared with the game)")
            return "cutscene", RAW, "", "", ""
        if ext in ("pak", "fpk"):
            if m.exists("game"):
                return ("pack of archive files", READ, "extract_all.py paks", "game/",
                        "every entry is a copy of an archive file, but nine level texts written beside the pack")
            return "pack of archive files", RAW, "", "", ""
        if ext in ("ptl", "par"):
            family = "particle effects" if ext == "ptl" else "brick debris"
            if self.particles:
                general = path.startswith("stuff/general.")
                tables = {"ptl": "particles/effects.tsv, curves.tsv" if general else "particles/emitters.tsv",
                          "par": "particles/parts.tsv, part_emitters.tsv"}[ext]
                return family, READ, "ptl.py", tables, "some fields have no name yet (#210)"
            return family, RAW, "", "", ""
        if ext in ("gip", "gix", "gil"):
            if path in self.gui:
                return "interface page or project", READ, "gui.py", "gui/properties.tsv, widgets.tsv, pages.tsv", ""
            return "interface page or project", RAW, "", "", ""
        if ext == "lua":
            if path in self.lua:
                return ("interface script (Lua)", READ, "gui.py", "gui/scripts.tsv",
                        "its functions and what they call; the file is source text")
            return "interface script (Lua)", RAW, "", "", ""
        if ext == "apj":
            if self.projects:
                return "animation project", READ, "apj.py", "animations/projects.tsv", ""
            return "animation project", RAW, "", "", ""
        if ext == "tgd":
            if self.tags:
                return "tag names by hash", READ, "apj.py", "animations/tags.tsv", ""
            return "tag names by hash", RAW, "", "", ""
        if ext in ("ft2", "fnt"):
            if path in self.fonts:
                return "font", READ, "ft2.py", "fonts/fonts.tsv, glyphs.tsv, kerning.tsv", ""
            return "font", RAW, "", "", ""
        if ext == "fmv":
            if path in self.videos:
                return "video", READ, "fmv.py", "video/videos.tsv, <name>.mp4", "colours to confirm (#233)"
            return "video", RAW, "", "", ""
        if ext == "ats":
            if path in self.ats:
                return "texture script", READ, "smallfiles.py", "misc/texture_scripts.tsv", ""
            return "texture script", RAW, "", "", ""
        if ext == "cfg":
            if self.audio_tables.get(path):
                table = {"audio/samples.cfg": "audio/samples.tsv, groups.tsv", "audio/tracks.cfg": "audio/tracks.tsv",
                         "audio/sfxtypemap.cfg": "audio/events.tsv"}[path]
                return "sound list", READ, "extract_audio.py", table, ""
            family = "sound mixer settings" if path.startswith("audio/") else "beam effect types (vfx.cfg)"
            if path in self.definition_lines:
                table = {"audio/busses.cfg": "audio/busses.tsv", "audio/settings.cfg": "audio/mixer_settings.tsv"}
                return (family, READ, "definitions.py",
                        "misc/definition_lines.tsv, " + table.get(path, "misc/beams.tsv"), "")
            return family, RAW, "", "", "text: run tools/definitions.py"
        if ext == "csv":
            if path == "levels/frameanalyser.csv" and self.budgets:
                return "frame budget sheet", READ, "smallfiles.py", "misc/frame_budgets.tsv", ""
            return "sheet", RAW, "", "", ""
        if ext == "png":
            return "picture (PNG)", RAW, "", "", "the PlayStation 3 menu picture, already a PNG (docs/small-files.md)"
        if ext == "txt":
            return self.text(path)
        return "unknown", RAW, "", "", ""

    def text(self, path):
        name = path.rsplit("/", 1)[-1]
        if name.startswith("nufilestat-opened"):
            if self.opened:
                return "list of opened files", READ, "smallfiles.py", "misc/opened_files.tsv", ""
            return "list of opened files", RAW, "", "", ""
        if path in self.sheets:
            return "character sheet", READ, "character_tables.py", "characters/character_sheet_fields.tsv", ""
        if path in self.lists:
            if self.m.rows("levels/levels.tsv"):
                return "list of levels, areas or films", READ, "levelmap.py", "levels/" + self.lists[path], ""
            return "list of levels, areas or films", RAW, "", "", ""
        if path == "chars/collection.txt":
            if self.definitions:
                return ("character roster", READ, "character_tables.py", "characters/characters.tsv",
                        "the roster columns (unlock, area, price, code)")
            return "character roster", RAW, "", "", ""
        if path == "stuff/particleeffecttypes.txt":
            if self.events:
                return "effect of each game event", READ, "ptl.py", "particles/events.tsv", ""
            return "effect of each game event", RAW, "", "", ""
        if name == "compass.txt":
            if path in self.compass and self.m.rows("levels/collectibles.tsv"):
                return ("compass trails and zone links", READ, "collectibles.py, levelmap.py",
                        "levels/collectibles.tsv, level_links.tsv", "")
            return "compass trails and zone links", RAW, "", "", ""
        if name == "script.txt":
            if path in self.script_lists:
                return "list of the scripts of a level", READ, "scripts.py", "levels/script_users.tsv", ""
            return "list of the scripts of a level", RAW, "", "", ""
        if path.startswith("cut/"):
            # tools/cu2.py lays out every line of the text files under cut/ that is not a comment.
            if path in self.cut_lists:
                if name == "cutscenes_main.txt":
                    return ("list of the cutscene lists", READ, "cu2.py", "cutscenes/lists.tsv",
                            "`txt_file` lines and two clip distances, read at 0x942654")
                return ("cutscene list", READ, "cu2.py, levelmap.py",
                        "cutscenes/flags.tsv, cutscenes.tsv, words.tsv, levels/levels.tsv", "")
            if name == "frateoverrides.txt" and self.m.rows("cutscenes/frame_overrides.tsv"):
                return ("cutscene settings", READ, "cu2.py", "cutscenes/frame_overrides.tsv",
                        "frame percentages per cutscene, character and prop; the game does not open the file")
            return ("cutscene settings", RAW, "", "",
                    "comments only: nothing to lay out" if name == "startcutscene.txt" else "")
        if path in self.level_text:  # tools/leveltext.py lays out every line of these files
            note = "" if self.level_text[path] != "none" else "no row of levels.txt or areas.txt names this file"
            family, table = next(v for test, v in (
                (name == "legosets.txt", ("shared sets a level loads", "level_sets.tsv")),
                (path.startswith("levels/krawlies/"), ("crowd figure detail levels", "level_sets.tsv")),
                (name.endswith("_audio.txt"), ("level sound settings", "sample_overrides.tsv")),
                (name == "spellitcontrollers.txt", ("gold brick builds of the harbor", "spellit_controllers.tsv")),
                (True, ("level settings", "level_text_lines.tsv, level_settings.tsv"))) if test)
            return family, READ, "leveltext.py", "levels/" + table, note
        if name == "legosets.txt":
            return ("shared sets a level loads", PART, "scripts.py, logic.py", "levels/script_refs.tsv",
                    "followed to find a level's gizmos (the `found` column); no table lists the sets of a level; run tools/leveltext.py")
        if path in ("chars/hgopathnames.txt", "chars/chardata.txt"):
            return ("character name list", PART, "scripts.py", "levels/script_refs.tsv",
                    "its names only, to tell a character in a script line; the paths beside them are in no table")
        if path.startswith("levels/builder/builderbasemap/"):
            note = "a studio leftover: no reader of it is in the PC exe (docs/small-files.md)"
            if any(path == f"levels/builder/builderbasemap/{r['part']}.txt"
                   for r in self.m.rows("misc/builder_parts.tsv")):
                return "builder base map (studio leftover)", READ, "smallfiles.py", "misc/builder_parts.tsv", note
            return "builder base map (studio leftover)", RAW, "", "", note + "; run tools/smallfiles.py"
        if path.startswith("levels/krawlies/"):
            return ("crowd figure detail levels", RAW, "", "",
                    "text: the scenes of a crowd figure by level of detail (`Level \"Krawly_Crab_Hi\" NXG_only`); run tools/leveltext.py")
        if path.startswith("levels/"):
            if name.endswith("_audio.txt"):
                if path in self.music:
                    return ("level sound settings", PART, "levelmap.py", "levels/levels.tsv",
                            "its Trackbank line (the `music` column); the SampleOverride and SampleDisable lines "
                            "are in no table; run tools/leveltext.py")
                return ("level sound settings", RAW, "", "",
                        "text: Trackbank, SampleOverride, SampleDisable lines; run tools/leveltext.py")
            if name == "spellitcontrollers.txt":
                return ("gold brick builds of the harbor", RAW, "", "",
                        "text: the gold bricks each build asks for, read by the game at 0x75d86a; run tools/leveltext.py")
            tables = [t for t, hit in (("levels/area_characters.tsv", path in self.cast),
                                       ("levels/script_messages.tsv", path in self.declared),
                                       ("levels/levels.tsv", path in self.music)) if hit]
            if tables:
                return "level settings", PART, "levelmap.py, scripts.py, collectibles.py", ", ".join(tables), LEVEL_TEXT
            return ("level settings", RAW, "", "",
                    "text, the format of the level settings files; no table holds a line of this one; run tools/leveltext.py")
        if path in CREDIT_TEXT:
            table, note = CREDIT_TEXT[path]
            if self.m.rows("texts/" + table):
                return "credits and word list", READ, "texts.py", "texts/" + table, note
            return "credits and word list", RAW, "", "", note + ": run tools/texts.py"
        family, note = OTHER_TEXT.get(path) or next((v for k, v in OTHER_TEXT.items() if k.endswith("/")
                                                     and path.startswith(k)), ("text", ""))
        if family == "game definitions":
            if path in self.definition_lines:
                return family, READ, "definitions.py", "misc/definition_lines.tsv and the table of its list", note
            return family, RAW, "", "", note + ": run tools/definitions.py"
        return family, RAW, "", "", note

    def table(self):
        rows = []
        for path in sorted(self.m.have):
            family, status, tool, where, note = self.decide(path)
            ext = path.rsplit(".", 1)[-1] if "." in path.rsplit("/", 1)[-1] else ""
            rows.append((path, ext, str(dat.A[self.m.have[path]][1][2]), family, status, tool, where, note))
        return rows


# The credits and the forbidden words: the table of tools/texts.py that holds every line, and a note.
CREDIT_TEXT = {
    "stuff/text/badwords.txt": ("bad_words.tsv", "the words a name may not hold, read at 0x9421ab"),
    "stuff/text/english_credits.txt": ("credits.tsv", "the credits in every language, read at 0xa0577c"),
    "stuff/text/american_credits.txt": ("credits.tsv", "a shorter list of credits; the game does not open it"),
}
# The text files no rule above reads: what each is. An address is where the exe image uses the file's name.
OTHER_TEXT = {
    "stuff/game.txt": ("game definitions", "ground surfaces with their footstep sounds, and other lists (0x94266b)"),
    "stuff/bolttypes.txt": ("game definitions", "the projectile types: effects, speed, damage, sounds (0x941a47)"),
    "stuff/ropes.txt": ("game definitions", "the rope types: mode, shadow, material; the exe image does not name "
                                            "the file"),
    "stuff/securitydoortypes.txt": ("game definitions", "the access panels a character type opens (0x941a57)"),
    "stuff/interactivedisplay/interactivedisplay.txt": ("game definitions", "the four film maps of the harbor "
                                                                             "(0x941c89)"),
    "stuff/vehicles/setups/": ("game definitions", "a vehicle's physics: power, brakes, drag (Stuff\\Vehicles\\"
                                                   "Setups\\%s.txt)"),
    "chars/specialmoves.txt": ("game definitions", "the paired attacks: attacker, victim, distance, chance "
                                                   "(0x942019)"),
    "chars/specialmoves_ref.txt": ("game definitions", "the reference of specialmoves.txt, with its comments"),
    "chars/animindexes.txt": ("game definitions", "five animation numbers by name (0x941c9d)"),
    "chars/defined_locators.txt": ("game definitions", "the eleven attachment points of a character (0x941a07)"),
    "stuff/ats/ats.txt": ("texture script list", "names the two texture scripts (docs/small-files.md)"),
    "stuff/version.txt": ("studio leftover", "a version number (0x942634)"),
    "stuff/status_screen/": ("level settings", "the settings file of the status screen scene"),
    "framework-data/frameworkdataversion.txt": ("studio leftover", "a version number (0x674051)"),
    "framework-data/gui/test.txt": ("studio leftover", "five bytes of test text"),
    "rbh_testfolder/": ("studio leftover", "test text"),
    "builds/": ("studio leftover", "the studio's build logs: the issues closed in each build"),
    "chars/commonhgos.txt": ("studio leftover", "two model paths under a `DO NOT USE` comment"),
}


def summary(rows):
    """[(extension, files, read, in part, in progress, raw only, bytes)], the extensions with most files first."""
    count = collections.defaultdict(collections.Counter)
    for _, ext, size, _, status, *_ in rows:
        count[ext][status] += 1
        count[ext]["files"] += 1
        count[ext]["bytes"] += int(size)
    out = [(e, c["files"], c[READ], c[PART], c[PROGRESS], c[RAW], c["bytes"])
           for e, c in sorted(count.items(), key=lambda x: (-x[1]["files"], x[0]))]
    return out + [("all", *(sum(r[i] for r in out) for i in range(1, 7)))]


def write(folder):
    folder = Path(folder)
    c = Coverage(folder)
    rows = c.table()
    head = "path\textension\tbytes\tfamily\tstatus\ttool\ttable\tnote"
    (folder / "coverage.tsv").write_text("\n".join([head] + ["\t".join(r) for r in rows]) + "\n", encoding="utf-8")
    total = summary(rows)
    head = "extension\tfiles\tread\tin_part\tin_progress\traw_only\tbytes"
    (folder / "coverage_summary.tsv").write_text(
        "\n".join([head] + ["\t".join(map(str, r)) for r in total]) + "\n", encoding="utf-8")
    for name in sorted(set(c.m.missing)):
        print(f"{name} is missing in {folder}: the files it would cover count as raw only", file=sys.stderr)
    return rows, total


def families(rows):
    """[(family, status, files, extensions, a note)] of what is not read, the largest first."""
    out = collections.defaultdict(lambda: [0, set(), ""])
    for _, ext, _, family, status, _, _, note in rows:
        if status != READ:
            entry = out[family, status]
            entry[0] += 1
            entry[1].add(ext)
            entry[2] = entry[2] or note
    return sorted(((f, s, n, ", ".join(sorted(e)), note) for (f, s), (n, e, note) in out.items()),
                  key=lambda r: (-r[2], r[0]))


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) == 3 and sys.argv[1] in ("table", "summary"):
        made, totals = write(sys.argv[2])
        if sys.argv[1] == "table":
            print("files, read, in part, in progress, raw only:", totals[-1][1:6])
        else:
            print("| Extension | Files | Read | In part | In progress | Raw only |\n|---|---|---|---|---|---|")
            for e, *n in totals:
                print(f"| `.{e}` |" if e != "all" else "| all |", " | ".join(f"{x:,}" for x in n[:5]), "|")
            print("\n| Family | Status | Files | Extensions | What |\n|---|---|---|---|---|")
            for f, s, n, e, note in families(made):
                print(f"| {f} | {s} | {n:,} | {e} | {note} |")
    else:
        sys.exit(__doc__)
