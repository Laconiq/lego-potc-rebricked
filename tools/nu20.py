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
