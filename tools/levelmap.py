"""The game's map as tables: films, areas, levels, and every way from a level to another. Notes: docs/levels.md.

    python tools/levelmap.py list              counts, the story chain of each film, the levels no link reaches
    python tools/levelmap.py table <folder>    the tables below

- films.tsv            one row per film (levels/episodes.txt): its areas, the levels that end it, its story chain
- areas.tsv            one row per block of levels/areas.txt: number, film, kind, coins, characters given in story,
                       where it starts, its cutscenes
- area_levels.tsv      one row per `level` line of an area, in the order of the file
- area_characters.tsv  the `character` lines of the text file of each area and level: players, residents
- levels.tsv           one row per block of levels/levels.txt: number, kind, area, names, music, cutscenes, and
                       whether a link reaches it
- level_links.tsv      one row per way from a level to another: doors, cutscenes, status screens, logic, the boards
- level_folders.tsv    every folder of the archives under levels/: the row that names it, or `unused`

A column `basis` says where a link comes from: `code` (the game's code was read, the address is in docs/levels.md)
or `inferred`.
"""
import collections
import csv
import io
import re
import sys
from pathlib import Path

import guard

MAX_LEVELS, MAX_AREAS, MAX_AREA_LEVELS, MAX_FILMS = 600, 72, 45, 8  # 0x942421, 0xe0be00
# the keywords of the level parser (0x7f4740) that only set a bit, in its order
LEVEL_FLAGS = ("test_level", "unlit", "baddy_level", "best_time_level", "no_stats", "draw_borders", "autotest_ignore",
               "hub_level", "hub_new_level", "vehicle_level", "shop_level", "minikit_level", "customiser_level",
               "no_background_levels", "has_peril", "has_goldbrick", "builder_gold_brick", "lego_set",
               "arcade_teamdeathmatch", "disable_sabre_scar", "disable_bolt_shadows", "full_ground_assault",
               "story_end", "arcade_ctf", "arcade_all", "built_by_builder", "baseplate_builder",
               "no_builder_save_slot", "intro_level", "midtro_level", "cutscene_level", "outro_level", "status_level",
               "newgame_level", "loadgame_level", "start_level", "titles_level", "big_boss_level",
               "counts_to_completion", "levelplay_level", "super_bonus_level", "nicer_playerlights", "hub_story",
               "story_level", "freeplay_level", "bonus_level", "in_space", "use_bank", "lesson", "dont_use_bank",
               "dont_keep_progress", "keep_progress", "keep_progress_permanently", "save_progress", "byoa_minicut",
               "byoa_intro", "byoa_outro", "nopickupgravity", "streamed")
# its keywords that take a value; several words fill the same field, the first line met wins
LEVEL_VALUES = {"dir": "dir", "file": "file", "common_dir": "common_dir", "common_file": "common_file",
                "name": "name", "name_char": "name", "text_char": "text", "story_coins": "story_coins",
                "freeplay_coins": "freeplay_coins", "minikit": "minikit", "redbrick_cheat": "redbrick",
                "redbrick_extra": "redbrick", "ref_cheat": "ref_cheat", "continue_to_cutscene": "continue_cutscene",
                **dict.fromkeys(("continue_to_level", "status_continue_to_level", "status_next_level",
                                 "next_area_start_level"), "continue"),
                **dict.fromkeys(("exit_to_level", "status_exit_level", "status_exit_to_level", "story_hub_level"),
                                "exit"),
                **dict.fromkeys(("exit_to_level_door", "story_hub_door", "builder_doorexitname"), "exit_door")}
CUTSCENE = ("intro_level", "midtro_level", "cutscene_level", "outro_level")  # bits 0x20, 0x40, 0x40, 0x80
AREA_VALUES = ("dir", "file", "name", "minikit", "story_coins", "freeplay_coins", "coin_total")


def words(line):
    """The words of a line of the game's lists: comments (`;`, `//`) left out, quotes removed."""
    out = []
    for quoted, bare in re.findall(r'"([^"]*)"?|([^\s"]+)', line):
        if bare.startswith((";", "//")):
            break
        out.append(quoted if not bare else bare.split(";")[0].split("//")[0])
        if bare and re.search(r";|//", bare):
            break
    return out


def lines(path):
    import dat
    return [w for w in map(words, dat.load(path).decode("latin-1").splitlines()) if w]


def key(name):
    return name.lower().replace("\\", "/").strip("/")


