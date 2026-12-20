"""Reader of NU20 scenes (.gsc, version 18) that follows the game's own serializer.

The game reads a scene with one symmetric serializer (the same functions read and write), so the file has no chunk
sizes: each field is read in the order the code walks the objects. This module mirrors those functions; the address
of each one is given so that a field can be checked in `tools/re/exe.py dis`. Format notes: docs/nu20.md.

    python tools/nu20.py stats <archive path>...     draws, triangles and vertices of each scene
"""
import struct
import sys

import numpy as np

# Vertex element formats (byte of the declaration). Size from 0x49f450: formats up to 4 are 4 bytes per component.
FORMATS = {1: (">f4", 1), 2: (">f4", 2), 3: (">f4", 3), 4: (">f4", 4), 5: (">f2", 2), 6: (">f2", 4)}
# Element keys: what the shaders read (checked against the vertex shaders and the colours of the harbor).
KEYS = {0: "position", 1: "normal", 2: "colour", 3: "tangent", 4: "colour2", 5: "uv", 6: "uv2", 7: "uv3",
        8: "uv4", 9: "weights", 10: "bones", 12: "lightmap", 13: "extra"}


class Ref:
    def __init__(self, n, kind):
        self.n, self.kind, self.target = n, kind, None


def kind_of(o):
    if isinstance(o, dict):
        return o.get("kind")
    return "bytes" if isinstance(o, bytes) else "list"


def deref(o):
    return o.target if isinstance(o, Ref) else o


def element_size(fmt):
    return fmt * 4 if fmt <= 4 else 8 if fmt == 6 else 4


class Reader:
    """Read side of the serializer: big-endian values, and a table of every object read so far."""

    def __init__(self, data, pos=0, first_id=0):
        self.d = data
        self.p = pos
        self.objects = {}  # id -> object, in the order the game registers them (0x483da0)
        self.next_id = first_id
        self.refs = []
        self.versions = []

    def u8(self):
        v = self.d[self.p]
        self.p += 1
        return v

    def u16(self):
        v = struct.unpack_from(">H", self.d, self.p)[0]
        self.p += 2
        return v

    def u32(self):
        v = struct.unpack_from(">I", self.d, self.p)[0]
        self.p += 4
        return v

    def f32(self):
        v = struct.unpack_from(">f", self.d, self.p)[0]
        self.p += 4
        return v

    def raw(self, n):
        v = self.d[self.p:self.p + n]
        if len(v) != n:
            raise EOFError(self.p)
        self.p += n
        return v

    def ref(self, n, kind):
        """A reference to an object read earlier. Ids are global to the file; this reader may start in the middle,
        so references are kept and resolved once the offset of its ids is known (resolve)."""
        r = Ref(n, kind)
        self.refs.append(r)
        return r

    def resolve(self):
        """Find the id of the first object read here, the one with which every reference names an object of its kind."""
        kinds = {i: kind_of(o) for i, o in self.objects.items()}
        for base in range(0, 1 << 20):
            if all(kinds.get(r.n - base) == r.kind for r in self.refs):
                break
        else:
            raise ValueError("references do not resolve")
        for r in self.refs:
            r.target = self.objects[r.n - base]
        self.base = base
        return base

    def register(self, obj):
        self.objects[self.next_id] = obj
        self.next_id += 1
        return obj

    def header(self):
        """0x4cc6d0: the u32 before an array or a pointer. Returns (new, count, object id or None).

        0: empty. Top bits 00: a new array of that many items. 11 (or 01): a reference to an object already read,
        then a u32 count. 10: a reference, count 1."""
        h = self.u32()
        if h == 0:
            return False, 0, None
        kind = h >> 30
        if kind == 0:
            return True, h, None
        ref = h & 0x3FFFFFFF
        count = 1 if kind == 2 else self.u32()
        return False, count, ref

    def array(self, item):
        """An array of items with the generic header; a reference returns the earlier array."""
        new, count, ref = self.header()
        if ref is not None:
            return self.ref(ref, "list")
        if not new:
            return []
        items = self.register([])
        for _ in range(count):
            items.append(item())
        return items

    def pointer(self, read, kind):
        """A pointer to one object: null, a new object (header 1) or a reference."""
        new, count, ref = self.header()
        if ref is not None:
            return self.ref(ref, kind)
        if not new:
            return None
        obj = self.register({})
        obj.update(read())
        return obj

    def bytes_array(self):
        """0x4cc8e0: an array of unsigned chars."""
        new, count, ref = self.header()
        if ref is not None:
            return self.ref(ref, "bytes")
        if not new:
            return b""
        return self.register(self.raw(count))

    def chunk(self, tag):
        """0x470040 twice: the tag (read backwards in the file) and its version."""
        t = self.raw(4)
        if t != tag[::-1].encode():
            raise ValueError(f"expected {tag} at {self.p - 4:#x}, found {t!r}")
        return self.u32()


