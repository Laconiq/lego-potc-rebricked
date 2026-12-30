"""Every text of the game in every language (stuff/text/text.csv), with where each is used, then the credits and the
list of forbidden words of the same folder. Notes: docs/texts.md.

    python tools/texts.py list [folder]      counts: rows, uses, unused, missing, per language, per font
    python tools/texts.py table <folder>     the seven tables below (extracted/texts)

The uses come from the archives (level, cutscene and builder text files, scripts), from the exe image when
build/exe_mem.bin exists (python tools/re/exe.py dump), and from three tables laid out by other tools next to
<folder>: ../characters/characters.tsv (tools/character_tables.py), ../gui/properties.tsv (tools/gui.py) and
../levels/gizmo_records.tsv (tools/level_tables.py). Run them first; a source that is not there is left out and said.

- texts.tsv            one row per row of text.csv: label, platform, type, whether the PC game can return it, how many
                       uses name it, its tags and printf formats, the languages where it is empty, identical to
                       English, or where tags or formats differ from English, then the text in the 16 variants
- text_uses.tsv        one row per place that names a label: kind, file, where, and what the game's lookup gives
                       (found with its row, or missing, another platform only, another type only, wrong case)
- text_languages.tsv   one row per variant: column, LanguageVal ids, the exe's language number, font, rows that are
                       empty or identical to English, characters needed and how many each text font lacks
- text_glyphs.tsv      one row per character a variant needs and a text font lacks
- text_tags.tsv        one row per [[tag]]: what the PC game makes of it, and how many texts carry it
- credits.tsv          one row per line of english_credits.txt and american_credits.txt: kind, what the line does
                       (a text, a label of text.csv, a colour, the duration), the text, the colour it is drawn in
- bad_words.tsv        one row per line of badwords.txt: the language of its section, the word the game keeps, the
                       words of the line it drops, and how the word is matched
"""
import collections
import csv
import io
import json
import re
import struct
import sys
from pathlib import Path

import guard

ROOT = Path(__file__).resolve().parent.parent
FILE = "stuff/text/text.csv"
# Language columns of the file, in file order, as the locale keys of tools/guides.json.
COLUMN = {"ENGLISH": "en", "AMERICAN": "en-us", "FRENCH": "fr", "GERMAN": "de", "SPANISH": "es", "ITALIAN": "it",
          "DANISH": "da", "RUSSIAN": "ru", "CZECH": "cs", "POLISH": "pl", "FRENCH CANADIAN": "fr-ca",
          "LA SPANISH": "es-la", "SWEDISH": "sv", "NORWEGIAN": "nb", "BRAZILIAN": "pt-br", "DUTCH": "nl"}
# The exe's language number of each column (the switch at 0x471940, docs/texts.md).
EXE_LANGUAGE = {"ENGLISH": 2, "AMERICAN": 3, "GERMAN": 4, "FRENCH": 5, "SPANISH": 6, "ITALIAN": 7, "DUTCH": 8,
                "DANISH": 10, "NORWEGIAN": 11, "SWEDISH": 12, "CZECH": 15, "POLISH": 16, "RUSSIAN": 17,
                "BRAZILIAN": 18, "FRENCH CANADIAN": 21, "LA SPANISH": 22}
# The font the exe's language table (0xbf7f94) names for a language; the archives hold font and font_rus only.
EXE_FONT = {"ru": "font_rus", "cs": "font_cze", "pl": "font_pol"}
FONTS = {"font": "gui/font/font_nxg.ft2", "font_rus": "gui/font/font_rus_nxg.ft2"}
BASE = {"en-us": "en", "fr-ca": "fr", "es-la": "es"}
PLATFORM = "PC"  # what the PC game sets with 0x46b3a0 before its first lookup (0x5a6dbc)
# Words of a [[tag]] the key code knows (0x534860) and the pad button number each gives.
PAD_WORDS = {"padup": 8, "padright": 9, "paddown": 10, "padleft": 11, "triangle": 12, "circle": 13, "cross": 14,
             "square": 15, "l1": 16, "l2": 17, "r1": 18, "r2": 19, "l3": 20, "r3": 21, "select": 22, "start": 23,
             "back": 13, "accept": 14}
# Words this game turns into one of the above first (0x9554f0).
ACTION_WORDS = {"tag": "triangle", "special": "circle", "action": "square", "jump": "cross", "toggleleft": "l1",
                "toggleright": "r1"}
