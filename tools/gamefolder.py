"""The game folder outside the archives, as tables: the loose files, and what the exe embeds. Notes:
docs/game-folder.md.

    python tools/gamefolder.py table <folder>

- game_folder.tsv: one row per file of the game folder (the mod's own `remaster/` is one row);
- exe_resources.tsv: one row per resource of LEGOPirates.exe (icons, version, manifest, data);
- exe_shaders.tsv: one row per shader the exe embeds, the twelve sources it compiles and the compiled ones;
- exe_achievements.tsv: the console achievements of the title data kept in the exe's resources.

Reads the folder and the exe's file on disk only: the game is never run, nothing is written beside it. The files of
the copy protection and of the store are measured from the outside (bytes, first bytes, entropy, whether the exe
names them) and never opened further.
"""
import collections
import math
import re
import struct
import sys
from pathlib import Path

import guard

import dat

EXE = "LEGOPirates.exe"
# kind, read by the game, note; "?" in the second column is "not known"
KNOWN = {
    EXE.lower(): ("game executable", "yes", "the game; its code section is encrypted on disk by the store's wrapper"),
    "d3d9.dll": ("mod", "yes", "the mod's proxy of Direct3D 9 (the exe imports d3d9.dll); not a file of the game"),
    "remaster": ("mod", "yes", "the mod's folder; not walked"),
    "__disc__": ("game marker", "yes", "tested at start (0x537d66): a size above zero sets the flag 0xe5927c"),
    "installscript.vdf": ("store", "no", "Steam's install script, text: sets the registry value LanguageVal, "
                          "which the game reads (0x52e0d0)"),
    "rldata.dll": ("copy protection", "no", "a DLL the exe neither imports nor names; carries a Sony DADC marker"),
    "docs/eula.rtf": ("manual", "no", "the licence, rich text; named by the exe's Game Explorer data only"),
    "docs/readme.pdf": ("manual", "no", "the manual, PDF; the exe's Game Explorer data names Docs\\Readme.txt"),
}
PROTECTED = ("copy protection data", "?", "no header of a known format, bytes close to random, named nowhere in the "
             "exe: inferred to belong to the copy protection; left unopened")
RESOURCE_TYPES = {1: "cursor", 2: "bitmap", 3: "icon", 4: "menu", 5: "dialog", 6: "string table", 9: "accelerator",
                  10: "rcdata", 12: "group cursor", 14: "group icon", 16: "version", 24: "manifest"}
# the name the exe registers each source under (the calls from 0x53e295 to 0x53e827), by the address of its text
SOURCES = {0xdb7d58: "Lighting", 0xdbda60: "Surface", 0xdbf7c8: "deferredFilterCommon",
           0xdc3fa0: "deferredFilterShadows", 0xdce1d8: "deferredFilterLighting", 0xdd06f8: "fog", 0xdd13e8: "hdr",
           0xdd1e48: "ubershaderDeclarations", 0xdd6150: "ubershaderCommon", 0xdd6f70: "engineConstants",
           0xdd72f0: "ubershaderVertexShader", 0xde4818: "ubershaderPixelShader"}


def entropy(data):
    """Bits per byte, 0 to 8."""
    if not data:
        return 0.0
    n = len(data)
    return -sum(v / n * math.log2(v / n) for v in collections.Counter(data).values())