# --- MESH (0x4ce510): the scene's draws -------------------------------------------------------------------------------

def vertex_buffer(r):
    """0x518c00: usage, vertex count, declaration (0x4772a0), then the vertices, big-endian."""
    usage = r.u32()
    count = r.u32()
    elements = []
    for _ in range(r.u32()):
        key = r.u8()
        value = r.u16()
        elements.append((key, value >> 8, value & 0xFF))
    stride = sum(element_size(fmt) for _, fmt, _ in elements)
    start = r.p
    r.raw(stride * count)
    return {"kind": "vb", "usage": usage, "count": count, "elements": elements, "stride": stride, "at": start}


def index_buffer(r):
    """0x518b30: usage, index count, index size, then the indices."""
    usage = r.u32()
    count = r.u32()
    size = r.u32()
    start = r.p
    r.raw(count * size)
    return {"kind": "ib", "usage": usage, "count": count, "size": size, "at": start}


def vec4(r):
    return (r.f32(), r.f32(), r.f32(), r.f32())


def morph(r, version):
    """0x51a3f0: an object hung from a draw (blend shapes); only read so that the draws after it can be."""
    out = {"kind": "morph", "a": r.u32()}
    if version <= 2:
        r.u32()
    out["next"] = r.pointer(lambda: morph(r, version), "morph")
    out["points"] = r.array(lambda: (r.f32(), r.f32(), r.f32()))
    if version >= 4:
        out["flag"] = r.u8()
        out["vectors"] = r.array(lambda: vec4(r))
    if version >= 5:
        if version <= 6:
            r.u8()
        else:
            out["b"] = r.u32()
        out["pairs"] = r.array(lambda: (r.u16(), r.u16()))
        if version > 6:
            out["bytes"] = r.bytes_array()
            out["words"] = r.array(r.u32)
    return out


def draw(r, version):
    """0x51e310: one draw of the scene (array items of 0xb0 bytes in memory)."""
    streams = lambda: r.array(lambda: (r.pointer(lambda: vertex_buffer(r), "vb"), r.u32()))
    m = {"at": r.p}
    m["streams"] = streams()  # +0x20: vertex streams, each with an unknown u32
    m["instance_streams"] = streams()  # +0x64
    m["ib"] = r.pointer(lambda: index_buffer(r), "ib")  # +0x08
    m["first"] = r.u32()  # +0x0c: first index in the index buffer
    m["count"] = r.u32()  # +0x10: index count (a triangle list: 3 per triangle)
    m["base"] = r.u32()  # +0x14: base vertex, added to each index
    m["primitive"] = r.u16()  # +0x2c: 0 in every scene read so far: a triangle list
    m["vertices"] = r.u32()  # +0x30: vertices used from the base (NumVertices of the draw)
    m["u1c"] = r.u32()
    m["bytes"] = r.bytes_array()  # +0x54
    m["morph"] = r.pointer(lambda: morph(r, version), "morph")  # +0x60
    if version >= 6:
        m["u70"] = r.u32()
        m["center"] = vec4(r)  # +0x80
        m["extent"] = vec4(r)  # +0x90
    if version >= 8:
        m["radius"] = r.f32()  # +0xa0
    if version >= 0x2F:
        # The depth-only copy of the draw (shadows): its own position stream and indices.
        m["u34"] = r.u32()
        m["shadow_vb"] = r.pointer(lambda: vertex_buffer(r), "vb")  # +0x38
        m["u3c"] = r.u32()
        m["u40"] = r.u32()
        m["shadow_ib"] = r.pointer(lambda: index_buffer(r), "ib")  # +0x44
        # The depth copy draws the same number of indices; they follow the draw's own in a shared index buffer.
        m["shadow_base"] = r.u32()  # +0x48: base vertex in the depth stream
        m["shadow_first"] = r.u32()  # +0x4c: first index
        m["shadow_base2"] = r.u32()  # +0x48 again in the code (0x51e514): the same value
    return m


