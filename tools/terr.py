"""Ground collision (`*_terr.dno`): read a mesh, add faces to it.

The format is in docs/seamless-harbor.md ("Ground collision format"); seamless_patch.meshes finds the meshes of a file.
What this module adds, from reading every harbor ground and the smallest one
(`1-5islademuerta_midtro1a_terr.dno`):

- **The tree** is stored depth first. An inner node's first child is the next node, its second the node its u16 names.
  Along the node's axis, its first float is at least the greatest value of the second child's leaves and its second
  float at most the smallest of the first child's: the first child holds the greater side. The bounds are loose (often
  one value for both, a split plane): every node of the three harbor grounds keeps them, two thirds of them exactly. A leaf (axis 3) has the number of its leaf
  as u16; its two floats are leftovers with no pattern in the game's files (Hub_D, Hub_A: none is 3n or 3n + 1),
  so the game does not read them. build writes the bits of 3n and 3n + 1 (n: the node number), which holds.
- **Winding**: on a floor, cross(b - a, c - a) points down: the faces turn clockwise seen from their walkable side.
- The u32 at offset 0 is the file size minus 4. Nothing else in the file counts bytes, so a mesh can grow in place.

add_faces puts each new face into the leaf of the nearest face, so the tree keeps its shape: the leaf's box grows,
and so does every split value above it that the box now passes. Each new face is written as triangles, copies the
flags and the two u16 of the nearest triangle turned the same way, and the surface type (the footsteps) of the
nearest face turned the same way.

build writes a ground from nothing (a new level's): every polygon as triangles, its own vertices, a new tree.

**The face's 12-bit value follows its shape**, it is not a flag to copy: four 3-bit fields, each bit set by how two
corners compare on one axis (bit 1, corner 0 against 3 on x, holds in 96% of the faces of Hub_D; bits 0, 2, 4 near
85%). On 41,713 triangles of 400 grounds, the signs of x, y and z of corners 0-1, 0-2 and 1-2 give the value in 94%;
code_table learns it from them. It decides whether the face holds: Hub_D's ground rebuilt with every face's own
value holds the player; with another face's value (the template's, most alike in normal) or 0, he falls through
(checked in game in a room made in Blender, Hub_R). Coplanar neighbours share a value only in 10% of the pairs.

Not decoded: the two u16 of a face, each three 5-bit fields after a top bit (one u16 per triangle of a quad, the
second 0 for a triangle; the game keeps them with each triangle it builds). Hub_D rebuilt with others' u16 still
holds, so build takes them from the template's triangle most alike in normal.
"""
import struct

import numpy as np

import seamless_patch as sp


def read(dno, k=0):
    """Mesh k of a ground file, as numpy arrays and the offsets of its parts."""
    at, nv, nn, nf, nl = sp.meshes(dno)[k]
    m = {"counts_at": at - 20, "nv": nv, "nn": nn, "nf": nf, "nl": nl}
    o = at
    m["vertices"] = np.frombuffer(dno, ">f4", nv * 3, o).reshape(nv, 3).astype("f8")
    o += nv * 12
    m["faces"] = np.frombuffer(dno, ">u2", nf * 5, o).reshape(nf, 5).astype(np.int64)
    o += nf * 10
    leaves = np.frombuffer(dno, "u1", nl * 32, o).reshape(nl, 32)
    m["leaf_lo"] = leaves[:, :12].copy().view(">f4").astype("f8")
    m["leaf_n"] = leaves[:, 12:16].copy().view(">u4").ravel().astype(np.int64)
    m["leaf_hi"] = leaves[:, 16:28].copy().view(">f4").astype("f8")
    m["leaf_first"] = leaves[:, 28:32].copy().view(">u4").ravel().astype(np.int64)
    o += nl * 32
    m["extra"] = np.frombuffer(dno, ">u2", nf * 2, o).reshape(nf, 2).astype(np.int64)
    o += nf * 4
    m["surface"] = np.frombuffer(dno, "u1", nf, o).astype(np.int64)
    o += nf
    m["nodes"] = [struct.unpack_from(">2fHB", dno, o + i * 11) for i in range(nn)]
    m["end"] = o + nn * 11
    m["surfaces"] = struct.unpack_from(">I", dno, at - 4)[0]
    return m


def normals(m, faces=None):
    """Each face's normal from its first three corners, as the game winds them (a floor's points down)."""
    v, f = m["vertices"], m["faces"] if faces is None else faces
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def write(m):
    """The bytes of a mesh: its five counts and its parts."""
    nv, nf, nl = len(m["vertices"]), len(m["faces"]), len(m["leaf_n"])
    out = [struct.pack(">5I", nv, len(m["nodes"]), nf, nl, m["surfaces"]),
           m["vertices"].astype(">f4").tobytes(), m["faces"].astype(">u2").tobytes()]
    for i in range(nl):
        out.append(struct.pack(">3fI3fI", *m["leaf_lo"][i], m["leaf_n"][i], *m["leaf_hi"][i], m["leaf_first"][i]))
    out += [m["extra"].astype(">u2").tobytes(), m["surface"].astype("u1").tobytes()]
    out += [struct.pack(">2fHB", *node) for node in m["nodes"]]
    return b"".join(out)