TAG = re.compile(r"\[\[+([^\]]*)\]*")
FORMAT = re.compile(r"%(?:%|[-0-9.]*[A-Za-z])")
FIND = 0x4738F0  # text.find
NUMBERED = ((0xE177C0, 211), (0xC0E058, 77))  # text.ids, text.ids_game: rows {u32 number, char *label}
EXE = "LEGOPirates.exe"
CREDITS = ("stuff/text/english_credits.txt", "stuff/text/american_credits.txt")
CREDITS_READ = CREDITS[0]  # the only one this game opens (0xa0576e)
# The kinds of a credits line, in the order of the exe's table (0xe39608), which is the number kept in the entry.
CREDIT_KINDS = ("heading", "company", "title", "name", "credit", "thanks")
CREDIT_COLOUR = (255, 255, 255, 128)  # of every kind before a `colour` line (the table's +0xc, read in the image)
CREDIT_DURATION = 120.0  # before a `duration` line (0xa7451c)
CREDIT_ENTRIES = 1000  # the lines the game keeps (0xa05b2e)
# First words of a credits line that are a condition (0xa05835): the line is dropped, or goes on with the next word.
CREDIT_DROPPED = ("360_only", "ps2_only", "ps3_only", "wii_only")
CREDIT_KEPT = ("pc_only", "bink")
CREDIT_LANGUAGE = {"english_only": 2, "american_only": 3, "french_only": 5, "german_only": 4, "italian_only": 7,
                   "spanish_only": 6, "danish_only": 10}
BAD_WORDS = "stuff/text/badwords.txt"
BAD_WORD_WHOLE = 4  # a word of fewer characters is matched as a whole word only (0x48590e)
BOM = b"\xef\xbb\xbf"  # the reader tests for it when it opens a text file (0x45923b)
USE_KINDS = ("character_sheet", "area", "level", "film", "cutscene_tag", "cutscene_subtitle", "script_hint",
             "hint_gizmo", "builder_piece", "interface", "exe_find", "exe_number", "exe_code", "exe_data")


# ---------------------------------------------------------------------------------------------- the file

def game_lines(data):
    """The lines of a text file as the game's line reader gives them (0x458e90): outside quotes a `;` starts a
    comment and a line break ends the line; inside quotes a line break becomes the two characters `\\n`. Lines
    without anything but blanks are skipped."""
    out, i, n = [], 0, len(data)

    def char():
        nonlocal i
        c = data[i] if i < n else 0
        i += 1
        return c

    def skip():
        c = char()
        while c not in (0, 10, 13):
            c = char()
        if c == 13:
            char()

    while i < n:
        line, quoted, content = bytearray(), False, False
        while True:
            c = char()
            if c == 0:
                break
            if c in (10, 13):
                if c == 13:
                    char()
                if quoted:
                    line += b"\\n"
                elif line and content:
                    break
                else:
                    content = False
            elif c == 0x3B and not quoted:
                skip()
                if line and content:
                    break
                line, content = bytearray(), False
            else:
                if c == 0x22:
                    quoted = not quoted
                if c not in (9, 0x20):
                    content = True
                line.append(c)
        if line:
            out.append(bytes(line))
    return out


def game_words(line):
    """The words of a line as the game's word reader gives them (0x455ea0): tab, space and comma separate them
    outside quotes, the quotes are dropped, nothing escapes a quote, and an empty pair of quotes is one space."""
    out, word, quoted, started = [], bytearray(), False, False
    for c in line:
        if c in (9, 0x20, 0x2C) and not quoted:
            if started:
                out.append(bytes(word))
                word, started = bytearray(), False
        elif c == 0x22:
            if quoted and not word:
                word += b" "
            quoted, started = not quoted, True
        else:
            word.append(c)
            started = True
    if started:
        out.append(bytes(word))
    return out


def game_rows(data):
    """(header words, rows) as the game's loader reads the file (0x484c90): the header is the first line that names
    LABEL, PLATFORM, TYPE and a language; a row needs a label and the language's cell."""
    lines = [[w.decode("utf-8") for w in game_words(line)] for line in game_lines(data)]
    head = next(i for i, w in enumerate(lines) if {"LABEL", "PLATFORM", "TYPE", "ENGLISH"} <= {x.upper() for x in w})
    width = len(lines[head])
    return lines[head], [w for w in lines[head + 1:] if len(w) == width]


