"""The settings of every level, as tables: its text files line by line, its sound overrides, the sets it loads.
Notes: docs/level-text.md.

    python tools/leveltext.py table <folder>   the tables below (folder: extracted/levels)
    python tools/leveltext.py words            rewrites docs/memory/level-words.tsv from build/exe_mem.bin

- level_text_files.tsv    one row per text file: what names it (area, level, common file, sound file, set list...),
                          its lines, those whose word a reader knows, those no reader receives
- level_text_lines.tsv    one row per line of every one of these files: block, word, arguments, the readers that
                          know the word, and whether one of them receives this file
- level_settings.tsv      one row per level of levels.txt: each setting word of its own text file as a column,
                          and how many camera zones, ripple effects, backdrops... it declares
- sample_overrides.tsv    one row per line of a level's sound file (`<level>_audio.txt`)
- level_sets.tsv          one row per set a `legosets.txt` loads, the lists it includes (`levels/krawlies/*.txt`)
                          opened out
- spellit_controllers.tsv one row per `GoldBrickController` line of a `spellitcontrollers.txt`

The words a reader knows come from docs/memory/level-words.tsv, read out of the game's own tables and code.
"""
import collections
import csv
import re
import struct
import sys
from pathlib import Path

import guard

import levelmap

ROOT = Path(__file__).resolve().parent.parent
WORDS = ROOT / "docs" / "memory" / "level-words.tsv"
IMAGE, BASE, OPEN = ROOT / "build" / "exe_mem.bin", 0x400000, 0x459350

