"""Every character of the game side by side, as tables. Notes: docs/characters.md, "The character tables".

    python -B tools/character_tables.py table <folder>

The original game's archives only (tools/dat.py): what tools/characters.py adds is named in one column, not merged.
- characters.tsv: one row per definition of the character list, in the game's order (its number). The sheet's
  named fields, the parts its definition (.cd) dresses it with, its roster line (chars/collection.txt: unlock, price,
  code, whether it counts in the completion) and where it is used;
- character_names.tsv: the name of each one in the 16 language columns of stuff/text/text.csv;
- character_sheet_fields.tsv: every line of every sheet (chars/charstxt.fpk), with the function of the game that
  reads its word and the column of characters.tsv that carries it, if any: nothing of a sheet is dropped;
- character_parts.tsv: every object of every definition (.cd): animation sets, textures, attachments, layers, sounds;
- character_uses.tsv: the area files, scripts and cutscenes that name each character. Scripts and cutscenes come
  from the tables next to <folder> (levels/script_refs.tsv of tools/scripts.py, cutscenes/cast.tsv of tools/cu2.py);
- character_unlisted.tsv: the definitions (.cd) of chars/animprojects.pac that no project lists, so that have no
  number: the columns of characters.tsv, then what the files say about why. Their parts and sheet lines are rows of
  character_parts.tsv and character_sheet_fields.tsv with an empty number.
"""
import csv
import io
import json
import re
import sys
from pathlib import Path

import guard

import apj
import chardef
import characters
import dat

ROOT = Path(__file__).resolve().parents[1]
# The projects in the order the game loads them: the suffix list of the exe at 0xc8eb40 ("_skirt" has no file).
PROJECTS = ("vehicles", "creatures", "faces", "misc", "small", "skirt", "minifig", "builder")
# The two word tables the sheet reader (0x80a780) walks, as rows of docs/memory/config-words.tsv: the engine's, then
# this game's own (skeleton, crew, piratelord, AnimalRideon).
WORD_TABLES = ((0xE15F58, 0xE17190), (0xC91190, 0xC911B0))
EMPTY = "0x7e5ed0"  # a bare ret: the word is known and does nothing on PC
APART = {"icon": "0x80f0e7", "txt_file": "0x80110a"}  # read by code outside the tables
# stuff/text/text.csv language columns, in file order, as the locale keys of tools/guides.json
LANGUAGES = (("ENGLISH", "en"), ("AMERICAN", "en-us"), ("FRENCH", "fr"), ("GERMAN", "de"), ("SPANISH", "es"),
             ("ITALIAN", "it"), ("DANISH", "da"), ("RUSSIAN", "ru"), ("CZECH", "cs"), ("POLISH", "pl"),
             ("FRENCH CANADIAN", "fr-ca"), ("LA SPANISH", "es-la"), ("SWEDISH", "sv"), ("NORWEGIAN", "nb"),
             ("BRAZILIAN", "pt-br"), ("DUTCH", "nl"))
# chars/collection.txt, as the reader at 0x7d1462 takes it: the unlock words (the last one of a line wins) ...
UNLOCKS = {"story": 1, "area_complete": 2, "all_episodes_complete": 3, "all_hero_episodes_complete": 4,
           "any_hero_episode_complete": 5, "all_villain_episodes_complete": 6, "any_villain_episode_complete": 7,
           "all_minikits_complete": 8, "minikit": 9, "gold_bricks": 10, "100_percent": 11,
           "supercounter_complete": 12, "cheat_code_only": 13}
# ... and the words that only set a flag
ROSTER_FLAGS = ("only_in_hub", "funvehicle", "no_progress", "token", "customiser_parts", "debug", "debug_only")
# sheet words with a column of their own in characters.tsv
NAMED = {"name": "name_label", "name_char": "name_label", "txt_file": "base_sheet", "icon": "icon",
         "default_item": "weapons", "clear_default_items": "weapons", "ability": "abilities",
         "security_access": "security_access", "crew": "crew", "baddie": "side", "neutral": "side",
         "hit_points": "hit_points"}
BODY, LEGS = ("body",), ("hips", "leg", "skirts")