def find_chunk(d, tag, version):
    i = d.find(tag[::-1].encode() + struct.pack(">I", version))
    if i < 0:
        raise ValueError(f"no {tag} {version}")
    return i


def meshes(d):
    """Every draw of the MESH chunk. Object ids are counted from the MESH array, calibrated on the first reference."""
    at = find_chunk(d, "MESH", 0x2F)
    r = Reader(d, at)
    version = r.chunk("MESH")
    draws = r.array(lambda: draw(r, version))
    r.resolve()
    for m in draws:
        m["streams"] = [(deref(vb), u) for vb, u in deref(m["streams"])]
        m["instance_streams"] = [(deref(vb), u) for vb, u in deref(m["instance_streams"])]
        for k in ("ib", "shadow_vb", "shadow_ib", "morph"):
            m[k] = deref(m[k])
    return draws, r


# --- TXGH (0x4d2580): the texture list; the images follow the serialized scene ----------------------------------------

def texture_entry(r):
    """One texture header (0x58 bytes in the game): a 16-byte hash, the size, flags, then the source path."""
    t = {"hash": r.raw(16).hex(), "width": r.u32(), "height": r.u32(), "u_18": r.u32(), "flags": list(r.raw(4)),
         "u_1c": r.u32(), "u_20": r.u32(), "u_28": r.u32(), "u_24": r.u32(), "u_flag": r.u8(), "u_38": r.u32()}
    t["name"] = r.bytes_array().split(b"\0")[0].decode("latin-1")
    t["u_3c"], t["u_40"], t["u_50"] = r.u32(), r.u32(), r.u16()
    return t


def textures(d):
    """TXGH: one entry per texture, in the order the materials index them, each with its DDS image.

    The serialized scene ends at 4 + the u32 at offset 0 of the file; the DDS files follow it, one per entry, back to
    back and in the same order."""
    r = Reader(d, find_chunk(d, "TXGH", 7))
    r.chunk("TXGH")
    r.raw(4 * r.u32())  # one u32 per texture, 0 in the files of the game
    entries = r.array(lambda: texture_entry(r))
    starts = []
    at = struct.unpack_from(">I", d, 0)[0] + 4
    while True:
        i = d.find(b"DDS \x7c\0\0\0", at)
        if i < 0:
            break
        starts.append(i)
        at = i + 4
    if len(starts) != len(entries):
        raise ValueError(f"{len(entries)} textures listed, {len(starts)} images")
    for t, a, b in zip(entries, starts, starts[1:] + [len(d)]):
        t["dds"] = d[a:b]
    return entries


# --- UMTL (0x48c100): the materials, and the shaders they name (BCSH, nested) ------------------------------------------