def texts():
    """{label: English text} of stuff/text/text.csv."""
    import dat
    sheet = csv.reader(io.StringIO(dat.load("stuff/text/text.csv").decode("utf-8", "replace")))
    return {row[0]: row[3] for row in sheet if len(row) > 3}


def levels():
    """The blocks of levels.txt as the parser 0x7f4740 reads them. `number` is the place among the rows it keeps
    (a row without `dir` or `file`, or with `test_level`, is dropped at `level_end`), "" for a dropped row."""
    rows, cur, kept = [], None, 0
    for w in lines("levels/levels.txt"):
        word = w[0].lower()
        if cur is None:
            if word == "level_start":
                cur = {"row": len(rows), "flags": [], "unknown": []}
        elif word == "level_end":
            cur["kept"] = bool(cur.get("dir") and cur.get("file") and "test_level" not in cur["flags"]
                               and kept < MAX_LEVELS)
            cur["number"] = kept if cur["kept"] else ""
            kept += cur["kept"]
            rows.append(cur)
            cur = None
        elif word in LEVEL_VALUES:
            field = LEVEL_VALUES[word]
            if len(w) > 1 and (field in ("dir", "file", "common_dir", "common_file") or field not in cur):
                cur[field] = w[1]
        elif word in LEVEL_FLAGS:
            cur["flags"].append(word)
        elif word != "level_start":
            cur["unknown"].append(word)
    return rows


def areas(level_rows):
    """The blocks of areas.txt as the parser 0x6ac280 reads them. A `level` line counts when a kept level has that
    file name and the area does not hold it yet, up to 45; an area is kept when it has `dir`, `file`, a level that
    counts and no `test_area`."""
    known = {r["file"].lower(): r for r in level_rows if r["kept"]}
    rows, cur, kept = [], None, 0
    for w in lines("levels/areas.txt"):
        word = w[0].lower()
        if cur is None:
            if word == "area_start":
                cur = {"block": len(rows), "levels": [], "flags": []}
        elif word == "area_end":
            cur["counted"] = [name for name, _, counts in cur["levels"] if counts]
            cur["kept"] = bool(cur.get("dir") and cur.get("file") and cur["counted"]
                               and "test_area" not in cur["flags"] and kept < MAX_AREAS)
            cur["number"] = kept if cur["kept"] else ""
            kept += cur["kept"]
            rows.append(cur)
            cur = None
        elif word == "level" and len(w) > 1:
            held = [n.lower() for n, _, counts in cur["levels"] if counts]
            counts = w[1].lower() in known and w[1].lower() not in held and len(held) < MAX_AREA_LEVELS
            cur["levels"].append((w[1], " ".join(w[2:]), counts))
        elif word in AREA_VALUES and len(w) > 1:
            cur.setdefault(word, w[1])
        elif word != "area_start":
            cur["flags"].append(" ".join(w))
    return rows


def films():
    """The blocks of episodes.txt (parser 0x814b00)."""
    rows, cur = [], None
    for w in lines("levels/episodes.txt"):
        word = w[0].lower()
        if word == "episode_start":
            cur = {"order": len(rows) + 1, "areas": [], "flags": []}
        elif cur is None:
            continue
        elif word == "episode_end":
            rows.append(cur)
            cur = None
        elif word == "area" and len(w) > 1:
            cur["areas"].append(w[1])
        elif word in ("name", "text", "text_char", "intro_area", "finishstory_level", "postcredits_level"):
            cur[word] = w[1] if len(w) > 1 else ""
        else:
            cur["flags"].append(" ".join(w))
    return rows[:MAX_FILMS]


def characters(path):
    """The `character` lines of an area's or a level's text file: (name, role, other words). The parser (0x7c66b9)
    knows the roles `player` (up to 16, in the order of the file) and `resident`."""
    out = []
    for w in lines(path):
        if w[0].lower() == "character" and len(w) > 1:
            rest = [x.lower() for x in w[2:]]
            role = next((x for x in rest if x in ("player", "resident")), "")
            out.append((w[1], role, " ".join(x for x in w[2:] if x.lower() != role)))
    return out


def party_size(path):
    """The `ActivePartySize` of the `includesBigParty` line of an area's text file, "" without one."""
    for w in lines(path):
        if w[0].lower() == "includesbigparty":
            return next((w[i + 1] for i, x in enumerate(w[:-1]) if x.lower() == "activepartysize"), "")
    return ""


