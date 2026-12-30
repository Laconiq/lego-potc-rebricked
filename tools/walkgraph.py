"""The walk graph of every level as tables: the ground the game's characters find their way on (`*_ai_graph.led`).

    python tools/walkgraph.py list              counts per graph, and the totals
    python tools/walkgraph.py table <folder>    the three tables below (default folder: extracted/levels)

- walk_graphs.tsv   one row per file: its counts (vertices, nodes, edges, links, groups, zones), how many pieces the
                    graph is in, its box, the AI file beside it with its locators, and the ground files under it
- walk_nodes.tsv    one row per node (class ConvexNode): a convex polygon, with its centre, its area, its zones, its
                    group, the height of the ground under its centre and the locators standing on it
- walk_edges.tsv    one row per edge (class ConvexEdge: the side two nodes share, stored once in each) and per link
                    (class ConvexLink: a jump from one node to another)

The file names its own fields (tools/led.py); the game's class tables give the names of the zones and of the
capability flags. What is read in the game's code and what is inferred: docs/paths.md ("The walk graph").
"""
import collections
import json
import math
import sys
from pathlib import Path

import guard

import dat
import led

# The zone names of a node's `Zones` (table 0xe02018 of the exe) and the capability names of an edge's `Flags`
# (registered at run time, 0x40abb3 to 0x40adde and 0x626f89: docs/paths.md).
ZONES = {0x1: "Base", 0x2: "Zone A", 0x4: "Zone B", 0x8: "Zone C", 0x10: "Zone D", 0x20: "Zone E", 0x40: "Zone F",
         0x80: "Zone G", 0x100: "Zone H", 0x200: "Recovery Zone"}
CAPABILITIES = {0x1: "Jump", 0x2: "DoubleJump", 0x4: "BigJump", 0x8: "Climb", 0x10: "NoDestCheck", 0x20: "JumpNow",
                0x40: "DontJumpNow", 0x80: "LedgeMove", 0x100: "Door", 0x200: "ForGoodies", 0x400: "ForBaddies",
                0x800: "TightRope", 0x1000: "Zipup", 0x2000: "PoleClimb", 0x4000: "RopeSwing", 0x8000: "Grapple",
                0x10000: "Compass", 0x20000: "Swim", 0x40000: "SmallAccess", 0x80000: "SlurpAccess",
                0x100000: "CompassBlocked", 0x200000: "HighJump", 0x40000000: "PermBlock", 0x80000000: "Block"}

GRAPH_COLUMNS = ("level", "file", "graph", "unique_id", "two_dimensional", "has_split_passages", "vertices",
                 "vertices_unused", "nodes", "nodes_no_edge", "edges", "passages", "edges_one_way", "edges_other_ends",
                 "edges_not_a_side",
                 "links", "pieces", "largest_piece", "node_groups", "zones", "area", "min_x", "min_y", "min_z", "max_x",
                 "max_y", "max_z", "ai_file", "locators", "locators_over_a_node", "ai_links", "ground_files",
                 "nodes_with_ground", "nodes_on_ground")
NODE_COLUMNS = ("level", "file", "node", "vertices", "x", "y", "z", "area", "zones", "zone_names", "attributes",
                "group", "edges", "links", "ground_dy", "locators", "polygon")
EDGE_COLUMNS = ("level", "file", "node", "kind", "edge", "to_node", "min_vertex", "max_vertex", "min_x", "min_y",
                "min_z", "max_x", "max_y", "max_z", "length", "side", "returns", "same_ends", "cost", "flags", "flag_names",
                "min_wall", "max_wall", "attributes", "data", "root_radius", "dest_radius", "root_height",
                "dest_height")
ON_GROUND = 0.1   # a node counts as on the ground when the ground is that near its centre, in height


def num(v):
    return f"{v:.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def names(value, table):
    """The names of the bits set, and the bits the table does not name as a number."""
    value &= 0xffffffff
    out = [n for bit, n in table.items() if value & bit]
    rest = value & ~sum(table)
    return ", ".join(out + ([hex(rest)] if rest else []))


def level_dir(path):
    """The folder of the level: the one above `tech`."""
    d = path.rsplit("/", 1)[0]
    return d[:-5] if d.lower().endswith("/tech") else d


def graph_files():
    return sorted(p for p in dat.A if p.lower().endswith("_graph.led"))


def read(path):
    """The graph of a file (a dict of its fields, tools/led.py), or None when the file holds no object."""
    g = dict(led.Led(dat.load(path)).lists).get("ConvexGraph", [])
    if len(g) > 1:
        raise ValueError(f"{path}: {len(g)} graphs in one file")
    return g[0] if g else None


def over(poly, x, z):
    """Whether (x, z) is over a convex polygon, seen from above."""
    sign = 0
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        c = (b[0] - a[0]) * (z - a[2]) - (b[2] - a[2]) * (x - a[0])
        if abs(c) < 1e-9:
            continue
        if sign and (c > 0) != (sign > 0):
            return False
        sign = 1 if c > 0 else -1
    return True