def rows(data=None):
    """(header, rows) of the file with Python's csv reader: each row is the list of its 19 cells, line breaks inside
    a cell written `\\n` as the game holds them. Rows of another width (blank lines, the closing mark) are left
    out: the game drops them too, they have no cell in the language's column."""
    if data is None:
        import dat
        data = dat.load(FILE)
    table = list(csv.reader(io.StringIO(data.decode("utf-8"), newline="")))
    head = table[0]
    return head, [[re.sub(r"\r\n|\r|\n", r"\\n", c) for c in r] for r in table[1:] if len(r) == len(head)]


def bucket(label):
    """The loader's hash of a label (0x46b330): the sum of its characters 1, 4, 7 and 10, modulo 100. It is taken
    on the label as written, while the comparison ignores case."""
    b = label.encode("latin1", "replace")
    return sum(b[i] for i in (0, 3, 6, 9) if i < len(b)) % 100


def same(a, b):
    """The game's comparison (0x473770): a to z folded to upper case, and the bytes from 0xe0 up."""
    return a.upper() == b.upper()


class Texts:
    def __init__(self, data=None):
        self.head, self.rows = rows(data)
        self.languages = [c for c in self.head[3:]]
        unknown = [c for c in self.languages if c not in COLUMN]
        if unknown or self.head[:3] != ["LABEL", "PLATFORM", "TYPE"]:
            raise ValueError(f"text.csv: unexpected header {self.head}")
        self.by_label = collections.defaultdict(list)  # upper-case label -> row indexes, in file order
        for i, r in enumerate(self.rows):
            self.by_label[r[0].upper()].append(i)

    def find(self, label, kind=None):
        """(status, row index) of what text.find (0x4738f0) returns on PC for a label, limited to the rows of TYPE
        `kind` when given: the last PC row of the file, else the first row without a platform (`All`, `None`).
        Status: found, missing, other_platform, other_type, wrong_case."""
        named = self.by_label.get(label.upper(), [])
        if not named:
            return "missing", None
        chain = [i for i in reversed(named) if bucket(self.rows[i][0]) == bucket(label)]
        if not chain:
            return "wrong_case", None
        typed = [i for i in chain if kind is None or same(self.rows[i][2], kind)]
        if not typed:
            return "other_type", None
        best = None
        for i in typed:
            platform = self.rows[i][1]
            common = same(platform, "All") or same(platform, "none")
            if not common and not same(platform, PLATFORM):
                continue
            best = i
            if not common:
                break
        return ("found", best) if best is not None else ("other_platform", None)


def tags(text):
    return [m.lower() for m in TAG.findall(text)]


def tag_kind(word):
    if word in PAD_WORDS:
        return f"pad button {PAD_WORDS[word]}"
    if word in ACTION_WORDS:
        return f"action, drawn as {ACTION_WORDS[word]}"
    if word == "logo":
        return "logo"
    return "unknown on PC"


# ---------------------------------------------------------------------------------------------- the uses

def tsv(path):
    lines = [line.rstrip("\r") for line in Path(path).read_bytes().decode("utf-8").split("\n")]
    head = lines[0].split("\t")
    return [dict(zip(head, line.split("\t"))) for line in lines[1:] if line]


def file_uses():
    """(kind, label, file, where, type the lookup is limited to) from the text files and scripts of the archives."""
    import dat
    out = []

    def lines(k):
        for n, line in enumerate(dat.load(k).decode("latin1").splitlines(), 1):
            line = re.split(r";|//", line)[0]
            if line.strip():
                yield n, line

    for k, kind in (("levels/areas.txt", "area"), ("levels/levels.txt", "level"), ("levels/episodes.txt", "film")):
        if k in dat.A:
            for n, line in lines(k):
                m = re.match(r'\s*(name|name_char|text_char)\s+"?([^"\s]+)', line, re.I)
                if m:
                    out.append((kind, m[2], k, f"line {n}: {m[1].lower()}", None))
    for k in sorted(dat.A):
        if k.startswith("cut/") and k.endswith(".txt"):
            for n, line in lines(k):
                for word, label in re.findall(r'\b(name_tag|text_char)\s+"?([^"\s]+)', line, re.I):
                    kind = "cutscene_tag" if word.lower() == "name_tag" else "cutscene_subtitle"
                    out.append((kind, label, k, f"line {n}: {word.lower()}", None))
        elif k.startswith("levels/builder/") and k.endswith(".txt"):
            for n, line in lines(k):
                if re.match(r"\s*giz\s", line, re.I):
                    for word, label in re.findall(r'\b(name|hint)\s+"?([^"\s]+)', line, re.I):
                        out.append(("builder_piece", label, k, f"line {n}: {word.lower()}", None))
        elif k.endswith(".scp"):
            for n, line in lines(k):
                m = re.match(r'\s*(SetHint\w*)\s+"name=([^"]+)"', line, re.I)
                if m:
                    out.append(("script_hint", m[2], k, f"line {n}: {m[1]}", None))
    return out