# The readers of the game. name: (address, what it reads, word tables (address, row size, offset of the name),
# functions whose compared strings count, the strings that start a line (the others are arguments)).
READERS = {
    "before_load": (0x7f4330, "own text of a level, before its scenes load",
                    ((0xe153ac, 8, 0), (0xe1d51c, 8, 0), (0xc92860, 8, 0)), (0x44ab70,),
                    ("roll_axis", "roll_special")),
    "mid_load": (0x7f4410, "common text of a level, else its own, once its scenes are loaded",
                 ((0xe153c4, 8, 0),), (), ()),
    "after_load": (0x7f44d0, "own text of a level, after everything else", ((0xe153f8, 8, 0),), (), ()),
    "characters": (0x7c6650, "text of an area and of a level: the cast and its animation sets", (), (0x7c6650,),
                   ("character", "replay_character", "animset", "load_animset", "include")),
    "terrain": (0x8203e0, "own text of a level: what a ground surface does", (), (0x8203e0, 0x820120),
                ("surface",)),
    "special_minikits": (0x6c0050, "own text of a level: pickups placed by name", (), (0x6c0050,),
                         ("specialminikit", "pickup")),
    "socks": (0x69a590, "block sock_start..sock_end: a camera zone", ((0xe0a010, 8, 0),), (0x69a590,),
              ("sock_start", "sock_end")),
    "sock_game": (0x7f9440, "the values of the `game` word of a camera zone", ((0xe15c78, 8, 0),), (), ()),
    "split_settings": (0x829fc0, "block area_split_settings_start..end: the split screen of a named area",
                       ((0xe18c18, 8, 0),), (0x829fc0,), ("area_split_settings_start", "area_split_settings_end")),
    "coop_override": (0x8285b0, "block Coop_Sub_Mode_Override_Start..End: the split mode between two areas", (),
                      (0x8285b0,), ("coop_sub_mode_override_start", "areas_start", "area", "areas_end",
                                    "override_entries_start", "overrideentry", "override_entries_end",
                                    "coop_sub_mode_override_end")),
    "flowbox": (0x825700, "block flowbox_start..flowbox_end: a sequence or a group of gizmos", (),
                (0x825700, 0x864720, 0x864db0),
                ("flowbox_start", "flowbox_end", "type", "name", "gizmo", "gizmo_output", "match_count",
                 "wrong_count", "group_size")),
    "backdrop": (0x82dbc0, "block backdrop_start..backdrop_end: scenery that scrolls past",
                 ((0xe18e68, 8, 0), (0xe18ee8, 8, 0)), (0x82dbc0,), ("backdrop_start", "backdrop_end")),
    "ripples": (0x88c600, "block rippleeffects_start..rippleeffects_end: a ripple on water",
                ((0xe1aad0, 8, 0),), (0x88c600,), ("rippleeffects_start", "rippleeffects_end")),
    "lightning": (0x88e010, "block lightning_start..lightning_end", ((0xe1ab24, 8, 0),), (0x88e010,),
                  ("lightning_start", "lightning_end")),
    "grabbers": (0x88f920, "block grabber_start..grabber_end: a crane", ((0xe1ab58, 8, 0),), (0x88f920,),
                 ("grabber_start", "grabber_end", "grabbercontrol", "grabber_shadow")),
    "audio": (0x7f2960, "sound text of a level (<level>_audio.txt)", ((0xe156b0, 8, 0),), (), ()),
    "area": (0x6aae40, "text of an area", (), (0x6aae40,),
             ("supercounter_start", "character", "music", "aimessage", "message", "task", "guide", "triallevel",
              "story_coins", "freeplay_coins", "timetrial_time", "change_mass", "include", "includesbigparty")),
    "supercounter": (0x865060, "block supercounter_start..supercounter_end of an area: a ship in a bottle", (),
                     (0x865060,), ("supercounter_end", "pickup", "colour", "all_together", "no_save")),
    "sets": (0x7f1580, "legosets.txt and the lists it includes", (), (0x7f1580,), ("collection", "level")),
    "spellit": (0x75d7f0, "spellitcontrollers.txt", (), (0x75d7f0,), ("goldbrickcontroller",)),
    "items": (0x74def0, "playeritemtypes.txt: the item types",
              ((0xbe2948, 16, 0), (0xbe2c88, 16, 0), (0xc8edf0, 4, 0), (0xc8eec8, 4, 0)), (0x74def0,),
              ("item_type", "set_locator_defaults", "}", "obj", "extra", "reference", "char", "maya_special_offset", "special_offset",
               "maya_shoot_offset", "shoot_offset", "streak_offset", "damage", "max_ammo", "rating", "lifetime",
               "respawn_delay", "pickup_time", "stopped_time", "hold_time", "bolttype", "plug_id", "gdeb_kill",
               "pdeb_kill", "rtl_vfx", "hold_locator", "putaway_locator", "link_id", "link_type")),
    "item_locator": (0x6bac40, "block { } of an item type: where it is held", (), (0x6bac40,),
                     ("}", "locator", "maya_offset", "offset", "maya_rot", "rot", "scale", "also_occupies",
                      "layer_off", "layer_on", "not_current", "not_carried", "auto_take_out_default")),
}
STATUS = "stuff/status_screen/status_screen.txt"  # named at 0x93669f; which reader gets it was not read
# Blocks of a level's text: reader -> (first word, last word). A block reader only looks inside its block.
BLOCKS = {"socks": ("sock_start", "sock_end"),
          "split_settings": ("area_split_settings_start", "area_split_settings_end"),
          "coop_override": ("coop_sub_mode_override_start", "coop_sub_mode_override_end"),
          "flowbox": ("flowbox_start", "flowbox_end"), "backdrop": ("backdrop_start", "backdrop_end"),
          "ripples": ("rippleeffects_start", "rippleeffects_end"),
          "lightning": ("lightning_start", "lightning_end"), "grabbers": ("grabber_start", "grabber_end")}
WHOLE = ("before_load", "mid_load", "after_load", "characters", "terrain", "special_minikits")
# Which text each reader of a level receives (docs/level-text.md): `camera` is the text beside the camera scene.
RECEIVES = {"before_load": "own", "after_load": "own", "terrain": "own", "special_minikits": "own",
            "flowbox": "own", "backdrop": "own", "ripples": "own", "lightning": "own", "grabbers": "own",
            "mid_load": "common else own", "socks": "camera", "sock_game": "camera", "split_settings": "camera",
            "coop_override": "camera", "characters": "?"}