class Image:
    """The exe's file on disk: sections, and the bytes at a virtual address."""

    def __init__(self, data):
        self.data = data
        pe = struct.unpack_from("<I", data, 0x3c)[0]
        count, = struct.unpack_from("<H", data, pe + 6)
        size, = struct.unpack_from("<H", data, pe + 20)
        self.stamp, = struct.unpack_from("<I", data, pe + 8)
        self.base, = struct.unpack_from("<I", data, pe + 24 + 28)
        self.dirs = [struct.unpack_from("<II", data, pe + 24 + 96 + 8 * i) for i in range(16)]
        self.sections = []  # (name, rva, virtual size, raw offset, raw size)
        for i in range(count):
            s = pe + 24 + size + 40 * i
            vsize, rva, rsize, raw = struct.unpack_from("<IIII", data, s + 8)
            self.sections.append((data[s:s + 8].rstrip(b"\0").decode("latin1"), rva, vsize, raw, rsize))

    def offset(self, rva):
        for _, start, vsize, raw, rsize in self.sections:
            if start <= rva < start + rsize:
                return rva - start + raw
        raise ValueError(hex(rva))

    def address(self, offset):
        """(virtual address, section name) of a file offset."""
        for name, rva, _, raw, rsize in self.sections:
            if raw <= offset < raw + rsize:
                return self.base + offset - raw + rva, name
        return 0, ""

    def text(self, rva):
        o = self.offset(rva)
        return self.data[o:self.data.index(b"\0", o)].decode("latin1")

    def imports(self):
        """{dll: [function names]} of the import table."""
        out, o = {}, self.offset(self.dirs[1][0])
        while True:
            lookup, _, _, name, thunks = struct.unpack_from("<IIIII", self.data, o)
            if not name:
                return out
            names, t = [], self.offset(lookup or thunks)
            while True:
                v, = struct.unpack_from("<I", self.data, t)
                if not v:
                    break
                names.append(f"#{v & 0xffff}" if v >> 31 else self.text(v + 2))
                t += 4
            out[self.text(name)] = names
            o += 20

    def resources(self):
        """[(type, name, language, file offset, bytes)] of the resource tree."""
        rva = self.dirs[2][0]
        root = self.offset(rva)

        def label(v):
            if v >> 31:
                o = root + (v & 0x7fffffff)
                n, = struct.unpack_from("<H", self.data, o)
                return self.data[o + 2:o + 2 + 2 * n].decode("utf-16le")
            return v

        def walk(o, path):
            named, numbered = struct.unpack_from("<HH", self.data, root + o + 12)
            for i in range(named + numbered):
                name, to = struct.unpack_from("<II", self.data, root + o + 16 + 8 * i)
                if to >> 31:
                    yield from walk(to & 0x7fffffff, path + [label(name)])
                else:
                    at, size = struct.unpack_from("<II", self.data, root + to)
                    yield (*path, label(name), self.offset(at), size)
        return list(walk(0, []))


def describe(image, kind, name, at, size):
    """What a resource holds, from its first bytes."""
    data = image.data[at:at + size]
    if kind == 3:
        if data[:4] == b"\x89PNG":
            return "PNG %d x %d" % struct.unpack_from(">II", data, 16)
        width, height, _, bits = struct.unpack_from("<iiHH", data, 4)
        return f"bitmap {width} x {height // 2}, {bits} bits"
    if kind == 14:
        count, = struct.unpack_from("<H", data, 4)
        sizes = []
        for i in range(count):
            w, h, _, _, _, bits, _, ident = struct.unpack_from("<BBBBHHIH", data, 6 + 14 * i)
            sizes.append(f"{w or 256}x{h or 256}/{bits} (icon {ident})")
        return ", ".join(sizes)
    if kind == 16:
        words = [w.decode("utf-16le") for w in re.findall(rb"(?:[ -~\xa9\xae]\0){2,}", data)]
        pairs = dict(zip(words, words[1:]))
        return "; ".join(f"{k} {pairs[k]}" for k in ("CompanyName", "FileVersion", "ProductVersion",
                                                      "OriginalFilename", "LegalCopyright") if k in pairs)
    if kind == 24:
        text = data.decode("latin1")
        found = re.findall(r'name="([^"]+)"|level="([^"]+)"|<dpiAware>(\w+)', text)
        return "side-by-side manifest: " + ", ".join(x for f in found for x in f if x)
    if data[:4] == b"XDBF":
        return "console title data (XDBF): %d entries" % struct.unpack_from(">I", data, 12)
    if data[:2] == b"\xff\xfe" and "GameDefinitionFile" in data[:400].decode("utf-16", "replace"):
        text = data.decode("utf-16")
        return "Windows Game Explorer definition, XML: " + ", ".join(
            re.findall(r'gameID="([^"]+)"|<ReleaseDate>([^<]+)|FileTask path="([^"]+)"', text)[i][i and 1 if i < 2
                                                                                                    else 2]
            for i in range(min(4, len(re.findall(r'gameID="([^"]+)"|<ReleaseDate>([^<]+)|FileTask path="([^"]+)"',
                                                 text)))))
    return ""