# One material (0x48b470), field by field, in the order the serializer reads it (0x38 in every scene of the game).
# Names come from what changes between the materials of the harbor and what the shaders do with it; "u_xxx" is a field
# whose role is not known yet, named after its offset in the game's 0xdd0-byte material (or its read order for values
# that only pass through the stack). Codes: I u32, f float, B u8, H u16, x skipped bytes; a count repeats the field.
MATERIAL = [
    # 0x479cf0: blend and texture stage setup (+0xaa4 .. +0xb33)
    ("u_aa4", "I"), ("stage_setup", "14I"), ("u_flag0", "B"), ("u_ad8", "I"), ("u_stage_a", "3I"),
    ("u_b20", "B"), ("u_b21", "B"), ("stage_pairs", "28I"), ("stage_flags", "57B"),
    ("u_b30", "4B"),
    ("u_fc", "2I"), ("u_104", "B"), ("u_105", "I"), ("u_109", "14I"),
    # texture ids: an index into the TXGH list of the scene, ffffffff for no texture. Slot 0 is the colour map.
    ("textures", "16I"),
    # 0x47e840: lighting and colour (+0xb98 .. +0xd70)
    ("u_b98", "10I"), ("u_bc0", "10f"), ("u_be8", "14I"),
    ("layers", "4L"),
    ("colour", "I"), ("u_c94", "3I"), ("u_ca0", "B"), ("u_ca4", "4f"),
    ("u_cb4", "6I"), ("u_ccc", "3f"), ("u_cd8", "I"),
    ("u_cdc", "10f"), ("u_d0c", "4I"), ("u_d1c", "24f"),
    ("name", "N"),
    ("u_d74", "I"),
    # shader hashes: the keys of the BCSH entries (vertex, pixel and other programs of this material)
    ("shaders", "30I"),
    ("declaration", "D"), ("declaration2", "D"), ("u_a8c", "I"), ("u_14c", "f"),
    ("u_d88", "5B"), ("u_d89", "B"), ("render_bits", "17B"),
    ("u_da0", "4I"), ("u_db0", "I"), ("u_db4", "B"), ("u_db5", "B"), ("u_db8", "2H"),
    ("u_a90", "B"), ("u_a91", "B"), ("u_a94", "4f"), ("u_tail", "2I"), ("u_dbc", "8B"), ("id", "I"), ("u_dc0", "I"),
]


def declaration(r):
    """0x4772a0: a vertex declaration, a u32 count then per element its key (u8) and format<<8 | offset (u16)."""
    return [(r.u8(), r.u16()) for _ in range(r.u32())]


def _field(r, code):
    n = int(code[:-1] or 1)
    t = code[-1]
    if t == "N":
        return r.bytes_array().split(b"\0")[0].decode("latin-1")
    if t == "D":
        return declaration(r)
    if t == "L":  # a texture layer: two u8 then four floats (blend mode, uv set, factors)
        v = [(r.u8(), r.u8(), [r.f32() for _ in range(4)]) for _ in range(n)]
    else:
        read = {"I": r.u32, "f": r.f32, "B": r.u8, "H": r.u16}[t]
        v = [read() for _ in range(n)]
    return v[0] if n == 1 and code[0] not in "0123456789" else v


def material(r):
    return {name: _field(r, code) for name, code in MATERIAL}


TEXTURE_SLOTS = {0: "colour", 1: "colour2", 4: "specular", 5: "specular2", 6: "normal", 7: "normal2", 8: "cubemap",
                 11: "height", 12: "normal3"}


def look(m):
    """What a viewer needs from a material. render_bits (0x474320, +0xd90): byte 0 is the blend (0 opaque, 1 alpha,
    2 additive: caustics), bit 2 of byte 1 the alpha test with byte 3 as its reference, bit 1 of byte 4 two sides
    (foliage, flags, water). Checked against the names of the harbor materials, not in the renderer."""
    b = m["render_bits"]
    return {
        "name": m["name"],
        "colour": [((m["colour"] >> s) & 255) / 255 for s in (16, 8, 0, 24)],  # ARGB in the file, RGBA here
        "textures": {TEXTURE_SLOTS.get(i, f"slot{i}"): t for i, t in enumerate(m["textures"]) if t != 0xFFFFFFFF},
        "blend": {0: "opaque", 1: "alpha", 2: "add"}.get(b[0], f"blend{b[0]}"),
        "alpha_test": b[3] / 255 if b[1] & 4 else None,
        "two_sided": bool(b[4] & 2),
    }