def table_uses(folder):
    """The uses read from the tables of the other tools, and the notes on those that are not there."""
    out, notes = [], []
    parent = Path(folder).resolve().parent
    path = parent / "characters/characters.tsv"
    if path.exists():
        for r in tsv(path):
            if r.get("name_label"):
                out.append(("character_sheet", r["name_label"], r.get("sheet", "").replace("\\", "/").lower(),
                            f"character {r['number']} {r['name']}: name", "Char"))
    else:
        notes.append(f"no {path}: the character sheets are left out (python -B tools/character_tables.py table)")
    path = parent / "gui/properties.tsv"
    if path.exists():
        for r in tsv(path):
            if (r["kind"], r["property"]) in (("text", "Text"), ("MenuEntry", "String")) and r["value"]:
                out.append(("interface", r["value"], r["file"], f"line {r['line']}: {r['kind']} {r['name']}", None))
    else:
        notes.append(f"no {path}: the interface pages are left out (python -B tools/gui.py table)")
    path = parent / "levels/gizmo_records.tsv"
    if path.exists():
        for r in tsv(path):
            if r["type"] == "GizHint":
                fields = json.loads(r["fields"])
                for key in ("hint_text?", "hint_type"):
                    if fields.get(key) and fields[key] != "DEFAULT":
                        out.append(("hint_gizmo", fields[key], r["file"], f"{r['name']}: {key}", None))
    else:
        notes.append(f"no {path}: the hint gizmos are left out (python -B tools/level_tables.py table)")
    return out, notes


def exe_uses(labels):
    """The uses in the exe image.
    `exe_find`: the string pushed last before a call of text.find (read in the code), label or not.
    `exe_number`: a row of the two tables of numbered texts (0xe177c0, 0xc0e058), which the code asks by number.
    `exe_code`, `exe_data`: any other string that is a label, named by code or by a pointer in the data: a string
    match, not a traced lookup."""
    sys.path.insert(0, str(ROOT / "tools/re"))
    import exe
    if not exe.IMAGE.exists():
        return [], [f"no {exe.IMAGE}: the exe is left out (python tools/re/exe.py dump, with the game running)"]
    b = exe.IMAGE.read_bytes()
    base, code_end = exe.BASE, exe.CODE_END - exe.BASE

    def string(va):
        m = re.match(rb"[ -~]{1,80}\0", b[va - base:va - base + 90]) if code_end <= va - base < len(b) - 90 else None
        return m[0][:-1].decode("latin1") if m else None

    out, direct, numbered = [], set(), set()
    for m in re.finditer(rb"\xe8(?=(.{4}))", b[:code_end], re.S):
        if (base + m.start() + 5 + struct.unpack("<i", m[1])[0]) & 0xFFFFFFFF != FIND:
            continue
        for o in range(m.start() - 5, m.start() - 17, -1):  # the nearest push of a string before the call
            label = string(struct.unpack_from("<I", b, o + 1)[0]) if b[o] == 0x68 else None
            if label and re.fullmatch(r"[\w-]{2,}", label):
                direct.add(o + 1)
                out.append(("exe_find", label, EXE, f"0x{base + o:x}", None))
                break
    for table, count in NUMBERED:
        for i in range(count):
            number, va = struct.unpack_from("<II", b, table - base + 8 * i)
            label = string(va) if number > 6 else None  # 1 to 6 are messages, not labels
            if label:
                numbered.add(table - base + 8 * i + 4)
                out.append(("exe_number", label, EXE, f"text number {number} (0x{table + 8 * i:x})", None))
    strings = {}
    for m in re.finditer(rb"(?<=\0)[ -~]{2,80}\0", b[code_end:]):
        s = m[0][:-1].decode("latin1")
        if s.upper() in labels:
            strings[base + code_end + m.start()] = s
    wanted = {struct.pack("<I", va): va for va in strings}
    for m in re.finditer(b"|".join(re.escape(p) for p in wanted), b):
        o, va = m.start(), wanted[m[0]]
        if o not in direct and o not in numbered:
            out.append(("exe_code" if o < code_end else "exe_data", strings[va], EXE,
                        f"0x{base + o:x}: string at 0x{va:x}", None))
    return out, []