def resources(image):
    """Rows of exe_resources.tsv."""
    out = []
    for kind, name, language, at, size in image.resources():
        out.append((RESOURCE_TYPES.get(kind, kind), name, language, "%#x" % at, size,
                    describe(image, kind, name, at, size)))
    return out


def title_data(image):
    """The first console title data of the resources: {(namespace, id): bytes}."""
    for kind, name, _, at, size in image.resources():
        data = image.data[at:at + size]
        if data[:4] == b"XDBF":
            _, _, table, used, free, _ = struct.unpack_from(">4sIIIII", data, 0)
            start, out = 24 + 18 * table + 8 * free, {}
            for i in range(used):
                space, ident, at, size = struct.unpack_from(">HQII", data, 24 + 18 * i)
                out[space, ident] = data[start + at:start + at + size]
            return out
    return {}


def achievements(image):
    """Rows of exe_achievements.tsv: (id, points, kind, shown before it is earned, picture, name, how it is earned,
    text once earned), texts in English."""
    entries = title_data(image)
    table = entries.get((1, int.from_bytes(b"XACH", "big")))
    words = entries.get((3, 1))
    if not table or not words:
        return []
    texts, o = {}, 14
    for _ in range(struct.unpack_from(">H", words, 12)[0]):
        ident, size = struct.unpack_from(">HH", words, o)
        texts[ident] = words[o + 4:o + 4 + size].decode("utf-8")
        o += 4 + size
    out = []
    for i in range(struct.unpack_from(">H", table, 12)[0]):
        ident, name, earned, how, picture, points, _, flags = struct.unpack_from(">HHHHIHHI", table, 14 + 36 * i)
        out.append((ident, points, flags & 7, int(bool(flags & 8)), picture, texts.get(name, ""), texts.get(how, ""),
                    texts.get(earned, "")))
    return out


def compiled_end(data, start):
    """The offset after a compiled shader that starts at `start`: its tokens walked to the end token."""
    version, = struct.unpack_from("<I", data, start)
    o = start + 4
    while o < len(data) - 4:
        token, = struct.unpack_from("<I", data, o)
        if token == 0xffff:
            return o + 4
        if token & 0xffff == 0xfffe:  # a comment: its length in words
            o += 4 + 4 * (token >> 16 & 0x7fff)
        elif version & 0xff00 >= 0x200:  # from version 2 an instruction gives its length
            o += 4 + 4 * (token >> 24 & 0xf)
        else:  # before: one word at a time (an operand always has its top bit set, the end token has not)
            o += 4
    return o


def constants(blob):
    """The names of a compiled shader's constant table, in the table's order."""
    at = blob.find(b"CTAB")
    if at < 0:
        return []
    base = at + 4
    _, _, _, count, info = struct.unpack_from("<IIIII", blob, base)
    out = []
    for i in range(count):
        name, = struct.unpack_from("<I", blob, base + info + 20 * i)
        out.append(blob[base + name:blob.index(b"\0", base + name)].decode("latin1"))
    return out


def fnv(blob):
    """The 64-bit FNV-1a hash of a shader's bytes, as the mod names a shader (16 hexadecimal digits)."""
    h = 0xcbf29ce484222325
    for b in blob:
        h = (h ^ b) * 0x100000001b3 & 0xffffffffffffffff
    return "%016x" % h