def area(poly):
    """The area of a polygon seen from above."""
    return abs(sum(a[0] * b[2] - b[0] * a[2] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2


def pieces(count, pairs):
    """The sizes of the connected pieces of a graph of `count` nodes joined by `pairs`."""
    parent = list(range(count))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in pairs:
        parent[root(a)] = root(b)
    return sorted(collections.Counter(root(i) for i in range(count)).values(), reverse=True)


class Ground:
    """The ground collision of a level (`*_terr.dno` of its folder and of its `tech` folder), as triangles."""

    def __init__(self, folder):
        import numpy as np
        import seamless_patch
        import terr
        self.np, self.files, tris = np, [], []
        for p in sorted(dat.A):
            if level_dir(p).lower() == folder.lower() and p.lower().endswith("_terr.dno"):
                data = dat.load(p)
                try:
                    count = len(seamless_patch.meshes(data))
                except ValueError:
                    continue
                self.files.append(p)
                for k in range(count):
                    m = terr.read(data, k)
                    v, f = m["vertices"], m["faces"]
                    tris.append(v[f[:, [0, 1, 2]]])
                    quads = f[f[:, 3] != f[:, 2]]
                    tris.append(v[quads[:, [0, 2, 3]]])
        self.tris = np.concatenate(tris) if tris else np.zeros((0, 3, 3))

    def height(self, x, y, z):
        """The height of the ground nearest y under or over (x, z), or None when no face is there."""
        np, t = self.np, self.tris
        if not len(t):
            return None
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        d = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
        ok = np.abs(d) > 1e-12
        d = np.where(ok, d, 1)
        u = ((b[:, 2] - c[:, 2]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 2])) / d
        w = ((c[:, 2] - a[:, 2]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 2])) / d
        hit = ok & (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6)
        if not hit.any():
            return None
        h = (u * a[:, 1] + w * b[:, 1] + (1 - u - w) * c[:, 1])[hit]
        return float(h[np.abs(h - y).argmin()])