def uses(texts, folder):
    """Rows of text_uses.tsv: (label, kind, file, where, type, status, row), and the notes."""
    found, notes = table_uses(folder)
    found = file_uses() + found
    more, n = exe_uses(set(texts.by_label))
    notes += n
    out = []
    for kind, label, file, where, limit in found + more:
        status, row = texts.find(label, limit)
        if kind == "interface" and status == "missing":
            # the Text of a page is a label when one matches, else the text itself: only what is written like a
            # label counts as a missing one
            if not re.fullmatch(r"[A-Z0-9]+(_[A-Z0-9]+)+", label):
                continue
        if kind in ("exe_code", "exe_data") and status == "wrong_case":
            continue  # a word of the exe that only looks like a label ("Start", "Back"): the lookup would miss it
        out.append((label, kind, file, where, limit or "", status, "" if row is None else row + 1))
    return out, notes


# ---------------------------------------------------------------------------------------------- the tables

def glyphs():
    """{font: the characters it has} of the two text fonts."""
    import dat
    import ft2
    return {name: set(ft2.Font(dat.load(k)).chars) for name, k in FONTS.items() if k in dat.A}


def needed(text):
    """The characters a text asks a font for: tags and the `\\n` of a line break left out, spaces too."""
    return set(TAG.sub("", text).replace("\\n", "")) - {" "}


def collect(folder):
    texts = Texts()
    used, notes = uses(texts, folder)
    named = collections.Counter(u[0].upper() for u in used)
    returned = collections.Counter(u[6] for u in used if u[6] != "")
    cols = [COLUMN[c] for c in texts.languages]
    english = texts.head.index("ENGLISH")
    table = []
    for i, r in enumerate(texts.rows):
        cells = dict(zip(cols, r[3:]))
        status, row = texts.find(r[0])
        if row == i:
            on_pc = "yes"
        elif texts.find(r[0], r[2])[1] == i:
            on_pc = "by type"
        elif same(r[1], "All") or same(r[1], "none") or same(r[1], PLATFORM):
            on_pc = "no: another row of the label comes first" if status == "found" else f"no: {status}"
        else:
            on_pc = "no: other platform"
        if returned[i + 1]:
            use = "yes"
        elif not named[r[0].upper()]:
            use = "no: nothing names the label"
        else:
            use = "no: no use gets this row"
        en = r[english]
        table.append({
            "row": i + 1, "label": r[0], "platform": r[1], "type": r[2], "on_pc": on_pc, "used": use,
            "uses": named[r[0].upper()], "tags": " ".join(sorted(set(tags(en)))),
            "formats": " ".join(FORMAT.findall(en)),
            "empty_in": " ".join(c for c in cols if not cells[c].strip()),
            "same_as_english_in": " ".join(c for c in cols if c != "en" and en.strip() and cells[c] == en),
            "tags_differ_in": " ".join(c for c in cols if cells[c].strip() and sorted(tags(cells[c])) != sorted(tags(en))),
            "formats_differ_in": " ".join(c for c in cols if cells[c].strip()
                                          and sorted(FORMAT.findall(cells[c])) != sorted(FORMAT.findall(en))),
            **cells})
    return texts, table, used, notes