def routes(path):
    """The `Link <from> <to> <door>` lines of an area's Compass.txt (block reader 0x80c990): two letters A to E
    and a door name."""
    out, inside = [], False
    for w in lines(path):
        word = w[0].lower()
        if word in ("levellinks_start", "levellinks_end"):
            inside = word.endswith("start")
        elif inside and word == "link" and len(w) > 3 and w[1][:1].upper() in "ABCDE" and w[2][:1].upper() in "ABCDE":
            out.append((w[1][:1].upper(), w[2][:1].upper(), w[3]))
    return out


def banks():
    """{track bank in lower case: "Class=file ..."} of audio/tracks.cfg."""
    out, cur = {}, None
    for w in lines("audio/tracks.cfg"):
        if w[0].lower() == "bank" and len(w) > 1:
            cur = out.setdefault(w[1].lower(), [])
        elif w[0].lower() == "track" and cur is not None:
            get = lambda k: next((w[i + 1] for i, x in enumerate(w[:-1]) if x.lower() == k), "")
            cur.append(f"{get('class')}={get('filename')}")
    return {k: " ".join(v) for k, v in out.items()}


def music(row, have):
    """The track bank of a level: the `Trackbank` line of its audio text file, else of its own text file."""
    folder = "levels/" + key(row["dir"])
    for path in (f"{folder}/{row['file'].lower()}_audio.txt", f"{folder}/{row['file'].lower()}.txt"):
        if path in have:
            for w in lines(path):
                if w[0].lower() == "trackbank" and len(w) > 1:
                    return w[1]
    return ""


def cutscenes():
    """[{"file", "level", "next", "next_level", "intro", "bank", "name_tag"}] of the lists under cut/, in their
    order (tools/cu2.py reads the same blocks)."""
    import dat
    out = []
    for path in sorted(p for p in dat.A if p.startswith("cut/") and p.endswith(".txt")):
        cur = None
        for w in lines(path):
            word = w[0].lower()
            if word == "cutscene_start":
                cur = {"list": path, "intro": False}
            elif cur is None:
                continue
            elif word == "cutscene_end":
                if cur.get("file") and cur.get("level"):
                    out.append(cur)
                cur = None
            elif word in ("file", "level", "next_playcutscene", "next_playlevel", "trackbank", "name_tag"):
                cur.setdefault({"next_playcutscene": "next", "next_playlevel": "next_level",
                                "trackbank": "bank"}.get(word, word), w[1] if len(w) > 1 else "")
            elif word == "level_intro":
                cur["intro"] = True
    return out


def doors(level_rows):
    """[(level file names, door)] of every .giz: the doors of a file are those of each level whose common scene it
    is (`common_dir`, `common_file`), else of the level of its folder."""
    import dat
    import level_tables
    by_file = collections.defaultdict(list)
    for r in level_rows:
        if r["kept"]:
            if r.get("common_dir") and r.get("common_file"):
                by_file[f"levels/{key(r['common_dir'])}/{r['common_file'].lower()}.giz"].append(r["file"])
            by_file[f"levels/{key(r['dir'])}/{r['file'].lower()}.giz"].append(r["file"])
    out = []
    for path in sorted(p for p in dat.A if p.endswith(".giz")):
        try:
            version, sections, _ = level_tables.giz_sections(dat.load(path))
        except Exception:  # a file the section reader does not follow has no door table either
            continue
        for kind, payload in sections:
            if kind == "Door":
                out += [(by_file.get(path, []), path, d) for d in level_tables.doors(payload, version)]
    return out


def actions():
    """[(source file, action, "level" or "cutscene", its name)] of the logic files and scripts that change level or
    play a cutscene: GoToNewLevel, CompleteLevel and PlayCutscene."""
    import dat
    import logic
    import scripts
    out = []
    for path in logic.paths():
        try:
            boxes, _ = logic.read(path)
        except Exception:
            continue
        for box in boxes:
            for action in box.get("actions", []):
                name, args = action[0], list(action[1]) if len(action) > 1 else []
                low = name.lower()
                if low == "gotonewlevel":
                    out.append((path, "GoToNewLevel", "level", logic.parameter(args, "level")))
                elif low == "playcutscene":
                    out.append((path, "PlayCutscene", "cutscene", logic.parameter(args, "name")))
                elif low == "completelevel":
                    out.append((path, "CompleteLevel", "cutscene", logic.parameter(args, "cutscene")))
    for path in scripts.paths((".scp",)):
        for line in dat.load(path).decode("latin-1").splitlines():
            m = re.match(r'\s*playcutscene\s+name\s*=\s*"?([^"\s;]+)', line.split(";")[0], re.I)
            if m:
                out.append((path, "PlayCutscene", "cutscene", m.group(1)))
    return out


