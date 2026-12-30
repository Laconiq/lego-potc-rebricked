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
        8: "uv4", 9: "bones", 10: "weights", 12: "lightmap", 13: "extra"}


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
    """0x51e310: one draw of the scene (array items of 0xb0 bytes in memory). m["pos"] holds the file offset of every
    scalar field, for the writer (replace_geometry)."""
    streams = lambda: r.array(lambda: (r.pointer(lambda: vertex_buffer(r), "vb"), r.u32()))
    m = {"at": r.p}
    pos = m["pos"] = {}

    def field(name, read):
        pos[name] = r.p
        m[name] = read()

    m["streams"] = streams()  # +0x20: vertex streams, each with an unknown u32
    m["instance_streams"] = streams()  # +0x64: the poses of a vertex animation, one position stream each (poses)
    m["ib"] = r.pointer(lambda: index_buffer(r), "ib")  # +0x08
    field("first", r.u32)  # +0x0c: first index in the index buffer
    field("count", r.u32)  # +0x10: index count (a triangle list: 3 per triangle)
    field("base", r.u32)  # +0x14: base vertex, added to each index
    field("primitive", r.u16)  # +0x2c: 0 in every scene read so far: a triangle list
    field("vertices", r.u32)  # +0x30: vertices used from the base (NumVertices of the draw)
    field("u1c", r.u32)
    m["bytes"] = r.bytes_array()  # +0x54
    m["morph"] = r.pointer(lambda: morph(r, version), "morph")  # +0x60
    if version >= 6:
        field("u70", r.u32)
        field("center", lambda: vec4(r))  # +0x80
        field("extent", lambda: vec4(r))  # +0x90
    if version >= 8:
        field("radius", r.f32)  # +0xa0
    if version >= 0x2F:
        # The depth-only copy of the draw (shadows): its own position stream and indices.
        field("u34", r.u32)
        m["shadow_vb"] = r.pointer(lambda: vertex_buffer(r), "vb")  # +0x38
        field("u3c", r.u32)
        field("u40", r.u32)  # +0x40: vertices of the depth copy
        m["shadow_ib"] = r.pointer(lambda: index_buffer(r), "ib")  # +0x44
        # The depth copy draws the same number of indices; they follow the draw's own in a shared index buffer.
        field("shadow_base", r.u32)  # +0x48: base vertex in the depth stream
        field("shadow_first", r.u32)  # +0x4c: first index
        field("shadow_base2", r.u32)  # +0x48 again in the code (0x51e514): the same value
    return m


def morph_targets(draw):
    """The blend shapes of a draw (the expressions of a face): {number: (vertices, 3) offsets of the positions}.

    A draw's `morph` is a chain of targets, each with a number (0 to 19 in a face) and a block of 16-byte records:
    a count of vertices, then the x, y, z they all move by. The runs follow the draw's vertices in order; a record
    of count 0 ends a range of them. A target without a block (the teeth of a face) moves nothing and is left out.
    Read off the data of the 68 faces, where every block covers its draw's vertices exactly; what gives a target its
    weight in the game is not known."""
    out, m = {}, draw.get("morph")
    while isinstance(m, dict):
        block = m.get("bytes") or b""
        if block:
            records = np.frombuffer(block, ">u4").reshape(-1, 4)
            counts = records[:, 0].astype(np.int64)
            moves = records[:, 1:].copy().view(">f4").astype("f8")
            rows = np.repeat(moves, counts, axis=0)
            if len(rows) != draw["vertices"]:
                raise ValueError(f"blend shape {m['a']}: {len(rows)} rows for {draw['vertices']} vertices")
            out[m["a"]] = rows
        elif len(m.get("points") or ()) == draw["vertices"]:
            # the other way a target is stored (the four grips of a minifig's hand): one offset per vertex
            rows = np.asarray(m["points"], "f8")
            if rows.any():
                out[m["a"]] = rows
        m = deref(m["next"]) if m.get("next") is not None else None
    return out


def find_chunk(d, tag, version):
    """The offset of a chunk, by its tag and its version (or one of several versions)."""
    versions = (version,) if isinstance(version, int) else version
    found = [i for i in (d.find(tag[::-1].encode() + struct.pack(">I", v)) for v in versions) if i >= 0]
    if not found:
        raise ValueError(f"no {tag} {'/'.join(str(v) for v in versions)}")
    return min(found)


# The versions the readers know. Not every file of the game is of the last one: 233 of its 1,265 scenes and characters
# (props, cutscene objects, hats, hair, some characters) were exported earlier and never again. The writers only know
# the last one.
MESH_VERSIONS = (0x2E, 0x2F)
TXGH_VERSIONS = (5, 6, 7)
UMTL_VERSIONS = tuple(range(0x2F, 0x39))
DISP_VERSIONS = (7, 8)
HGOL_VERSIONS = (5, 6)


def meshes(d):
    """Every draw of the MESH chunk. Object ids are counted from the MESH array, calibrated on the first reference."""
    at = find_chunk(d, "MESH", MESH_VERSIONS)
    r = Reader(d, at)
    version = r.chunk("MESH")
    draws = r.array(lambda: draw(r, version))
    r.resolve()
    for m in draws:
        m["streams"] = [(deref(vb), u) for vb, u in deref(m["streams"])]
        m["instance_streams"] = [(deref(vb), u) for vb, u in deref(m["instance_streams"])]
        for k in ("ib", "shadow_vb", "shadow_ib", "morph"):
            m[k] = deref(m[k]) if k in m else None  # no depth copy before version 47
        m["split"] = version < 0x2F  # version 46: positions in one stream, the rest in another, both from the base
    return draws, r


# --- TXGH (0x4d2580): the texture list; the images follow the serialized scene ----------------------------------------

def texture_entry(r, version=7):
    """One texture header (0x58 bytes in the game): a 16-byte hash, the size, flags, then the source path. number:
    1, 2, 3... in the order of the named textures, 0 for the lightmaps (no name), in Hub_A, Hub_D and icon_torch.
    Version 5 ends at the name and version 6 has no number (0x4cf3bd to 0x4cf3fc): 0 here."""
    t = {"hash": r.raw(16).hex(), "width": r.u32(), "height": r.u32(), "u_18": r.u32(), "flags": list(r.raw(4)),
         "u_1c": r.u32(), "u_20": r.u32(), "u_28": r.u32(), "u_24": r.u32(), "u_flag": r.u8(), "u_38": r.u32()}
    t["name"] = r.bytes_array().split(b"\0")[0].decode("latin-1")
    t["u_3c"], t["u_40"] = (r.u32(), r.u32()) if version >= 6 else (0, 0)
    t["number"] = r.u16() if version >= 7 else 0
    return t


def textures(d):
    """TXGH: one entry per texture, in the order the materials index them, each with its DDS image.

    The serialized scene ends at 4 + the u32 at offset 0 of the file; the DDS files follow it, one per entry, back to
    back and in the same order."""
    r = Reader(d, find_chunk(d, "TXGH", TXGH_VERSIONS))
    version = r.chunk("TXGH")
    r.raw(4 * r.u32())  # one u32 per texture, 0 in the files of the game
    entries = r.array(lambda: texture_entry(r, version))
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
    # texture ids: an index into the TXGH list of the scene, ffffffff for no texture. Slot 0 is the colour map, also in
    # colour_texture (equal in every material of the harbor and Hub_D: a new material must set both)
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
    ("u_da0", "4I"), ("colour_texture", "I"), ("u_db4", "B"), ("definition_slot", "B"), ("u_db8", "2H"),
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


def _render_bits_old(old):
    """The 30 bytes of a material before version 50 (0x4747a9), as the 17 of the later ones: the same bit fields of
    +0xd90, read in another order, matched by the bits each read sets. Bytes 6 and 14 to 16 of the later layout have
    no counterpart found: 0."""
    new = [0] * 17
    for n, o in ((0, 0), (1, 10), (2, 12), (3, 11), (4, 5), (5, 6), (7, 1), (8, 3), (9, 4), (10, 8), (11, 9),
                 (12, 19), (13, 22)):
        new[n] = old[o]
    return new


