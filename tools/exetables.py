"""The tables compiled into LEGOPirates.exe, as tables. Notes: docs/exe-tables.md.

    python tools/exetables.py table <folder>     writes the tables below (default folder: extracted/exe)
    python tools/exetables.py list               one line per table: address, rows, same as the exe on disk or not

Read from build/exe_mem.bin (python tools/re/exe.py dump), the image of the exe taken in memory. The exe on disk has
its code encrypted but its data in clear: each table is compared with it, to tell what the mod or the running game
changed in the image.

- red_hats.tsv                 the 20 Red Hats: save variable, definition, name, price, code, effect bits
- red_hats_engine_default.tsv  the engine's own list, with codes: another game's, replaced by the list above
- extras.tsv                   the 69 extras the engine knows by name, and which the game sells
- cheat_codes.tsv              every code the code screen accepts (the characters' come from chars/collection.txt)
- pickups.tsv                  the 12 pickup kinds: letter, stud value, objects
- abilities.tsv                the abilities a character sheet can name
- items.tsv                    the weapons and items (levels/builder/builderdefault/playeritemtypes.txt, a file)
- text_ids.tsv                 the texts the exe asks for by number: number, label, English text
- name_tables.tsv              the other name tables found, one row per name
- tables.tsv                   the list of all of the above: address, row size, rows, compared with the exe on disk
"""
import csv
import io
import re
import struct
import sys
from pathlib import Path

import guard

ROOT = Path(__file__).resolve().parents[1]
IMAGE = ROOT / "build/exe_mem.bin"
BASE, CODE_END = 0x400000, 0xA32000
HATS, HATS_ENGINE, EXTRAS, SAVED_NAMES = 0xC8E948, 0xE0BE28, 0xE1B148, 0xC8F468
PICKUPS, TEXT_IDS, TEXT_IDS_GAME, ALPHABET = 0xC8F340, 0xE177C0, 0xC0E058, 0xE18854
ABILITIES = 0x42E960  # the function that registers them, one `push name` and one call each
ABILITY_ADD = 0x7107F0
SPECIAL_CODES = ((0x821C95,  # the address of the text in a `push`
                  "sets the byte at +0xa0 of the cutscene player (cutscene.player) to 1, when it is 0"),)
ITEMS = "levels/builder/builderdefault/playeritemtypes.txt"
ROSTER = "chars/collection.txt"
# bits of an extra's definition whose use was read in the code (docs/exe-tables.md)
MULTIPLIERS = {0x4: 2, 0x8: 3, 0x10: 4, 0x20: 6, 0x40: 8, 0x80: 10}
BITS = {0x2000000: "usable_without_buying", 0x8000000: "hidden_in_the_list"}
# key, first row, bytes per row, column of the name, what it is. Row boundaries: the address the code uses.
NAME_TABLES = (
    ("item_kinds", 0xBE2940, 16, 8, "words of an item type that set its kind: {u64 bits, name, 0}"),
    ("item_flags", 0xBE2C80, 16, 8, "words of an item type that set a flag: {u64 bits, name, 0}"),
    ("item_animations", 0xC8EDF0, 4, 0, "the act_* words of an item type, one animation slot each"),
    ("item_sounds", 0xC8EEC8, 4, 0, "the sfx_* words of an item type, one sound slot each"),
    ("item_names_in_code", 0xC8FA78, 12, 0, "eight item names the game's code looks up: {name, -1, flag}"),
    ("grab_flags", 0xBFC4A0, 16, 8, "flag words of a grab or special move: {u64 bits, name, 0}"),
    ("bolt_flags", 0xE0C398, 16, 0, "flag words of a projectile type: {name, 0, u64 bits}"),
    ("level_code", 0xC8D1A8, 48, 0, "the levels that have code of their own: {name, pointer, 10 functions or 0}"),
    ("hints", 0xC8EC1C, 16, 0, "hints with a condition in code: {text label, function, two numbers}"),
    ("character_names_in_code", 0xC8DCE8, 8, 0, "character names the game's code looks up: {name, where its number goes}"),
    ("character_classes", 0xC8E140, 8, 0, "seven names from weirdo to norrington: {name, pointer to a byte}"),
    ("crowd_creatures", 0xC8F388, 16, 0, "thirteen names from Crab to Pigeon: {name, 0, number, 0}"),
    ("customiser_parts", 0xC90A10, 4, 0, "names from None and Head Front to Extra 11"),
    ("test_definitions", 0xC92ED8, 4, 0, "twelve definition names from Skeleton_Setup1 on"),
    ("glows", 0xE0CA00, 12, 0, "GLOW_* names: {name, number, 0}"),
    ("character_sounds", 0xE0CD18, 4, 0, "CHARSFX 0 to CHARSFX 31"),
    ("cutscene_words", 0xE0CDA0, 8, 0, "words of a cutscene text file: {name, function}"),
    ("pickup_colours", 0xE0D10C, 4, 0, "nine colour names from red to yellow"),
    ("animation_flags", 0xE14938, 16, 0, "flag names of an animation, written as sentences: {name, 0, u64 bits}"),
    ("area_modes", 0xE15C78, 8, 0, "words from one_player_only on: {name, function}"),
    ("character_classes_engine", 0xE1AFC0, 8, 0, "27 names of another game, weirdo and stormtrooper on: {name, pointer}"),
    ("animations", 0xE20310, 8, 0, "every animation name the game knows: {name, flags}"),
    ("particles", 0xE244E0, 4, 0, "particle effect names the code uses, from SABRE_RED on"),
    ("vehicle_particles", 0xE19648, 4, 0, "particle effect names of the vehicles, from UNUSED on"),
    ("camera_words", 0xE24E08, 8, 0, "words of a camera text: {name, function}"),
    ("title_levels", 0xE0C030, 16, 0, "the title level of each language: {level, second level, number, 0}"),
    ("languages", 0xBF7F90, 40, 8, "one row per language: {number, display name, name, font, six floats}"),
    ("text_languages", 0xE188B0, 4, 0, "eleven language names from english to russian"),
    ("scene_objects", 0xE1B8EC, 12, 0, "107 object names from lever_on on: {name, 0, number}"),
    ("icons", 0xE1C024, 12, 0, "90 icon names from icon_question on: {name, 0, number}"),
    ("batman_objects", 0xE1C7B0, 12, 0, "154 object names of another game, from joker_base on: {name, 0, 0}"),
)