def language_rows(texts, table, fonts):
    """(text_languages rows, text_glyphs rows)."""
    guides = json.loads((ROOT / "tools/guides.json").read_text(encoding="utf-8"))
    langs, lacking = [], []
    for column in texts.languages:
        code = COLUMN[column]
        chars = collections.defaultdict(list)  # character -> rows that need it
        for r in table:
            for ch in needed(r[code]):
                chars[ch].append(r)
        missing = {}
        for font, have in fonts.items():
            missing[font] = sorted(ch for ch in chars if ord(ch) not in have)
            for ch in missing[font]:
                needing = chars[ch]
                lacking.append((code, font, f"U+{ord(ch):04X}", ch if ch.isprintable() else "", len(needing),
                                sum(r["on_pc"] in ("yes", "by type") for r in needing),
                                sum(r["used"] == "yes" for r in needing), needing[0]["label"]))
        base = BASE.get(code)
        exe_font = EXE_FONT.get(code, "font")
        on_pc = [r for r in table if r["on_pc"] in ("yes", "by type")]
        shown = [r for r in table if r["used"] == "yes"]
        empty = lambda rows: sum(code in r["empty_in"].split() for r in rows)  # noqa: E731
        english = lambda rows: sum(code in r["same_as_english_in"].split() and r["type"] != "Char" for r in rows)  # noqa: E731
        langs.append({
            "variant": code, "column": column, "name": guides.get(code, {}).get("name", ""),
            "language_ids": " ".join(map(str, guides.get(code, {}).get("ids", []))),
            "exe_language": EXE_LANGUAGE[column], "exe_font": exe_font,
            "font_in_archives": "yes" if exe_font in fonts else "no", "rows": len(table),
            "empty": empty(table), "empty_on_pc": empty(on_pc), "empty_used": empty(shown),
            "same_as_english": sum(code in r["same_as_english_in"].split() for r in table),
            "same_as_english_not_names": english(table), "same_as_english_not_names_used": english(shown),
            "same_as_base_language": sum(r[code] == r[base] for r in table) if base else "",
            "tags_differ": sum(code in r["tags_differ_in"].split() for r in table),
            "formats_differ": sum(code in r["formats_differ_in"].split() for r in table),
            "characters": len(chars),
            **{f"lacking_in_{f}": len(missing[f]) if f in fonts else "" for f in FONTS},
            **{f"lacking_in_{f}_used": sum(any(ch in needed(r[code]) for r in shown) for ch in missing[f])
               if f in fonts else "" for f in FONTS}})
    return langs, lacking


def tag_rows(texts, table):
    cols = [COLUMN[c] for c in texts.languages]
    seen = collections.defaultdict(lambda: [0, 0, 0, set(), ""])
    for r in table:
        for code in cols:
            for word in set(tags(r[code])):
                s = seen[word]
                s[0] += 1
                s[1] += r["on_pc"] in ("yes", "by type")
                s[2] += r["used"] == "yes"
                s[3].add(code)
                s[4] = s[4] or r["label"]
    return [(f"[[{w}]]", tag_kind(w), s[0], s[1], s[2], " ".join(c for c in cols if c in s[3]), s[4])
            for w, s in sorted(seen.items())]


# ---------------------------------------------------------------------------------------------- credits, bad words

def credit_byte(word, scale):
    """A colour number as the game keeps it (0xa052b0): a float held between 0 and 1, times 255 (128 for the
    fourth), cut to a whole number."""
    try:
        value = struct.unpack("<f", struct.pack("<f", float(word)))[0]
    except (ValueError, OverflowError):
        value = 0.0
    return int(min(max(value, 0.0), 1.0) * scale)