def material(r, version=0x38):
    """One material; m["pos"] holds the file offset of every field.

    Versions 47 to 55 (the game holds files of 47, 48, 49, 50, 52 and 55) lack some fields, given 0 here so that a
    material has one shape whatever its version, and hold a few values the game reads then drops, skipped here. Read
    off the version tests of 0x479cf0, 0x47e840, 0x48b470 and 0x474320, and checked against the reads of the game's
    own reader on one file of each version. Nothing writes an older version."""
    m, pos = {}, {}
    for name, code in MATERIAL:
        if version < 0x31 and name in ("u_ca0", "u_da0", "colour_texture"):
            r.raw({"u_ca0": 16, "u_da0": 12, "colour_texture": 4}[name])  # floats the game narrows or drops
        if version < 0x32 and name == "u_db4":
            r.raw(4)
        pos[name] = r.p
        if version >= 0x38:
            m[name] = _field(r, code)
        elif (name == "u_flag0" and version < 0x30) or (name == "u_a8c" and version < 0x34):
            m[name] = 0
        elif name == "stage_flags" and version < 0x33:  # byte 9 comes with version 51, byte 56 with version 50
            v = [r.u8() for _ in range(56 if version >= 0x32 else 55)]
            m[name] = v[:9] + [0] + v[9:] + [0] * (56 - len(v))
        elif name == "shaders" and version < 0x33:
            m[name] = [r.u32() for _ in range(24)]  # three lists of 8; 30 values in another order from 51 on
        elif name == "render_bits" and version < 0x32:
            m[name] = _render_bits_old([r.u8() for _ in range(30)])
        elif name == "u_dbc" and version < 0x37:  # byte 3 comes with version 55
            v = [r.u8() for _ in range(7)]
            m[name] = v[:3] + [0] + v[3:]
        else:
            m[name] = _field(r, code)
    m["pos"] = pos
    return m


TEXTURE_SLOTS = {0: "colour", 1: "colour2", 4: "specular", 5: "specular2", 6: "normal", 7: "normal2", 8: "cubemap",
                 11: "height", 12: "normal3"}


def look(m):
    """What a viewer needs from a material. render_bits (0x474320, +0xd90): byte 0 is the blend (0 opaque, 1 alpha,
    2 additive: caustics), bit 2 of byte 1 the alpha test with byte 3 as its reference, bit 1 of byte 4 two sides
    (foliage, flags, water). Checked against the names of the harbor materials, not in the renderer."""
    b = m["render_bits"]
    return {
        "name": m["name"],
        # 0xAABBGGRR in the file: the game keeps the u32 and reads its bytes in memory order as R, G, B, A (0x4b9af0)
        "colour": [((m["colour"] >> s) & 255) / 255 for s in (0, 8, 16, 24)],
        "textures": {TEXTURE_SLOTS.get(i, f"slot{i}"): t for i, t in enumerate(m["textures"]) if t != 0xFFFFFFFF},
        "blend": {0: "opaque", 1: "alpha", 2: "add"}.get(b[0], f"blend{b[0]}"),
        "alpha_test": b[3] / 255 if b[1] & 4 else None,
        "two_sided": bool(b[4] & 2),
        "reflection": reflection(m),
    }