# ---- the words, from the exe image ---------------------------------------------------------------------------

def exe_words():
    """(reader, word, kind, where, handler) for every reader: `table` rows of its word tables, then the strings its
    code compares, `line` when they start a line and `argument` otherwise."""
    b = IMAGE.read_bytes()
    word = lambda a: struct.unpack_from("<I", b, a - BASE)[0]

    def text(p):
        o = p - BASE
        m = re.match(rb"[!-~][ -~]{0,79}\0", b[o:o + 90]) if 0x500000 <= o < len(b) - 4 else None
        return m[0][:-1].decode("latin1") if m else None

    out = []
    for name, (_, _, tables, functions, starts) in READERS.items():
        seen = set()
        for start, size, at in tables:
            a = start
            while (t := text(word(a + at))):
                handler = word(a + at + 4) if size == 8 else 0
                out.append((name, t, "table", f"{a:#x}", f"{handler:#x}" if BASE < handler < 0xa00000 else ""))
                seen.add(t.lower())
                a += size
        for f in functions:
            end = f + re.search(rb"\xCC\xCC\xCC", b[f - BASE:f - BASE + 0x4000]).start()
            code = b[f - BASE:end - BASE]
            for m in re.finditer(rb"(?s)\x68(....)", code):
                t = text(struct.unpack("<I", m[1])[0])
                # the name a reader gives its file when it opens it is no word: the push right before that call
                tag = any(code[k] == 0xE8 and f + k + 5 + struct.unpack_from("<i", code, k + 1)[0] == OPEN
                          for k in range(m.end(), min(m.end() + 12, len(code) - 5)))
                if t and not tag and t.lower() not in seen and re.fullmatch(r"[\w{}=<>,]+", t):
                    seen.add(t.lower())
                    kind = "line" if t.lower() in starts else "argument"
                    out.append((name, t, kind, f"{f + m.start():#x}", ""))
        missing = [s for s in starts if s not in seen]
        if missing:
            sys.exit(f"leveltext.py: {name}: not in the code: {missing}")
    return out


def write_words():
    rows = exe_words()
    head = ("# Written by tools/leveltext.py words: the words the readers of the level text files know. reader, "
            "word, kind (table: a row of a word table; line: compared in the reader's code, starts a line; "
            "argument: compared in its code, the rest), where (the row, or the instruction), handler")
    WORDS.write_text("\n".join([head] + ["\t".join(r) for r in rows]) + "\n", encoding="utf-8", newline="\n")
    return collections.Counter(r[0] for r in rows)


def known_words():
    """{reader: {word in lower case: kind}} of docs/memory/level-words.tsv."""
    out = collections.defaultdict(dict)
    for line in WORDS.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            reader, word, kind = line.split("\t")[:3]
            out[reader].setdefault(word.lower(), kind)
    return out


# ---- reading a file as the game does --------------------------------------------------------------------------