def check(m):
    """Raises if the tree does not bound the leaves as the game's do (see the module's docstring)."""
    nodes = m["nodes"]

    def walk(i):
        a, b, r, axis = nodes[i]
        if axis == 3:
            return m["leaf_lo"][r], m["leaf_hi"][r], i + 1
        lo1, hi1, j = walk(i + 1)
        if j != r:
            raise ValueError(f"node {i}: second child at {r}, expected {j}")
        lo2, hi2, end = walk(r)
        if not (np.float32(b) <= np.float32(lo1[axis]) + 1e-6 and np.float32(a) >= np.float32(hi2[axis]) - 1e-6):
            raise ValueError(f"node {i}: split ({a}, {b}) against ({hi2[axis]}, {lo1[axis]})")
        return np.minimum(lo1, lo2), np.maximum(hi1, hi2), end

    walk(0)
    first = np.r_[0, np.cumsum(m["leaf_n"])[:-1]]
    if (m["leaf_first"] != first).any() or m["leaf_n"].sum() != len(m["faces"]):
        raise ValueError("the leaves do not list the faces in order")


def add_faces(dno, polygons, k=0):
    """The ground file with polygons added to its mesh k. polygons: [(points, up)], 3 or more points (x, y, z) in
    game space in order around a flat convex face, up the side the player stands on or is stopped by (the outward
    normal). Each polygon is written as triangles, quads cut along their shorter diagonal as the game's exporter cut
    them: some new quads did not hold the player, depending on which corner came first, where the same quads as two
    triangles did (checked in game on Hub_A's pier). Returns (bytes, [leaf of each polygon])."""
    m = read(dno, k)
    v, faces = m["vertices"], m["faces"]
    face_n = normals(m)
    face_c = v[faces[:, :4]].mean(1)
    tri = (faces[:, 2] == faces[:, 3]) | (faces[:, 3] == faces[:, 0]) | (faces[:, 1] == faces[:, 2]) | (faces[:, 0] == faces[:, 1])
    face_leaf = np.repeat(np.arange(len(m["leaf_n"])), m["leaf_n"])
    new_v, new_f, new_x, new_s, where = [], [], [], [], []

    def corner(q):  # corners shared between the new faces, as the game's meshes share them
        for j, w in enumerate(new_v):
            if np.abs(w - q).max() < 1e-5:
                return len(v) + j
        new_v.append(q)
        return len(v) + len(new_v) - 1

    for points, up in polygons:
        p = np.asarray(points, "f8")
        if len(p) < 3:
            raise ValueError("a face has 3 points or more")
        up = np.asarray(up, "f8") / np.linalg.norm(up)
        if np.dot(np.cross(p[1] - p[0], p[2] - p[0]), up) > 0:  # the game's winding: the normal away from up
            p = p[::-1]
        if len(p) == 4 and np.linalg.norm(p[3] - p[1]) < np.linalg.norm(p[2] - p[0]):
            p = np.roll(p, -1, axis=0)
        lo, hi = p.min(0), p.max(0)
        # the leaf of the nearest face; as templates the nearest faces turned the same way: a triangle for the flags
        # and the two u16 (a triangle's second is 0), any face for the surface type (the footsteps): a box on the
        # pier joins the pier's leaf and takes its wood
        d = np.linalg.norm(face_c - p.mean(0), axis=1)
        leaf = int(face_leaf[np.argmin(d)])
        facing = face_n @ -up > 0.7
        best = int(np.argmin(np.where(facing & tri, d, np.inf))) if (facing & tri).any() else int(np.argmin(d))
        ground = int(np.argmin(np.where(facing, d, np.inf))) if facing.any() else int(np.argmin(d))
        for i in range(1, len(p) - 1):
            a, b, c = corner(p[0]), corner(p[i]), corner(p[i + 1])
            new_f.append((leaf, [a, b, c, c, faces[best, 4]]))
            new_x.append(m["extra"][best])
            new_s.append(m["surface"][ground])
        where.append(leaf)
        m["leaf_lo"][leaf] = np.minimum(m["leaf_lo"][leaf], lo)
        m["leaf_hi"][leaf] = np.maximum(m["leaf_hi"][leaf], hi)
    # faces: each new one goes at the end of its leaf's range
    order, extra, surface = [], [], []
    for leaf in range(len(m["leaf_n"])):
        s, n = m["leaf_first"][leaf], m["leaf_n"][leaf]
        order += [faces[i] for i in range(s, s + n)]
        extra += [m["extra"][i] for i in range(s, s + n)]
        surface += [m["surface"][i] for i in range(s, s + n)]
        for (lf, f), x, su in zip(new_f, new_x, new_s):
            if lf == leaf:
                order.append(np.array(f, np.int64)); extra.append(x); surface.append(su)
        m["leaf_n"][leaf] = n + sum(1 for lf, _ in new_f if lf == leaf)
    m["leaf_first"] = np.r_[0, np.cumsum(m["leaf_n"])[:-1]]
    faces, m["extra"], m["surface"] = np.array(order), np.array(extra), np.array(surface)
    # vertices: kept sorted by x, the faces renumbered
    every = np.r_[v, np.array(new_v)]
    sort = np.argsort(every[:, 0], kind="stable")
    rank = np.empty(len(sort), np.int64)
    rank[sort] = np.arange(len(sort))
    faces[:, :4] = rank[faces[:, :4]]
    m["vertices"], m["faces"] = every[sort], faces
    if len(every) > 0xFFFF:
        raise ValueError("too many vertices for u16 indices")
    m["nodes"] = _refit(m)
    check(m)
    body = write(m)
    out = dno[:m["counts_at"]] + body + dno[m["end"]:]
    return struct.pack(">I", len(out) - 4) + out[4:], where