def build():
    """Everything the tables hold: {"films", "areas", "levels", "links", "characters", "folders"}."""
    import dat
    have = set(dat.A)
    text = texts()
    level_rows = levels()
    area_rows = areas(level_rows)
    film_rows = films()
    by_name = {r["file"].lower(): r for r in level_rows if r["kept"]}
    proper = lambda name: by_name[name.lower()]["file"] if name.lower() in by_name else name
    track = banks()

    # areas: film, kind, text file
    film_of = {a.lower(): (f, i + 1) for f in film_rows for i, a in enumerate(f["areas"])}
    for a in area_rows:
        a["film"], a["place"] = film_of.get(a.get("file", "").lower(), (None, ""))
        a["kind"] = ("test" if "test_area" in a["flags"] else "hub" if "hub_area" in a["flags"] else
                     "story" if a["film"] else "bonus" if a["kept"] else "dropped")
        a["text_file"] = f"levels/{key(a.get('dir', ''))}/{a.get('file', '').lower()}.txt"
        a["cast"] = characters(a["text_file"]) if a["text_file"] in have else []
        a["party"] = party_size(a["text_file"]) if a["text_file"] in have else ""
        a["compass"] = f"levels/{key(a.get('dir', ''))}/compass.txt"
        a["routes"] = routes(a["compass"]) if a["compass"] in have else []
        flags = [by_name[n.lower()]["flags"] for n in a["counted"]]
        a["first"] = a["counted"][0] if a["counted"] else ""
        a["first_playable"] = next((n for n, f in zip(a["counted"], flags) if not set(f) & set(CUTSCENE)), "")
        a["status"] = next((n for n, f in zip(a["counted"], flags) if "status_level" in f), "")

    # levels: the areas that name each, kind
    for r in level_rows:
        r["areas"] = [a for a in area_rows if r["kept"] and r["file"].lower() in (n.lower() for n in a["counted"])]
        home = next((a for a in r["areas"] if a["kept"]), None)
        r["area"] = home
        r["place"] = [n.lower() for n in home["counted"]].index(r["file"].lower()) if home else ""
        f = r["flags"]
        r["kind"] = ("test" if not r["kept"] else "hub" if "hub_level" in f else "status" if "status_level" in f
                     else "intro" if "intro_level" in f else "midtro" if set(f) & {"midtro_level", "cutscene_level"}
                     else "outro" if "outro_level" in f else "titles" if "titles_level" in f
                     else "object set" if "lego_set" in f
                     else "loading screen" if key(r.get("dir", "")).startswith("loading") else "")
        r["music"] = music(r, have) if r.get("dir") and r.get("file") else ""
        folder = "levels/" + key(r.get("dir", ""))
        r["files"] = sum(1 for p in have if p.rsplit("/", 1)[0] == folder) if r.get("dir") else 0

    cuts = cutscenes()
    cut_by_name = {}
    for c in cuts:
        cut_by_name.setdefault(c["file"].lower(), c)
    played = collections.defaultdict(list)
    for c in cuts:
        played[c["level"].lower()].append(c)
    for r in level_rows:
        r["cutscenes"] = [c["file"] for c in played.get(r.get("file", "").lower(), [])] if r["kept"] else []
        if not r["kind"]:
            playable = r.get("common_file") or f"levels/{key(r['dir'])}/{r['file'].lower()}.giz" in have
            r["kind"] = ("story level" if playable and r["area"] and r["area"]["kind"] == "story" else
                         "bonus level" if playable and r["area"] and r["area"]["kind"] == "bonus" else
                         "cutscene set" if r["cutscenes"] and not playable else "other")

    # links
    links = []

    def link(src, dst, kind, via, mode, source, basis, follows=True):
        if src and dst and src.lower() in by_name and src.lower() != dst.lower():
            links.append({"from": proper(src), "to": proper(dst), "kind": kind, "via": via, "mode": mode,
                          "source": source, "basis": basis, "follows": follows and dst.lower() in by_name,
                          "known": dst.lower() in by_name})

    def cutscene_link(src, name, kind, via, source, basis):
        cut = cut_by_name.get(name.lower())
        if cut:
            link(src, cut["level"], kind, f"{via} cutscene {cut['file']}".strip(), "any", source, basis)
        elif name and name.lower() != "none":
            links.append({"from": proper(src), "to": "", "kind": kind, "via": f"{via} cutscene {name}".strip(),
                          "mode": "any", "source": source, "basis": "no list under cut/ names this cutscene",
                          "follows": False, "known": False})

    start = next((r for r in level_rows if "start_level" in r["flags"]), None)
    titles = next((r for r in level_rows if "titles_level" in r["flags"]), None)
    for word, kind in (("newgame_level", "new_game"), ("loadgame_level", "load_game")):
        target = next((r for r in level_rows if word in r["flags"]), None)
        if titles and target:
            link(titles["file"], target["file"], kind, word, "any", "levels/levels.txt",
                 "code" if kind == "new_game" else "inferred")
    for r in level_rows:
        if r["kept"]:
            link(r["file"], r.get("continue", ""), "status_continue", "status_continue_to_level", "story",
                 "levels/levels.txt", "inferred")
            if r.get("exit"):
                link(r["file"], r["exit"], "status_exit", "status_exit_level", "any", "levels/levels.txt", "inferred")
            elif r["kind"] == "status" and r["area"] and r["area"]["kind"] in ("story", "bonus"):
                link(r["file"], "Hub_A", "status_exit", "back to the harbor", "any", "", "inferred")
    for f in film_rows:
        last = next((a for a in area_rows if a.get("file", "").lower() == f["areas"][-1].lower()), None) \
            if f["areas"] else None
        if last and last["status"]:
            link(last["status"], f.get("finishstory_level", ""), "finish_story", "finishstory_level", "story",
                 "levels/episodes.txt", "inferred")
        link("credits", f.get("postcredits_level", ""), "post_credits", f"postcredits_level of {f.get('name', '')}",
             "story", "levels/episodes.txt", "inferred")
    for a in area_rows:
        if a["kept"] and a["kind"] in ("story", "bonus"):
            board = "Hub_A" if a["film"] else "Hub_C"
            via = f"Film{a['film']['order']}_Door, level {a['place']}" if a["film"] else "bonus board"
            link(board, a["first"], "board", via, "story", "levels/areas.txt", "inferred")
            link(board, a["first_playable"], "board", via, "free_play", "levels/areas.txt", "code")
        for src, dst, door in a["routes"]:
            link(f"{a['file']}_{src}", f"{a['file']}_{dst}", "route", door, "any", a["compass"], "inferred", False)
    area_of = lambda name: by_name[name.lower()]["area"] if name.lower() in by_name else None
    outro = lambda name: name.lower() in by_name and "outro_level" in by_name[name.lower()]["flags"]
    for owners, path, d in doors(level_rows):
        saved, skipped = d["flags"] & 0x40, d["flags"] & 0x4004
        for owner in owners:
            a, b, c = (list(d["targets"]) + ["", "", ""])[:3]
            via = d["name"] + (" (skipped: flags 0x4 or 0x4000)" if skipped else "")
            free = c or a
            home = area_of(owner)
            if free and outro(free) and home and home["status"] and not saved:
                free, via_free = home["status"], f"{via} (outro {free} skipped)"
            else:
                via_free = via
            same = (c or a).lower() == a.lower() and free.lower() == a.lower()
            if saved:
                link(owner, a, "door", via, "target not completed", path, "code", not skipped)
                link(owner, c, "door_c", via, "target completed", path, "code", not skipped)
            else:
                link(owner, a, "door", via, "any" if same else "story", path, "code", not skipped)
                if not same:
                    link(owner, free, "door_c" if c else "door", via_free, "free_play", path, "code", not skipped)
                target_area = area_of(a or owner)
                live = bool(b and target_area and target_area is area_of(b))
                if b.lower() != (a or owner).lower():
                    link(owner, b, "door_b", via, "story, target visited", path, "code", live and not skipped)
            if d["cutscene"] and d["cutscene"].lower() != "none":
                cutscene_link(owner, d["cutscene"], "door_cutscene", d["name"], path, "code")
    level_of = {}
    for r in level_rows:
        if r["kept"]:
            level_of.setdefault("levels/" + key(r["dir"]), r["file"])
    for path, action, what, name in actions():
        folder = path.rsplit("/", 1)[0]
        folder = folder.rsplit("/", 1)[0] if folder.endswith(("/ai", "/tech")) else folder
        owner = level_of.get(folder, "")
        if what == "level":
            link(owner, name, "logic", action, "any", path, "code")
        elif name:
            cutscene_link(owner, name, "logic_cutscene", action, path, "inferred")
        elif action == "CompleteLevel":
            home = area_of(owner) if owner else None
            link(owner, home["status"] if home else "", "logic", "CompleteLevel", "any", path, "code")
    for c in cuts:
        nxt = cut_by_name.get(c.get("next", "").lower())
        if nxt:
            link(c["level"], nxt["level"], "cutscene_next", f"{c['file']} then {nxt['file']}", "any", c["list"],
                 "code")
        link(c["level"], c.get("next_level", ""), "cutscene_end", c["file"], "any", c["list"], "code")
        # a level without a folder whose name is a cutscene's: the cutscene plays in another level's set
        named = by_name.get(c["file"].lower())
        if named and not named["files"]:
            link(named["file"], c["level"], "cutscene_set", f"cutscene {c['file']}", "any", c["list"], "inferred")
    links = list({tuple(x.values()): x for x in links}.values())

    # what a link reaches, from the level the game starts in
    ways = collections.defaultdict(set)
    for x in links:
        if x["follows"]:
            ways[x["from"].lower()].add(x["to"].lower())
    reached, todo = set(), [start["file"].lower()] if start else []
    while todo:
        name = todo.pop()
        if name not in reached:
            reached.add(name)
            todo += ways[name]
    for r in level_rows:
        place = r["kept"] and r["kind"] != "object set"
        r["reached"] = "" if not place else int(r["file"].lower() in reached)
        r["links_in"] = sum(1 for x in links if x["follows"] and x["to"].lower() == r.get("file", "").lower())
        r["links_out"] = sum(1 for x in links if x["follows"] and x["from"].lower() == r.get("file", "").lower())

    # the story chain of a film: through each area, the longest way along the story links from the area's first
    # level to its status screen, no link taken twice and no level passed twice but those without a door (the
    # sets of the cutscenes: several cutscenes of an area play in the same one); then the shortest way to the harbor
    def path(src, dst, allowed):
        before, todo = {src.lower(): None}, collections.deque([src.lower()])
        while todo:
            name = todo.popleft()
            if name == dst.lower():
                out = []
                while name is not None:
                    out.append(proper(name))
                    name = before[name]
                return out[::-1]
            for x in links:
                if x["from"].lower() == name and x["follows"] and allowed(x) and x["to"].lower() not in before:
                    before[x["to"].lower()] = name
                    todo.append(x["to"].lower())
        return []

    story = lambda x: x["mode"] in ("any", "story") and x["kind"] not in ("board", "status_exit", "route")

    def longest(area):
        inside = {n.lower() for n in area["counted"]}
        ways = collections.defaultdict(list)
        for x in links:
            if x["follows"] and story(x) and x["from"].lower() in inside and x["to"].lower() in inside \
                    and x["to"].lower() not in ways[x["from"].lower()]:
                ways[x["from"].lower()].append(x["to"].lower())
        best, goal, steps = [], area["status"].lower(), 0
        doored = {x["from"].lower() for x in links if x["kind"].startswith("door")}
        sets = inside - doored  # a level without a door of its own: the set of cutscenes

        def walk(way, used):
            nonlocal best, steps
            steps += 1
            if way[-1] == goal:
                best = max(best, list(way), key=len)
                return
            for nxt in ways[way[-1]]:
                if (way[-1], nxt) not in used and (nxt in sets or nxt not in way) and steps < 300000:
                    walk(way + [nxt], used | {(way[-1], nxt)})
        walk([area["first"].lower()], frozenset())
        return [proper(n) for n in best]

    for f in film_rows:
        chain, whole = [], bool(f["areas"])
        for name in f["areas"]:
            a = next((x for x in area_rows if x.get("file", "").lower() == name.lower()), None)
            way = longest(a) if a and a["first"] and a["status"] else []
            a and a.update(chain=way)
            whole = whole and bool(way)
            chain += way or [f"({name}: no way found)"]
        end = path(chain[-1], f.get("postcredits_level", ""), story) if whole and f.get("postcredits_level") else []
        back = path(end[-1], "Hub_A", lambda x: x["kind"].startswith("cutscene_")) if end else []
        f["chain"] = chain + end[1:] + back[1:]
        f["whole"] = whole and bool(end) and bool(back)
    for a in area_rows:
        if "chain" not in a and a["kept"] and a["first"] and a["status"]:
            a["chain"] = longest(a)

    # folders of the archives
    named = collections.defaultdict(list)
    for r in level_rows:
        if r.get("dir"):
            named["levels/" + key(r["dir"])].append(("level", r.get("file", "")))
        if r.get("common_dir"):
            named["levels/" + key(r["common_dir"])].append(("common scene of", r.get("file", "")))
    for a in area_rows:
        if a.get("dir"):
            named["levels/" + key(a["dir"])].append(("area", a.get("file", "")))
    counts = collections.Counter(p.rsplit("/", 1)[0] for p in have if p.startswith("levels/"))
    folders = []
    for folder in sorted(set(counts) | set(named)):
        roles = named.get(folder, [])
        parent = next((p for p in (folder.rsplit("/", n)[0] for n in (1, 2)) if p in named and p != folder), "")
        holds = any(p.startswith(folder + "/") for p in counts)
        role = ("; ".join(sorted({r for r, _ in roles})) if roles else
                f"part of {parent}" if parent and any(r == "level" for r, _ in named[parent]) else
                "the lists themselves" if folder == "levels" else "unused")
        folders.append((folder, counts.get(folder, 0), role, " ".join(sorted({n for _, n in roles}))[:400],
                        int(holds)))
    return {"films": film_rows, "areas": area_rows, "levels": level_rows, "links": links, "text": text,
            "track": track, "folders": folders, "cuts": cuts}