def image():
    if not IMAGE.exists():
        sys.exit(f"exetables.py: no {IMAGE}: start the game, then python tools/re/exe.py dump")
    return IMAGE.read_bytes()


class Exe:
    """The image, and the exe on disk to compare it with (None when the game folder is not found)."""

    def __init__(self):
        self.b = image()
        self.disk, self.sections = None, []
        try:
            folder = next(Path("S:/SteamLibrary/steamapps/common").glob("LEGO*Pirates*"))
            self.disk = next(folder.glob("LEGOPirates.exe")).read_bytes()
        except (StopIteration, OSError):
            return
        pe = struct.unpack_from("<I", self.disk, 0x3C)[0]
        count, optional = struct.unpack_from("<H", self.disk, pe + 6)[0], struct.unpack_from("<H", self.disk, pe + 20)[0]
        for i in range(count):
            _, vsize, va, rsize, raw = struct.unpack_from("<8sIIII", self.disk, pe + 24 + optional + i * 40)
            self.sections.append((BASE + va, min(vsize, rsize), raw))

    def u32(self, a):
        return struct.unpack_from("<I", self.b, a - BASE)[0]

    def text(self, a, limit=120):
        """The text at an address, None when it is not one."""
        o = a - BASE
        if not 0x1000 <= o < len(self.b) - 4:
            return None
        m = re.match(rb"[ -~]{1,%d}\0" % limit, self.b[o:o + limit + 1])
        return m[0][:-1].decode("latin1") if m else None

    def against_disk(self, a, size):
        """How the image differs from the exe on disk over a range: '' when the file is not there, 'same',
        'not in the file' (memory the exe only reserves) or '<n> bytes differ[, <m> pointers out of the exe]'."""
        if self.disk is None:
            return ""
        for start, length, raw in self.sections:
            if start <= a and a + size <= start + length:
                mine, theirs = self.b[a - BASE:a - BASE + size], self.disk[raw + a - start:raw + a - start + size]
                if mine == theirs:
                    return "same"
                n = sum(x != y for x, y in zip(mine, theirs))
                out = sum(1 for o in range(0, size - 3, 4) if mine[o:o + 4] != theirs[o:o + 4]
                          and struct.unpack_from("<I", mine, o)[0] >= BASE + len(self.b))
                return f"{n} bytes differ" + (f", {out} pointers out of the exe" if out else "")
        return "not in the file"