def cell(x):
    return re.sub(r"[\t\r\n]+", " ", str(x))


def write(path, header, rows):
    lines = ["\t".join(header)] + ["\t".join(cell(x) for x in r) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return len(rows)


def definitions():
    """[(number, project, folder, name)]: the "Char Def Files" of the projects, in the game's order."""
    out = []
    for suffix in PROJECTS:
        path = f"chars/pirates_{suffix}.apj"
        if path in dat.A:
            out += [(path, folder, name) for kind, folder, name, _ in apj.project(dat.load(path))
                    if kind == "character definition"]
    return [(n, *d) for n, d in enumerate(out)]


def unlisted(defs, pack):
    """[("", "", folder, name)] of the .cd of the pack that are no "Char Def Files" entry, in the pack's order."""
    listed = {f"{folder}{name}.cd".lower() for _, _, folder, name in defs}
    out = []
    for k in pack:
        if k.lower().endswith(".cd") and k.lower() not in listed:
            folder, _, name = k.rpartition("\\")
            out.append(("", "", folder + "\\", name[:-3]))
    return out


def files_of(d):
    """The files a definition names (its fields whose name holds "File"), without the empty ones."""
    return list(dict.fromkeys(v for objects in d.lists.values() for o in objects for k, v in o.items()
                              if "File" in k and isinstance(v, str) and v))


def in_archives(file):
    """Whether a file a definition names is in the archives: under chars/ or chars/minifigs/, as a model, a texture
    or a scene (the definitions write some paths from the minifig folder)."""
    p = file.replace("\\", "/").lower()
    p = p[6:] if p.startswith("chars/") else p
    return any(f"chars/{under}{p}{suffix}" in dat.A for under in ("", "minifigs/")
               for suffix in ("_nxg.ghg", ".tex", "_nxg.tex", "_nxg.gsc"))


def why(d, p, own, s, label, twin, beside, sets, missing, used, new):
    """What the files say about a definition outside the list, as one line. Facts only: docs/characters.md sorts
    them into kinds."""
    out = []
    if new:
        out.append("tools/characters.py adds its record (NEW_DEFS)")
    if twin != "":
        out.append(f"definition {twin} of the list has the same name, in another folder")
    if d and not in_archives(d.model):
        out.append("its model is not in the archives")
    others = [m for m in missing if not d or m != d.model]
    if others:
        out.append(f"{len(others)} other files it names are not in the archives")
    if d and d.attachments and not (p["body"] or p["hat"] or p["hair"]):
        out.append(f"not dressed: face {p['face']}, no body print, hat or hair")
    if d and not d.anim_sets:
        out.append("no animation set")
    if not own:
        out.append("no sheet")
    elif not s["name_label"]:
        out.append("its sheet gives no name")
    elif not label:
        out.append(f"its name {s['name_label']} has no text")
    if beside:
        out.append(f"{len(beside)} listed definitions share its folder")
    out.append(f"a project still lists its animation set ({sets})" if sets else "no project lists an animation set of its folder")
    if used:
        out.append("named by " + ", ".join(f"{n} {k}{'s' * (n > 1)}" for k, n in sorted(used.items())))
    return "; ".join(out)


def words(text):
    """[(line number, word, value)] of a sheet: comments (";" and "//") out, the word ends at a space or "="."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        line = re.split(r";|//", line)[0].strip()
        m = re.match(r"([^\s=]+)[\s=]*(.*)", line)
        if m:
            out.append((n, m.group(1), m.group(2).strip()))
    return out


def bare(value):
    return value.split()[0].strip('",') if value.split() else ""


def readers():
    """{word in lower case: function} of the sheet reader's two word tables."""
    out = {}
    for line in (ROOT / "docs/memory/config-words.tsv").read_text(encoding="utf-8").splitlines():
        p = line.split("\t")
        if len(p) == 3 and any(a <= int(p[1], 16) < b for a, b in WORD_TABLES):
            out.setdefault(p[0].lower(), p[2])
    return out


def sheet_of(sheets, folder, name):
    """(own path, base path, [(path, line, word, value)]) of a definition: its sheet chars\\<folder><name>.txt, read
    after the sheet its first txt_file line names, in the same folder (0x8010a0, 0x80af19)."""
    own = sheets.get(f"chars\\{folder}{name}.txt".lower())
    if not own:
        return "", "", []
    lines = [(own[0], *w) for w in words(own[1])]
    base = next((bare(v) for _, _, w, v in lines if w.lower() == "txt_file"), "")
    under = sheets.get(f"chars\\{folder}{base}.txt".lower()) if base else None
    if under:
        lines = [(under[0], *w) for w in words(under[1])] + lines
    return own[0], under[0] if under else "", lines


def named(lines):
    """The columns of characters.tsv a sheet fills."""
    out = {"name_label": "", "icon": "", "security_access": [], "crew": [], "side": "", "hit_points": "",
           "abilities": [], "flags": []}
    items = []
    for _, _, word, value in lines:
        w, v = word.lower(), bare(value)
        if w in ("name", "name_char"):
            out["name_label"] = v
        elif w in ("icon", "hit_points"):
            out[w] = v
        elif w in ("security_access", "crew"):
            out[w].append(v)
        elif w in ("baddie", "neutral"):
            out["side"] = w
        elif w == "clear_default_items":
            items = []
        elif w == "default_item" and v:  # five slots (0x804e20): a sixth is not kept
            rest = [x.lower() for x in value.split()[1:]]
            if len(items) < 5:
                items.append(v + ("(always_got)" if "always_got" in rest else ""))
        elif w == "ability" and v:  # "off" as a second word takes it away (0x747760)
            off = [x.lower() for x in value.split()[1:2]] == ["off"]
            out["abilities"] = [a for a in out["abilities"] if a.lower() != v.lower()] + ([] if off else [v])
        elif w not in NAMED and re.fullmatch(r"[a-z]\w*", w) and v.lower() in ("", "on", "off"):
            flag = w + ("=off" if v.lower() == "off" else "")
            out["flags"] = [f for f in out["flags"] if f.split("=")[0] != w] + [flag]
    out["weapons"] = items
    return {k: " ".join(v) if isinstance(v, list) else v for k, v in out.items()}


def parts(d):
    """face, hat, hair, body and legs of a definition, by the names of its attachments, layers and texture folders."""
    def leaf(path):
        return path.replace("/", "\\").split("\\")[-1]

    def attached(kind):
        return [leaf(a.get("Resource File", "")) for a in d.attachments if a.get("Attachment Name") == kind]

    # two classes carry the textures: "Character Texture", and "Character Material Mapping" in the older files
    files = [f for _, _, f in d.textures] + [v for m in d.lists.get("Character Material Mapping", [])
                                             for k, v in m.items() if "Texture File" in k and v]

    def textured(folders):
        found = [leaf(f) for f in files if f.replace("/", "\\").split("\\")[-2:-1]
                 and f.replace("/", "\\").split("\\")[-2].lower() in folders]
        return list(dict.fromkeys(found))

    layers = [n[:-5] for _, n in d.layer_specials if re.match(r"(?i)(hair|beard).*_mesh$", n)]
    return {"face": " ".join(attached("Face")), "hat": " ".join(attached("Hat")),
            "hair": " ".join(attached("Hair") + layers), "body": " ".join(textured(BODY)),
            "legs": " ".join(textured(LEGS))}


def roster(text):
    """[dict] of the lines of chars/collection.txt, as the game's reader takes them (0x7d1462): name, unlock, area,
    price, code, flags, counts (the completion's rule, at 0x7d1916)."""
    out = []
    for line in text.splitlines():
        tokens = re.findall(r'"[^"]*"|[^\s"]+', line.split(";")[0])
        tokens = [t.strip('"') for t in tokens]
        if len(tokens) < 2 or tokens[0].lower() != "collect":
            continue
        e = {"name": tokens[1], "unlock": "", "area": "", "price": 0, "code": "", "flags": [], "buy": False}
        i = 2
        while i < len(tokens):
            w = tokens[i].lower()
            i += 1
            if w == "area_complete":
                if i < len(tokens):
                    e["unlock"], e["area"] = w, tokens[i]
                    i += 1
            elif w in ("supercounter_complete", "gold_bricks"):
                e["unlock"] = w + (f" {tokens[i]}" if i < len(tokens) else "")
                i += 1
            elif w in UNLOCKS:
                e["unlock"] = w
            elif w == "buy_in_shop":
                e["buy"] = True
                e["price"] = int(tokens[i]) if i < len(tokens) and re.fullmatch(r"-?\d+", tokens[i]) else 0
                i += 1
            elif w == "cat":
                e["flags"].append(f"cat={tokens[i] if i < len(tokens) else ''}")
                i += 1
            elif w == "cheat_code":
                if i < len(tokens) and len(tokens[i]) == 6:
                    e["code"] = tokens[i]
                i += 1
            elif w in ROSTER_FLAGS:
                e["flags"].append(w)
        kind = UNLOCKS.get(e["unlock"].split()[0] if e["unlock"] else "", 0)
        e["counts"] = bool((kind or e["buy"]) and "no_progress" not in e["flags"] and e["price"] > 0
                           and kind not in (11, 13))
        out.append(e)
    return out


def texts():
    """{label in upper case: the 16 names} of the rows of TYPE "Char" of stuff/text/text.csv: the reader of a sheet's
    name (0x801210) asks for that type only."""
    rows = list(csv.reader(io.StringIO(dat.load("stuff/text/text.csv").decode("utf-8"))))
    head = [h.strip().upper() for h in rows[0]]
    at = [head.index(h) for h, _ in LANGUAGES]
    out = {}
    for r in rows[1:]:
        if len(r) > max(at) and r[2].strip().lower() == "char":
            out.setdefault(r[0].upper(), [r[i] for i in at])
    return out


def uses(folder, numbers):
    """[(number, character, kind, where, how, count)]: area files of the archives, then the tables of the scripts and
    the cutscenes when they are there. Second value: the tables that were missing."""
    found, missing = {}, []

    def add(name, kind, where, how):
        key = (name.lower(), kind, where, how)
        found[key] = (name, found.get(key, (name, 0))[1] + 1)

    for k in sorted(dat.A):
        if k.startswith("levels/") and k.endswith(".txt"):
            for m in re.finditer(r'(?im)^[ \t]*character[ \t]+"?([^"\s]+)"?([^\r\n]*)', dat.load(k).decode("latin1")):
                add(m.group(1), "area file", k, " ".join(re.split(r";|//", m.group(2))[0].split()).lower())
    for path, kind, pick in (
            ("levels/script_refs.tsv", "script",
             lambda r: (r["name"], r["file"], r["command"]) if r["kind"] == r["found"] == "character type" else None),
            ("cutscenes/cast.tsv", "cutscene",
             lambda r: (r["name"], r["cutscene"], "actor") if r["kind"] == "actor" else None)):
        table = folder.parent / path
        if not table.exists():
            missing.append(path)
            continue
        with open(table, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                got = pick(r)
                if got:
                    add(got[0], kind, got[1], got[2])
    rows = [(numbers.get(low, ""), name, kind, where, how, n) for (low, kind, where, how), (name, n) in found.items()]
    rows.sort(key=lambda r: (r[0] == "", r[0] if r[0] != "" else 0, r[1].lower(), r[2], r[3], r[4]))
    return rows, missing


def area_of(path):
    """The area a level path belongs to: levels/<film>/<area>/..., or the folder under levels/ (hub, builder...)."""
    p = path.split("/")
    return p[2] if len(p) > 3 and re.match(r"\d-", p[1]) else p[1] if len(p) > 2 else p[-1].rsplit(".", 1)[0]


def table(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    defs = definitions()
    numbers = {name.lower(): n for n, _, _, name in defs}
    packed = characters.fpk_read(dat.load("chars/charstxt.fpk"))[0]
    sheets = {k.lower(): (k, v[0].decode("latin1")) for k, v in packed.items()}
    pack = characters.fpk_read(dat.load("chars/animprojects.pac"))[0]
    cds = {k.lower(): v[0] for k, v in pack.items()}
    extra = unlisted(defs, pack)
    set_files = {k.lower().rpartition("\\")[2][:-3] for k in pack if k.lower().endswith(".as")}
    project_sets = {}
    for suffix in PROJECTS:
        if f"chars/pirates_{suffix}.apj" in dat.A:
            for kind, folder_, name, _ in apj.project(dat.load(f"chars/pirates_{suffix}.apj")):
                if kind == "animation set":
                    project_sets.setdefault(folder_.lower(), {})[name.lower()] = f"pirates_{suffix}.apj"
    beside = {}
    for _, _, folder_, name in defs:
        beside.setdefault(folder_.lower(), []).append(name)
    known, names = readers(), texts()
    lines_of = roster(dat.load("chars/collection.txt").decode("latin1"))
    line_of = {}
    for i, e in enumerate(x for x in lines_of if x["name"].lower() in numbers):  # another name is skipped (0x7d14a5)
        line_of.setdefault(e["name"].lower(), (i + 1, e))
    added = {n.lower(): f"{area} {price} {hub}" for n, area, price, hub in characters.ROSTER}
    used, missing = uses(folder, numbers)
    areas, scenes, used_by = {}, {}, {}
    for number, name, kind, where, _, _ in used:  # a name outside the list is its own key
        who = number if number != "" else name.lower()
        (scenes if kind == "cutscene" else areas).setdefault(who, set()).add(
            where if kind == "cutscene" else area_of(where))
        used_by.setdefault(who, {}).setdefault(kind, set()).add(where)

    main, out_rows, name_rows, field_rows, part_rows, read_sheets = [], [], [], [], [], set()
    for number, project, folder_, name in defs + extra:
        who = number if number != "" else name.lower()
        own, base, lines = sheet_of(sheets, folder_, name)
        read_sheets |= {own.lower(), base.lower()}
        s = named(lines)
        for path, n, word, value in lines:
            field_rows.append((number, name, path, n, word, value, APART.get(word.lower(), known.get(word.lower(), "")),
                               NAMED.get(word.lower(), "flags" if word.lower() in s["flags"].replace("=off", "").split() else "")))
        cd = cds.get(f"{folder_}{name}.cd".lower())
        d = chardef.Definition(cd) if cd else None
        p = parts(d) if d else dict.fromkeys(("face", "hat", "hair", "body", "legs"), "")
        if d:
            for kind, objects in d.lists.items():
                for i, o in enumerate(objects):
                    part_rows.append((number, name, kind, i, json.dumps(o, ensure_ascii=False)))
        label = names.get(s["name_label"].upper())
        if number != "":
            name_rows.append((number, name, s["name_label"], int(bool(label)) if s["name_label"] else "", *(label or [""] * 16)))
        twin = numbers.get(name.lower(), "") if number == "" else ""  # a listed definition of the same name owns the rest
        line, e = line_of.get(name.lower(), ("", None)) if number != "" else ("", None)
        row = (
            number, name, project, folder_, own, base, f"{folder_}{name}.cd" if cd else "",
            s["name_label"], label[0] if label else "", d.model if d else "",
            p["face"], p["hat"], p["hair"], p["body"], p["legs"], " ".join(d.anim_sets) if d else "",
            s["weapons"], s["abilities"], s["flags"], s["security_access"], s["crew"], s["side"], s["hit_points"],
            s["icon"], int(bool(e) and "can_not_be_a_player" not in s["flags"].split()), line, e["unlock"] if e else "", e["area"] if e else "",
            e["price"] if e and e["buy"] else "", e["code"] if e else "", " ".join(e["flags"]) if e else "",
            int(e["counts"]) if e else 0, added.get(name.lower(), "") if twin == "" else "",
            " ".join(sorted(areas.get(who, ()))), len(scenes.get(who, ())))
        if number != "":
            main.append(row)
            continue
        missing = [f for f in files_of(d) if not in_archives(f)] if d else []
        missing_sets = [x for x in d.anim_sets if x.lower() not in set_files] if d else []
        sets = " ".join(f"{project_sets[folder_.lower()][x.lower()]}:{x}" for x in (d.anim_sets if d else ())
                        if x.lower() in project_sets.get(folder_.lower(), {}))
        icon = f"stuff/icons/{name.lower()}_nxg.tex"
        used_here = {k: len(v) for k, v in used_by.get(who, {}).items()}
        new = name.lower() in {x[0].lower() for x in characters.NEW_DEFS}
        out_rows.append(row + (
            int(in_archives(d.model)) if d else "", " ".join(missing), " ".join(missing_sets), sets,
            icon if icon in dat.A else "", twin, " ".join(beside.get(folder_.lower(), ())),
            why(d, p, own, s, label, twin, beside.get(folder_.lower(), ()), sets, missing, used_here, new)))
    for low, (path, text) in sorted(sheets.items()):  # the sheets of no definition, so that none is left out
        if low not in read_sheets:
            field_rows += [("", "", path, n, word, value, APART.get(word.lower(), known.get(word.lower(), "")), "")
                           for n, word, value in words(text)]

    head = ("number", "name", "project", "folder", "sheet", "base_sheet", "definition", "name_label", "name_en",
            "model", "face", "hat", "hair", "body", "legs", "animation_sets", "weapons", "abilities", "flags",
            "security_access", "crew", "side", "hit_points", "icon", "playable", "roster_line", "unlock", "area",
            "price", "cheat_code", "roster_flags", "counts_for_completion", "mod_roster", "level_areas",
            "cutscenes")
    counts = {
        "characters.tsv": write(folder / "characters.tsv", head, main),
        "character_unlisted.tsv": write(folder / "character_unlisted.tsv", head + (
            "model_in_archives", "missing_files", "missing_animation_sets", "sets_in_projects", "icon_file",
            "listed_same_name", "listed_in_folder", "why"), out_rows),
        "character_names.tsv": write(folder / "character_names.tsv", (
            "number", "name", "name_label", "label_found", *(key for _, key in LANGUAGES)), name_rows),
        "character_sheet_fields.tsv": write(folder / "character_sheet_fields.tsv", (
            "number", "name", "sheet", "line", "word", "value", "reader", "column"), field_rows),
        "character_parts.tsv": write(folder / "character_parts.tsv", ("number", "name", "list", "n", "fields"), part_rows),
        "character_uses.tsv": write(folder / "character_uses.tsv", (
            "number", "name", "kind", "where", "how", "lines"), used),
    }
    in_list = [e for e in lines_of if e["name"].lower() in numbers]
    counted = [e["name"] for e in in_list if e["counts"]]
    total = characters.ORIGINAL_TOTAL - characters.ORIGINAL_SOLD + len(counted) + len(characters.ROSTER)
    facts = {
        "definitions": len(defs), "definitions outside the list": len(extra),
        "sheets of no definition": len(set(sheets) - read_sheets), "roster lines": len(lines_of), "roster lines the game keeps": len(in_list),
        "counted in the completion": len(counted), "added by tools/characters.py": len(characters.ROSTER),
        "points.total with them": total,
    }
    problems = [f"{p} is missing: no {k} in character_uses.tsv" for p, k in
                (("levels/script_refs.tsv", "script"), ("cutscenes/cast.tsv", "cutscene")) if p in missing]
    in_pack = sum(k.endswith(".cd") for k in cds)
    with_file = sum(f"{folder_}{name}.cd".lower() in cds for _, _, folder_, name in defs)
    if with_file + len(extra) != in_pack:
        problems.append(f"{in_pack} .cd in the pack, {with_file} of the list and {len(extra)} outside it")
    if sorted(counted) != sorted(characters.sold(dat.load("chars/collection.txt"))) or len(counted) != characters.ORIGINAL_SOLD:
        problems.append(f"{len(counted)} lines counted, tools/characters.py says {characters.ORIGINAL_SOLD}")
    if total != characters.EXPECTED_TOTAL:
        problems.append(f"points.total {total}, tools/characters.py expects {characters.EXPECTED_TOTAL}")
    return counts, facts, problems


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) == 3 and sys.argv[1] == "table":
        rows, facts, problems = table(sys.argv[2])
        print("rows:", ", ".join(f"{k} {v}" for k, v in rows.items()))
        print(", ".join(f"{k} {v}" for k, v in facts.items()))
        for p in problems:
            print("problem:", p)
        sys.exit(1 if problems else 0)
    sys.exit(__doc__)
