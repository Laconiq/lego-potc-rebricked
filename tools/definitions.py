"""The game's definition lists, as tables. Notes: docs/definitions.md.

    python tools/definitions.py table <folder>   the tables, under <folder>/misc and <folder>/audio
    python tools/definitions.py words            docs/memory/definition-words.tsv, from the exe image (tools/re/exe.py)

- misc/definition_lines.tsv: every line of the twenty files below, with whether the game's reader knows its word;
- misc/bolt_types.tsv, rope_types.tsv, security_door_types.tsv, special_moves.tsv, beams.tsv: one row per block of
  stuff/bolttypes.txt, stuff/ropes.txt, stuff/securitydoortypes.txt, chars/specialmoves.txt (and _ref) and
  stuff/vfx/vfx.cfg, one column per word;
- misc/vehicle_setups.tsv, vehicle_setup_blocks.tsv: the five stuff/vehicles/setups/*.txt, and their inner blocks
  (wheels, emitters, sounds, lights, damage stages);
- misc/surfaces.tsv, game_settings.tsv: stuff/game.txt, the ground surfaces and the other lines;
- misc/interactive_displays.tsv, anim_indexes.tsv, defined_locators.tsv: the three short lists;
- audio/busses.tsv, mixer_settings.tsv: audio/busses.cfg and audio/settings.cfg.
"""
import csv
import re
import struct
import sys
from pathlib import Path

import guard

import dat

ROOT = Path(__file__).resolve().parent.parent
WORDS = ROOT / "docs/memory/definition-words.tsv"
SETUPS = "stuff/vehicles/setups/"
# file: (the list of docs/memory/definition-words.tsv its lines are checked against, the word that opens a block,
# the word that closes it); no list: the exe image holds neither the file's name nor its words
FILES = {
    "stuff/bolttypes.txt": ("bolt", "bolttype_start", "bolttype_end"),
    "stuff/ropes.txt": ("", "ropetype_start", "ropetype_end"),
    "stuff/securitydoortypes.txt": ("security door", "securitydoortype_start", "securitydoortype_end"),
    "chars/specialmoves.txt": ("special move", "specialmove_start", "specialmove_end"),
    "chars/specialmoves_ref.txt": ("special move", "specialmove_start", "specialmove_end"),
    "stuff/vfx/vfx.cfg": ("vfx", "beam_begin", "beam_end"),
    "stuff/game.txt": ("game", "", ""),
    "stuff/interactivedisplay/interactivedisplay.txt": ("display", "", ""),
    "chars/animindexes.txt": ("anim index", "", ""),
    "chars/defined_locators.txt": ("", "", ""),
    "audio/busses.cfg": ("bus", "", ""),
    "audio/settings.cfg": ("mixer setting", "", ""),
}
# the inner blocks of a vehicle setup: opening word, closing word, the list of its words
INNER = {"wheelstart": ("wheelend", "vehicle wheel"), "emitterstart": ("emitterend", "vehicle emitter"),
         "attachspecial": ("attachspecialend", "vehicle attach"), "streakstart": ("streakend", "vehicle streak"),
         "sfxstart": ("sfxend", "vehicle sound"), "damagestagestart": ("damagestageend", "vehicle damage stage"),
         "lightstart": ("lightend", "vehicle light")}
SPEAKERS = ("fl", "fc", "fr", "lfe", "rl", "rr", "bl", "br")


# ---- reading a file the way the game does

def words(line):
    """The words of a line as the game's reader cuts them (file.next_line 0x458e90, file.next_word 0x455ea0): a ';'
    outside quotes starts a comment, space, tab and comma separate outside quotes, the quotes are dropped. '//' is
    not a comment for the game: such a line is a line whose first word is unknown."""
    out, word, quoted, started = [], "", False, False
    for c in line:
        if c == '"':
            quoted, started = not quoted, True
        elif not quoted and c == ";":
            break
        elif not quoted and c in " \t,\r\n":
            if started:
                out.append(word)
            word, started = "", False
        else:
            word, started = word + c, True
    if started:
        out.append(word)
    return out