def texts():
    """{label in upper case: English text} of stuff/text/text.csv."""
    import dat
    rows = csv.reader(io.StringIO(dat.load("stuff/text/text.csv").decode("utf-8", "replace")))
    return {r[0].upper(): r[3] for r in rows if len(r) > 3}


def hats(e, start):
    """The rows of a Red Hat list, up to the row without a definition: (row address, definition address, definition
    name, price, code, area, level, standalone, on, flags)."""
    out, a = [], start
    while e.u32(a):
        d = e.u32(a)
        price, code = struct.unpack_from("<i7s", e.b, a + 4 - BASE)
        area, level, alone, on = struct.unpack_from("<bhBB", e.b, a + 15 - BASE)
        flags = struct.unpack_from("<Q", e.b, d + 8 - BASE)[0]
        out.append((a, d, e.text(e.u32(d)), price, code.split(b"\0")[0].decode("latin1"), area, level, alone, on, flags))
        a += 24
    return out


def effect(flags):
    """What the bits of a definition do, for those read in the code."""
    out = [f"studs_x{m}" for bit, m in MULTIPLIERS.items() if flags & bit]
    return " ".join(out + [name for bit, name in BITS.items() if flags & bit])


def extras(e):
    """The definitions the engine knows: (index, address, name, flags), up to the row without a name."""
    out, a = [], EXTRAS
    while e.u32(a):
        out.append((len(out), a, e.text(e.u32(a)), struct.unpack_from("<Q", e.b, a + 8 - BASE)[0]))
        a += 16
    return out


def saved_names(e):
    """The variables the save keeps (vars.saved_names), in order: the Red Hats first, then the harbor's doors."""
    out, a = [], SAVED_NAMES
    while (t := e.text(e.u32(a))):
        out.append(t)
        a += 4
    return out


def alphabet(e):
    return e.b[ALPHABET - BASE:ALPHABET - BASE + 36].decode("latin1")


def roster_codes():
    """(character, code, line number) of every roster line that carries a code of six characters."""
    import dat
    out = []
    for n, line in enumerate(dat.load(ROSTER).decode("latin1").splitlines(), 1):
        line = re.split(r";|//", line)[0]
        name = re.match(r'\s*collect\s+"([^"]+)"', line, re.I)
        codes = re.findall(r'cheat_code\s+"([^"]*)"', line, re.I)
        if name and codes and len(codes[-1]) == 6:
            out.append((name[1], codes[-1], n))
    return out


def codes(e):
    """(code, kind, what it gives, where it is) of the codes the code screen can spell: six of its 36 characters.
    A Red Hat or a roster line whose code is `------` has none."""
    letters = alphabet(e)
    can = lambda c: len(c) == 6 and all(x in letters for x in c.upper())
    out = [(e.text(e.u32(a)), "special", what, f"exe {a:#x}") for a, what in SPECIAL_CODES]
    out += [(code, "red_hat", name, f"exe {a:#x}") for a, _, name, _, code, *_ in hats(e, HATS)]
    out += [(code, "character", name, f"{ROSTER}:{n}") for name, code, n in roster_codes()]
    return [(c.upper(), kind, what, where) for c, kind, what, where in out if can(c)]


def pickups(e):
    """The pickup kinds: (row address, name, letter, stud value, object at +4, object at +8, flags, two radii, a
    time, the function called when it is taken), and the numbers of the minikit, red hat and gold brick kinds."""
    rows, count = e.u32(PICKUPS), struct.unpack_from("<H", e.b, PICKUPS + 8 - BASE)[0]
    out = []
    for i in range(count):
        a = rows + i * 0x54
        flags, _, letter = struct.unpack_from("<IIB", e.b, a + 12 - BASE)
        r1, r2, time = struct.unpack_from("<3f", e.b, a + 0x20 - BASE)
        value = struct.unpack_from("<H", e.b, a + 0x3C - BASE)[0]
        out.append((a, e.text(e.u32(a)), chr(letter), value, e.text(e.u32(a + 4)) or "", e.text(e.u32(a + 8)) or "",
                    flags, r1, r2, time, e.u32(a + 0x34)))
    special = dict(zip(("minikit", "red_hat", "gold_brick"), (e.b[PICKUPS + o - BASE] for o in (0xB, 0xD, 0xF))))
    return out, special


