"""Ground collision (`*_terr.dno`): read a mesh, add faces to it.

The format is in docs/seamless-harbor.md ("Ground collision format"); seamless_patch.meshes finds the meshes of a file.
What this module adds, from reading every harbor ground and the smallest one
(`1-5islademuerta_midtro1a_terr.dno`):

- **The tree** is stored depth first. An inner node's first child is the next node, its second the node its u16 names.
  Along the node's axis, its first float is at least the greatest value of the second child's leaves and its second
  float at most the smallest of the first child's: the first child holds the greater side. The bounds are loose (often
  one value for both, a split plane): every node of the three harbor grounds keeps them, two thirds of them exactly. A leaf (axis 3) has the number of its leaf
  as u16, and as floats the bits of the integers 3n and 3n + 1, n being its node number.
- **Winding**: on a floor, cross(b - a, c - a) points down: the faces turn clockwise seen from their walkable side.
- The u32 at offset 0 is the file size minus 4. Nothing else in the file counts bytes, so a mesh can grow in place.

add_faces puts each new face into the leaf of the nearest face, so the tree keeps its shape: the leaf's box grows,
and so does every split value above it that the box now passes. Each new face is written as triangles, copies the
flags and the two u16 of the nearest triangle turned the same way, and the surface type (the footsteps) of the
nearest face turned the same way.

Not decoded: the face's 12-bit flags (neighbouring coplanar faces often share a value) and its two u16, each three
5-bit fields after a top bit (one u16 per triangle of a quad, the second 0 for a triangle; the game keeps them with
each triangle it builds). A quad's holding depended on them and on which corner came first; triangles held.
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