PAIRS = ((0, 1), (0, 2), (1, 2))


def pattern(a, b, c):
    """How a triangle's corners compare on each axis: for 0-1, 0-2 and 1-2, the sign of each of x, y, z (0 within
    0.1 mm). The 12-bit value of a face follows it (see code_table)."""
    p = (np.asarray(a, "f8"), np.asarray(b, "f8"), np.asarray(c, "f8"))
    return tuple(int(np.sign(round(float(p[i][ax] - p[j][ax]), 4))) for i, j in PAIRS for ax in range(3))


_CODES = None


def code_table(limit=200):
    """{pattern: 12-bit value} learnt from the triangles of the game's grounds: the value its triangles with that
    pattern have most often. Not decoded, but it must be right: the same ground, rebuilt with each face's own value,
    holds the player; with the value of another face turned the same way, or 0, the player falls through everything
    (checked in game on Hub_D's room). Each bit follows one comparison of two corners on one axis in about 85% of the
    triangles, the whole pattern in 94% (41,713 triangles of 400 grounds)."""
    global _CODES
    if _CODES is None:
        import collections
        import dat
        seen = collections.defaultdict(collections.Counter)
        for path in sorted(k for k in dat.A if k.endswith("_terr.dno"))[:limit]:
            try:
                m = read(dat.load(path))
            except Exception:
                continue
            f, v = m["faces"], m["vertices"]
            for i in np.where(f[:, 2] == f[:, 3])[0]:
                seen[pattern(v[f[i, 0]], v[f[i, 1]], v[f[i, 2]])][int(f[i, 4])] += 1
        _CODES = {k: c.most_common(1)[0][0] for k, c in seen.items()}
    return _CODES


def code_of(a, b, c):
    """The 12-bit value of a new triangle: code_table's for its pattern, or for the pattern nearest to it."""
    table, key = code_table(), pattern(a, b, c)
    if key in table:
        return table[key]
    near = max(table, key=lambda k: sum(x == y for x, y in zip(k, key)))
    return table[near]