def credit_rows(texts, language=2):
    """Rows of credits.tsv, each file read as the game's loader does (0xa05700) for a language number of the exe
    (2: English): (file, opened by the game, order, condition, kind, what, text, shown, colour, scale, entry)."""
    import dat
    out = []
    for file in CREDITS:
        colours = {k: list(CREDIT_COLOUR) for k in CREDIT_KINDS}
        scales, duration, entries = {}, CREDIT_DURATION, 0
        opened = "yes" if file == CREDITS_READ else "no"
        for order, line in enumerate(game_lines(dat.load(file).removeprefix(BOM)), 1):
            words = [w.decode("utf-8") for w in game_words(line)]
            row = {"file": file, "opened": opened, "order": order, "condition": "", "kind": words[0].lower(),
                   "what": "", "text": " ".join(words[1:]), "shown": "", "colour": "", "scale": "", "entry": ""}
            out.append(row)
            first = words[0].lower()
            if first in CREDIT_DROPPED or first in CREDIT_LANGUAGE and CREDIT_LANGUAGE[first] != language:
                row.update(condition=first, kind="", what="dropped: " + first)
                continue
            if first in CREDIT_KEPT or first in CREDIT_LANGUAGE:
                words = words[1:]
                row.update(condition=first, kind=words[0].lower() if words else "", text=" ".join(words[1:]))
            if not words:
                row["what"] = "dropped: no word"
            elif words[0].lower() == "duration":
                try:
                    value = float(words[1])
                except (IndexError, ValueError):
                    value = 0.0
                if duration != CREDIT_DURATION:
                    row["what"] = "dropped: the duration is set already"
                elif value <= 0:
                    row["what"] = "dropped: no value above 0"
                else:
                    duration, row["what"] = value, "duration"
            elif words[0].lower() not in CREDIT_KINDS:
                row["what"] = "dropped: unknown word"
            elif len(words) < 2:
                row["what"] = "dropped: no text"
            elif words[1].lower() == "colour":
                kind = words[0].lower()
                for i, word in enumerate(words[2:6]):
                    colours[kind][i] = credit_byte(word, 128 if i == 3 else 255)
                row.update(what="colour", colour="%02x%02x%02x%02x" % tuple(colours[kind]))
            elif words[1].lower() == "scale":
                kind = words[0].lower()
                try:
                    scales[kind] = abs(float(words[2]))
                    row.update(what="scale", scale=scales[kind])
                except (IndexError, ValueError):
                    row["what"] = "dropped: no value"
            elif entries >= CREDIT_ENTRIES:
                row["what"] = f"dropped: more than {CREDIT_ENTRIES} lines"
            else:
                kind = words[0].lower()
                entries += 1
                row.update(what="text", text=words[1], shown=words[1], entry=entries, scale=scales.get(kind, ""),
                           colour="%02x%02x%02x%02x" % tuple(colours[kind]))
                if words[1].lower() == "tagname" and len(words) > 2:
                    status, found = texts.find(words[2], "Credit")
                    shown = texts.rows[found][texts.head.index("ENGLISH")] if found is not None else " "
                    row.update(what="label" if found is not None else f"label, {status}", text=words[2], shown=shown)
    return out


def bad_word_rows():
    """(rows of bad_words.tsv, lines the game's reader gives). A row: (language, order, word, dropped, match). The
    language is the one a comment names above the section (`; Italian`); the game does not read it."""
    import dat
    data = dat.load(BAD_WORDS).removeprefix(BOM)
    out, language = [], ""
    for line in data.split(b"\n"):
        text, _, comment = line.partition(b";")
        if comment.strip().decode("utf-8", "replace").upper() in COLUMN:
            language = COLUMN[comment.strip().decode("utf-8").upper()]
        words = [w.decode("utf-8") for w in game_words(text.rstrip(b"\r"))]
        if words:
            match = "whole word" if len(words[0]) < BAD_WORD_WHOLE else "anywhere"
            out.append((language, len(out) + 1, words[0], " ".join(words[1:]), match))
    return out, len(game_lines(data))


def write(path, head, body):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(head) + "\n")
        for r in body:
            f.write("\t".join(str(x).replace("\t", " ").replace("\r", "").replace("\n", "\\n") for x in r) + "\n")
    return f"{Path(path).name}: {len(body)} rows"


def summary(texts, table, used, langs, lacking, fonts):
    lines = [f"{len(table)} texts, {len(texts.by_label)} labels, {len(texts.languages)} variants"]
    import dat
    head, game = game_rows(dat.load(FILE))
    agree = head == texts.head and len(game) == len(texts.rows) and all(
        [c or " " for c in a] == b for a, b in zip(texts.rows, game))
    lines.append("the game's own reader gives the same rows" if agree else "DIFFERENT from the game's own reader")
    on_pc = collections.Counter(r["on_pc"] for r in table)
    lines.append("returned on PC: " + ", ".join(f"{k} {v}" for k, v in sorted(on_pc.items())))
    use = collections.Counter(r["used"] for r in table)
    lines.append("used: " + ", ".join(f"{k} {v}" for k, v in sorted(use.items())))
    kinds = collections.Counter(u[1] for u in used)
    lines.append(f"{len(used)} uses: " + ", ".join(f"{k} {kinds[k]}" for k in USE_KINDS if kinds[k]))
    status = collections.Counter(u[5] for u in used)
    lines.append("lookups: " + ", ".join(f"{k} {v}" for k, v in sorted(status.items())))
    for kind in USE_KINDS:
        bad = sorted({(u[0], u[5]) for u in used if u[5] != "found" and u[1] == kind})
        if bad:
            shown = ", ".join(f"{a} ({b})" for a, b in bad[:40]) + (", ..." if len(bad) > 40 else "")
            lines.append(f"{kind}: {len(bad)} labels named and not returned: {shown}")
    lines.append("per variant: cells empty (all rows, rows the PC can return, rows used), cells identical to English "
                 "outside the names of characters (all, used), characters a text font lacks (all, used)")
    lines.append(f"{'variant':8}{'empty':>14}{'= English':>12}" + "".join(f"{f:>12}" for f in FONTS if f in fonts))
    for g in langs:
        lines.append(f"{g['variant']:8}{g['empty']:>6}{g['empty_on_pc']:>4}{g['empty_used']:>4}"
                     f"{g['same_as_english_not_names']:>8}{g['same_as_english_not_names_used']:>4}"
                     + "".join(f"{g['lacking_in_' + f]:>8}{g['lacking_in_' + f + '_used']:>4}" for f in FONTS if f in fonts))
    return lines


