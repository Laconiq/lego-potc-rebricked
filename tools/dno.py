"""Collision files (.dno): every list of the file, as the game reads them.

    python tools/dno.py <archive path or file>      what the file holds, object by object

A .dno is the physics of a scene, of a character or of a vehicle: named objects, each with a place and one or more
shapes (a box, a sphere, a hull, a rope, a mesh...), and the joints between two objects. Big-endian. The layout
comes from the game's own reader (0x9a03b0, which checks the `SERIALISED` header), run on the 321 files of the game
in an emulator (tools/re/emu_dno.py): every read of this module is at the offset and of the size of the game's, and
both end on the last byte of every file. What a field means is inferred from its values unless said otherwise.

u32 size of the rest, `SERIALISED` and a zero, u32 version (20), then twelve lists, each a u16 count, a u32 version
and its items:

| # | Version | Item |
|---|---|---|
| 0 | 1, 2 | names: u32 length with the zero, the text |
| 1 | 1 | matrices: 16 f32, rows, the place in the last one |
| 2 | 2 to 6 | objects (OBJECT below) |
| 3 | 1 | always empty |
| 4 | 4 | joints between two objects (JOINT) |
| 5 | 1, 2 | shapes (SHAPE) |
| 6 | 1 | ropes: u16 count, 3 u8, that many points (vec3) |
| 7 | 1 | 4 u8, 2 u16, u8: not understood (12 in the game: Davy Jones, the Kraken...) |
| 8 | 1 | always empty |
| 9 | 2 | hulls (convex solids, HULL) |
| 10 | 1 | meshes (the ground: tools/terr.py) |
| 11 | 1 | always empty |

OBJECT: 3 f32, u16 its name, u16 its matrix, 8 u8 (the first is 0 for an object that does not move, 1 for one the
physics moves, 2 for one the game moves), 3 f32, u8 count and that many u16, 2 u8, then from version 2 a u8 and
3 f32, from 3 a u32, from 4 two u32, from 6 a u16. The game's reader gives the sizes and the version tests.

SHAPE: vec3 size, f32 radius (only a rope has one, its thickness; -1 otherwise), u16 its object (65535: none),
u16 its matrix (65535: none; it is the shape's place on its object, not in the level), u16 its number in the list
its kind uses (hulls, meshes or ropes; 65535 otherwise), u16, 3 u8, u8 kind, 2 u8, and from version 2 an f32.
The kinds, each built by its own case of 0x9a04b0, which says what it takes from the size: 1 sphere (the radius,
first), 2 capsule (radius, then half the height, ends included), 3 box (the three half sizes), 4 hull, 5 mesh,
6 rope, 7 a solid made from the three sizes (named ellipsoid here: skulls, fish, sand castles), 10 cylinder (radius,
half height). 8 and 9 exist in the code and in no file. Capsules and cylinders are taken to stand along y.

JOINT: 23 f32 (two anchors, axes, then limits: 45 and -45 are degrees, 3.4e38 is no limit), 2 u16 the two objects,
u8 kind, 3 u8, u16 its name, 3 f32, 2 u32.

HULL: 16 f32, 5 u16 counts (n, n, faces, corners, n: n is twice the number of edges), the corners (vec3, u16
count, u16 first), a plane per face (unit normal and a zero), a (count, first) pair of u16 per face, then three
lists of n u16. The first list gives the corners around each face (checked: they lie in one plane with the face's
normal, in the 1,069 hulls); the two others, taken by a corner's count and first, hold face numbers and corner
numbers (likely the faces and the corners around it).

MESH: tools/terr.py, then one (u8, u8, u16, u8) per surface type, which that module does not know of.
"""
import re
import struct
import sys

# The kind of a shape: the game builds each one in its own case of 0x9a04b0. 8 and 9 are in no file.
KINDS = {1: "sphere", 2: "capsule", 3: "box", 4: "hull", 5: "mesh", 6: "rope", 7: "ellipsoid", 10: "cylinder"}
ITEMS = {4: "hulls", 5: "meshes", 6: "ropes"}  # the list the `item` of a shape counts in
MOTIONS = {0: "fixed", 1: "physics", 2: "moved"}
NONE = 0xFFFF


