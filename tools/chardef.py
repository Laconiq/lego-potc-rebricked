"""Character definitions (.cd): which model, layers, textures and attachments make a character. Notes: docs/characters.md.

A .cd is the same tree of chunks as a .led (tools/led.py) without the `Editors` wrapper: `StreamInfo`, `TypeList`,
`ClassList`, a u32 count, then the object lists. One `Character Definition` object holds lists of components.

    python tools/chardef.py <archive path of a .cd>
"""
import struct
import sys

import led

NUMBERS = {"Char": "B", "Short": "h", "Int": "i", "Int64": "q", "Float": "f"}


class Definition:
    """model: the .ghg, as the file writes it. fields: the definition's own fields up to `App Data`.
    textures: [(material slot, texture slot, file)]. layer_specials: [(layer, name of the part shown in it)].
    attachments: [dict]. anim_sets: [name]."""

    def __init__(self, b):
        try:
            self._read(b)
        except (struct.error, KeyError, IndexError) as e:
            raise ValueError("a character definition in an older layout, not read") from e

    def _read(self, b):
        o = led.header(b, 0)[0]
        size, name, body = led.header(b, o)
        self.types = []
        for ko, ks, kn, kb in led.inside(b, body + 4, o + size):
            s, q = led.text(b, kb)
            self.types.append((s, struct.unpack_from("<i", b, q)[0]))
        o += size
        size, name, body = led.header(b, o)
        self.classes = []
        for ko, ks, kn, kb in led.inside(b, body + 4, o + size):
            cname, q = led.text(b, kb)
            fields = []
            for xo, xs, xn, xb in led.inside(b, q, ko + ks):
                if xn == "Types":
                    # a field ends in four numbers, or in three in 8 of the game's 428 files (an older layout,
                    # none of whose fields is a list): the one that fills the chunk exactly
                    for tail in (16, 12):
                        fields, p = [], xb + 4
                        try:
                            for _ in range(struct.unpack_from("<I", b, xb)[0]):
                                t = struct.unpack_from("<I", b, p)[0]
                                fname, p = led.text(b, p + 4)
                                many = tail == 16 and struct.unpack_from("<i", b, p + 12)[0] >= 0
                                fields.append((self.types[t][0], fname, many))
                                p += tail
                        except (struct.error, IndexError, UnicodeDecodeError):
                            continue
                        if p == xo + xs:
                            break
            self.classes.append((cname, fields))
        self.lists = {}
        end = o + size
        for lo, ls, ln in led.chunks(b):
            if ln != "OLST" or lo < end:
                continue
            body = led.header(b, lo)[2]
            cname, fields = self.classes[struct.unpack_from("<H", b, body)[0]]
            self.lists.setdefault(cname, []).extend(
                self._fields(b, mb + 5, fields) for mo, ms, mn, mb in led.inside(b, body + 4, lo + ls))
        top = self.lists["Character Definition"][0]
        self.fields = top
        self.model = top["Model File"]
        self.textures = [(x["Material"], x["Texture Slot"], x["Texture File"])
                         for x in self.lists.get("Character Texture", [])]
        self.layer_specials = [(x["Layer Id"], x["Layer Special"])
                               for x in self.lists.get("Character Layer Special", [])]
        self.attachments = self.lists.get("Character Attachment", [])
        self.anim_sets = [next(iter(x.values())) for x in self.lists.get("Character Anim Set Reference", []) if x]

    def _fields(self, b, o, fields):
        """The fields of an object in order, up to the first one of a type not read here (a class object, a light)."""
        sizes, out = dict(self.types), {}
        for kind, name, many in fields:
            def one(o):
                if kind == "String":
                    return led.text(b, o)
                if kind in NUMBERS:
                    return struct.unpack_from("<" + NUMBERS[kind], b, o)[0], o + sizes[kind]
                return list(struct.unpack_from(f"<{sizes[kind] // 4}f", b, o)), o + sizes[kind]
            if kind not in NUMBERS and kind != "String" and not kind.startswith(("Colour", "Vec", "Mtx")):
                break
            if many:
                v = []
                count = struct.unpack_from("<H", b, o)[0]
                o += 2
                for _ in range(count):
                    e, o = one(o)
                    v.append(e)
            else:
                v, o = one(o)
            out[name] = v
        return out


def archive_path(file, suffix):
    """A file as a definition names it (`MiniFigs\\Super_Characters\\Body\\BODY_X`) to its path in the archives."""
    p = file.replace("\\", "/").lower()
    return (p if p.startswith("chars/") else "chars/" + p) + suffix


if __name__ == "__main__":
    import dat
    import guard
    guard.limit()
    d = Definition(dat.load(sys.argv[1]))
    print("model", d.model)
    for k, v in d.fields.items():
        print(f"  {k}: {v:#x}" if isinstance(v, int) and "Layers" in k else f"  {k}: {v}")
    print("anim sets", d.anim_sets)
    for t in d.textures:
        print("texture", *t)
    for s in d.layer_specials:
        print("layer", *s)
    for a in d.attachments:
        print("attachment", {k: v for k, v in a.items() if not isinstance(v, list)})