def lines(path):
    """[(line number, [words])] of a file of the archives, empty lines and comments left out."""
    out = []
    for n, line in enumerate(dat.load(path).decode("latin1").splitlines(), 1):
        w = words(line)
        if w:
            out.append((n, w))
    return out


def known():
    """{list: {word in lower case: (where, value)}} of docs/memory/definition-words.tsv."""
    out = {}
    for row in WORDS.read_text(encoding="utf-8").splitlines():
        if row and not row.startswith("#"):
            name, word, where, value = (row.split("\t") + ["", ""])[:4]
            out.setdefault(name, {}).setdefault(word.lower(), (where, value))
    return out


def blocks(path, start, end, inner=None):
    """The blocks of a file: [{"line", "name", "rows": [(line number, word, [arguments])]}], then the rows outside
    any block. With inner, a block also ends at the word that closes it and the outer lines are the 'outside'."""
    found, outside, block = [], [], None
    for n, w in lines(path):
        low = w[0].lower()
        if block is None and (low == start or (inner and low in inner)):
            block = {"line": n, "kind": low, "name": " ".join(w[1:]), "rows": []}
        elif block is not None and low == (inner[block["kind"]][0] if inner else end):
            found.append(block)
            block = None
        elif block is not None:
            block["rows"].append((n, w[0], w[1:]))
        else:
            outside.append((n, w[0], w[1:]))
    if block is not None:
        found.append(block)
    return found, outside


def wide(found, head, extra=lambda block: (), names=None, flags=None):
    """One row per block and one column per word, in the order the words first appear; a word given twice in a
    block has its values joined by ' | '. names: the words to make columns of (others go to 'unknown_words');
    flags: the words that stand alone on their line, gathered in 'flags'. A word with nothing after it reads 'yes'."""
    columns = []
    for b in found:
        for _, word, _ in b["rows"]:
            low = word.lower()
            if low not in columns and (names is None or low in names) and not (flags and low in flags):
                columns.append(low)
    rows = ["\t".join((*head, *columns, *(("flags",) if flags else ()), "unknown_words"))]
    for b in found:
        cells, alone, unknown = {}, [], []
        for _, word, args in b["rows"]:
            low = word.lower()
            if flags and low in flags:
                alone.append(low)
            elif low in columns:
                cells.setdefault(low, []).append(" ".join(args) or "yes")
            else:
                unknown.append(" ".join((word, *args)))
        rows.append("\t".join((*extra(b), *(" | ".join(cells.get(c, [])) for c in columns),
                               *((" ".join(alone),) if flags else ()), " | ".join(unknown))))
    return rows


# ---- who names a definition

def column(folder, table, name):
    """The rows of a table already written under the folder, as dictionaries; none when it is not there."""
    file = folder / table
    if not file.exists():
        print(f"definitions.py: no {file}: the references to it are left empty")
        return []
    with open(file, encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE) if r.get(name) is not None]


def sheet_uses(folder, word):
    """{value in lower case: [character names]} for a word of the character sheets."""
    out = {}
    for r in column(folder, "characters/character_sheet_fields.tsv", "word"):
        if r["word"].lower() == word:
            for value in words(r["value"]):
                out.setdefault(value.lower(), []).append(r["name"])
    return out


def collision_surfaces():
    """({number: records}, {number: files}) over the surface type records of every collision mesh (.dno): the second
    byte of a record, taken as the surface's number (inferred, docs/definitions.md)."""
    import dno
    records, files = {}, {}
    for path in dat.A:
        if path.lower().endswith(".dno"):
            for mesh in dno.read(dat.load(path))["meshes"]:
                for record in mesh["surface_types"]:
                    records[record[1]] = records.get(record[1], 0) + 1
                    files.setdefault(record[1], set()).add(path)
    return records, files


def count(names):
    names = sorted(set(names), key=str.lower)
    return f"{len(names)}: {' '.join(names[:12])}" if names else ""


# ---- the tables