class Reader:
    """Big-endian reads from `data`, each noted in `trace` as (offset, size) when a list is given."""

    def __init__(self, data, at=0, trace=None):
        self.data, self.at, self.trace = data, at, trace

    def take(self, fmt):
        """The values of a struct format, one read per value (as the game does)."""
        out = []
        for c in re.sub(r"(\d+)(\w)", lambda m: m[2] * int(m[1]), fmt):
            n = struct.calcsize(">" + c)
            if self.at + n > len(self.data):
                raise ValueError(f"read past the end at {self.at:#x}")
            if self.trace is not None:
                self.trace.append((self.at, n))
            out.append(struct.unpack_from(">" + c, self.data, self.at)[0])
            self.at += n
        return out

    def one(self, c):
        return self.take(c)[0]

    def text(self):
        n = self.one("I")
        raw = self.data[self.at:self.at + n]
        if self.trace is not None:
            self.trace += [(self.at + i, 1) for i in range(n)]
        self.at += n
        return raw.split(b"\0")[0].decode("latin-1")


def _object(r, version):
    o = {"numbers": r.take("3f")}
    o["name"], o["matrix"] = r.take("HH")
    o["flags"] = r.take("8B")
    o["motion"] = o["flags"][0]
    o["scale"] = r.take("3f")
    o["links"] = r.take("H" * r.one("B"))
    o["flags"] += r.take("BB")
    if version > 1:
        o["flags"] += r.take("B")
        o["more"] = r.take("3f")
    if version > 2:
        o["more"] += r.take("I")
    if version > 3:
        o["more"] += r.take("II")
    if version > 5:
        o["more"] += r.take("H")
    return o


def _shape(r, version):
    s = {"size": r.take("3f"), "radius": r.one("f")}
    s["object"], s["matrix"], s["item"], s["number"] = r.take("4H")
    flags = r.take("6B")
    s["kind"], s["flags"] = flags[3], flags[:3] + flags[4:]
    if version > 1:
        s["last"] = r.one("f")
    return s


def _joint(r, version):
    j = {"numbers": r.take("23f"), "objects": r.take("HH")}
    j["kind"], *j["flags"] = r.take("4B")
    j["name"] = r.one("H")
    j["more"] = r.take("3fII")
    return j


def _rope(r, version):
    n, *flags = r.take("H3B")
    return {"flags": flags, "points": [r.take("3f") for _ in range(n)]}


def _group(r, version):
    return {"values": r.take("4BHHB")}


def _hull(r, version):
    h = {"numbers": r.take("16f")}
    a, b, faces, corners, c = h["counts"] = r.take("5H")
    h["corners"] = [r.take("3fHH") for _ in range(corners)]
    h["planes"] = [r.take("4f") for _ in range(faces)]
    h["faces"] = [r.take("HH") for _ in range(faces)]
    h["edges"] = [r.take("H" * n) for n in (a, b, c)]
    return h


def _mesh(r, version):
    """A mesh, as tools/terr.py reads it: here its counts and where its vertices start."""
    counts_at = r.at
    nv, nn, nf, nl, surfaces = r.take("5I")
    m = {"counts_at": counts_at, "at": r.at, "vertices": nv, "nodes": nn, "faces": nf, "leaves": nl,
         "surfaces": surfaces}
    lo = [3.4e38] * 3
    hi = [-3.4e38] * 3
    for _ in range(nv):
        p = r.take("3f")
        lo, hi = [min(a, b) for a, b in zip(lo, p)], [max(a, b) for a, b in zip(hi, p)]
    m["min"], m["max"] = lo, hi
    for _ in range(nf):
        r.take("5H")
    for _ in range(nl):
        r.take("3fI3fI")
    for _ in range(nf):
        r.take("HH")
    r.take("B" * nf)
    for _ in range(nn):
        r.take("ffHB")
    m["end"] = r.at
    m["surface_types"] = [r.take("BBHB") for _ in range(surfaces)]
    return m


LISTS = (("names", lambda r, v: r.text()), ("matrices", lambda r, v: r.take("16f")), ("objects", _object),
         ("list3", None), ("joints", _joint), ("shapes", _shape), ("ropes", _rope), ("groups", _group),
         ("list8", None), ("hulls", _hull), ("meshes", _mesh), ("list11", None))


def read(data, trace=None):
    """The lists of a .dno by name (LISTS), with "version" and "versions" (of each list). Raises ValueError when the
    file does not end where the lists do."""
    if data[4:15] != b"SERIALISED\0":
        raise ValueError("not a serialised collision file")
    r = Reader(data, 15, trace)
    if trace is not None:
        trace.append((4, 11))
    out = {"version": r.one("I"), "versions": {}}
    for name, item in LISTS:
        count, version = r.take("HI")
        if count and item is None:
            raise ValueError(f"{name} holds {count} items")
        out["versions"][name] = version
        out[name] = [item(r, version) for _ in range(count)]
    if r.at != len(data) or struct.unpack_from(">I", data, 0)[0] != len(data) - 4:
        raise ValueError(f"lists end at {r.at:#x} of {len(data):#x}")
    return out