def sheets(m):
    """{table name: (header, rows)}."""
    text, track = m["text"], m["track"]
    join = lambda names: " ".join(names)
    out = {}
    out["films.tsv"] = (("order", "name", "name_english", "areas", "finishstory_level", "postcredits_level",
                         "other_words", "chain_complete", "story_chain"), [
        (f["order"], f.get("name", ""), text.get(f.get("name", ""), ""), join(f["areas"]),
         f.get("finishstory_level", ""), f.get("postcredits_level", ""), "; ".join(f["flags"]), int(f["whole"]),
         " > ".join(f["chain"])) for f in m["films"]])
    part = lambda a, word: join(c["file"] for c in m["cuts"]
                                if c["list"].rsplit("/", 1)[1][:-4] == a.get("file", "").lower()
                                and word in c["file"].lower())
    out["areas.tsv"] = (("block", "number", "name", "name_english", "dir", "file", "kind", "film", "place_in_film",
                         "lines_level", "levels_counted", "first_level", "first_playable_level", "status_level",
                         "minikit", "story_coins", "freeplay_coins", "coin_total", "other_words", "story_characters",
                         "free_play_party", "active_party_size", "residents", "intro_cutscenes", "midtro_cutscenes",
                         "outro_cutscenes", "story_chain"), [
        (a["block"], a["number"], a.get("name", ""), text.get(a.get("name", ""), ""), a.get("dir", ""),
         a.get("file", ""), a["kind"], a["film"]["order"] if a["film"] else "", a["place"], len(a["levels"]),
         len(a["counted"]), a["first"], a["first_playable"], a["status"], a.get("minikit", ""),
         a.get("story_coins", ""), a.get("freeplay_coins", ""), a.get("coin_total", ""), "; ".join(a["flags"]),
         join(n for n, role, _ in a["cast"] if role == "player" and not n.startswith("<")),
         join(n for n, role, more in a["cast"] if role == "player" and "infreeplayparty" in more.lower()),
         a["party"], sum(1 for _, role, _ in a["cast"] if role == "resident"),
         part(a, "intro"), part(a, "midtro"), part(a, "outro"), " > ".join(a.get("chain", [])))
        for a in m["areas"]])
    out["area_levels.tsv"] = (("area_block", "area", "order", "level", "other_words", "counted", "level_number",
                               "level_kind"), [
        (a["block"], a.get("file", ""), i, name, more, int(counts),
         next((r["number"] for r in m["levels"] if r["kept"] and r["file"].lower() == name.lower()), ""),
         next((r["kind"] for r in m["levels"] if r["kept"] and r["file"].lower() == name.lower()), ""))
        for a in m["areas"] for i, (name, more, counts) in enumerate(a["levels"])])
    import dat
    cast = []
    for a in m["areas"]:
        cast += [(a.get("file", ""), "", "area", a["text_file"], i, n, role, more)
                 for i, (n, role, more) in enumerate(a["cast"])]
    for r in m["levels"]:
        path = f"levels/{key(r.get('dir', ''))}/{r.get('file', '').lower()}.txt"
        if r.get("dir") and path in dat.A and not any(path == a["text_file"] for a in m["areas"]):
            cast += [(r["area"].get("file", "") if r["area"] else "", r["file"], "level", path, i, n, role, more)
                     for i, (n, role, more) in enumerate(characters(path))]
    out["area_characters.tsv"] = (("area", "level", "scope", "file", "order", "character", "role", "other_words"),
                                  cast)
    out["levels.tsv"] = (("row", "number", "file", "dir", "kind", "name", "name_english", "area", "area_number",
                          "place_in_area", "film", "other_areas", "common_dir", "common_file", "words", "unknown_words",
                          "continue_to", "exit_to", "music", "music_tracks", "cutscenes", "files_in_folder",
                          "links_in", "links_out", "reached"), [
        (r["row"], r["number"], r.get("file", ""), r.get("dir", ""), r["kind"], r.get("name", ""),
         text.get(r.get("name", ""), ""), r["area"].get("file", "") if r["area"] else "",
         r["area"]["number"] if r["area"] else "", r["place"],
         r["area"]["film"]["order"] if r["area"] and r["area"]["film"] else "",
         join(a.get("file", "") for a in r["areas"] if a is not r["area"]), r.get("common_dir", ""),
         r.get("common_file", ""), join(r["flags"]), join(r["unknown"]), r.get("continue", ""), r.get("exit", ""),
         r["music"], track.get(r["music"].lower(), ""), join(r["cutscenes"]), r["files"], r["links_in"],
         r["links_out"], r["reached"]) for r in m["levels"]])
    out["level_links.tsv"] = (("from", "to", "kind", "via", "mode", "source", "basis", "follows", "to_is_a_level"), [
        (x["from"], x["to"], x["kind"], x["via"], x["mode"], x["source"], x["basis"], int(x["follows"]),
         int(x["known"])) for x in m["links"]])
    out["level_folders.tsv"] = (("folder", "files", "role", "named_by", "holds_folders"), m["folders"])
    return out