def table(folder):
    folder = Path(folder)
    misc, audio = folder / "misc", folder / "audio"
    misc.mkdir(parents=True, exist_ok=True)
    audio.mkdir(parents=True, exist_ok=True)
    know, counts = known(), {}

    def write(file, rows):
        file.write_text("\n".join(rows) + "\n", encoding="utf-8")
        counts[file.name] = len(rows) - 1

    # every line, and whether the reader knows its word
    out = ["file\tline\tblock\tword\targuments\tknown_word\tread_at\tunknown_arguments"]
    setups = sorted(p for p in dat.A if p.lower().startswith(SETUPS) and p.lower().endswith(".txt"))
    for path in [*FILES, *setups]:
        name, start, end = FILES.get(path, ("vehicle", "", ""))
        block, inner = "", ""
        for n, w in lines(path):
            low, lists = w[0].lower(), [name]
            if name == "vehicle" and inner:
                lists = [INNER[inner][1]]
            if name == "special move":
                lists = ["special move", "special move flag"]
            where = next((know[x][low][0] for x in lists if low in know.get(x, {})), "")
            if low in (start, end):
                where = know.get(name, {}).get(low, ("", ""))[0] or ("block" if not name else "")
            unknown = []
            if name in ("bolt", "security door") and low == "flags":
                unknown = [a for a in w[1:] if a.lower() not in know[name + " flag"]]
            if name == "game" and low == "surface" and len(w) > 1:
                unknown = [w[1]] * (w[1].lower() not in know["surface"])
                unknown += [a for a, b in zip(w[2:], w[3:]) if a.lower() in ("turn_on", "turn_off")
                            and b.lower() not in know["surface flag"]]
                unknown += [a for a in w[2::2] if a.lower() not in know["surface word"]]
            out.append("\t".join((path, str(n), block if low not in (start, end) else "", w[0], " ".join(w[1:]),
                                  ("1" if where else "0") if name else "", where, " ".join(unknown))))
            if low == start and start:
                block = " ".join(w[1:])
            elif low == end and end:
                block = ""
            elif start and block == "" and low == "name" and len(w) > 1:
                block = w[1]
            if name == "vehicle":
                if low in INNER and not inner:
                    inner, block = low, " ".join(w)
                elif inner and low == INNER[inner][0]:
                    inner, block = "", ""
    write(misc / "definition_lines.tsv", out)

    # bolt types
    found, _ = blocks("stuff/bolttypes.txt", "bolttype_start", "bolttype_end")
    # the reader of 'name' takes the next word only: what follows it on the line is not part of the name
    name_of = lambda b: next((a[0] for _, w, a in b["rows"] if w.lower() == "name" and a), b["name"])  # noqa: E731
    sheets = sheet_uses(folder, "bolt_type")
    items = {}
    for r in column(folder, "exe/items.tsv", "other"):
        for m in re.finditer(r"bolttype=(\S+)", r["other"]):
            items.setdefault(m[1].lower(), []).append(r["name"])
    gizmos, texts = {}, {}
    for r in column(folder, "levels/gizmo_records.tsv", "fields"):
        for m in re.finditer(r'"projectile\?":"([^"]+)"', r["fields"]):
            gizmos.setdefault(m[1].lower(), []).append(r["file"].rsplit("/", 1)[-1])
    for path in dat.A:
        if path.lower().startswith("levels/") and path.lower().endswith(".txt"):
            for _, w in lines(path):
                for a, b in zip(w, w[1:]):
                    if a.lower() in ("bolt", "bolttype"):
                        texts.setdefault(b.lower(), []).append(path.rsplit("/", 1)[-1])
    write(misc / "bolt_types.tsv", wide(
        found, ("line", "items", "characters", "gizmos", "level_texts"),
        lambda b: (str(b["line"]), *(count(x.get(name_of(b).lower(), [])) for x in (items, sheets, gizmos, texts))),
        names=set(know["bolt"])))

    # rope types: the exe image has none of the words, every word is a column
    found, _ = blocks("stuff/ropes.txt", "ropetype_start", "ropetype_end")
    write(misc / "rope_types.tsv", wide(
        found, ("number", "line", "name"), lambda b: (str(found.index(b)), str(b["line"]), b["name"])))

    # security door types
    found, _ = blocks("stuff/securitydoortypes.txt", "securitydoortype_start", "securitydoortype_end")
    access, guards = sheet_uses(folder, "security_access"), sheet_uses(folder, "security_guard")
    doors = {}
    for r in column(folder, "levels/gizmo_records.tsv", "type"):
        m = re.search(r'"door_type":"([^"]*)"', r["fields"]) if r["type"] == "SecurityDoor" else None
        if m:
            doors.setdefault(m[1].lower(), []).append(r["file"].rsplit("/", 1)[-1])
    write(misc / "security_door_types.tsv", wide(
        found, ("line", "doors", "characters_with_access", "guards"),
        lambda b: (str(b["line"]), count(doors.get(name_of(b).lower(), [])),
                   count(access.get(name_of(b).lower(), [])), count(guards.get(name_of(b).lower(), []))),
        names=set(know["security door"])))

    # special moves
    listed = {r["name"].lower(): r["name"] for r in column(folder, "characters/characters.tsv", "name")}
    rows = None
    for path in ("chars/specialmoves.txt", "chars/specialmoves_ref.txt"):
        found, _ = blocks(path, "specialmove_start", "specialmove_end")

        def cast(b):
            who = [a[1] for _, w, a in b["rows"] if w.lower() == "attacker" and len(a) > 1
                   and a[0].lower() == "character"]
            return (path, str(b["line"]), " ".join(who), " ".join(x for x in who if x.lower() not in listed))
        part = wide(found, ("file", "line", "attacker_characters", "attackers_not_listed"), cast,
                    names=set(know["special move"]), flags=set(know["special move flag"]))
        if rows is None:
            rows = part
        else:  # the reference file has its own set of words: its rows are laid on the first file's columns
            head, mine = rows[0].split("\t"), part[0].split("\t")
            for c in mine:
                if c not in head:
                    head.insert(len(head) - 2, c)
                    rows = ["\t".join(head)] + ["\t".join((*r.split("\t")[:-2], "", *r.split("\t")[-2:]))
                                                for r in rows[1:]]
            for r in part[1:]:
                cells = dict(zip(mine, r.split("\t")))
                rows.append("\t".join(cells.get(c, "") for c in head))
    write(misc / "special_moves.tsv", rows)

    # beams
    found, _ = blocks("stuff/vfx/vfx.cfg", "beam_begin", "beam_end")
    bolts, _ = blocks("stuff/bolttypes.txt", "bolttype_start", "bolttype_end")
    users = {}
    for b in bolts:
        for _, w, a in b["rows"]:
            if w.lower() == "vfx_beam" and a:
                users.setdefault(a[0].lower(), []).append(name_of(b))
    write(misc / "beams.tsv", wide(
        found, ("line", "name", "bolt_types"),
        lambda b: (str(b["line"]), b["name"].split(" ")[0], count(users.get(b["name"].split(" ")[0].lower(), []))),
        names=set(know["vfx"])))

    # vehicle setups
    tops, inners = [], []
    for path in setups:
        stem = path.rsplit("/", 1)[-1][:-4]
        found, outside = blocks(path, "", "", INNER)
        tops.append({"line": 1, "name": stem, "rows": outside})
        for b in found:
            b["vehicle"] = stem
        inners += found
    write(misc / "vehicle_setups.tsv", wide(
        tops, ("vehicle", "character"),
        lambda b: (b["name"], listed.get(b["name"].lower(), "")),
        names=set(know["vehicle"])))
    every = set().union(*(know[v[1]] for v in INNER.values()))
    write(misc / "vehicle_setup_blocks.tsv", wide(
        inners, ("vehicle", "line", "block", "name"),
        lambda b: (b["vehicle"], str(b["line"]), b["kind"][:-5].upper(), b["name"]), names=every))

    # stuff/game.txt: the surfaces, then the other lines
    table_of = know["surface"]
    surfaces, order, others = {}, [], ["line\tword\targuments\tknown_word\tread_at"]
    for n, w in lines("stuff/game.txt"):
        low = w[0].lower()
        if low == "surface" and len(w) > 1:
            s = surfaces.setdefault(w[1].lower(), {"lines": []})
            s["lines"].append(str(n))
            if w[1].lower() not in order:
                order.append(w[1].lower())
            for a, b in zip(w[2::2], w[3::2]):
                s.setdefault(a.lower(), []).append(b)
        else:
            where = know["game"].get(low, ("", ""))[0]
            others.append(f"{n}\t{w[0]}\t{' '.join(w[1:])}\t{int(bool(where))}\t{where}")
    meshes, files = collision_surfaces()
    rows = ["number\tsurface\tflags_in_exe\tfriction_in_exe\tcollision_meshes\tcollision_files\tlines"
            "\tsfx_footstep\tsfx_land\tturn_on\tturn_off\tother_words"]
    for name, (where, value) in sorted(table_of.items(), key=lambda kv: int(kv[1][1].split()[0])):
        number, bits, friction = value.split()
        s = surfaces.get(name, {})
        rest = " ".join(f"{k} {' '.join(v)}" for k, v in s.items()
                        if k not in ("lines", "sfx_footstep", "sfx_land", "turn_on", "turn_off"))
        rows.append("\t".join((number, name, bits, friction, str(meshes.get(int(number), 0)),
                               str(len(files.get(int(number), ()))), " ".join(s.get("lines", [])),
                               *(" ".join(s.get(k, [])) for k in ("sfx_footstep", "sfx_land", "turn_on", "turn_off")),
                               rest)))
    for name in order:
        if name not in table_of:
            rows.append(f"\t{name}\t\t\t\t\t{' '.join(surfaces[name]['lines'])}\t\t\t\t\tnot in the exe's table")
    write(misc / "surfaces.tsv", rows)
    write(misc / "game_settings.tsv", others)

    # the three short lists
    rows = ["line\tword\ttype\tconfig\tother"]
    for n, w in lines("stuff/interactivedisplay/interactivedisplay.txt"):
        config = w[w.index("config") + 1] if "config" in w[:-1] else ""
        rows.append(f"{n}\t{w[0]}\t{w[1] if w[0].lower() == 'adddisplayoftype' else ''}\t{config}\t"
                    f"{' '.join(w[1:]) if w[0].lower() != 'adddisplayoftype' else ''}")
    write(misc / "interactive_displays.tsv", rows)
    rows = ["line\tindex\tname\tkept"]
    for n, w in lines("chars/animindexes.txt"):
        number = w[1] if len(w) > 1 else ""
        # the reader keeps a line only when its number is above zero (0x7b759a)
        kept = int(w[0].lower() == "index" and len(w) > 2 and number.isdigit() and int(number) > 0)
        rows.append(f"{n}\t{number}\t{' '.join(w[2:])}\t{kept}")
    write(misc / "anim_indexes.tsv", rows)
    rows = ["number\tline\tlocator"]
    for i, (n, w) in enumerate(lines("chars/defined_locators.txt")):
        rows.append(f"{i}\t{n}\t{' '.join(w)}")
    write(misc / "defined_locators.tsv", rows)

    # the mixer
    users = {}
    for line in dat.load("audio/samples.cfg").decode("latin1").splitlines():
        w = [x.lower() for x in words(line)]
        if "bus" in w[:-1]:
            users[w[w.index("bus") + 1]] = users.get(w[w.index("bus") + 1], 0) + 1
    buses, links, rest = [], {}, []
    for n, w in lines("audio/busses.cfg"):
        low = [x.lower() for x in w]
        if low[0] == "bus" and "name" in low[:-1]:
            name = w[low.index("name") + 1]
            levels = dict(zip(low[3::2], w[4::2]))
            buses.append((n, name, levels))
        elif low[0] == "connect" and len(w) > 2:
            links[low[1]] = w[2]
        else:
            rest.append((n, w))
    rows = ["line\tbus\tconnected_to\tallchannels\t" + "\t".join(SPEAKERS) + "\tsamples\tother"]
    for n, name, levels in buses:
        other = " ".join(f"{k} {v}" for k, v in levels.items() if k not in SPEAKERS and k != "allchannels")
        rows.append("\t".join((str(n), name, links.get(name.lower(), ""), levels.get("allchannels", ""),
                               *(levels.get(s, "") for s in SPEAKERS), str(users.get(name.lower(), 0)), other)))
    for n, w in rest:
        rows.append(f"{n}\t\t\t\t" + "\t" * len(SPEAKERS) + f"\t{' '.join(w)}")
    write(audio / "busses.tsv", rows)
    rows = ["line\tsetting\tvalue\tknown_word\tread_at"]
    for n, w in lines("audio/settings.cfg"):
        where = know["mixer setting"].get(w[0].lower(), ("", ""))[0]
        rows.append(f"{n}\t{w[0]}\t{' '.join(w[1:])}\t{int(bool(where))}\t{where}")
    write(audio / "mixer_settings.tsv", rows)
    return counts