def shaders(image):
    """Rows of exe_shaders.tsv: the sources first, then the compiled shaders."""
    data, out = image.data, []
    runs = [m for m in re.finditer(rb"[\t\r\n -~]{300,}", data)
            if re.search(rb"#include|#if|float4|half4", m.group())]
    # the first text follows a printable byte that is not part of it
    starts = [m.start() + (m.group()[:1] not in b"/#\r\n\t ") for m in runs]
    for m, start in zip(runs, starts):
        text = data[start:m.end()]
        address, section = image.address(start)
        name = SOURCES.get(address, "")
        includes = sorted(set(re.findall(rb'#include\s+"([^"]+)"', text)), key=bytes.lower)
        out.append(("source", name and name + ".hlsl", "%#x" % address, "%#x" % start, section, len(text),
                    text.count(b"\n"), "", "", "includes " + ", ".join(i.decode() for i in includes)
                    if includes else ""))
    for m in re.finditer(rb"..[\xfe\xff]\xff\xfe\xff..CTAB", data, re.S):
        start = m.start()
        blob = data[start:compiled_end(data, start)]
        minor, major, kind = blob[0], blob[1], "vs" if blob[2] == 0xfe else "ps"
        address, section = image.address(start)
        maker = re.search(rb"Microsoft \(R\) [ -~]+", blob)
        names = constants(blob)
        out.append(("compiled", "", "%#x" % address, "%#x" % start, section, len(blob), "",
                    f"{kind}_{major}_{minor}", fnv(blob),
                    (maker.group().decode().split("Compiler ")[-1] + ": " if maker else "") + " ".join(names)))
    return out


def named(image, name):
    """How many times the exe's file names a file, as 8-bit or 16-bit text in any case (the path's last part)."""
    word = name.rsplit("/", 1)[-1].lower()
    low = image.lower
    return low.count(word.encode()) + low.count(word.encode("utf-16le"))


def folder_rows(image, root=None):
    """Rows of game_folder.tsv."""
    root, out = Path(root or dat.G), []
    paths = sorted(p for p in root.rglob("*") if "remaster" not in p.relative_to(root).parts[:1] and p.is_file())
    for p in paths + [root / "remaster"]:
        name = p.relative_to(root).as_posix()
        if p.is_dir():
            out.append((name + "/", "", *KNOWN["remaster"][:2], "", "", "", KNOWN["remaster"][2]))
            continue
        size = p.stat().st_size
        if re.fullmatch(r"GAME\d*\.DAT", name, re.I):
            out.append((name, size, "archive", "yes", "", "", "", "an archive of the game's files (tools/dat.py)"))
            continue
        data = p.read_bytes()
        kind, read, note = KNOWN.get(name.lower(), PROTECTED)
        if name.lower() not in KNOWN and not (entropy(data) > 7.5 and size > 256):
            kind, read, note = "unknown", "?", "not described: a file this tool does not know"
        out.append((name, size, kind, read, "%.2f" % entropy(data), data[:8].hex(" "), named(image, name), note))
    return out


def table(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    image = Image((Path(dat.G) / EXE).read_bytes())
    image.lower = image.data.lower()

    def write(name, head, rows):
        lines = [head] + ["\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in r) for r in rows]
        (folder / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return len(rows)
    return (write("game_folder.tsv", "file\tbytes\tkind\tread_by_game\tentropy\tfirst_bytes\tnamed_in_exe\tnote",
                  folder_rows(image)),
            write("exe_resources.tsv", "type\tname\tlanguage\tfile_offset\tbytes\twhat", resources(image)),
            write("exe_shaders.tsv", "kind\tname\taddress\tfile_offset\tsection\tbytes\tlines\tprofile\thash"
                  "\tnote", shaders(image)),
            write("exe_achievements.tsv", "id\tpoints\ttype\tshown\tpicture\tname\thow\tearned",
                  achievements(image)))


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) == 3 and sys.argv[1] == "table":
        print("files, resources, shaders, achievements:", table(sys.argv[2]))
    else:
        sys.exit(__doc__)
