"""The animation projects (chars/pirates_*.apj) and the tag list (cctags.tgd), as tables.

    python tools/apj.py table <folder>      projects.tsv and tags.tsv

An .apj is a level editor stream (tools/led.py): one `CharSys Project` object with two lists, the animation sets
and the character definitions it gathers; each entry is a folder and a name under chars/, and an animation set says
whether it loads by itself. cctags.tgd is a table of names found by their hash: 1024 buckets of 8 bytes, then the
entries (u32 hash, u8 length with the zero, the name).
"""
import re
import struct
import sys
from pathlib import Path

import guard
import led

KINDS = {1: "animation set", 4: "character definition"}  # the class of a list: its index in the file's class list
TAG = re.compile(rb"(.{4})([\x02-\x40])([ -~]+?)\x00", re.S)


def project(data):
    """[(kind, folder, name, loads by itself or None)] of an .apj."""
    out = []
    lists = [(o, s) for o, s, n in led.chunks(data) if n == "OLST"][1:]  # the first is the project's own
    for o, size in lists:
        cls, count = struct.unpack_from("<2H", data, o + 13)
        at = o + 17
        for _ in range(count):
            size_, name, body = led.header(data, at)
            folder, p = led.text(data, body + 5)
            file, p = led.text(data, p)
            out.append((KINDS.get(cls, str(cls)), folder, file, data[p] if p < at + size_ else None))
            at += size_
    return out


def tags(data):
    """[(hash, name)] of cctags.tgd, in file order."""
    buckets, width = struct.unpack_from("<2I", data, 0)
    out, o = [], 8 + buckets * width
    for m in TAG.finditer(data, o):
        if m.group(2)[0] == len(m.group(3)) + 1:
            out.append((struct.unpack("<I", m.group(1))[0], m.group(3).decode("latin-1")))
    return out


def table(out):
    import dat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = ["project\tkind\tfolder\tname\tloads_by_itself"]
    for k in sorted(p for p in dat.A if p.endswith(".apj")):
        for kind, folder, name, auto in project(dat.load(k)):
            rows.append(f"{k}\t{kind}\t{folder}\t{name}\t{'' if auto is None else auto}")
    names = ["hash\tname"] + [f"{h:08x}\t{n}" for h, n in tags(dat.load("cctags.tgd"))]
    (out / "projects.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (out / "tags.tsv").write_text("\n".join(names) + "\n", encoding="utf-8")
    return len(rows) - 1, len(names) - 1


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) > 2 and sys.argv[1] == "table":
        print("project entries, tags:", table(sys.argv[2]))
    else:
        print(__doc__)