def other_summary(credits, words, lines):
    out = []
    for file in CREDITS:
        mine = [r for r in credits if r["file"] == file]
        what = collections.Counter(r["what"] if r["what"] != "text" else r["kind"] for r in mine)
        out.append(f"{file}: {len(mine)} lines, {sum(r['entry'] != '' for r in mine)} entries: "
                   + ", ".join(f"{k} {v}" for k, v in sorted(what.items())))
    per = collections.Counter(w[0] or "none" for w in words)
    out.append(f"{BAD_WORDS}: {len(words)} words"
               + ("" if len(words) == lines else f" (DIFFERENT from the game's reader: {lines} lines)") + ": "
               + ", ".join(f"{k} {v}" for k, v in per.items())
               + f"; {len({w[2].lower() for w in words})} different, {sum(bool(w[3]) for w in words)} lines with "
               f"words dropped, {sum(w[4] == 'whole word' for w in words)} matched as whole words only")
    return out


def build(folder):
    texts, table, used, notes = collect(folder)
    fonts = glyphs()
    langs, lacking = language_rows(texts, table, fonts)
    return texts, table, used, notes, fonts, langs, lacking


def table(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    texts, rows_, used, notes, fonts, langs, lacking = build(out)
    cols = [COLUMN[c] for c in texts.languages]
    head = ["row", "label", "platform", "type", "on_pc", "used", "uses", "tags", "formats", "empty_in",
            "same_as_english_in", "tags_differ_in", "formats_differ_in"] + cols
    done = [write(out / "texts.tsv", head, [[r[c] for c in head] for r in rows_]),
            write(out / "text_uses.tsv", ("label", "kind", "file", "where", "type", "status", "row"),
                  sorted(used, key=lambda u: (u[0].upper(), USE_KINDS.index(u[1]), u[2], u[3]))),
            write(out / "text_languages.tsv", list(langs[0]), [list(g.values()) for g in langs]),
            write(out / "text_glyphs.tsv",
                  ("variant", "font", "character", "text", "rows", "rows_on_pc", "rows_used", "first_label"), lacking),
            write(out / "text_tags.tsv",
                  ("tag", "on_pc", "cells", "cells_on_pc", "cells_used", "variants", "first_label"),
                  tag_rows(texts, rows_))]
    credits = credit_rows(texts)
    words, lines = bad_word_rows()
    done += [write(out / "credits.tsv", list(credits[0]), [list(r.values()) for r in credits]),
             write(out / "bad_words.tsv", ("language", "order", "word", "dropped", "match"), words)]
    return "\n".join(done + summary(texts, rows_, used, langs, lacking, fonts) + other_summary(credits, words, lines)
                     + notes)


def listing(folder):
    texts, rows_, used, notes, fonts, langs, lacking = build(folder)
    words, lines = bad_word_rows()
    return "\n".join(summary(texts, rows_, used, langs, lacking, fonts)
                     + other_summary(credit_rows(texts), words, lines) + notes)


if __name__ == "__main__":
    guard.limit()
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "table" and len(sys.argv) == 3:
        print(table(sys.argv[2]))
    elif cmd == "list" and len(sys.argv) <= 3:
        print(listing(sys.argv[2] if len(sys.argv) == 3 else "extracted/texts"))
    else:
        sys.exit(__doc__)