def abilities(e):
    """(bit, name, address of the push) of the abilities registered at start: the calls to the function that adds a
    name to the character list, in order."""
    out = []
    for a in range(ABILITIES, ABILITIES + 0x80):
        if e.b[a - BASE] == 0xE8 and (a + 5 + struct.unpack_from("<i", e.b, a + 1 - BASE)[0]) & 0xFFFFFFFF == ABILITY_ADD:
            push = next(p for p in range(a - 5, a - 16, -1) if e.b[p - BASE] == 0x68 and e.text(e.u32(p + 1)))
            out.append((len(out), e.text(e.u32(push + 1)), push))
    return out


def words(e, start, size, column):
    """The names of a {.., name, ..} table, up to the first row whose name is not a text."""
    out, a = [], start
    while (t := e.text(e.u32(a + column))) and len(out) < 5000:
        out.append(t)
        a += size
    return out


def items(e):
    """One row per item_type block of the item file: (order, name, line, object, damage, kind words, flag words,
    number of animations and sounds named, the other words with their arguments)."""
    import dat
    kinds = {w.lower() for w in words(e, 0xBE2940, 16, 8)}
    flags = {w.lower() for w in words(e, 0xBE2C80, 16, 8)}
    out, cur, depth = [], None, 0
    for n, line in enumerate(dat.load(ITEMS).decode("latin1").splitlines(), 1):
        w = [x.strip('"') for x in re.findall(r'"[^"]*"|\S+', re.split(r";|//", line)[0])]
        if not w:
            continue
        low = w[0].lower()
        if low == "item_type":  # one brace of the file is never closed: a new item always starts a block
            depth = 0
            cur = {"name": w[1] if len(w) > 1 else "", "line": n, "obj": "", "damage": "", "kinds": [], "flags": [],
                   "acts": 0, "sfx": 0, "rest": []}
            out.append(cur)
        elif low == "{":
            depth += 1
        elif low == "}":
            depth -= 1
        elif cur is not None and depth == 1:
            if low in ("obj", "damage") and len(w) > 1 and not cur[low]:
                cur[low] = w[1]
            elif low in kinds:
                cur["kinds"].append(low)
            elif low in flags:
                cur["flags"].append(low)
            elif low.startswith("act_"):
                cur["acts"] += 1
            elif low.startswith("sfx_"):
                cur["sfx"] += 1
            elif low not in ("hold_locator", "putaway_locator"):
                cur["rest"].append(low + ("=" + ",".join(w[1:]) if len(w) > 1 else ""))
    return out


def text_ids(e):
    """(number, label, row address) of the two lists of texts the exe asks for by number: the engine's, then the
    game's."""
    out = []
    for start in (TEXT_IDS, TEXT_IDS_GAME):
        a = start
        while (t := e.text(e.u32(a + 4))) and e.u32(a) < 0x10000:
            out.append((e.u32(a), t, a))
            a += 8
    return out


def cell(e, v):
    """A word of a row, as text when it points to one, as an address when it points into the exe."""
    t = e.text(v, 80) if v >= BASE + 0x600000 else None
    return t if t is not None and len(t) > 1 else f"{v:#x}"


def write(folder, name, header, rows):
    lines = ["\t".join(header)] + ["\t".join(str(x) for x in r) for r in rows]
    (folder / name).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return len(rows)