def unreached(m):
    return [r["file"] for r in m["levels"] if r["reached"] == 0]


def table(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    done = {}
    for name, (head, rows) in sheets(build()).items():
        with open(folder / name, "w", newline="", encoding="utf-8") as out:
            sheet = csv.writer(out, delimiter="\t", lineterminator="\n")
            sheet.writerow(head)
            sheet.writerows(rows)
        done[name] = len(rows)
    return done


def show():
    m = build()
    kept = [r for r in m["levels"] if r["kept"]]
    print(f"films  {len(m['films'])}")
    print(f"areas  {len(m['areas'])} blocks, {sum(a['kept'] for a in m['areas'])} kept")
    print(f"levels {len(m['levels'])} blocks, {len(kept)} kept: "
          + ", ".join(f"{n} {k}" for k, n in collections.Counter(r["kind"] for r in kept).most_common()))
    print(f"links  {len(m['links'])}: "
          + ", ".join(f"{n} {k}" for k, n in collections.Counter(x["kind"] for x in m["links"]).most_common()))
    for f in m["films"]:
        print(f"\n{f.get('name', '')} ({m['text'].get(f.get('name', ''), '')}): "
              f"{'whole' if f['whole'] else 'BROKEN'} chain of {len(f['chain'])} levels")
        print("  " + " > ".join(f["chain"]))
    lost = unreached(m)
    print(f"\nlevels no link reaches: {len(lost)}")
    for name in lost:
        r = next(x for x in kept if x["file"] == name)
        print(f"  {name}  ({r['kind']}{', ' + r['area']['file'] if r['area'] else ''})")
    unused = [f for f in m["folders"] if f[2] == "unused"]
    print(f"\nfolders of the archives no list names: {len(unused)}")
    for folder, files, *_ in unused:
        print(f"  {folder}  ({files} files)")


if __name__ == "__main__":
    guard.limit()
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) == 2 and sys.argv[1] == "list":
        show()
    elif len(sys.argv) == 3 and sys.argv[1] == "table":
        for name, rows in table(sys.argv[2]).items():
            print(f"{name}: {rows} rows")
    else:
        sys.exit(__doc__)