def build(dno, polygons, k=0, leaf_size=4, attributes=None):
    """A ground written from nothing into the file of another (dno, whose mesh k it replaces; the rest of the file,
    its entity and its surface table, is kept): polygons as for add_faces, written as triangles. Each triangle's
    12-bit value comes from code_of (it must be right: the template's does not hold the player); its two u16 and its
    surface type from the template's triangle turned most like it. attributes, (value, u16 pair, surface) or a
    function of the face number giving them, replaces all three (to rebuild a ground of the game with its own). The
    tree is built as the game's look: split along the longest side of the faces' centres at their median, the greater
    half first, down to leaf_size faces; a leaf node holds its leaf's number, the bits of 3n and 3n + 1 as floats (n
    its node number), and axis 3. Returns the bytes."""
    t = read(dno, k)
    tv, tf = t["vertices"], t["faces"]
    t_n = normals(t)
    t_tri = (tf[:, 2] == tf[:, 3]) | (tf[:, 3] == tf[:, 0]) | (tf[:, 1] == tf[:, 2]) | (tf[:, 0] == tf[:, 1])
    verts, faces, extra, surface = [], [], [], []

    def corner(q):
        for j, w in enumerate(verts):
            if np.abs(w - q).max() < 1e-5:
                return j
        verts.append(np.asarray(q, "f8"))
        return len(verts) - 1

    for points, up in polygons:
        p = np.asarray(points, "f8")
        up = np.asarray(up, "f8") / np.linalg.norm(up)
        if np.dot(np.cross(p[1] - p[0], p[2] - p[0]), up) > 0:  # the game's winding: the normal away from up
            p = p[::-1]
        if len(p) == 4 and np.linalg.norm(p[3] - p[1]) < np.linalg.norm(p[2] - p[0]):
            p = np.roll(p, -1, axis=0)
        like = t_n @ -up
        best = int(np.argmax(np.where(t_tri, like, -2)))
        if attributes is None:
            flag, ex, su = tf[best, 4], t["extra"][best], t["surface"][best]
        elif callable(attributes):
            flag, ex, su = attributes(len(faces))
        else:
            flag, ex, su = attributes
        for i in range(1, len(p) - 1):
            a, b, c = corner(p[0]), corner(p[i]), corner(p[i + 1])
            faces.append([a, b, c, c, code_of(p[0], p[i], p[i + 1]) if attributes is None else flag])
            extra.append(np.asarray(ex))
            surface.append(su)
    v = np.array(verts)
    if len(v) > 0xFFFF:
        raise ValueError("too many vertices for u16 indices")
    faces, extra, surface = np.array(faces, np.int64), np.array(extra, np.int64), np.array(surface, np.int64)
    lo_f, hi_f = v[faces[:, :3]].min(1), v[faces[:, :3]].max(1)
    centre = (lo_f + hi_f) / 2
    nodes, leaves, order = [], [], []

    def split(ids):
        at = len(nodes)
        nodes.append(None)
        if len(ids) <= leaf_size:
            nodes[at] = (struct.unpack(">f", struct.pack(">I", 3 * at))[0],
                         struct.unpack(">f", struct.pack(">I", 3 * at + 1))[0], len(leaves), 3)
            leaves.append((lo_f[ids].min(0), hi_f[ids].max(0), len(ids), len(order)))
            order.extend(ids)
            return lo_f[ids].min(0), hi_f[ids].max(0)
        c = centre[ids]
        axis = int(np.argmax(c.max(0) - c.min(0)))
        ids = ids[np.argsort(-c[:, axis], kind="stable")]  # the greater side first
        half = len(ids) // 2
        lo1, hi1 = split(ids[:half])
        second = len(nodes)
        lo2, hi2 = split(ids[half:])
        nodes[at] = (float(hi2[axis]), float(lo1[axis]), second, axis)
        return np.minimum(lo1, lo2), np.maximum(hi1, hi2)

    split(np.arange(len(faces)))
    order = np.array(order)
    m = {"surfaces": t["surfaces"], "nodes": nodes, "faces": faces[order], "extra": extra[order],
         "surface": surface[order],
         "leaf_lo": np.array([lf[0] for lf in leaves]), "leaf_hi": np.array([lf[1] for lf in leaves]),
         "leaf_n": np.array([lf[2] for lf in leaves], np.int64), "leaf_first": np.array([lf[3] for lf in leaves], np.int64)}
    sort = np.argsort(v[:, 0], kind="stable")  # vertices sorted by x, the faces renumbered
    rank = np.empty(len(sort), np.int64)
    rank[sort] = np.arange(len(sort))
    m["faces"][:, :4] = rank[m["faces"][:, :4]]
    m["vertices"] = v[sort]
    check(m)
    out = dno[:t["counts_at"]] + write(m) + dno[t["end"]:]
    return struct.pack(">I", len(out) - 4) + out[4:]


def _refit(m):
    """The tree's split values widened where the leaves' boxes grew past them (its shape and other values kept)."""
    nodes = list(m["nodes"])

    def walk(i):
        a, b, r, axis = nodes[i]
        if axis == 3:
            return m["leaf_lo"][r], m["leaf_hi"][r]
        lo1, hi1 = walk(i + 1)
        lo2, hi2 = walk(r)
        nodes[i] = (max(a, float(hi2[axis])), min(b, float(lo1[axis])), r, axis)
        return np.minimum(lo1, lo2), np.maximum(hi1, hi2)

    walk(0)
    return nodes


def box(centre, size, ground_y):
    """The polygons of a box standing on ground_y: its top and its four sides (no bottom), outward normals."""
    cx, cz = centre
    sx, sy, sz = size
    x0, x1, z0, z1, y0, y1 = cx - sx / 2, cx + sx / 2, cz - sz / 2, cz + sz / 2, ground_y, ground_y + sy
    return [([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 1, 0)),
            ([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1)),
            ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1)),
            ([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0)),
            ([(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], (1, 0, 0))]
