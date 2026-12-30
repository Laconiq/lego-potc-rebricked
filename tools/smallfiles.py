"""The small files nothing else reads, as tables. Notes: docs/small-files.md.

    python tools/smallfiles.py table <folder>

- frame_budgets.tsv: the studio's frame budget sheet (levels/frameanalyser.csv), one row per level and discipline;
- texture_scripts.tsv: the texture animation scripts (stuff/ats/*.ats), one row per line of each;
- opened_files.tsv: the files the studio's own runs opened (nufilestat-opened*.txt), and whether the PC archives
  hold each.
"""
import csv
import io
import re
import sys
from pathlib import Path

import guard

import dat

BUDGET = "levels/frameanalyser.csv"
SCRIPTS = ("stuff/ats/coin.ats", "stuff/ats/coin_pause.ats")
OPENED = ("nufilestat-opened.txt", "nufilestat-opened_manual.txt", "nufilestat-opened_pakfilecontents.txt",
          "nufilestat-opened_qagen.txt")
# the words the game's parser knows (the exe's table at 0xd1bc78), in its order
WORDS = ("scriptmask", "tex", "texr", "texadj", "texadjr", "wait", "rate", "on", "off", "label", "goto", "btex",
         "gosub", "ret", "repeat", "repend", "untiltex", "end", "scriptname", "xdef", "xref")


def budgets():
    """(level, discipline, responsible, milliseconds, triangles, draw calls, and the same three for the Wii). A row
    without a level belongs to the level above it; "*" is the whole game's budget."""
    level, out = "", []
    for row in list(csv.reader(io.StringIO(dat.load(BUDGET).decode("latin1"))))[1:]:
        if not any(x.strip() for x in row):
            continue
        row = [x.strip() for x in row] + [""] * 9
        level = row[0] or level
        out.append((level, *row[1:9]))
    return out


def script(text):
    """The lines of a texture script: (line number, label, word, arguments), comments (after ";") left out."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.split(";")[0].strip()
        if not line:
            continue
        label = ""
        m = re.match(r"(\w+):\s*(.*)", line)
        if m:
            label, line = m.group(1), m.group(2)
        words = re.split(r"[\s,=]+", line.strip()) if line.strip() else [""]
        out.append((n, label, words[0], " ".join(w.strip('"') for w in words[1:] if w)))
    return out


def opened():
    """{path: [the lists that name it]} of the nufilestat lists, paths in lower case with forward slashes."""
    out = {}
    for name in OPENED:
        for line in dat.load(name).decode("latin1").splitlines():
            path = line.strip().replace("\\", "/").lower()
            if path and path != "__disc__":
                out.setdefault(path, []).append(name[len("nufilestat-opened"):-4].lstrip("_") or "main")
    return out


def table(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rows = ["level\tdiscipline\tresponsible\tmilliseconds\ttriangles\tdraw_calls\twii_milliseconds\twii_triangles"
            "\twii_draw_calls"] + ["\t".join(r) for r in budgets()]
    (folder / "frame_budgets.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    lines = ["script\tline\tlabel\tword\targuments\tknown_word"]
    for path in SCRIPTS:
        for n, label, word, args in script(dat.load(path).decode("latin1")):
            lines.append(f"{path}\t{n}\t{label}\t{word}\t{args}\t{int(word.lower() in WORDS) if word else ''}")
    (folder / "texture_scripts.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    have = {k.lower() for k in dat.A}
    names = opened()
    out = ["path\tlists\tin_pc_archives"]
    for path in sorted(names):
        out.append(f"{path}\t{','.join(names[path])}\t{int(path in have)}")
    (folder / "opened_files.tsv").write_text("\n".join(out) + "\n", encoding="utf-8")
    return len(rows) - 1, len(lines) - 1, len(out) - 1


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) == 3 and sys.argv[1] == "table":
        print("budget rows, script lines, opened files:", table(sys.argv[2]))
    else:
        sys.exit(__doc__)
