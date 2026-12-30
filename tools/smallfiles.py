"""The small files nothing else reads, as tables. Notes: docs/small-files.md.

    python tools/smallfiles.py table <folder>

- frame_budgets.tsv: the studio's frame budget sheet (levels/frameanalyser.csv), one row per level and discipline;
- texture_scripts.tsv: the texture animation scripts (stuff/ats/*.ats), one row per line of each;
- opened_files.tsv: the files the studio's own runs opened (nufilestat-opened*.txt), and whether the PC archives
  hold each;
- builder_parts.tsv: the base maps of the level builder's parts (levels/builder/builderbasemap/*.txt), one row per
  part. Nothing in the PC game reads them.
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
MAPS = "levels/builder/builderbasemap/"
# the words that start a line of a base map (read from the 406 files: no reader of them is in the PC exe)
MAP_WORDS = ("tyoffset", "carry", "mapx", "mapz", "mapoffx", "mapoffz", "heightmap", "basemap", "ignoretiles",
             "studsnap", "global", "global_z", "flatten", "nowtontop", "embed", "renderscale")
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


def piece_maps():
    """{base map name: how many `giz` lines of the builder's piece lists name it with their `map` word}."""
    out = {}
    for path in dat.A:
        low = path.lower()
        if low.startswith("levels/builder/") and low.endswith(".txt") and not low.startswith(MAPS):
            for line in dat.load(path).decode("latin1").splitlines():
                line = re.split(r";|//", line)[0]
                m = re.search(r"\bmap\s+(\S+)", line, re.I) if re.match(r"\s*giz\s", line, re.I) else None
                if m:
                    out[m.group(1).lower()] = out.get(m.group(1).lower(), 0) + 1
    return out


def base_map(text):
    """A base map as {word in lower case: its values}: a setting takes the rest of its line (comments after "//"
    left out), `heightmap` and `basemap` the lines that follow, each a row of the grid; a setting inside a grid does
    not end it (two files have one). A line that starts with none of MAP_WORDS before the grids goes under
    "other"."""
    out, grid = {}, None
    for line in text.splitlines():
        words = line.split("//")[0].split()
        if not words:
            continue
        word = words[0].lower()
        if word in ("heightmap", "basemap"):
            grid = out.setdefault(word, [])
        elif word in MAP_WORDS:
            out[word] = words[1:]
        elif grid is not None:
            grid.append(words)
        else:
            out.setdefault("other", []).append(line.strip())
    return out


def parts():
    """Rows of builder_parts.tsv."""
    named, out = piece_maps(), []
    for path in sorted(p for p in dat.A if p.lower().startswith(MAPS)):
        m = base_map(dat.load(path).decode("latin1"))
        number = lambda word: " ".join(m.get(word, []))  # noqa: E731
        heights, codes = m.get("heightmap", []), m.get("basemap", [])
        size = (number("mapx"), number("mapz"))
        fits = lambda g: int(size[0].isdigit() and size[1].isdigit() and len(g) == int(size[1])  # noqa: E731
                             and all(len(r) == int(size[0]) for r in g))
        cells = lambda g: " ".join(sorted({c for r in g for c in r}, key=lambda c: (len(c), c)))  # noqa: E731
        other = [w + (" " + number(w) if m[w] else "") for w in MAP_WORDS[8:] if w in m]
        name = path.rsplit("/", 1)[-1][:-4].lower()
        out.append((name, *size, number("mapoffx"), number("mapoffz"), number("tyoffset"), number("carry"),
                    "; ".join(other + m.get("other", [])), named.get(name, 0), fits(heights), fits(codes),
                    cells(heights), cells(codes), " / ".join(" ".join(r) for r in heights),
                    " / ".join(" ".join(r) for r in codes)))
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
    maps = ["part\tmap_x\tmap_z\tmap_off_x\tmap_off_z\tty_offset\tcarry\tother\tpiece_lines\theights_fit"
            "\tcodes_fit\theight_values\tcode_values\theightmap\tbasemap"]
    maps += ["\t".join(map(str, r)) for r in parts()]
    (folder / "builder_parts.tsv").write_text("\n".join(maps) + "\n", encoding="utf-8")
    return len(rows) - 1, len(lines) - 1, len(out) - 1, len(maps) - 1


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) == 3 and sys.argv[1] == "table":
        print("budget rows, script lines, opened files, builder parts:", table(sys.argv[2]))
    else:
        sys.exit(__doc__)