def build(e):
    """{file: (header, rows)} and the rows of tables.tsv."""
    en, index, out = texts(), [], {}
    name = lambda label: en.get((label or "").upper(), "")

    def add(file, header, rows, address, size, count, source, layout):
        out[file] = (header, rows)
        index.append((file, "" if address is None else f"{address:#x}", size, len(rows) if count is None else count,
                      source, e.against_disk(address, size * (len(rows) if count is None else count))
                      if address is not None and size else "", layout))

    saved = saved_names(e)
    listed = {d: i for i, (_, d, *_r) in enumerate(hats(e, HATS))}
    for file, start in (("red_hats.tsv", HATS), ("red_hats_engine_default.tsv", HATS_ENGINE)):
        rows = []
        for i, (a, d, label, price, code, area, level, alone, on, flags) in enumerate(hats(e, start)):
            variable = next((s for s in saved if s.upper() == label.upper()), "") if start == HATS else ""
            rows.append((i, variable, label, name(label), price, code, f"{flags:#x}", effect(flags), area, level,
                         alone, on, f"{a:#x}", f"{d:#x}"))
        add(file, ("number", "save_variable", "definition", "name_en", "price", "code", "flags", "effect", "area",
                   "level", "standalone", "on", "row", "definition_row"), rows, start, 24, None, "exe",
            "{definition*, i32 price, char code[7], i8 area, i16 level, u8 standalone, u8 on, u8 order, 3 unused}")
    rows = [(i, label, name(label), f"{flags:#x}", effect(flags), listed.get(a, ""), f"{a:#x}")
            for i, a, label, flags in extras(e)]
    add("extras.tsv", ("index", "definition", "name_en", "flags", "effect", "red_hat", "row"), rows, EXTRAS, 16, None,
        "exe", "{char *name, char *text (filled at start), u64 flags}")
    add("cheat_codes.tsv", ("code", "kind", "gives", "where"), codes(e), None, 0, None,
        f"exe and {ROSTER}", "")
    kinds, special = pickups(e)
    rows = [(i, n, letter, value, o4, o8, f"{flags:#x}", f"{r1:g}", f"{r2:g}", f"{t:g}", f"{f:#x}",
             next((k for k, v in special.items() if v == i), ""), f"{a:#x}")
            for i, (a, n, letter, value, o4, o8, flags, r1, r2, t, f) in enumerate(kinds)]
    add("pickups.tsv", ("kind", "name", "letter", "studs", "text_4", "text_8", "flags", "float_20", "float_24",
                        "float_28", "taken_function", "special", "row"), rows, e.u32(PICKUPS), 0x54, None, "exe",
        "{char *name, char *, char *, u32 flags, .., u8 letter at +0x14, floats at +0x20, function at +0x34, u16 studs at +0x3c}")
    add("abilities.tsv", ("bit", "name", "registered_at"), [(i, n, f"{a:#x}") for i, n, a in abilities(e)],
        ABILITIES, 0, None, "exe (code)", "four calls of abilities.add, in order")
    rows = [(i, it["name"], it["line"], it["obj"], it["damage"], " ".join(it["kinds"]), " ".join(it["flags"]),
             it["acts"], it["sfx"], " ".join(it["rest"])) for i, it in enumerate(items(e))]
    add("items.tsv", ("order", "name", "line", "object", "damage", "kinds", "flags", "animations", "sounds", "other"),
        rows, None, 0, None, ITEMS, "")
    ids = text_ids(e)
    out["text_ids.tsv"] = (("number", "label", "text_en", "row"), [(n, t, name(t), f"{a:#x}") for n, t, a in ids])
    for start, what in ((TEXT_IDS, "engine"), (TEXT_IDS_GAME, "game")):
        n = sum(1 for _, _, a in ids if 0 <= a - start < 0x1000)
        index.append((f"text_ids.tsv ({what})", f"{start:#x}", 8, n, "exe", e.against_disk(start, 8 * n),
                      "{u32 number, char *label}"))
    rows = []
    for key, start, size, column, what in NAME_TABLES:
        names = words(e, start, size, column)
        for i, n in enumerate(names):
            a = start + i * size
            others = [cell(e, e.u32(a + o)) for o in range(0, size, 4) if o != column]
            rows.append((key, i, n, " ".join(others), f"{a:#x}"))
        index.append((f"name_tables.tsv ({key})", f"{start:#x}", size, len(names), "exe",
                      e.against_disk(start, size * len(names)), what))
    out["name_tables.tsv"] = (("table", "index", "name", "other_words", "row"), rows)
    index.append(("vars.saved_names (red_hats.tsv save_variable)", f"{SAVED_NAMES:#x}", 4, len(saved), "exe",
                  e.against_disk(SAVED_NAMES, 4 * len(saved)), "char *name"))
    sys.path.insert(0, str(ROOT / "tools/re"))
    import exe as image_tools  # the word tables it writes to docs/memory: only compared here
    for file, parts in image_tools.TABLES.items():
        for start, size, _ in parts:
            n = len(words(e, start, size, 0))
            index.append((f"docs/memory/{file}.tsv", f"{start:#x}", size, n, "exe", e.against_disk(start, size * n),
                          "{char *name, function, ..}"))
    out["tables.tsv"] = (("table", "address", "row_bytes", "rows", "source", "against_exe_on_disk", "layout"), index)
    return out


def table(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    return {file: write(folder, file, header, rows) for file, (header, rows) in build(Exe()).items()}


if __name__ == "__main__":
    guard.limit(gb=0.2)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) in (2, 3) and sys.argv[1] == "table":
        for file, n in table(sys.argv[2] if len(sys.argv) == 3 else ROOT / "extracted/exe").items():
            print(f"{file}: {n}")
    elif sys.argv[1:] == ["list"]:
        for row in build(Exe())["tables.tsv"][1]:
            print("\t".join(str(x) for x in row[:6]))
    else:
        sys.exit(__doc__)