def reflection(m):
    """The cube map reflection of a material, None without one: what the game's pixel shader adds it with
    (docs/nu20.md, "The cube map reflection"). source: "cubemap" for the material's own (texture slot 8), "scene" for
    the one the level sets. fresnel: None, or the reflection's share facing the eye, the power of its rise towards
    the edge and, where the surface colour fades as the reflection rises, the share of it that stays."""
    s = m["stage_setup"]
    if m["stage_pairs"][16] != 1:  # the exe defines ENVMAP on this (0x47d6d6)
        return None
    return {
        "source": {1: "cubemap", 2: "scene"}.get(s[10], f"reflection{s[10]}"),
        "reflectivity": m["u_cdc"][0],
        "strength": m["u_cdc"][2],
        "hdr_alpha": bool(m["stage_flags"][11]),
        "fresnel": None if s[2] == 0 else {"facing": m["u_cdc"][5], "power": m["u_cdc"][6],
                                           "colour_kept": m["u_d1c"][23] if s[2] == 2 else 1.0},
        "refraction": {0: None, 1: "additive", 2: "blend"}.get(s[9], f"refraction{s[9]}"),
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
    at = find_chunk(d, "UMTL", UMTL_VERSIONS) if at is None else at
    r = Reader(d, at)
    version = r.chunk("UMTL")
    count = r.u32()
    mats = r.array(lambda: material(r, version))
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
    """0x4d1a30: one entry of the third list (712 in hub_a). Guess: the objects of the scene that move or animate.
    In a character file, one per part of the model: u_b4 is its name (an offset into NTBL), u_b0 its block."""
    out = {"u_b4": r.u32(), "floats_at": r.p}
    out.update({"floats": [r.f32() for _ in range(44)], "u_b0": r.u32(), "u_b8": r.u32(),
                "values": _floats(r), "u_c8": r.u32(), "u_cc": r.u32(), "u_d0": r.u16(), "u_d2": r.u16()})
    return out


def display(d, at=None):
    """The DISP chunk. Commands, then lists indexed by them, then the matrices (4 rows of 3 floats: the three axes then
    the position). Ends at the u32 1 before DLGT."""
    at = find_chunk(d, "DISP", DISP_VERSIONS) if at is None else at
    r = Reader(d, at)
    out = {"version": r.chunk("DISP")}
    out["source"] = r.bytes_array().split(b"\0")[0].decode("latin-1")
    out["commands"] = r.array(lambda: (r.u8(), r.u8(), r.u32()))
    out["blocks"] = r.array(lambda: (r.u16(), _u32s(r), _u32s(r)))  # 0x4d1960: u16, then material and command
    out["u_20"] = r.array(r.u16)
    out["u_2c"] = _u32s(r)
    out["u_38"], out["u_44"] = _floats(r), _floats(r)
    out["u_50"] = _floats(r) if out["version"] >= 8 else []  # 0x4d2407: version 7 has one list fewer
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
    out["matrices_at"] = []
    out["matrices"] = r.array(lambda: (out["matrices_at"].append(r.p), [r.f32() for _ in range(12)])[1])
    # 0x4d1aa0: glow sprites (lamp beams, candles, fire): two u32, then points of x, y, z, two sizes, a u32 colour
    # (byte order not settled, #279: the importer reads A, R, G, B, the material colour is 0xAABBGGRR)
    out["sprites"] = r.array(lambda: (r.u32(), r.u32(), r.array(lambda: ([r.f32() for _ in range(5)], r.u32()))))
    out["end"] = r.p
    return out


def placements(disp):
    """Walk the commands: every (draw index, matrix index, material index, lightmap index) the game draws.

    The material blocks come first (0x85, 0x80, draws). After them, past the 0x87, come draws with no 0x80 of their
    own (712 in hub_a, the specials): the blocks list names the material of each draw command, by command index. A
    block holds one pair in a level, and one per piece in a model made of several (a builder model, a minikit, a hat:
    25 pairs in builder_pirateaccess)."""
    named = {c: m for _, mats, cmds in disp["blocks"] for m, c in zip(mats, cmds)}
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


def sprite_placements(disp):
    """Every glow sprite the game draws: (command index, sprite index, material index), walked like `placements`. A
    sprite command comes after the 0x87, in the block of a special, which names its material and places it."""
    named = {c: m for _, mats, cmds in disp["blocks"] for m, c in zip(mats, cmds)}
    material, out = None, []
    for i, (op, _, arg) in enumerate(disp["commands"]):
        if op == 0x80:
            material = arg
        elif op == 0xB5 and arg < len(disp["sprites"]):
            out.append((i, arg, named.get(i, material)))
    return out


# --- Characters (.ghg): the same scene, plus a skeleton per level of detail (HGOL) ------------------------------------

def names(d):
    """NTBL: the name table of the file. Returns a function giving the name at a byte offset of the table."""
    at = d.find(b"LBTN")
    if at < 0:
        raise ValueError("no NTBL")
    size = struct.unpack_from(">I", d, at + 8)[0]
    table = d[at + 12:at + 12 + size]
    # An empty layer of a character can carry a stale value instead of an offset (0xe8c26f90 in the elephant): no name.
    return lambda offset: table[offset:table.index(b"\0", offset)].decode("latin-1") if offset < size else ""


def _matrix(r):
    """0x4701f0: sixteen floats, a 4x4 matrix of row vectors (translation in the last row)."""
    return np.array([r.f32() for _ in range(16)]).reshape(4, 4)


def skeletons(d):
    """The HGOL chunks of a character file (0x4d38f0, version 6), one per level of detail, most detailed first.

    joints: name, parent (-1 for the root), `orient` (a rotation; its use is not known) and flags.
    rest: each joint's matrix relative to its parent. world: the rest pose, rest @ world of the parent.
    inverse: the inverse of world, as the file stores it (checked equal on the horse and the minifig).
    locators: named points hung from a joint (hands, hat, feet).
    parts: (flags, joint, special): a special of DISP, skinned when bit 0 of flags is set (its vertices carry bone
    indices into the draw's own palette), otherwise rigid, with its vertices in the space of `joint`.
    layers: (name, first part, rigid parts, skinned parts): what a character definition turns on and off.
    What follows the layers in the chunk is not read."""
    name = names(d)
    end = struct.unpack_from(">I", d, 0)[0] + 4

    def find(start):
        found = [i for i in (d.find(b"LOGH" + struct.pack(">I", v), start, end) for v in HGOL_VERSIONS) if i >= 0]
        return min(found) if found else -1

    def layer_v5(parts):
        """Version 5 (13 character files) has no list of parts. A layer holds them: per joint the special of its
        rigid part (ffffffff for none, or an empty list), the special of a skinned part, a second list per joint
        (empty or all ffffffff in the game's files) and a second skinned special. Given as the parts and layers of
        version 6."""
        label, rigid, skin, rigid2, skin2 = name(r.u32()), r.array(r.u32), r.u32(), r.array(r.u32), r.u32()
        first = len(parts)
        parts.extend((0, j, s) for group in (rigid, rigid2) for j, s in enumerate(group) if s != 0xFFFFFFFF)
        rigid_count = len(parts) - first
        parts.extend((1, 0, s) for s in (skin, skin2) if s != 0xFFFFFFFF)
        return label, first, rigid_count, len(parts) - first - rigid_count

    out, at = [], find(0)
    while at >= 0:
        r = Reader(d, at)
        h = {"at": at, "version": r.chunk("HGOL")}
        h["joints"] = r.array(lambda: {"name": name(r.u32()), "orient": _matrix(r), "u_vec": (r.f32(), r.f32(), r.f32()),
                                       "parent": (r.u8() + 1) % 256 - 1, "flags": r.u8()})  # 0xff: no parent
        h["rest"] = r.array(lambda: _matrix(r))
        h["inverse"] = r.array(lambda: _matrix(r))
        h["u_bytes"] = r.bytes_array()
        h["locators"] = r.array(lambda: {"name": name(r.u32()), "matrix": _matrix(r), "joint": r.u8()})
        h["locator_order"] = r.bytes_array()
        if h["version"] >= 6:
            h["parts"] = r.array(lambda: (r.u8(), r.u8(), r.u16()))
            h["layers"] = r.array(lambda: (name(r.u32()), r.u16(), r.u16(), r.u16()))
        else:
            h["parts"] = []
            h["layers"] = r.array(lambda: layer_v5(h["parts"]))
        h["world"] = []
        for j, m in zip(h["joints"], h["rest"]):
            h["world"].append(m if j["parent"] < 0 else m @ h["world"][j["parent"]])
        out.append(h)
        at = find(r.p)
    return out


def special_draws(disp):
    """For each special of DISP, its name offset (NTBL) and its (draw, material) pairs: a special names a block
    (`u_b0`), a block lists the draw commands of the part, one per material."""
    out = []
    for s in disp["specials"]:
        _, materials, commands = disp["blocks"][s["u_b0"]]
        out.append((s["u_b4"], [(disp["commands"][c][2], m) for m, c in zip(materials, commands)]))
    return out


def placement_commands(disp):
    """The index of the 0xb3 command of each placement, in the order placements gives them."""
    return [i for i, (op, _, _) in enumerate(disp["commands"]) if op == 0xB3]


def bnds_items(d, disp=None, commands=None):
    """{draw command index: file offset of its BNDS item}, for the blocks of DISP that hold one of commands (all by
    default). A BNDS item is the world box of a block's draws through their matrices: in hub_a one item per block, in
    their order (1,764 of the 1,833 items are their draw's box to 2 mm); hub_d has 420 items for 436 blocks, so an item
    is found by its box (within 5 mm of the union of the block's draws), not by its rank."""
    disp = display(d) if disp is None else disp
    at, n = _bnds(d)
    items = np.frombuffer(d, ">f4", 8 * n, at).reshape(n, 8).astype("f8")
    box = np.c_[items[:, :3] - items[:, 4:7], items[:, :3] + items[:, 4:7]]
    draws, _ = meshes(d)
    place = {c: p for c, p in zip(placement_commands(disp), placements(disp))}
    out = {}
    for _, _, cmds in disp["blocks"]:
        if not cmds or (commands is not None and not set(cmds) & set(commands)) or not all(c in place for c in cmds):
            continue
        lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
        for c in cmds:
            di, mi, _, _ = place[c]
            l, h = world_box(d, draws[di], matrix4(disp["matrices"][mi]))
            lo, hi = np.minimum(lo, l), np.maximum(hi, h)
        err = np.abs(box - np.r_[lo, hi]).max(1)
        j = int(np.argmin(err))
        if err[j] < 5e-3:
            out.update({c: at + 32 * j for c in cmds})
    return out


def grow_bnds(d, at, lo, hi):
    """The BNDS item at offset at grown to hold the box lo..hi too."""
    c = np.frombuffer(d, ">f4", 8, at).astype("f8")
    return set_bnds(d, at, np.minimum(c[:3] - c[4:7], lo), np.maximum(c[:3] + c[4:7], hi))


def set_bnds(d, at, lo, hi):
    """The BNDS item at offset at set to the box lo..hi: centre, radius (of the box's corners), half extent, 1.0."""
    lo, hi = np.asarray(lo, "f8"), np.asarray(hi, "f8")
    b = bytearray(d)
    struct.pack_into(">8f", b, at, *(lo + hi) / 2, float(np.linalg.norm(hi - lo) / 2), *(hi - lo) / 2, 1.0)
    return bytes(b)


def world_box(d, draw, place):
    """(lo, hi) of a draw's vertices through its 4x4 row placement."""
    g = stream(d, draw["streams"][0][0], 0, draw["base"], draw["vertices"])
    w = (np.c_[g, np.ones(len(g))] @ place)[:, :3]
    return w.min(0), w.max(0)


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
    (see docs/nu20.md). In a file of MESH version 46 the vertices are split in two streams of the same rows, the
    positions and the rest: both are read from the base vertex."""
    n = m["vertices"]
    out = {}
    for i, (vb, offset) in enumerate(m["streams"]):
        start = offset // vb["stride"] + (m["base"] if i == 0 or m.get("split") else 0)
        for key, _, _ in vb["elements"]:
            if key not in out:
                out[key] = stream(d, vb, key, start, n)
    if 0 not in out and m["instance_streams"]:
        out[0] = poses(d, m)[0]  # a vertex animation: the positions are those of its first pose
    if m["primitive"] != 0:
        raise ValueError(f"primitive {m['primitive']}")
    out["faces"] = indices(d, m["ib"], m["first"], m["count"]).reshape(-1, 3)
    if len(out["faces"]) and out["faces"].max() >= n:
        raise ValueError("index outside the draw")
    return out


def poses(d, m):
    """The poses of a draw animated by its vertices, (poses, vertices, 4) as x, y, z, 1, or None for any other draw.

    Such a draw (a crowd figure of levels/krawlies, seaweed, a net, a shock wave) has no position in its own stream,
    only normal, colour and UV. Its second list of streams (+0x64) holds one stream per pose, positions alone as four
    halves, each as long as the draw. The game blends two of them at a time, as the clips of BSCB say (pose_clips).
    In the 103 files of the game that have some, a draw without positions always has poses, and the other way round."""
    if not m["instance_streams"]:
        return None
    return np.stack([stream(d, vb, 0, offset // vb["stride"], m["vertices"]) for vb, offset in m["instance_streams"]])


def pose_clips(d):
    """BSCB (version 2): the clips of the draws animated by their vertices, [(name, [(clip, steps)])].

    name is the NTBL offset of a special of DISP (`u_b4`: its draws are the animated ones, special_draws), clip the
    NTBL offset of the clip's name (Idle, Walk, Fly...) and steps a list of (pose, next pose, blend): the positions
    are those of `pose` moved blend / 256 of the way to `next pose`. A loop ends on a step back to its first pose.
    The game counts a clip's time in steps and blends in a straight line between them (0x492de0): 30 steps a second
    for a crowd figure (0x410e40), over the steps but the last; a level object follows the time of its ALA3 entry.
    Empty in a scene without such a draw."""
    end = struct.unpack_from(">I", d, 0)[0] + 4
    at = d.find(b"BCSB" + struct.pack(">I", 2), 0, end)
    if at < 0:
        return []
    r = Reader(d, at)
    r.chunk("BSCB")
    return r.array(lambda: (r.u32(), r.array(lambda: (r.u32(), r.array(lambda: (r.u16(), r.u16(), r.u8()))))))


# --- ALA3 (0x50b0d0): the objects of the scene that move, appear and fade --------------------------------------------

CURVE_STREAM_BYTES = {1: 4, 6: 4, 7: 8, 8: 4, 9: 8, 10: 4, 11: 16}  # what one stream code carries (0x50a710)


def curve(r):
    """0x50a710: an animation curve as a scene holds it, the fields of an `ANI9` clip (docs/an3.md) written one by
    one instead of as a memory image. A slot of the array without a curve has a tag of zero: None.

    The layout is Rebricked Studio's (its `tail.rs`, `ani9`); the names are those of the clip's own fields. The
    stream is typed by `stream_codes`, one code per channel that has a curve, for every block: its bytes are those
    of the clip's stream. an3.Clip.from_scene makes a clip of it."""
    out = {"tag": r.raw(4)}
    (out["joints"], out["keys"], out["block"], out["frames"], out["channels"],
     out["start"]) = (r.u16() for _ in range(6))
    out["bytes_10"] = [r.u8() for _ in range(4)]  # the clip's bytes 0x10 to 0x13: the last is its flags
    out["last_frame"], out["minimum"], out["step"] = r.u16(), r.f32(), r.f32()
    out["rate"], out["origin"] = (r.f32(), r.f32()) if out["bytes_10"][3] & 0x80 else (0.0, 0.0)
    out["stream_codes"], out["table"], out["codes"] = r.array(r.u16), r.array(r.u16), r.array(r.u16)
    out["pairs"] = r.array(lambda: (r.f32(), r.f32()))
    out["stepped"], out["joint_flags"] = r.bytes_array(), r.bytes_array()
    start = r.p
    r.p += sum(CURVE_STREAM_BYTES.get(c, 0) for c in out["stream_codes"])
    out["stream"] = r.d[start:r.p]
    return out if out["tag"][:3] == b"ANI" else None


def animations(d):
    """ALA3 (version 2): what moves in a scene. {"entries", "tracks", "curves"}, empty lists in most scenes.

    An entry (0x50a290) animates one special of DISP, the one whose `u_cc` is the entry's index:
    - matrix: the special's rest matrix (a copy of both matrices of the special, and of the DISP matrix of its draws);
    - speed, start, first, time: the floats at +0x80 to +0x8c, as the update loop at 0x491230 uses them (frames added
      per frame of the game, the time it waits for when `delayed`, the first frame, the current time);
    - playing, backwards, delayed, loops, flag4: the five bools, bits 0 to 4 of +0xa7;
    - curve, track: indices into the two other lists, or None; special: the index into DISP's specials;
    - pose_model: for a special animated by its vertices, the index of its model in BSCB (pose_clips), else None.
    A track (0x50aed0) is (frames, [(frame, shown)]): the special is shown or hidden from each of these frames on.
    A curve is `curve`'s fields, or None. A curve no entry names animates nothing."""
    end = struct.unpack_from(">I", d, 0)[0] + 4
    at = max(d.find(b"3ALA" + struct.pack(">I", v), 0, end) for v in (1, 2))
    if at < 0:
        return {"entries": [], "tracks": [], "curves": []}
    r = Reader(d, at)
    version = r.chunk("ALA3")

    def entry():
        e = {"matrix": _matrix(r), "speed": r.f32(), "start": r.f32(), "first": r.f32(), "time": r.f32()}
        for flag in ("playing", "backwards", "delayed", "loops", "flag4"):
            e[flag] = r.u8() >= 1
        e["u_90"], e["u_94"] = r.f32(), r.f32()
        a, b, e["special"] = r.u16(), r.u32(), r.u16()
        e["curve"], e["track"] = None if a == 0xFFFF else a, b - 1 if b else None
        model = r.u16() if version >= 2 else 0
        e["pose_model"] = model - 1 if model else None
        return e

    def track():
        frames, times, shown = r.u16(), r.array(r.f32), r.bytes_array()
        return frames, list(zip(times, (v >= 1 for v in shown)))

    return {"version": version, "entries": r.array(entry), "tracks": r.array(track),
            "curves": r.array(lambda: curve(r))}


# --- TANB (0x4d31f0): the textures of the scene that change: flipbooks and scrolls -----------------------------------

# What a track of a texture animation sets in its materials (0x4e4330), by its target code. 1 to 10: one of the
# material's texture slots (an index into `textures`; code 1 also sets `colour_texture`, and 5 and 10 name the same
# slot), given the picture the curve names. 11 to 18: the offset (the fourth value) of a row of the material's UV
# matrices at +0x200 (vs_UVMatrix01 and 23: u' = (u, v, 0, 1) . row): u then v of the layers 0 to 3.
TEXTURE_TARGETS = {1: ("texture", 0), 2: ("texture", 1), 3: ("texture", 2), 4: ("texture", 3), 5: ("texture", 4),
                   6: ("texture", 6), 7: ("texture", 11), 8: ("texture", 12), 9: ("texture", 7), 10: ("texture", 4),
                   11: ("u", 0), 12: ("u", 1), 13: ("u", 2), 14: ("u", 3),
                   15: ("v", 0), 16: ("v", 1), 17: ("v", 2), 18: ("v", 3)}


def texture_animations(d):
    """TANB (version 4): the materials whose textures change. {"rate", "entries"}, no entry in most scenes.

    rate: the frames a second of the times below (the float after the chunk, 30). An entry (0x4cfe80; the game makes
    a record of it at 0x4d5b60, updates it at 0x4e40a0 and applies it at 0x4e4330):
    - hash: a u32 (+0x00), the same for the same material from scene to scene: guess, a hash of a name. Not read by
      the functions above;
    - id: the u16 (+0x04) a script names the animation by (0x4e37d0 starts and stops the entries of an id), or None;
    - materials: the materials it changes, indices into UMTL (eight u16 at +0x06, 0xffff for none: one, two on 2);
    - bytes_40, bytes_48: one byte per material slot each (+0x40, +0x48), role unknown;
    - pictures: indices into TXGH, the pictures of every texture track one after the other (+0x18), and
      picture_counts: how many of them a track of each target code 0 to 10 has (+0x24; empty without pictures);
    - tracks: what it animates, each one joint of the curve (0x4cb460):
      value (the last value applied, 0), start (the frame it begins at), length (frames), playing, loops (past its
      end it starts again, else it stops on its last frame), wraps (before its start it is already looping, else
      it waits on its first frame), changed (0), target (TEXTURE_TARGETS) and, for a texture, its own `pictures`;
    - curve: `curve`'s fields: one joint per track, one channel. an3.texture_value evaluates a track."""
    end = struct.unpack_from(">I", d, 0)[0] + 4
    at = d.find(b"BNAT" + struct.pack(">I", 4), 0, end)
    if at < 0:
        return {"rate": 30.0, "entries": []}
    r = Reader(d, at)
    version = r.chunk("TANB")

    def track():
        t = {"value": r.u32(), "start": r.u16(), "length": r.u16(), "playing": r.u8() >= 1, "loops": r.u8() >= 1,
             "wraps": r.u8() >= 1, "changed": r.u8(), "target": r.u8()}
        t["start"] -= (t["start"] & 0x8000) * 2  # both are signed in the game
        t["length"] -= (t["length"] & 0x8000) * 2
        return t

    def entry():
        e = {"hash": r.u32(), "id": r.u16(), "materials": [r.u16() for _ in range(8)],
             "bytes_40": list(r.raw(8)), "bytes_48": list(r.raw(8))}
        e["id"] = None if e["id"] == 0xFFFF else e["id"]
        e["materials"] = [m for m in e["materials"] if m < 0x8000]
        e["pictures"], e["picture_counts"], e["tracks"] = r.array(r.u16), r.array(r.u16), r.array(track)
        first = 0
        for t in e["tracks"]:  # 0x4e43ca: the pictures of the texture tracks follow each other
            if t["target"] < 11:
                t["pictures"] = e["pictures"][first:first + e["picture_counts"][t["target"]]]
                first += len(t["pictures"])
        new, _, ref = r.header()
        if ref is not None:
            raise ValueError("a TANB curve shared with an earlier object: not met in the game's files")
        e["curve"] = curve(r) if new else None
        return e

    entries = r.array(entry)
    return {"version": version, "entries": entries, "rate": r.f32()}


# --- Writing: a scene rewritten in place, every size and count kept consistent (#172) --------------------------------

def pack_vertices(elements, stride, columns):
    """Rows of a vertex buffer: columns = {key: array (n, k)} in the reader's units (floats for formats 1-6, the bytes
    for 8 and 9: a normal as round(127 * (n + 1)), a colour as R, G, B, A). A key the format has but columns lacks is 0."""
    n = len(next(iter(columns.values())))
    out = np.zeros((n, stride), "u1")
    for key, fmt, off in elements:
        if key not in columns:
            continue
        t, k = FORMATS.get(fmt, ("u1", 4))
        v = np.asarray(columns[key], "f8")[:, :k]
        if v.shape[1] < k:  # a normal's or a colour's fourth byte: 255, as in the game's files
            v = np.c_[v, np.full((n, k - v.shape[1]), 255.0 if np.dtype(t) == np.uint8 else 0.0)]
        if np.dtype(t) == np.uint8:
            out[:, off:off + k] = np.clip(np.rint(v), 0, 255)
        else:
            out[:, off:off + k * np.dtype(t).itemsize] = np.ascontiguousarray(v.astype(t)).view("u1").reshape(n, -1)
    return out.tobytes()


def _bnds(d):
    """(offset of the first item, item count) of BNDS v18: u32 count, u32 count, u32 0, u32 4, then per draw 8 floats:
    world centre x y z, radius, half extent x y z, 1.0."""
    at = find_chunk(d, "BNDS", 0x12) + 8
    n = struct.unpack_from(">I", d, at)[0]
    return at + 16, n


def replace_geometry(d, parts, place=None):
    """The scene d with the geometry of its draws replaced: parts[i] = (vertex rows for the draw's first stream, as
    pack_vertices gives them, positions (n, 3), triangles (m, 3) local to the draw). Every draw must share one vertex
    buffer, one depth buffer and one index buffer (icon_torch_nxg.gsc and the other small scenes). The index buffer
    holds each draw's indices then its depth copy's; counts, bases, firsts, centres, extents, radii and BNDS follow,
    and the u32 at offset 0. place[i] (a 4x4 row matrix, the draw's placement) puts its BNDS item in the world."""
    draws, _ = meshes(d)
    vb, ib, svb = draws[0]["streams"][0][0], draws[0]["ib"], draws[0]["shadow_vb"]
    if len(parts) != len(draws) or any(m["streams"][0][0] is not vb or m["ib"] is not ib or m["shadow_vb"] is not svb
                                       or len(m["streams"]) != 1 for m in draws):
        raise ValueError("replace_geometry needs one shared stream, depth stream and index buffer, a part per draw")
    b = bytearray(d)
    rows, depth, idx = [], [], []
    base = first = 0
    bounds = []
    for m, (vrows, pos, tris) in zip(draws, parts):
        pos, tris = np.asarray(pos, "f4"), np.asarray(tris, np.int64).reshape(-1, 3)
        n = len(pos)
        if len(vrows) != n * vb["stride"] or (len(tris) and tris.max() >= n):
            raise ValueError("a part's rows, positions and triangles do not agree")
        lo, hi = pos.min(0), pos.max(0)
        centre, half = (lo + hi) / 2, (hi - lo) / 2
        radius = float(np.linalg.norm(pos - centre, axis=1).max())
        values = {"first": first, "count": tris.size, "base": base, "vertices": n, "u40": n, "shadow_base": base,
                  "shadow_first": first + tris.size, "shadow_base2": base}
        for k, v in values.items():
            struct.pack_into(">I", b, m["pos"][k], v)
        struct.pack_into(">4f", b, m["pos"]["center"], *centre, 1.0)
        struct.pack_into(">4f", b, m["pos"]["extent"], *half, 0.0)
        struct.pack_into(">f", b, m["pos"]["radius"], radius)
        bounds.append((centre, radius, half))
        rows.append(vrows)
        depth.append(pos.astype(">f4").tobytes())
        flat = tris.ravel().astype(">u2" if ib["size"] == 2 else ">u4").tobytes()
        idx += [flat, flat]
        base += n
        first += 2 * tris.size
    if base > 0xFFFF and ib["size"] == 2:
        raise ValueError("more than 65,535 vertices for 16-bit indices")
    at, count = _bnds(b)
    for i, (centre, radius, half) in enumerate(bounds[:count]):
        c = centre if place is None else (np.r_[centre, 1] @ np.asarray(place[i]))[:3]
        struct.pack_into(">7f", b, at + 32 * i, *c, radius * (1 if place is None else 1), *half)

    def buffer(start, count_at, size, data, n):
        return count_at, start + size, struct.pack(">I", n) + bytes(b[count_at + 4:start]) + data

    edits = [buffer(vb["at"], vb["at"] - 3 * len(vb["elements"]) - 8, vb["stride"] * vb["count"], b"".join(rows), base),
             buffer(svb["at"], svb["at"] - 3 * len(svb["elements"]) - 8, svb["stride"] * svb["count"], b"".join(depth), base),
             buffer(ib["at"], ib["at"] - 8, ib["size"] * ib["count"], b"".join(idx), first)]
    for start, end, data in sorted(edits, reverse=True):
        b[start:end] = data
    struct.pack_into(">I", b, 0, struct.unpack_from(">I", d, 0)[0] + len(b) - len(d))
    return bytes(b)


def extend_draw(d, k, pos, nor, uv, tris, colours=None):
    """The scene d with a model added to draw k: positions, normals and UVs (n, 3/3/2) in the draw's own space, and
    triangles local to them. The draw keeps its material, placement and display list entry, and draws its old
    geometry and the model. Its rows are copied to the end of its vertex buffer with the model's after them; each
    model vertex starts as a copy of the nearest old one (baked colour, light and lightmap coordinates, so it is lit
    like what it stands on), then gets its own position, normal, tangent and UV. Its indices, and its depth copy's,
    go to the end of the index buffer, its depth positions to the end of the depth buffer. No other draw moves: they
    keep their bases and firsts. Counts and the u32 at offset 0 follow. colours: {key: (n, 4) bytes} to use instead
    of the copied ones for those D3DCOLOR keys (2 the colour, 6 the baked light)."""
    draws, _ = meshes(d)
    m = draws[k]
    if len(m["streams"]) != 1:
        raise ValueError("extend_draw: a draw with one vertex stream only")
    vb, ib, svb = m["streams"][0][0], m["ib"], m["shadow_vb"]
    n_old, s_old = m["vertices"], m["u40"]
    pos, nor, uv = np.asarray(pos, "f4"), np.asarray(nor, "f4"), np.asarray(uv, "f4")
    tris = np.asarray(tris, np.int64).reshape(-1, 3)
    stride = vb["stride"]
    old_rows = np.frombuffer(d, "u1", n_old * stride, vb["at"] + m["base"] * stride).reshape(n_old, stride)
    old_pos = stream(d, vb, 0, m["base"], n_old)
    near = np.argmin(((pos[:, None, :] - old_pos[None, :, :]) ** 2).sum(2), 1)
    rows = old_rows[near].copy()
    tangent = np.cross(nor, np.where(np.abs(nor[:, 1:2]) > 0.9, [[1, 0, 0]], [[0, 1, 0]]))
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    for key, fmt, off in vb["elements"]:
        t, w = FORMATS.get(fmt, ("u1", 4))
        if key == 0:
            rows[:, off:off + 12] = pos.astype(">f4").view("u1").reshape(-1, 12)
        elif key in (1, 3) and np.dtype(t) == np.uint8:
            rows[:, off:off + 3] = np.clip(np.rint(127 * ((nor if key == 1 else tangent) + 1)), 0, 255)
        elif key == 5:
            size = np.dtype(t).itemsize
            rows[:, off:off + 2 * size] = np.ascontiguousarray(uv.astype(t)).view("u1").reshape(-1, 2 * size)
        elif colours and key in colours and fmt == 9:  # given colour or baked light (n, 4 bytes as stored)
            rows[:, off:off + 4] = np.clip(np.rint(np.asarray(colours[key], "f8")), 0, 255).astype("u1")
    old_idx = indices(d, ib, m["first"], m["count"])
    old_sidx = indices(d, ib, m["shadow_first"], m["count"])
    old_spos = np.frombuffer(d, ">f4", s_old * 3, svb["at"] + m["shadow_base"] * 12)
    idx = np.r_[old_idx, (tris + n_old).ravel()]
    sidx = np.r_[old_sidx, (tris + s_old).ravel()]
    t = ">u2" if ib["size"] == 2 else ">u4"
    if max(n_old, s_old) + len(pos) > (0xFFFF if ib["size"] == 2 else 0xFFFFFFFF):
        raise ValueError("too many vertices for the draw's index size")
    b = bytearray(d)
    every = np.r_[old_pos, pos]
    lo, hi = every.min(0), every.max(0)
    centre, half = (lo + hi) / 2, (hi - lo) / 2
    values = {"first": ib["count"], "count": idx.size, "base": vb["count"], "vertices": n_old + len(pos),
              "u40": s_old + len(pos), "shadow_base": svb["count"], "shadow_first": ib["count"] + idx.size,
              "shadow_base2": svb["count"]}
    for name, v in values.items():
        struct.pack_into(">I", b, m["pos"][name], v)
    struct.pack_into(">4f", b, m["pos"]["center"], *centre, 1.0)
    struct.pack_into(">4f", b, m["pos"]["extent"], *half, 0.0)
    struct.pack_into(">f", b, m["pos"]["radius"], float(np.linalg.norm(every - centre, axis=1).max()))
    disp = display(d)
    mine = [(c, mi) for c, (di, mi, _, _) in zip(placement_commands(disp), placements(disp)) if di == k]
    items = bnds_items(d, disp, [c for c, _ in mine])
    for c, mi in mine:
        if c in items:  # the world box of each placement of the draw grows too
            w = np.c_[every, np.ones(len(every))] @ matrix4(disp["matrices"][mi])
            b[:] = grow_bnds(bytes(b), items[c], w[:, :3].min(0), w[:, :3].max(0))
    edits = []
    for buf, data, n_new in ((vb, old_rows.tobytes() + rows.tobytes(), n_old + len(pos)),
                             (svb, old_spos.astype(">f4").tobytes() + pos.astype(">f4").tobytes(), s_old + len(pos)),
                             (ib, idx.astype(t).tobytes() + sidx.astype(t).tobytes(), 2 * idx.size)):
        size = buf["stride"] if buf["kind"] == "vb" else buf["size"]
        count_at = buf["at"] - (3 * len(buf["elements"]) + 8 if buf["kind"] == "vb" else 8)
        edits.append((buf["at"] + size * buf["count"], count_at, buf["count"] + n_new, data))
    for end, count_at, count, data in sorted(edits, reverse=True):
        b[end:end] = data
        struct.pack_into(">I", b, count_at, count)
    struct.pack_into(">I", b, 0, struct.unpack_from(">I", d, 0)[0] + len(b) - len(d))
    return bytes(b)


def set_matrix(d, k, m):
    """The scene with DISP matrix k replaced: m is 12 floats, 4 rows of 3 (the axes, then the position)."""
    b = bytearray(d)
    struct.pack_into(">12f", b, display(d)["matrices_at"][k], *m)
    return bytes(b)


def set_special(d, k, world, lo, hi, radius):
    """Special k of DISP placed: its two 4x4 matrices (rows, translation last) set to world, its box to lo..hi and its
    radius: the specials hold their own copy of the placement of the draws past the 0x87."""
    b = bytearray(d)
    at = display(d)["specials"][k]["floats_at"]
    m = np.asarray(world, "f4").ravel().tolist()
    struct.pack_into(">44f", b, at, *m, *m, *lo, 1.0, *hi, 1.0, 0.0, 0.0, 0.0, radius)
    return bytes(b)


def set_blend(d, k, blend):
    """Material k with its blend (byte 0 of render_bits): 0 opaque, 1 alpha, 2 additive."""
    b = bytearray(d)
    b[materials(d)["materials"][k]["pos"]["render_bits"]] = blend
    return bytes(b)


def dxt1(rgb):
    """DXT1 (BC1) blocks of an RGB image (h, w, 3) of uint8, h and w multiples of 4 or below 4: per 4 x 4 block the
    brightest and darkest colours as endpoints (565, the first above the second: four-colour mode), then for each pixel
    the nearest of the four colours, 2 bits, row by row. Little-endian, as DDS stores it."""
    rgb = np.asarray(rgb, np.float32)
    h, w = rgb.shape[:2]
    if h < 4 or w < 4:
        rgb = np.pad(rgb, ((0, max(4 - h, 0)), (0, max(4 - w, 0)), (0, 0)), mode="edge")
        h, w = rgb.shape[:2]
    blocks = rgb.reshape(h // 4, 4, w // 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 3)
    lum = blocks @ np.array([0.299, 0.587, 0.114], np.float32)
    hi = blocks[np.arange(len(blocks)), lum.argmax(1)]
    lo = blocks[np.arange(len(blocks)), lum.argmin(1)]

    def to565(c):
        c = np.rint(c / 255 * [31, 63, 31]).astype(np.uint32)
        return (c[:, 0] << 11) | (c[:, 1] << 5) | c[:, 2]

    def from565(v):
        return np.stack([(v >> 11) & 31, (v >> 5) & 63, v & 31], 1) * (255 / np.array([31, 63, 31]))

    c0, c1 = to565(hi), to565(lo)
    swap = c0 < c1
    c0[swap], c1[swap] = c1[swap], c0[swap]
    same = c0 == c1
    c1[same & (c0 > 0)] -= 1  # keep the four-colour mode
    c0[same & (c0 == 0)] = 1
    e0, e1 = from565(c0), from565(c1)
    palette = np.stack([e0, e1, (2 * e0 + e1) / 3, (e0 + 2 * e1) / 3], 1)  # (n, 4, 3)
    idx = ((blocks[:, :, None, :] - palette[:, None, :, :]) ** 2).sum(3).argmin(2).astype(np.uint32)
    bits = (idx << (2 * np.arange(16, dtype=np.uint32))).sum(1).astype(np.uint32)
    out = np.zeros((len(blocks), 8), np.uint8)
    out[:, 0:2] = c0.astype("<u2").view(np.uint8).reshape(-1, 2)
    out[:, 2:4] = c1.astype("<u2").view(np.uint8).reshape(-1, 2)
    out[:, 4:8] = bits.astype("<u4").view(np.uint8).reshape(-1, 4)
    return out.tobytes()


def dxt1_mips(rgb, size, mips):
    """The DXT1 data of a square image resampled to size, with mips levels (each half the last, by 2 x 2 means)."""
    rgb = np.asarray(rgb, np.float32)[..., :3]
    h, w = rgb.shape[:2]
    ys, xs = (np.arange(size) + 0.5) * h / size, (np.arange(size) + 0.5) * w / size
    level = rgb[ys.astype(int)[:, None], xs.astype(int)[None, :]]
    out = b""
    for i in range(mips):
        out += dxt1(np.clip(np.rint(level), 0, 255).astype(np.uint8))
        if level.shape[0] > 1:
            level = level.reshape(level.shape[0] // 2, 2, level.shape[1] // 2, 2, 3).mean((1, 3))
    return out


def replace_image(d, k, dds):
    """Texture k's DDS image replaced by dds, of the same size (same dimensions, format and mip count)."""
    t = textures(d)
    start = 4 + struct.unpack_from(">I", d, 0)[0] + sum(len(x["dds"]) for x in t[:k])
    if len(dds) != len(t[k]["dds"]):
        raise ValueError(f"image of {len(dds)} bytes for {len(t[k]['dds'])}")
    return d[:start] + dds + d[start + len(dds):]


# --- Writing a scene from nothing (#185) ------------------------------------------------------------------------------

class Writer:
    """Write side of the serializer, big-endian: what Reader reads. Every new array, pointer or byte array takes the
    next object id, from 0 (the game registers it right after its header, before its items); a reference is written
    0xc0000000 | (id + 1), then a count of 1, as the game writes them: its lookup (0x468140) takes the value minus 1
    (icon_torch rewritten by new_scene gives the game's own MESH bytes)."""

    def __init__(self, first_id):
        self.b = bytearray()
        self.next_id = first_id

    def u8(self, v):
        self.b += struct.pack(">B", v)

    def u16(self, v):
        self.b += struct.pack(">H", v)

    def u32(self, v):
        self.b += struct.pack(">I", v & 0xFFFFFFFF)

    def f32(self, v):
        self.b += struct.pack(">f", v)

    def raw(self, v):
        self.b += v

    def chunk(self, tag, version):
        self.raw(tag[::-1].encode())
        self.u32(version)

    def new(self, count):
        """The header of a new array of count items (or of a pointer, count 1): its id, or None when empty."""
        self.u32(count)
        if not count:
            return None
        self.next_id += 1
        return self.next_id - 1

    def ref(self, n):
        self.u32(0xC0000000 | (n + 1))
        self.u32(1)

    def array(self, items, write):
        if self.new(len(items)) is not None:
            for x in items:
                write(x)

    def bytes_array(self, v):
        self.new(len(v))
        self.raw(v)


def _write_vb(w, vb):
    """vb = {usage, elements [(key, format, offset)], count, data}: 0x518c00."""
    w.u32(vb["usage"])
    w.u32(vb["count"])
    w.u32(len(vb["elements"]))
    for key, fmt, off in vb["elements"]:
        w.u8(key)
        w.u16(fmt << 8 | off)
    w.raw(vb["data"])


def _write_ib(w, ib):
    w.u32(0)
    w.u32(len(ib) // 2)
    w.u32(2)
    w.raw(ib)


def _write_mesh(w, draws):
    """MESH v0x2f as a pointer (the u32 1 before the tag). Each draw names its vertex buffer, depth buffer and index
    buffer (m["vb"], m["svb"], m["ib"]): the first draw to use one writes it, the next ones reference it (as
    icon_torch's two draws)."""
    w.new(1)
    w.chunk("MESH", 0x2F)
    ids = {}

    def pointer(obj, write):
        if id(obj) in ids:
            w.ref(ids[id(obj)])
        else:
            ids[id(obj)] = w.new(1)
            write(w, obj)

    def draw(m):
        w.new(1)  # the streams: one, at offset 0
        pointer(m["vb"], _write_vb)
        w.u32(0)
        w.u32(0)  # no instance streams
        pointer(m["ib"], _write_ib)
        for k in ("first", "count", "base"):
            w.u32(m[k])
        w.u16(0)  # a triangle list
        w.u32(m["vertices"])
        w.u32(0)
        w.u32(0)  # no bytes
        w.u32(0)  # no morph
        w.u32(m["u70"])
        for v in (*m["center"], 1.0, *m["extent"], 0.0, m["radius"]):
            w.f32(v)
        w.u32(m["u34"])
        pointer(m["svb"], _write_vb)
        w.u32(0)
        w.u32(m["vertices"])
        pointer(m["ib"], _write_ib)
        for v in (m["base"], m["first"] + m["count"], m["base"]):
            w.u32(v)

    w.array(draws, draw)


def triangle_size(pos, tris):
    """What a draw holds at +0xa0 (read as "radius"): sqrt(mean triangle area / pi), the radius of a disc as big as
    its average triangle (every draw of hub_d and icon_torch). Not the bounding radius, which BNDS holds."""
    t = np.asarray(pos, "f8")[np.asarray(tris, np.int64).reshape(-1, 3)]
    area = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
    return float(np.sqrt(area.mean() / np.pi)) if len(area) else 0.0


def _write_txgh(w, entries):
    """TXGH v7 as a pointer: an array of a u32 0 per texture, then the headers (texture_entry). 3 + n objects, as
    the game counts them on hub_d and icon_torch."""
    w.new(1)
    w.chunk("TXGH", 7)
    w.array([0] * len(entries), w.u32)

    def entry(t):
        w.raw(bytes.fromhex(t["hash"]))
        for k in ("width", "height", "u_18"):
            w.u32(t[k])
        w.raw(bytes(t["flags"]))
        for k in ("u_1c", "u_20", "u_28", "u_24"):
            w.u32(t[k])
        w.u8(t["u_flag"])
        w.u32(t["u_38"])
        w.bytes_array(t["name"].encode("latin-1") + b"\0")
        w.u32(t["u_3c"])
        w.u32(t["u_40"])
        w.u16(t["number"])

    w.array(entries, entry)


def _write_bnds(w, boxes):
    """BNDS v0x12 (inline): u32 n twice, an empty vec4 array, then two vec4 per box: centre and radius, half extent
    and 1.0."""
    w.chunk("BNDS", 0x12)
    w.u32(len(boxes))
    w.u32(len(boxes))
    w.u32(0)
    if w.new(2 * len(boxes)) is not None:
        for lo, hi in boxes:
            lo, hi = np.asarray(lo, "f8"), np.asarray(hi, "f8")
            for v in (*(lo + hi) / 2, np.linalg.norm(hi - lo) / 2, *(hi - lo) / 2, 1.0):
                w.f32(float(v))


def _write_disp(w, source, groups, draws):
    """DISP v8 (inline). groups: [(material, [draw])], each a material block as hub_d's: 0x85 (the next block), 0x80
    (its material), 0x8b, 0xb0 (lightmap 0 of LMDT: none), then per draw 0x83 (its matrix, the identity) and 0xb3; then 0x84, 0x87 and 0x8e. One block
    of the lists after the commands per draw (draws: their count): its material and its 0xb3, one BNDS item, flag
    0x25, not a special. One entry of u_5c per material block (its 0x8b and 0x85), one group of every material block
    (u_68)."""
    w.chunk("DISP", 8)
    w.bytes_array(source.encode("latin-1") + b"\0")
    commands, u5c, block = [], [], {}
    for material, ds in groups:
        start = len(commands)
        commands += [(0x85, 1, start + 4 + 2 * len(ds)), (0x80, 3, material), (0x8B, 1, 0), (0xB0, 3, 0)]
        for di in ds:
            commands += [(0x83, 0, di), (0xB3, 0, di)]
            block[di] = (material, len(commands) - 1)
        u5c.append((start + 2, start))
    commands += [(0x84, 4, 0), (0x87, 0, 0), (0x8E, 0, 0)]
    w.array(commands, lambda c: (w.u8(c[0]), w.u8(c[1]), w.u32(c[2])))
    blocks = [block[di] for di in range(draws)]

    def write_block(b):
        w.u16(0)
        w.array([b[0]], w.u32)
        w.array([b[1]], w.u32)

    w.array(blocks, write_block)
    w.array([1] * draws, w.u16)
    w.array([b[0] for b in blocks], w.u32)
    for _ in range(3):
        w.array([0.0] * draws, w.f32)
    w.array(u5c, lambda p: (w.u32(p[0]), w.u32(p[1])))
    w.array([(0, 0, len(groups), 0, 0)], lambda g: (w.u32(g[0]), w.u32(g[1]), w.u16(g[2]), w.u16(g[3]), w.u32(g[4])))
    w.u32(0)  # no specials
    w.u32(0)  # +0x80, empty in every scene
    w.u8(0)
    w.u32(draws)
    w.bytes_array(bytes((draws + 7) // 8))  # the blocks that are specials: none
    w.bytes_array(bytes([0x25] * draws))
    w.array(range(draws), lambda _: (w.f32(0.0), w.f32(0.0)))
    w.u32(0)
    identity = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0]
    w.array(range(draws), lambda _: [w.f32(v) for v in identity])
    w.u32(0)  # no sprites


def _txgh_end(d):
    r = Reader(d, find_chunk(d, "TXGH", 7))
    r.chunk("TXGH")
    r.raw(4 * r.u32())
    r.array(lambda: texture_entry(r))
    return r.p


def _segments(d):
    """Offsets of a scene's top-level parts, from its readers: TXGH (its pointer) and its end, BNDS, MESH (its
    pointer), UMTL (its pointer), its materials and their end, its end, DISP and its end, the end of the serialized
    part."""
    umtl = find_chunk(d, "UMTL", 0x38)
    r = Reader(d, umtl)
    r.chunk("UMTL")
    r.u32()
    starts = []
    r.array(lambda: (starts.append(r.p), material(r))[1])
    return {"txgh": find_chunk(d, "TXGH", 7) - 4, "after_txgh": _txgh_end(d), "bnds": find_chunk(d, "BNDS", 0x12),
            "mesh": find_chunk(d, "MESH", 0x2F) - 4, "umtl": umtl - 4, "materials": starts, "materials_end": r.p,
            "umtl_end": materials(d)["end"], "disp": find_chunk(d, "DISP", 8), "disp_end": display(d)["end"],
            "end": 4 + struct.unpack_from(">I", d, 0)[0]}


def new_scene(template, minimal, parts, material, size=256, looks=None):
    """A scene written from nothing: one draw per part, one material and one texture per look, nothing of the
    template's.

    parts: [{columns {key: (n, k)} for the template draw's vertex format (pack_vertices), pos (n, 3), tris (m, 3),
    look (an index into looks)}], in the space of the level (identity placements). looks: [{rgb (h, w, 3) 0-255}];
    without it, each part is its own look and holds its rgb. From template (a scene's bytes): its
    head (INFO, NTBL), material number material (cloned, its colour texture set to the part's), the vertex format of
    a draw of that material, its colour texture's header (resized to size, DXT1) and its shader cache. From minimal (a
    small scene: levels/compassicons/icon_torch_nxg.gsc), the parts of a scene no part needs, copied as they are: CPUS
    (after LMDT) and everything after DISP. No chunk but MESH holds a reference (checked with tools/re/emu.py on
    hub_d), so only MESH's ids must be right: Writer counts every object as the game does (checked with
    build-time emulation: the head's 3, TXGH's 3 + one per texture, the item list's 2, BNDS's 1).

    A count copied from another scene breaks the level only later: the game loads it, then crashes on the next
    level (heap) or never leaves it. Every list sized by the draws, materials or textures is written here."""
    import hashlib
    if looks is None:
        looks, parts = parts, [{**p, "look": i} for i, p in enumerate(parts)]
    seg, small = _segments(template), _segments(minimal)
    mats = materials(template)["materials"]
    tex = textures(template)[mats[material]["textures"][0]]
    disp = display(template)
    draw = next(meshes(template)[0][di] for di, _, ma, _ in placements(disp) if ma == material)
    vb_t = draw["streams"][0][0]
    mips = int(np.log2(size)) + 1
    dds_head = bytearray(tex["dds"][:128])
    struct.pack_into("<III", dds_head, 12, size, size, size * size // 2)
    struct.pack_into("<I", dds_head, 28, mips)
    # the draws share one vertex, depth and index buffer (at their own base and first), a new one past 65,535
    # vertices, as the game's files do: a buffer of its own per draw broke the game's heap (a crash on the next level)
    draws, boxes, sets = [], [], []
    for p in parts:
        pos, tris = np.asarray(p["pos"], "f4"), np.asarray(p["tris"], np.int64).reshape(-1, 3)
        n = len(pos)
        if n > 0xFFFF:
            raise ValueError("more than 65,535 vertices in one material, for 16-bit indices")
        if not sets or sets[-1]["vertices"] + n > 0xFFFF:
            sets.append({"vertices": 0, "indices": 0, "rows": [], "depth": [], "ib": []})
        b = sets[-1]
        flat = tris.ravel().astype(">u2").tobytes()
        lo, hi = pos.min(0), pos.max(0)
        draws.append({"first": b["indices"], "count": tris.size, "base": b["vertices"], "vertices": n,
                      "u70": draw["u70"], "u34": draw["u34"], "center": (lo + hi) / 2 + 0.0, "extent": (hi - lo) / 2,
                      "radius": triangle_size(pos, tris), "set": len(sets) - 1})
        b["rows"].append(pack_vertices(vb_t["elements"], vb_t["stride"], {0: pos, **p["columns"]}))
        b["depth"].append(pos.astype(">f4").tobytes())
        b["ib"] += [flat, flat]  # the draw's indices, then its depth copy's
        b["vertices"] += n
        b["indices"] += 2 * tris.size
        boxes.append((lo, hi))
    made = [{"vb": {"usage": vb_t["usage"], "elements": vb_t["elements"], "count": b["vertices"],
                    "data": b"".join(b["rows"])},
             "svb": {"usage": draw["shadow_vb"]["usage"], "elements": [(0, 3, 0)], "count": b["vertices"],
                     "data": b"".join(b["depth"])},
             "ib": b"".join(b["ib"])} for b in sets]
    for m in draws:
        m.update(made[m.pop("set")])
    # textures: the template's header, a hash of its own (the game may share textures by hash)
    entries, images = [], []
    for i, p in enumerate(looks):
        dds = bytes(dds_head) + dxt1_mips(p["rgb"], size, mips)
        entries.append({**tex, "hash": hashlib.md5(dds).hexdigest(), "width": size, "height": size, "u_20": mips,
                        "name": f"blender/part{i}.nut", "number": i + 1})
        images.append(dds)
    w = Writer(3)
    w.raw(template[4:seg["txgh"]])  # NU20, INFO, NTBL: objects 0 to 2
    _write_txgh(w, entries)
    # between TXGH and BNDS, a pointer (u32 1), u32 1 and 0, then an array of the items (BNDS, DISP u_90): a
    # permutation of them in the game's files, 0, 1, 2... here
    w.new(1)
    w.raw(struct.pack(">2I", 1, 0))
    w.array(range(len(parts)), w.u16)
    _write_bnds(w, boxes)
    _write_mesh(w, draws)
    # UMTL: the template's header, n clones of the material, then its shader cache and tail as they are
    start, end = seg["materials"][material], (seg["materials"] + [seg["materials_end"]])[material + 1]
    raw = template[start:end]
    at = mats[material]["pos"]["textures"] - start
    at2 = mats[material]["pos"]["colour_texture"] - start
    w.new(1)
    w.chunk("UMTL", 0x38)
    w.u32(len(looks))
    w.new(len(looks))
    for i in range(len(looks)):
        m = bytearray(raw)
        struct.pack_into(">16I", m, at, i, *[0xFFFFFFFF] * 15)
        struct.pack_into(">I", m, at2, i)
        w.raw(bytes(m))
    w.raw(template[seg["materials_end"]:seg["umtl_end"]])
    # LMDT v2 with one lightmap, entry 0 of hub_d's: none (type 6, no texture, scale 1, 1); then minimal's CPUS
    w.new(1)
    w.chunk("LMDT", 2)
    w.u32(1)
    w.raw(struct.pack(">9I2f", 6, *[0xFFFFFFFF, 0, 0, 0] * 2, 1.0, 1.0))
    w.raw(minimal[find_chunk(minimal, "CPUS", 1) - 4:small["disp"]])
    groups = [(k, [i for i, p in enumerate(parts) if p["look"] == k]) for k in range(len(looks))]
    _write_disp(w, disp["source"], [g for g in groups if g[1]], len(parts))
    # minimal's tail, its META (v0x12: a name per texture, "Lightmap" for a lightmap, then the rest) rewritten
    tail = minimal[small["disp_end"]:small["end"]]
    at = tail.find(b"ATEM\0\0\0\x12")
    if at < 0:
        raise ValueError("no META in the minimal scene")
    p = at + 12
    for _ in range(struct.unpack_from(">I", tail, at + 8)[0]):
        p += 4 + struct.unpack_from(">I", tail, p)[0]
    w.raw(tail[:at + 8])
    w.u32(len(entries))
    for t in entries:
        w.bytes_array(t["name"].encode("latin-1") + b"\0")
    w.raw(tail[p:])
    out = struct.pack(">I", len(w.b)) + bytes(w.b)
    return out + b"".join(images)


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