def shader_cache(r):
    """BCSH (0x53bd10): the compiled shaders of the scene, keyed by hash. Each entry: u32 type, u32 hash, the vertex
    and pixel program sizes, the two programs (Direct3D 9 bytecode), then a u32."""
    version = r.chunk("BCSH")
    out = {}
    for _ in range(r.u32()):
        kind, key, vs, ps = r.u32(), r.u32(), r.u32(), r.u32()
        out[key] = {"type": kind, "vs": r.raw(vs), "ps": r.raw(ps), "tail": r.u32()}
    return version, out


def materials(d, at=None):
    """The UMTL chunk: every material and the shader cache. Ends on the two u32 of the owner (+0x28, +0x2c)."""
    at = find_chunk(d, "UMTL", 0x38) if at is None else at
    r = Reader(d, at)
    version = r.chunk("UMTL")
    count = r.u32()
    mats = r.array(lambda: material(r))
    shaders = shader_cache(r)[1] if r.u8() else {}
    tail = (r.u32(), r.u32())
    return {"version": version, "count": count, "materials": mats, "shaders": shaders, "tail": tail, "end": r.p}


# --- DISP (0x4d22e0): the display list -------------------------------------------------------------------------------

# Opcodes of the display list (u8 opcode, u8, u32 argument; 0x4cd830). Names after BrickBench's DisplayCommand where
# the meaning matches; the argument of each was checked on the harbor.
OPCODES = {
    0x80: "material",    # index into UMTL
    0x83: "matrix",      # index into the matrices at the end of DISP
    0x84: "terminate",
    0x85: "clip",        # index of the next 0x85 command: a material block, skipped as a whole when culled
    0x87: "dummy",
    0x8B: "dynamic",
    0x8E: "end",
    0xB0: "lightmap",    # index into LMDT
    0xB3: "draw",        # index into MESH: draw it with the current material, matrix and lightmap
    0xB5: "sprite",      # index into the glow sprites at the end of DISP
}


def _u32s(r):
    return r.array(r.u32)


def _floats(r):
    return r.array(r.f32)


def special(r):
    """0x4d1a30: one entry of the third list (712 in hub_a). Guess: the objects of the scene that move or animate."""
    return {"u_b4": r.u32(), "floats": [r.f32() for _ in range(44)], "u_b0": r.u32(), "u_b8": r.u32(),
            "values": _floats(r), "u_c8": r.u32(), "u_cc": r.u32(), "u_d0": r.u16(), "u_d2": r.u16()}


def display(d, at=None):
    """The DISP chunk. Commands, then lists indexed by them, then the matrices (4 rows of 3 floats: the three axes then
    the position). Ends at the u32 1 before DLGT."""
    at = find_chunk(d, "DISP", 8) if at is None else at
    r = Reader(d, at)
    out = {"version": r.chunk("DISP")}
    out["source"] = r.bytes_array().split(b"\0")[0].decode("latin-1")
    out["commands"] = r.array(lambda: (r.u8(), r.u8(), r.u32()))
    out["blocks"] = r.array(lambda: (r.u16(), _u32s(r), _u32s(r)))  # 0x4d1960: u16, then material and command
    out["u_20"] = r.array(r.u16)
    out["u_2c"] = _u32s(r)
    out["u_38"], out["u_44"], out["u_50"] = _floats(r), _floats(r), _floats(r)
    out["u_5c"] = r.array(lambda: (r.u32(), r.u32()))
    out["u_68"] = r.array(lambda: (r.u32(), r.u32(), r.u16(), r.u16(), r.u32()))
    out["specials"] = r.array(lambda: special(r))
    new, count, ref = r.header()  # 0x4cf610, version >= 7: empty in every scene read
    if count:
        raise ValueError(f"DISP +0x80 holds {count} items, a layout not read yet")
    out["u_8c"], out["u_90"] = r.u8(), r.u32()
    out["u_94"] = r.bytes_array()
    out["u_a0"] = r.bytes_array()
    out["u_ac"] = r.array(lambda: (r.f32(), r.f32()))
    out["u_b8"] = _u32s(r)
    out["matrices"] = r.array(lambda: [r.f32() for _ in range(12)])
    # 0x4d1aa0: glow sprites (lamp beams, candles, fire): two u32, then points of x, y, z, two sizes, ARGB colour
    out["sprites"] = r.array(lambda: (r.u32(), r.u32(), r.array(lambda: ([r.f32() for _ in range(5)], r.u32()))))
    out["end"] = r.p
    return out