def matrix(d, shape):
    """The 4x4 matrix (numpy, rows, the place in the last) that takes a shape to the file's space: its own, which
    is its place on its object, times its object's."""
    import numpy as np
    m = np.eye(4)
    if shape["matrix"] != NONE:
        m = np.array(d["matrices"][shape["matrix"]]).reshape(4, 4)
    if shape["object"] != NONE and d["objects"][shape["object"]]["matrix"] != NONE:
        m = m @ np.array(d["matrices"][d["objects"][shape["object"]]["matrix"]]).reshape(4, 4)
    return m


def owner(d, shape):
    """(name, how it moves) of the object a shape belongs to; ("", "") without one."""
    if shape["object"] == NONE:
        return "", ""
    o = d["objects"][shape["object"]]
    return (d["names"][o["name"]] if o["name"] != NONE else ""), MOTIONS.get(o["motion"], str(o["motion"]))


def _round(rings, radii, heights, n=12):
    """A solid of revolution around y: rings of n points at the given radii and heights, closed at both ends."""
    import math
    points = [(r * math.cos(2 * math.pi * k / n), h, r * math.sin(2 * math.pi * k / n))
              for r, h in zip(radii, heights) for k in range(n)]
    faces = [[i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k]
             for i in range(rings - 1) for k in range(n)]
    return points, faces + [list(range(n))[::-1], list(range((rings - 1) * n, rings * n))]


def solid(d, shape):
    """(points, faces, edges) of a shape that is not a mesh, in the file's space, to draw it: a box, a hull and a
    rope are exact, the round ones are drawn with 12 sides."""
    import math
    import numpy as np
    kind, (a, b, c) = shape["kind"], shape["size"]
    edges = []
    if kind == 3:
        points = [(x * a, y * b, z * c) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        faces = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
    elif kind in (1, 7):
        x, y, z = (a, a, a) if kind == 1 else (a, b, c)
        angles = [math.pi * (i + 0.5) / 6 for i in range(6)]
        points, faces = _round(6, [math.sin(t) for t in angles], [-math.cos(t) for t in angles])
        points = [(px * x, py * y, pz * z) for px, py, pz in points]
    elif kind == 2:
        straight = max(b - a, 0.0)
        angles = [math.pi / 2 * (i + 0.5) / 3 for i in range(3)]
        low = [(a * math.sin(t), -straight - a * math.cos(t)) for t in angles]
        rings = low + [(r, -h) for r, h in reversed(low)]
        points, faces = _round(6, [r for r, _ in rings], [h for _, h in rings])
    elif kind == 10:
        points, faces = _round(2, [a, a], [-b, b])
    elif kind == 4:
        hull = d["hulls"][shape["item"]]
        points = [tuple(p[:3]) for p in hull["corners"]]
        faces = [list(hull["edges"][0][first:first + count]) for count, first in hull["faces"]]
    elif kind == 6:
        points = [tuple(p) for p in d["ropes"][shape["item"]]["points"]]
        faces, edges = [], [(i, i + 1) for i in range(len(points) - 1)]
    else:
        raise ValueError(f"shape of kind {kind}")
    world = np.c_[np.array(points, float).reshape(-1, 3), np.ones(len(points))] @ matrix(d, shape)
    return world[:, :3].tolist(), faces, edges


if __name__ == "__main__":
    import guard
    guard.limit()
    from pathlib import Path
    if Path(sys.argv[1]).exists():
        data = Path(sys.argv[1]).read_bytes()
    else:
        import dat
        data = dat.load(sys.argv[1])
    d = read(data)
    print({name: len(d[name]) for name, _ in LISTS})
    for n, s in enumerate(d["shapes"]):
        print(n, KINDS.get(s["kind"], s["kind"]), *owner(d, s), [round(v, 3) for v in s["size"]],
              [round(float(v), 3) for v in matrix(d, s)[3, :3]])
    for j in d["joints"]:
        print("joint", j["kind"], d["names"][j["name"]] if j["name"] != NONE else "",
              [owner(d, {"object": k})[0] for k in j["objects"]])