# ---- the words the game's readers know, from the exe image

def exe_words():
    """Rewrites docs/memory/definition-words.tsv: list, word, where the exe holds or compares it, a value."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "re"))
    import exe
    from capstone import CS_ARCH_X86, CS_MODE_32, Cs
    b, md = exe.image(), Cs(CS_ARCH_X86, CS_MODE_32)
    u32 = lambda a: struct.unpack("<I", b[a - exe.BASE:a - exe.BASE + 4])[0]  # noqa: E731
    text = lambda a: exe.text(b, a, rb"[!-~][ -~]{0,79}\0")  # noqa: E731
    compare = {0x473770, 0x6753A0}  # the two comparisons of a word with a text, case ignored
    out = ["# Written by tools/definitions.py words: the words the game's readers of its definition lists know. list, "
           "word, where (a table row, or the instruction that compares the word), value"]

    def rows(name, start, size, at=0, value=None, end=None):
        a = start
        while (end is None or a < end) and (t := text(u32(a + at))):
            out.append(f"{name}\t{t}\t{a:#x}\t{value(a) if value else ''}")
            a += size

    def code(lo, hi):
        return list(md.disasm(b[lo - exe.BASE:hi - exe.BASE], lo))

    def compared(ins):
        """[(index, address, text)] of the texts a word is compared with."""
        found = []
        for i, x in enumerate(ins):
            if x.mnemonic == "push" and re.fullmatch(r"0x[0-9a-f]{6,}", x.op_str) and (t := text(int(x.op_str, 16))):
                if any(y.mnemonic == "call" and y.op_str.startswith("0x") and int(y.op_str, 16) in compare
                       for y in ins[i + 1:i + 4]):
                    found.append((i, x.address, t))
        return found

    def chain(name, lo, hi, start, rest=None):
        """The words tried one after the other from start (each failed comparison jumps to the next): the first
        word of a line. The other texts compared in the function are what follows a word (rest)."""
        ins = code(lo, hi)
        index = {x.address: i for i, x in enumerate(ins)}
        texts = {i: (a, t) for i, a, t in compared(ins)}
        first, at = set(), start
        while at in index and at not in first:
            i = next((j for j in range(index[at], min(index[at] + 12, len(ins))) if j in texts), None)
            if i is None:
                break
            first.add(at)
            jump = next(x for x in ins[i:] if x.mnemonic in ("jne", "je"))
            out.append(f"{name}\t{texts.pop(i)[1]}\t{ins[i].address:#x}\t")
            at = int(jump.op_str, 16) if jump.mnemonic == "jne" else ins[index[jump.address] + 1].address
        if rest:
            for a, t in texts.values():
                if a >= start:
                    out.append(f"{rest}\t{t}\t{a:#x}\t")

    bits = lambda a: f"{u32(a + 8) | u32(a + 12) << 32:#x}"  # noqa: E731
    out += ["bolt\tbolttype_start\t0x6d4304\t", "bolt\tbolttype_end\t0x6d42dd\t"]
    rows("bolt", 0xE0C6C8, 8)                                   # passed to the reader at 0x6d429d
    rows("bolt flag", 0xE0C398, 16, value=bits)                 # walked by the word 'flags' (0x778f60)
    out += ["security door\tsecuritydoortype_start\t0x768f38\t", "security door\tsecuritydoortype_end\t0x768fd3\t"]
    rows("security door", 0xE0D310, 8)                          # passed at 0x768ee8
    rows("security door flag", 0xE0C2C0, 8, value=lambda a: f"{u32(a + 4):#x}")   # walked at 0x6c2622
    out.append("special move\tspecialmove_start\t0x878217\t")
    chain("special move", 0x878190, 0x8793C9, 0x878452, "special move argument")
    for _, a, t in compared(code(0x871D70, 0x87281B)):          # what follows 'attacker' and 'victim'
        out.append(f"special move argument\t{t}\t{a:#x}\t")
    rows("special move flag", 0xBFC4A0, 16, at=8, value=lambda a: f"{u32(a) | u32(a + 4) << 32:#x}")  # 0x870d70
    rows("vehicle type", 0xE18F90, 4, end=0xE18FD0)
    rows("vehicle wheel", 0xE18FD0, 8)
    rows("vehicle emitter", 0xE190A0, 8)                        # 0x83793d
    rows("vehicle attach", 0xE19148, 8)                         # 0x841efc
    rows("vehicle streak", 0xE19170, 8)                         # 0x841f6c
    rows("vehicle sound", 0xE191B8, 8)                          # 0x8301dc
    rows("vehicle damage stage", 0xE19298, 8)                   # 0x830392
    rows("vehicle light", 0xE192B8, 8)                          # 0x8305bc
    rows("vehicle", 0xE19318, 8)                                # 0x830635
    rows("vfx", 0xE06068, 8)                                    # 0x64049e
    chain("game", 0x7DEBB0, 0x7E0310, 0x7DEC91, "game argument")
    for lo, hi in ((0x6B3A60, 0x6B3B05), (0x6C9E20, 0x6C9F33), (0x6B3C10, 0x6B3D52), (0x6B62B0, 0x6B636B)):
        chain("game", lo, hi, lo, "game argument")              # readers the line is offered to when none above took it
    for i in range(32):                                         # 0x81f4b0 walks 0xe18140 to 0xe185c0
        a = 0xE18140 + 36 * i
        name = b[a - exe.BASE:a - exe.BASE + 16].split(b"\0")[0].decode("latin1")
        friction = struct.unpack("<f", b[a + 16 - exe.BASE:a + 20 - exe.BASE])[0]
        out.append(f"surface\t{name}\t{a:#x}\t{i} {u32(a + 20):#x} {friction:g}")
    for _, a, t in compared(code(0x820120, 0x8203DB)):
        out.append(f"surface word\t{t}\t{a:#x}\t")
    ins = code(0x81F530, 0x81F88E)                              # a flag's name to its bit
    index = {x.address: i for i, x in enumerate(ins)}
    for i, a, t in compared(ins):
        jump = next((x for x in ins[i:i + 6] if x.mnemonic in ("jne", "je")), None)
        got = ins[i + 5] if jump is None else ins[
            index[int(jump.op_str, 16)] if jump.mnemonic == "je" else index[jump.address] + 1]
        value = got.op_str[5:] if got.mnemonic == "mov" and got.op_str.startswith("eax, ") else ""
        if got.mnemonic == "neg":  # the last one: neg, sbb, and, add leave 0x80000000 on a match (0x81f870)
            value = "0x80000000"
        out.append(f"surface flag\t{t}\t{a:#x}\t{value}")
    for _, a, t in compared(code(0x891C40, 0x891F06)):
        out.append(f"{'display' if t.lower() != 'config' else 'display argument'}\t{t}\t{a:#x}\t")
    out.append("anim index\tindex\t0x7b7568\t")
    for _, a, t in compared(code(0x5CB310, 0x5CB3A8)):
        out.append(f"bus\t{t}\t{a:#x}\t")
    for _, a, t in compared(code(0x5C89B0, 0x5C8C49)):
        out.append(f"bus argument\t{t}\t{a:#x}\t")
    for _, a, t in compared(code(0x7478F0, 0x747CE2)):
        out.append(f"mixer setting\t{t}\t{a:#x}\t")
    WORDS.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    tally = {}
    for row in out[1:]:
        tally[row.split("\t")[0]] = tally.get(row.split("\t")[0], 0) + 1
    return tally


if __name__ == "__main__":
    guard.limit(gb=0.2)
    if len(sys.argv) == 3 and sys.argv[1] == "table":
        print("rows:", table(sys.argv[2]))
    elif sys.argv[1:] == ["words"]:
        print("words:", exe_words())
    else:
        sys.exit(__doc__)