def placements(disp):
    """Walk the commands: every (draw index, matrix index, material index, lightmap index) the game draws.

    The material blocks come first (0x85, 0x80, draws). After them, past the 0x87, come draws with no 0x80 of their
    own (712 in hub_a, the specials): the blocks list names the material of each draw command, by command index."""
    named = {cmds[0]: mats[0] for _, mats, cmds in disp["blocks"] if cmds and mats}
    material = matrix = lightmap = None
    out = []
    for i, (op, _, arg) in enumerate(disp["commands"]):
        if op == 0x80:
            material = arg
        elif op == 0x83:
            matrix = arg
        elif op == 0xB0:
            lightmap = arg
        elif op == 0xB3:
            out.append((arg, matrix, named.get(i, material), lightmap))
        elif op not in OPCODES:
            raise ValueError(f"unknown display opcode {op:#x}")
    return out


def matrix4(m):
    """A DISP matrix as a 4x4 row-major numpy array (row vectors: p' = p @ M)."""
    a = np.eye(4)
    a[:4, :3] = np.array(m).reshape(4, 3)
    return a


def stream(d, vb, key, start=0, count=None):
    """One vertex element as float32 rows (bytes for formats 8 and 9, unchanged), or None."""
    count = vb["count"] - start if count is None else count
    if start < 0 or start + count > vb["count"]:
        raise ValueError(f"rows {start}..{start + count} outside a stream of {vb['count']}")
    for k, fmt, off in vb["elements"]:
        if k == key:
            t, n = FORMATS.get(fmt, ("u1", 4))
            at = vb["at"] + start * vb["stride"] + off
            return np.ndarray((count, n), t, d, at, (vb["stride"], np.dtype(t).itemsize)).astype("f4")
    return None


def indices(d, ib, first, count):
    t = ">u2" if ib["size"] == 2 else ">u4"
    return np.frombuffer(d, t, count, ib["at"] + first * ib["size"]).astype(np.int64)


def geometry(d, m):
    """Vertex elements (by key) and triangles of one draw, local to the draw: vertex 0 is its first.

    Indices are relative. The first stream is read from the draw's base vertex. Another stream starts at its own
    byte offset (the u32 beside it): it holds per-vertex colour and lighting, one copy per placement of a shared mesh
    (see docs/nu20.md)."""
    n = m["vertices"]
    out = {}
    for i, (vb, offset) in enumerate(m["streams"]):
        start = m["base"] + offset // vb["stride"] if i == 0 else offset // vb["stride"]
        for key, _, _ in vb["elements"]:
            if key not in out:
                out[key] = stream(d, vb, key, start, n)
    if m["primitive"] != 0:
        raise ValueError(f"primitive {m['primitive']}")
    out["faces"] = indices(d, m["ib"], m["first"], m["count"]).reshape(-1, 3)
    if len(out["faces"]) and out["faces"].max() >= n:
        raise ValueError("index outside the draw")
    return out


def stats(path):
    import dat
    d = dat.load(path)
    draws, r = meshes(d)
    tris = sum(m["count"] // 3 for m in draws)
    vbs = {id(vb): vb for m in draws for vb, _ in m["streams"]}
    verts = sum(vb["count"] for vb in vbs.values())
    shadow = sum(1 for m in draws if m.get("shadow_vb"))
    print(f"{path}: {len(draws)} draws, {tris} triangles, {verts} vertices in {len(vbs)} buffers, {shadow} with a "
          f"depth copy, MESH ends at {r.p:#x}")


if __name__ == "__main__":
    import guard
    guard.limit()
    if sys.argv[1] == "stats":
        for p in sys.argv[2:]:
            stats(p)