def tables(ground=True):
    """The rows of the three tables, each a list of dicts."""
    have = {p.lower(): p for p in dat.A}
    graphs, nodes, edges = [], [], []
    for path in graph_files():
        g = read(path)
        level = level_dir(path).rsplit("/", 1)[-1]
        row = {"level": level, "file": path, "graph": int(g is not None)}
        graphs.append(row)
        ai = have.get(path.lower().replace("_ai_graph.led", "_ai.led"))
        lists = dict(led.Led(dat.load(ai)).lists) if ai else {}
        locators = lists.get("Locator", [])
        row.update(ai_file=ai or "", locators=len(locators), ai_links=len(lists.get("Link", [])))
        if g is None:
            continue
        v = [p[:3] for p in g["Vertices"]]
        if g["Vertices Count"] != len(v):
            raise ValueError(f"{path}: {g['Vertices Count']} vertices announced, {len(v)} read")
        polys = [[v[i] for i in n["V2Verts"]] for n in g["Nodes"]]
        land = Ground(level_dir(path)) if ground else None
        standing = collections.defaultdict(list)   # node: the locators over it, nearest in height
        over_a_node = 0
        for loc in locators:
            x, y, z = loc["Position"][:3]
            hits = [i for i, poly in enumerate(polys) if over(poly, x, z)]
            if hits:
                over_a_node += 1
                best = min(hits, key=lambda i: abs(sum(p[1] for p in polys[i]) / len(polys[i]) - y))
                standing[best].append(loc["Name"])
        used, pairs, one_way, other_ends, not_a_side, n_edges, n_links = set(), set(), 0, 0, 0, 0, 0
        with_ground = on_ground = 0
        for i, (n, poly) in enumerate(zip(g["Nodes"], polys)):
            if n["Save Index"] != i or n["Vertices Count"] != len(poly):
                raise ValueError(f"{path}: node {i} is out of order or miscounted")
            used.update(n["V2Verts"])
            cx, cy, cz = (sum(p[k] for p in poly) / len(poly) for k in range(3))
            h = land.height(cx, cy, cz) if land else None
            with_ground += h is not None
            on_ground += h is not None and abs(cy - h) <= ON_GROUND
            own = n.get("Edges", [])
            links = n.get("Links", [])
            nodes.append({"level": level, "file": path, "node": i, "vertices": len(poly), "x": cx, "y": cy, "z": cz,
                          "area": area(poly), "zones": n["Zones"], "zone_names": names(n["Zones"], ZONES),
                          "attributes": n["Attributes"], "group": n["NodeGroupName"], "edges": len(own),
                          "links": len(links), "ground_dy": "" if h is None else cy - h,
                          "locators": ", ".join(standing[i]),
                          "polygon": json.dumps([[round(c, 4) for c in p] for p in poly], separators=(",", ":"))})
            ring = n["V2Verts"]
            sides = {(ring[k], ring[(k + 1) % len(ring)]): k for k in range(len(ring))}
            for kind, items in (("edge", own), ("link", links)):
                for k, item in enumerate(items):
                    e = item["Convex Edge"] if kind == "link" else item
                    to, a, b = e["Destination Save Index"], e["MinIndex"], e["MaxIndex"]
                    side = sides.get((a, b), sides.get((b, a), ""))
                    back = g["Nodes"][to].get("Edges" if kind == "edge" else "Links", [])
                    back = [x["Convex Edge"] if kind == "link" else x for x in back]
                    back = [x for x in back if x["Destination Save Index"] == i]
                    returns = bool(back)
                    same_ends = any({x["MinIndex"], x["MaxIndex"]} == {a, b} for x in back)
                    pairs.add((min(i, to), max(i, to)))
                    if kind == "edge":
                        n_edges += 1
                        one_way += not returns
                        other_ends += returns and not same_ends
                        not_a_side += side == ""
                    else:
                        n_links += 1
                    edges.append({"level": level, "file": path, "node": i, "kind": kind, "edge": k, "to_node": to,
                                  "min_vertex": a, "max_vertex": b, "min_x": v[a][0], "min_y": v[a][1],
                                  "min_z": v[a][2], "max_x": v[b][0], "max_y": v[b][1], "max_z": v[b][2],
                                  "length": math.dist(v[a], v[b]), "side": side, "returns": int(returns),
                                  "same_ends": int(same_ends),
                                  "cost": e["Cost"], "flags": e["Flags"] & 0xffffffff,
                                  "flag_names": names(e["Flags"], CAPABILITIES), "min_wall": e["Min Wall"],
                                  "max_wall": e["Max Wall"], "attributes": e["Attributes"], "data": e["Data"],
                                  "root_radius": item.get("Root Radius", ""), "dest_radius": item.get("Dest Radius", ""),
                                  "root_height": item.get("Root Height", ""),
                                  "dest_height": item.get("Dest Height", "")})
        size = pieces(len(polys), pairs)
        zones = collections.Counter(names(n["Zones"], ZONES) for n in g["Nodes"])
        row.update(unique_id=g["UniqueID"], two_dimensional=g["TwoDimensional"],
                   has_split_passages=g.get("HasSplitPassages", ""), vertices=len(v), vertices_unused=len(v) - len(used),
                   nodes=len(polys), nodes_no_edge=sum(1 for n in g["Nodes"] if not n.get("Edges") and not n.get("Links")),
                   edges=n_edges, passages=len(pairs), edges_one_way=one_way, edges_other_ends=other_ends,
                   edges_not_a_side=not_a_side,
                   links=n_links, pieces=len(size), largest_piece=size[0] if size else 0,
                   node_groups=len({n["NodeGroupName"] for n in g["Nodes"]} - {""}),
                   zones=", ".join(f"{k} {c}" for k, c in zones.most_common()), area=sum(area(p) for p in polys),
                   locators_over_a_node=over_a_node,
                   ground_files=", ".join(p.rsplit("/", 1)[-1] for p in land.files) if land else "",
                   nodes_with_ground=with_ground if land else "", nodes_on_ground=on_ground if land else "")
        for k, axis in enumerate("xyz"):
            row[f"min_{axis}"] = min((p[k] for p in v), default="")
            row[f"max_{axis}"] = max((p[k] for p in v), default="")
    return graphs, nodes, edges


def write(folder, name, columns, rows):
    lines = ["\t".join(columns)] + ["\t".join(num(r.get(c, "")) for c in columns) for r in rows]
    (folder / f"{name}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def table(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    graphs, nodes, edges = tables()
    write(folder, "walk_graphs", GRAPH_COLUMNS, graphs)
    write(folder, "walk_nodes", NODE_COLUMNS, nodes)
    write(folder, "walk_edges", EDGE_COLUMNS, edges)
    return len(graphs), len(nodes), len(edges)


def listing():
    graphs, nodes, edges = tables(ground=False)
    for r in graphs:
        if r["graph"]:
            print(f"{r['file']}: {r['nodes']} nodes, {r['edges']} edges ({r['passages']} passages), {r['links']} "
                  f"links, {r['pieces']} pieces, {r['node_groups']} groups")
        else:
            print(f"{r['file']}: no graph")
    total = lambda k: sum(r.get(k, 0) for r in graphs)
    print(f"{len(graphs)} files, {total('graph')} graphs, {total('vertices')} vertices, {total('nodes')} nodes, "
          f"{total('edges')} edges, {total('passages')} passages, {total('links')} links")


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) in (2, 3) and sys.argv[1] == "table":
        print("files, nodes, edges and links:", table(sys.argv[2] if len(sys.argv) == 3 else "extracted/levels"))
    elif len(sys.argv) == 2 and sys.argv[1] == "list":
        listing()
    else:
        sys.exit(__doc__)
