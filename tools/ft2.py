"""Reader of the game's fonts (.ft2, and the one .fnt): the place of each glyph in the font's picture, the character
each is for, the kerning pairs, and the picture itself (a DDS at the end of the file). Format notes: docs/fonts.md.

    python tools/ft2.py list                  every font: glyphs, characters, kerning pairs, picture
    python tools/ft2.py table <folder>        <font>.png, glyphs.tsv and kerning.tsv, for the extracted folder
"""
import io
import struct
import sys
from pathlib import Path

import guard


class Font:
    def __init__(self, data):
        d = self.d = data
        size, version, magic = struct.unpack_from(">II4s", d, 0)
        if magic != b"TNFN" and self._fnt():
            return
        if magic != b"TNFN" or version != 1:
            raise ValueError(f"not a font: {magic!r} version {version}")
        self.u24, self.count, self.characters = struct.unpack_from(">HII", d, 24)
        self.line, self.ascent, self.u42 = struct.unpack_from(">3f", d, 34)
        at = 54
        n = struct.unpack_from(">I", d, at)[0]
        # a glyph: its left and top in the picture, its width; its height is the line's
        self.glyphs = [struct.unpack_from(">3f", d, at + 4 + 12 * i) for i in range(n)]
        at += 4 + 12 * n
        m = struct.unpack_from(">I", d, at)[0]
        pairs = struct.unpack_from(f">{2 * m}H", d, at + 4)
        # (character, glyph), sorted by character; the table is padded with 0xffff and ends with a zero
        self.chars = {c: g for c, g in zip(pairs[0::2], pairs[1::2]) if c not in (0, 0xFFFF) and g < n}
        at += 4 + 4 * m
        self.kerning = []  # (first character, second character, pixels added between them)
        end = size + 4
        if at + 4 <= end:
            k = struct.unpack_from(">I", d, at)[0]
            if at + 4 + 8 * k <= end:
                self.kerning = [struct.unpack_from(">HHf", d, at + 4 + 8 * i) for i in range(k)]
                at += 4 + 8 * k
        self.table_end, self.end = at, end
        self.picture = d[end:] if d[end:end + 4] == b"DDS " else b""

    def _fnt(self):
        """The other form (buttons_wii_pc.fnt): the same fields in little-endian, as the game holds them in memory.
        Each list is reached through a pointer stored as an offset from its own place, the picture too, and the
        file ends with the list of those pointers. True when the file is of that form."""
        d = self.d
        if len(d) < 80:
            return False
        size, first, picture = struct.unpack_from("<3I", d, 0)
        if size + 4 > len(d) or len(d) != size + 4 + 4 * struct.unpack_from("<I", d, size)[0]:
            return False
        at = 4 + first  # the font itself: a zero, the version, then the fields of a .ft2
        if struct.unpack_from("<I", d, at + 4)[0] != 1:
            return False
        self.u24, self.count, self.characters = struct.unpack_from("<3I", d, at + 8)
        self.line, self.ascent, self.u42 = struct.unpack_from("<3f", d, at + 20)
        glyphs, chars = (at + 52 + 4 * i + struct.unpack_from("<I", d, at + 52 + 4 * i)[0] for i in range(2))
        self.glyphs = [struct.unpack_from("<3f", d, glyphs + 12 * i) for i in range(self.count)]
        pairs = struct.unpack_from(f"<{2 * self.characters}H", d, chars)
        self.chars = {c: g for c, g in zip(pairs[0::2], pairs[1::2]) if c not in (0, 0xFFFF) and g < self.count}
        self.kerning = []  # its pointer is null
        self.table_end = self.end = 8 + picture
        self.picture = d[8 + picture:size] if d[8 + picture:12 + picture] == b"DDS " else b""
        return True

    def size(self):
        """(width, height) of the picture."""
        if not self.picture:
            return 0, 0
        height, width = struct.unpack_from("<2I", self.picture, 12)
        return width, height


def paths():
    import dat
    return sorted(k for k in dat.A if k.endswith((".ft2", ".fnt")))


def table(out):
    import dat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    fonts = ["font\tfile\tglyphs\tcharacters\tkerning_pairs\tline_height\tascent\tpicture"]
    glyphs = ["font\tcharacter\ttext\tglyph\tx\ty\twidth\theight"]
    kerning = ["font\tfirst\tsecond\ttext\tpixels"]
    show = lambda c: chr(c) if 0x20 < c < 0x530 and c != 0x7F else ""  # noqa: E731 (0x531 and up: the buttons)
    for k in paths():
        f = Font(dat.load(k))
        name = k.rsplit("/", 1)[-1].removesuffix("_nxg.ft2").removesuffix(".fnt")
        w, h = f.size()
        if f.picture:
            from PIL import Image
            try:
                Image.open(io.BytesIO(f.picture)).save(out / f"{name}.png")
            except Exception:  # noqa: BLE001 (a pixel format Pillow refuses: the DDS as it is)
                (out / f"{name}.dds").write_bytes(f.picture)
        fonts.append(f"{name}\t{k}\t{len(f.glyphs)}\t{len(f.chars)}\t{len(f.kerning)}\t{f.line:g}\t{f.ascent:g}\t{w}x{h}")
        for c, g in sorted(f.chars.items()):
            x, y, width = f.glyphs[g]
            glyphs.append(f"{name}\t{c:#06x}\t{show(c)}\t{g}\t{x:g}\t{y:g}\t{width:g}\t{f.line:g}")
        for a, b, v in f.kerning:
            kerning.append(f"{name}\t{a:#06x}\t{b:#06x}\t{show(a)}{show(b)}\t{v:g}")
    for file, rows in (("fonts.tsv", fonts), ("glyphs.tsv", glyphs), ("kerning.tsv", kerning)):
        (out / file).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return len(fonts) - 1, len(glyphs) - 1, len(kerning) - 1


if __name__ == "__main__":
    guard.limit()
    import dat
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for k in paths():
            f = Font(dat.load(k))
            print(f"{len(f.glyphs):4d} glyphs {len(f.chars):4d} characters {len(f.kerning):4d} kerning pairs "
                  f"{f.size()[0]}x{f.size()[1]} line {f.line:g}  {k}"
                  + ("" if f.table_end == f.end else f"  ({f.end - f.table_end} bytes not read)"))
    elif cmd == "table":
        print("fonts, characters, kerning pairs:", table(sys.argv[2]))