def strip(text):
    """What 0x823160 keeps of a level's text before any reader sees it: a `;`, a `#` or a `//` drops the rest of
    the line, a lone `/` is dropped, and `=`, `,` and `"` become spaces."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in ";#" or (c == "/" and text[i + 1:i + 2] == "/"):
            i += 1
            while i < n and text[i] not in "\r\n":
                i += 1
            if i >= n:
                break
            c = text[i]
        elif c == "/":
            i += 1
            if i >= n:
                break
            c = text[i]
        out.append(" " if c in '=,"' else c)
        i += 1
    return "".join(out)


def plain(line):
    """The words of a line the way file.next_line and file.next_word cut it (0x458e90, 0x455ea0): `;` starts a
    comment outside quotes; space, tab and comma separate outside quotes; quotes go."""
    out, cur, quoted, any_quote = [], "", False, False
    for c in line:
        if c == '"':
            quoted, any_quote = not quoted, True
        elif not quoted and c == ";":
            break
        elif not quoted and c in " \t,":
            if cur or any_quote:
                out.append(cur or " ")
            cur, any_quote = "", False
        else:
            cur += c
    if cur or any_quote:
        out.append(cur or " ")
    return out


def lines(path, stripped):
    """[(line number, words)] of a text file of the archives, empty lines left out."""
    import dat
    text = dat.load(path).decode("latin-1")
    if stripped:
        # the strip keeps the line breaks, so the numbers stay those of the file
        return [(n, w) for n, w in ((n, x.split()) for n, x in enumerate(strip(text).splitlines(), 1)) if w]
    return [(n, w) for n, w in ((n, plain(x)) for n, x in enumerate(text.splitlines(), 1)) if w]


# ---- which file is what ---------------------------------------------------------------------------------------

def roles():
    """{path: {role: [who]}} of every text file this tool lays out, from the lists of levels and areas, and
    {level file name: its row with the paths}."""
    import dat
    have = {k.lower(): k for k in dat.A}
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    level_rows = levelmap.levels()
    levels = {}
    for r in level_rows:
        if not r["kept"]:
            continue
        folder = "levels/" + levelmap.key(r["dir"])
        own = f"{folder}/{r['file'].lower()}"
        common_dir = "levels/" + levelmap.key(r["common_dir"]) if r.get("common_dir") else ""
        common = f"{common_dir}/{r.get('common_file', '').lower()}" if common_dir else ""
        scene = lambda base: any(f"{base}_cam{x}.gsc" in have for x in ("", "_nxg", "_lr"))
        info = {"name": r["file"], "own": own + ".txt", "common": common + ".txt" if common else "",
                "audio": own + "_audio.txt", "sets": [folder + "/legosets.txt"] + ([common_dir + "/legosets.txt"]
                                                                                 if common_dir else []),
                # 0x7c96da: the camera scene beside the own text first, then beside the common one (bit 8 of +0x28)
                "camera": "own" if scene(own) or not common else ("common" if scene(common) else "none")}
        levels[r["file"].lower()] = info
        for role in ("own", "common", "audio"):
            if info[role] in have:
                out[info[role]][role].append(r["file"])
        for p in info["sets"]:
            if p in have:
                out[p]["sets"].append(r["file"])
    for a in levelmap.areas(level_rows):
        if a["kept"]:
            p = f"levels/{levelmap.key(a['dir'])}/{a['file'].lower()}.txt"
            if p in have:
                out[p]["area"].append(a["file"])
            p = f"levels/{levelmap.key(a['dir'])}/legosets.txt"  # 0x8ad7aa: the list in an area's folder
            if p in have:
                out[p]["sets"].append("area " + a["file"])
    if "levels/legosets.txt" in have:
        out["levels/legosets.txt"]["sets"].append("(every level)")
    for p in sorted(have):
        name = p.rsplit("/", 1)[-1]
        if p.startswith("levels/krawlies/") and name.endswith(".txt"):
            out[p]["set list"]
        elif name == "legosets.txt":
            out[p]["sets"]
        elif name == "spellitcontrollers.txt":
            out[p]["spellit"]
        elif name == "playeritemtypes.txt":
            out[p]["items"]
        elif name.endswith("_audio.txt") and p.startswith("levels/"):
            out[p]["audio"]
        elif p.startswith("levels/") and name.endswith(".txt") and p.count("/") > 1 and name not in (
                "compass.txt", "script.txt") and "/builderbasemap/" not in p and "/ai/" not in p:
            out[p]
    if STATUS in have:
        out[STATUS]["status screen"]
    return out, levels, have


def receives(reader, role, who, levels):
    """Does this reader get the text that has this role for these levels? 1, 0, or "" when it was not read."""
    want = RECEIVES.get(reader)
    if role == "area":
        return 1 if reader in ("area", "supercounter", "characters") else 0
    if role in ("audio", "sets", "set list", "spellit", "items"):
        return 1
    if role == "status screen":
        return ""
    if want == "?" or want is None:
        return ""
    for name in who:
        info = levels[name.lower()]
        if want == "own":
            hit = role == "own"
        elif want == "common else own":
            hit = role == ("common" if info["common"] else "own")
        else:
            hit = role == info["camera"]
        if hit:
            return 1
    return 0


# ---- the tables -----------------------------------------------------------------------------------------------

def layout(path, role_map, known, levels):
    """The lines of one file: (line, block, word, arguments, readers, known, reached)."""
    kinds = set(role_map) or {"none"}
    out = []
    if kinds & {"sets", "set list"}:
        for n, w in lines(path, False):
            ok = known["sets"].get(w[0].lower()) == "line"
            out.append((n, "", w[0], " ".join(w[1:]), "sets" if ok else "", int(ok), 1 if ok else ""))
        return out
    if "spellit" in kinds:
        import dat
        for n, raw in enumerate(dat.load(path).decode("latin-1").splitlines(), 1):
            w = raw.split("//")[0].split()
            if w:
                ok = known["spellit"].get(w[0].lower()) == "line"
                out.append((n, "", w[0], " ".join(w[1:]), "spellit" if ok else "", int(ok), 1 if ok else ""))
        return out
    if "audio" in kinds:
        # 0x5c86b0: a `Platform` line that does not name PC pushes a table that only has `EndPlatform`, so every line
        # up to it is skipped; after a block for PC that table is not there and `EndPlatform` is an unknown word
        platform, skipping = "", False
        for n, w in lines(path, True):
            word = w[0].lower()
            ok = word in known["audio"] or (skipping and word == "endplatform")
            reach = int(bool(role_map.get("audio")) and (not skipping or word == "endplatform")) if ok else ""
            out.append((n, platform, w[0], " ".join(w[1:]), "audio" if ok else "", int(ok), reach))
            if skipping or word == "endplatform":
                skipping, platform = skipping and word != "endplatform", platform if word != "endplatform" else ""
            elif word == "platform":
                platform = "platform " + " ".join(w[1:])
                skipping = "pc" not in [x.lower() for x in w[1:]]
        return out
    if "items" in kinds:
        # neither reader compares `{`: an item runs from `item_type` to a `}`, a locator block from its word to a `}`
        item, locator = "", ""
        for n, w in lines(path, False):
            word = w[0].lower()
            reader = "item_locator" if locator else "items"
            ok = known[reader].get(word) in ("table", "line")
            block = " > ".join(x for x in (item, locator) if x)
            out.append((n, block, w[0], " ".join(w[1:]), reader if ok else "", int(ok), 1 if ok else ""))
            if locator:
                locator = "" if word == "}" else locator
            elif word in ("set_locator_defaults", "hold_locator", "putaway_locator"):
                locator = word
            elif word == "item_type":
                item = "item " + " ".join(w[1:])
            elif word == "}":
                item = ""
        return out
    area = bool(kinds & {"area", "status screen"})  # the status screen's one word, `music`, is the area reader's
    level = bool(kinds - {"area", "status screen"})
    open_blocks, counter = {}, False
    for n, w in lines(path, level):
        word = w[0].lower()
        readers = []
        if level:
            for reader, (first, last) in BLOCKS.items():
                if reader in open_blocks:  # 0x69a608: inside, only the closing word and the table count
                    if word == last or known[reader].get(word) == "table" or (
                            reader in ("flowbox", "coop_override") and word != first and word in known[reader]):
                        readers.append(reader)
                elif word == first:
                    readers.append(reader)
            readers += [r for r in WHOLE if known[r].get(word) in ("table", "line")]
        if area:
            if counter:
                readers += ["supercounter"] if known["supercounter"].get(word) == "line" else []
            readers += [r for r in ("area", "characters") if known[r].get(word) == "line" and r not in readers]
        block = ", ".join(f"{k} {v}".strip() for k, v in open_blocks.items()) or ("supercounter" if counter else "")
        if level:
            for reader, (first, last) in BLOCKS.items():
                if word == first and reader not in open_blocks:
                    open_blocks[reader] = " ".join(w[1:2]) if reader == "socks" else ""
                elif word == last:
                    open_blocks.pop(reader, None)
        if area:
            counter = word == "supercounter_start" or (counter and word != "supercounter_end")
        reach = ""
        if readers and kinds != {"none"}:
            got = [receives(r, role, who, levels) for r in readers for role, who in role_map.items()]
            reach = 1 if 1 in got else ("" if "" in got else 0)
        elif readers:
            reach = 0
        out.append((n, block, w[0], " ".join(w[1:]), ",".join(readers), int(bool(readers)), reach))
    return out


def build():
    known = known_words()
    role_map, levels, have = roles()
    files = {p: layout(have[p], role_map[p], known, levels) for p in sorted(role_map)}
    return files, role_map, levels, known, have


def settings(files, levels, known):
    """One row per level: the words of the whole-file tables its own text sets, and what its blocks declare."""
    columns = [w for r in ("after_load", "before_load") for w, k in known[r].items() if k == "table"]
    used = collections.OrderedDict()
    rows = []
    for name, info in levels.items():
        row = {"level": info["name"], "file": info["own"] if info["own"] in files else "",
               "common_file": info["common"], "camera_text": info["camera"]}
        counts = collections.Counter()
        lost = 0
        for role in ("own", "common"):
            for n, block, word, args, readers, ok, reach in files.get(info[role], ()):
                w, readers = word.lower(), readers.split(",")
                gets = lambda r: receives(r, role, [name], levels) == 1
                lost += bool(ok) and not any(receives(r, role, [name], levels) in (1, "") for r in readers)
                if w in columns and any(r in ("after_load", "before_load") for r in readers):
                    if role == "own":
                        row[w] = args or "1"
                        used[w] = 1
                for reader, key in (("socks", "sock_start"), ("ripples", "rippleeffects_start"),
                                    ("backdrop", "backdrop_start"), ("flowbox", "flowbox_start"),
                                    ("split_settings", "area_split_settings_start"),
                                    ("coop_override", "coop_sub_mode_override_start"), ("terrain", "surface"),
                                    ("special_minikits", "pickup"), ("special_minikits", "specialminikit"),
                                    ("mid_load", "aimessage"), ("mid_load", "cannon"), ("mid_load", "spyglass"),
                                    ("characters", "animset")):
                    if w == key and reader in readers:
                        if gets(reader) or reader == "characters":
                            counts[key] += 1
        row.update(counts)
        row["lines_not_received"] = lost
        rows.append(row)
    tail = ["animset", "sock_start", "area_split_settings_start", "coop_sub_mode_override_start",
            "rippleeffects_start", "backdrop_start", "flowbox_start", "surface", "pickup", "specialminikit",
            "aimessage", "cannon", "spyglass", "lines_not_received"]
    head = ["level", "file", "common_file", "camera_text"] + [c for c in columns if c in used] + tail
    return head, rows


def samples(files, role_map, folder):
    """One row per line of a sound text; `in_samples` says whether audio/samples.tsv has the sample."""
    have = set()
    table = Path(folder).parent / "audio" / "samples.tsv"
    if table.exists():
        with table.open(encoding="utf-8", newline="") as f:
            have = {r.get("name", "").lower() for r in csv.DictReader(f, delimiter="\t")}
    out = []
    for path, rows in files.items():
        if "audio" not in role_map[path]:
            continue
        for n, platform, word, args, readers, ok, reach in rows:
            a = args.split()
            sample = a[0] if a and word.lower().startswith(("sample", "groupoverride")) else ""
            rest = " ".join(a[1:]) if sample else args
            found = "" if not sample or not have else int(sample.lower() in have)
            out.append((",".join(role_map[path]["audio"]), path, n, word, sample, rest,
                        platform.replace("platform ", ""), ok, found))
    return out


def sets(files, role_map, known):
    """One row per line of a set list: (list, levels, line, word, name, flags, other words, through). A
    `Collection` line is followed by the lines of the list it names, `through` then names that list."""
    out = []

    def add(top, users, path, through, depth):
        for n, block, word, args, readers, ok, reach in files.get(path, ()):
            a = args.split()
            if word.lower() == "collection" and a and depth < 4:
                inner = a[0].replace("\\", "/").lower()
                out.append((top, users, n, word, inner, "", "" if inner in files else "missing", through))
                add(top, users, inner, inner, depth + 1)
            else:
                flags = [x for x in a[1:] if known.get(x.lower()) == "argument"]
                out.append((top, users, n, word if ok else f"unknown word: {word}", a[0] if a else "",
                            " ".join(flags), " ".join(x for x in a[1:] if x not in flags), through))

    for path in files:
        if "sets" in role_map[path]:
            add(path, ",".join(role_map[path]["sets"]), path, "", 0)
    used = {r[7] for r in out if r[7]}
    for path in files:
        if "set list" in role_map[path] and path not in used:
            add(path, "(no list names it)", path, "", 0)
    return out


def table(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    files, role_map, levels, known, have = build()

    def write(name, head, rows):
        text = "\n".join(["\t".join(head)] + ["\t".join(str(x) for x in r) for r in rows]) + "\n"
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
        return len(rows)

    done = {}
    done["level_text_files.tsv"] = write(
        "level_text_files.tsv", ("file", "roles", "used_by", "lines", "known_lines", "unknown_lines", "not_received"),
        [(p, ",".join(role_map[p]) or "none", ";".join(f"{k}:{','.join(v)}" for k, v in role_map[p].items() if v),
          len(r), sum(x[5] for x in r), sum(1 - x[5] for x in r), sum(x[6] == 0 for x in r))
         for p, r in files.items()])
    done["level_text_lines.tsv"] = write(
        "level_text_lines.tsv", ("file", "line", "block", "word", "arguments", "readers", "known_word", "received"),
        [(p, *x) for p, r in files.items() for x in r])
    head, rows = settings(files, levels, known)
    done["level_settings.tsv"] = write("level_settings.tsv", head, [[r.get(c, "") for c in head] for r in rows])
    done["sample_overrides.tsv"] = write(
        "sample_overrides.tsv", ("levels", "file", "line", "word", "sample", "settings", "platform", "known_word",
                                 "in_samples"), samples(files, role_map, folder))
    done["level_sets.tsv"] = write("level_sets.tsv", ("list", "levels", "line", "word", "name", "flags",
                                                      "other_words", "through"),
                                   sets(files, role_map, known["sets"]))
    spell = []
    for p, r in files.items():
        if "spellit" in role_map[p]:
            for n, block, word, args, readers, ok, reach in r:
                a = args.split()
                build_name = next((x.split("=", 1)[1] for x in a if x.lower().startswith("spellitname=")), "")
                need = next((a[i + 1] for i, x in enumerate(a[:-1]) if x.lower() == "goldbricksrequired"), "")
                spell.append((p, n, word, build_name, need, ok))
    done["spellit_controllers.tsv"] = write("spellit_controllers.tsv", ("file", "line", "word", "build",
                                                                        "gold_bricks", "known_word"), spell)
    return done


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) == 3 and sys.argv[1] == "table":
        for name, n in table(sys.argv[2]).items():
            print(f"{name}: {n} rows")
    elif sys.argv[1:] == ["words"]:
        print(dict(write_words()))
    else:
        sys.exit(__doc__)
