"""Static analysis of LEGOPirates.exe, from an image of it taken in memory (the file on disk is encrypted by Steam).

  python tools/re/exe.py dump                      build/exe_mem.bin, from the game being run (GAME=<folder>: the copy's)
  python tools/re/exe.py dis <address>[:length]... disassembly, with the strings and the names of docs/memory/symbols.tsv
  python tools/re/exe.py strings <regex>           strings, and where they are used
  python tools/re/exe.py xref <address|name>...    calls, jumps and references to an address
  python tools/re/exe.py tables                    rewrites docs/memory/script-*.tsv from the game's own named tables

Needs: pip install capstone (dis only). Addresses are those of the Steam version, loaded at 0x400000 (no relocation).
"""
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import guard  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
IMAGE = ROOT / "build/exe_mem.bin"
DOCS = ROOT / "docs/memory"
BASE, CODE_END = 0x400000, 0xA32000
# first row, bytes per row, column of the function, file: lists of {name, function, ...} that the game's script reader walks
TABLES = {
    "script-actions": [(0xE1E9A8, 12, 4), (0xE266B8, 12, 4), (0xE025A0, 12, 4), (0xC8FB80, 12, 4)],
    "script-conditions": [(0xE1D8E8, 12, 4), (0xE022E8, 12, 4), (0xC8DBE8, 12, 4)],
    "config-words": [(0xDB6508, 8, 4), (0xE153F8, 8, 4), (0xE15F58, 8, 4), (0xE0C6C8, 8, 4), (0xC91190, 8, 4)],
}


def symbols():
    rows = {}
    for line in (DOCS / "symbols.tsv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, address, kind, note = (line.split("\t") + ["", "", ""])[:4]
            rows[name] = (address, kind, note)
    return rows


def image():
    if not IMAGE.exists():
        sys.exit(f"exe.py: no {IMAGE}: start the game, then python tools/re/exe.py dump")
    return IMAGE.read_bytes()


def dump():
    import live
    data = live.read(BASE, 0x1045000)
    IMAGE.parent.mkdir(exist_ok=True)
    IMAGE.write_bytes(data)
    print(f"{IMAGE}: {len(data)} bytes")


def text(b, p, pattern=rb"[ -~]{3,80}\0"):
    o = p - BASE
    m = re.match(pattern, b[o:o + 90]) if 0x600000 <= o < len(b) - 4 else None
    return m[0][:-1].decode("latin1") if m else None


def number(word, names):
    return int(names[word][0], 16) if word in names else int(word, 16)


def dis(args):
    from capstone import CS_ARCH_X86, CS_MODE_32, Cs
    b, names = image(), symbols()
    known = {int(a, 16): n for n, (a, _, _) in names.items() if re.fullmatch(r"0x[0-9a-f]+", a)}
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    for arg in args:
        where, _, size = arg.partition(":")
        a = number(where, names)
        print("=====", hex(a), known.get(a, ""))
        for i in md.disasm(b[a - BASE:a - BASE + int(size or "0x80", 0)], a):
            notes = []
            for v in (int(x, 16) for x in re.findall(r"0x[0-9a-f]{6,}", i.op_str)):
                notes += [known[v]] if v in known else [repr(t) for t in [text(b, v)] if t]
            print(f"{i.address:x} {i.mnemonic} {i.op_str}" + (f"   ; {' '.join(notes)}" if notes else ""))


def uses(b, va):
    p, refs, i = struct.pack("<I", va), [], -1
    while (i := b.find(p, i + 1)) >= 0:
        refs.append(BASE + i)
    return refs


def strings(args):
    b, pattern = image(), re.compile(args[0].encode(), re.I)
    for m in re.finditer(rb"[ -~]{3,120}", b):
        if pattern.search(m[0]):
            print(hex(BASE + m.start()), m[0].decode(), [hex(x) for x in uses(b, BASE + m.start())[:6]])


def xref(args):
    b, names = image(), symbols()
    for arg in args:
        va = number(arg, names)
        calls = [BASE + j for j in range(0x1000, CODE_END - BASE) if b[j] in (0xE8, 0xE9) and (BASE + j + 5 + struct.unpack("<i", b[j + 1:j + 5])[0]) & 0xFFFFFFFF == va]
        refs = uses(b, va)
        print(f"{arg}: {len(calls)} calls {[hex(x) for x in calls[:60]]}, {len(refs)} references {[hex(x) for x in refs[:60]]}")


def tables():
    b = image()
    word = lambda a: struct.unpack("<I", b[a - BASE:a - BASE + 4])[0]
    for name, parts in TABLES.items():
        out = [f"# Written by tools/re/exe.py tables: {name.replace('-', ' ')} known by the game. name, row, function"]
        for start, size, column in parts:
            a = start
            while (t := text(b, word(a), rb"[!-~][ -~]{0,79}\0")):
                f = word(a + column)
                out.append(f"{t}\t{a:#x}\t{f:#x}" if BASE < f < CODE_END else f"{t}\t{a:#x}\t-")
                a += size
        (DOCS / f"{name}.tsv").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
        print(f"{name}: {len(out) - 1}")


if __name__ == "__main__":
    guard.limit(gb=0.2)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    command, args = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    todo = {"dump": lambda _: dump(), "dis": dis, "strings": strings, "xref": xref, "tables": lambda _: tables()}
    if command not in todo or (command in ("dis", "strings", "xref") and not args):
        sys.exit(__doc__)
    todo[command](args)
