"""The two copies of every scene side by side: enhanced graphics (`_nxg.gsc`) and standard graphics (`_lr.gsc`).

    python tools/scene_pairs.py list              counts: pairs, scenes on one side only, what differs
    python tools/scene_pairs.py table <folder>    the two tables below (default folder: extracted/misc)

- scene_pairs.tsv          one row per scene: on each side who exported it and when, its bytes, draws, triangles,
                           vertices, vertex formats, placed draws, objects, materials, shaders, lighting volumes
                           and textures, then what differs
- scene_pair_textures.tsv  one row per texture of a scene: its size, format and bytes on each side, and the change

The game picks the suffix from `UseHires` of pcconfig.txt (docs/nu20.md, "Standard graphics"). Each file is read
once and dropped: 2,112 scenes, 11 GB. The tables are in misc/ because the scenes are of every folder of the game
(characters' hats and hair, icons, props, levels), not of the levels alone.
"""
import collections
import hashlib
import struct
import sys
import time
from pathlib import Path

import guard

import numpy as np

import dat
import nu20

ROOT = Path(__file__).resolve().parent.parent
SIDES = ("nxg", "lr")
SUFFIX = {"nxg": "_nxg.gsc", "lr": "_lr.gsc"}
NUMBERS = ("bytes", "scene_bytes", "image_bytes", "draws", "triangles", "vertices", "vertex_bytes", "depth_copies",
           "placed", "objects", "sprites", "materials", "shaders", "light_volumes", "textures", "lightmaps",
           "texture_pixels")
COLUMNS = ("scene", "sides", "nxg_version", "lr_version", "nxg_exported", "lr_exported", "nxg_by", "lr_by",
           *(f"{s}_{n}" for n in NUMBERS for s in SIDES), "nxg_elements", "lr_elements",
           "nxg_largest", "lr_largest", "differs", "geometry", "geometry_changed", "textures_same", "textures_smaller", "textures_larger",
           "textures_only_nxg", "textures_only_lr", "objects_only_nxg", "objects_only_lr", "note")
TEXTURE_COLUMNS = ("scene", "texture", "name", "nxg_size", "lr_size", "nxg_format", "lr_format", "nxg_bytes",
                   "lr_bytes", "change")


def scenes():
    """{scene without its suffix: the sides it has}, in the order of the archive paths."""
    out = {}
    for path in sorted(dat.A):
        for side in SIDES:
            if path.endswith(SUFFIX[side]):
                out.setdefault(path[:-len(SUFFIX[side])], []).append(side)
    return out


def load(path):
    """A file of the archives: the copy laid out under extracted/game/ when it is there (the cache of dat.load is
    capped, and 11 GB through it would push the other tools' files out)."""
    file = ROOT / "extracted" / "game" / path
    try:
        if file.stat().st_size == dat.A[path][1][2]:
            return file.read_bytes()
    except OSError:
        pass
    return dat.load(path)


def pixel_format(dds):
    """The pixel format of a DDS: its FourCC, or the bits per pixel of an uncompressed one."""
    four = dds[84:88]
    if four.isalnum():
        return four.decode("latin-1")
    code = struct.unpack("<I", four)[0]  # a Direct3D format number instead of four letters (116: 32-bit float RGBA)
    return f"D3DFMT {code}" if code else f"{struct.unpack_from('<I', dds, 88)[0]} bits"


def info(d):
    """(NU20 version, who exported the scene, when) from the head of the file: the `INFO` chunk holds a user name
    and a date as text."""
    version = struct.unpack_from(">I", d, 12)[0]
    at = d.find(b"OFNI", 0, 64)
    if at < 0:
        return version, "", ""
    n = struct.unpack_from(">I", d, at + 8)[0]
    user = d[at + 12:at + 12 + n].split(b"\0")[0].decode("latin-1")
    m = struct.unpack_from(">I", d, at + 12 + n)[0]
    date = d[at + 16 + n:at + 16 + n + m].split(b"\0")[0].decode("latin-1").strip()
    try:
        date = time.strftime("%Y-%m-%d %H:%M:%S", time.strptime(date, "%a %b %d %H:%M:%S %Y"))
    except ValueError:
        pass
    return version, user, date


def buffers_of(d, draws):
    """The vertex and index buffers of a scene in the order the draws first use them, each as {element: bytes}."""
    seen, out = set(), []
    for m in draws:
        for vb in [vb for vb, _ in m["streams"]] + [m["ib"]]:
            if vb is None or id(vb) in seen:
                continue
            seen.add(id(vb))
            if vb["kind"] == "ib":
                out.append({"indices": hashlib.md5(d[vb["at"]:vb["at"] + vb["count"] * vb["size"]]).digest()})
            else:
                rows = np.frombuffer(d, "u1", vb["count"] * vb["stride"], vb["at"]).reshape(vb["count"], vb["stride"])
                parts = {}
                for k, fmt, off in vb["elements"]:
                    size = nu20.element_size(fmt)
                    if k == 1 and size == 4:  # a normal of four bytes: x, y, z, and a fourth byte no shader reads
                        parts["normal_w"] = hashlib.md5(rows[:, off + 3:off + 4].tobytes()).digest()
                        size = 3
                    parts[nu20.KEYS.get(k, f"key{k}")] = hashlib.md5(rows[:, off:off + size].tobytes()).digest()
                out.append(parts)
    return out


def changed(a, b):
    """What differs between two lists of buffers that pair one to one: the names of the elements, or "layout" when
    the buffers do not pair (another count, or another set of elements in one of them)."""
    if len(a) != len(b) or any(x.keys() != y.keys() for x, y in zip(a, b)):
        return "layout"
    return " ".join(sorted({k for x, y in zip(a, b) for k in x if x[k] != y[k]})) or "draw fields"


def read(path):
    """What one scene holds, as numbers and short lists. A part the reader does not know (an older version of a
    chunk) is left empty and named in `note`."""
    d = load(path)
    out = {"bytes": len(d), "scene_bytes": struct.unpack_from(">I", d, 0)[0] + 4, "note": []}
    out["image_bytes"] = out["bytes"] - out["scene_bytes"]
    out["version"], out["by"], out["exported"] = info(d)
    out["light_volumes"] = d.count(b"4LVI", 0, out["scene_bytes"])  # the tag of a lighting volume (docs/lights.md)
    try:
        draws, r = nu20.meshes(d)
        buffers = {id(vb): vb for m in draws for vb, _ in m["streams"]}
        elements = collections.Counter(nu20.KEYS.get(k, f"key{k}") for vb in buffers.values() for k, _, _ in vb["elements"])
        out.update(draws=len(draws), triangles=sum(m["count"] // 3 for m in draws),
                   vertices=sum(vb["count"] for vb in buffers.values()),
                   vertex_bytes=sum(vb["count"] * vb["stride"] for vb in buffers.values()),
                   depth_copies=sum(1 for m in draws if m.get("shadow_vb")),
                   elements=" ".join(f"{k}:{n}" for k, n in sorted(elements.items())),
                   mesh=hashlib.md5(d[nu20.find_chunk(d, "MESH", nu20.MESH_VERSIONS):r.p]).hexdigest(),
                   buffers=buffers_of(d, draws))
    except Exception as e:  # noqa: BLE001 (an older scene: said in the note)
        out["note"].append(f"MESH not read ({e})"[:80])
    try:
        out["images"] = [(t["name"].replace("\\", "/"), t["width"], t["height"], pixel_format(t["dds"]), len(t["dds"]),
                          hashlib.md5(t["dds"]).hexdigest()) for t in nu20.textures(d)]
        out["textures"] = len(out["images"])
        out["lightmaps"] = sum(1 for t in out["images"] if t[0] == "Lightmap")
        out["texture_pixels"] = sum(w * h for _, w, h, *_ in out["images"])
    except Exception as e:  # noqa: BLE001
        out["note"].append(f"TXGH not read ({e})"[:80])
    try:
        disp = nu20.display(d)
        name = nu20.names(d)
        out.update(placed=len(nu20.placements(disp)), sprites=len(disp["sprites"]),
                   names=collections.Counter(name(s["u_b4"]).lower() for s in disp["specials"]))
        out["objects"] = sum(out["names"].values())
    except Exception as e:  # noqa: BLE001
        out["note"].append(f"DISP not read ({e})"[:80])
    try:
        mats = nu20.materials(d)
        out.update(materials=len(mats["materials"]), shaders=len(mats["shaders"]))
    except Exception as e:  # noqa: BLE001
        out["note"].append(f"UMTL not read ({e})"[:80])
    return out


def match(a, b):
    """The textures of the two sides paired by name; several of one name (the lightmaps) pair in their order.
    [(name, nxg image or None, lr image or None)]"""
    left = collections.defaultdict(list)
    for t in b:
        left[t[0].lower()].append(t)
    out = []
    for t in a:
        twin = left[t[0].lower()]
        out.append((t[0], t, twin.pop(0) if twin else None))
    return out + [(t[0], None, t) for t in b if any(t is x for x in left[t[0].lower()])]


def change(a, b):
    if a is None or b is None:
        return "only lr" if a is None else "only nxg"
    if a[5] == b[5]:
        return "same image"
    pa, pb = a[1] * a[2], b[1] * b[2]
    return "smaller" if pb < pa else "larger" if pb > pa else "same size" if a[3] == b[3] else "same size, other format"


def compare(scene, sides):
    """(row of scene_pairs.tsv, rows of scene_pair_textures.tsv) of one scene."""
    got = {s: read(scene + SUFFIX[s]) for s in sides}
    row = {"scene": scene, "sides": "both" if len(sides) == 2 else sides[0] + " only"}
    for s, r in got.items():
        row.update({f"{s}_{n}": r.get(n, "") for n in NUMBERS})
        row[f"{s}_elements"] = r.get("elements", "")
        row.update({f"{s}_{n}": r[n] for n in ("version", "by", "exported")})
        if r.get("images"):
            row[f"{s}_largest"] = "%dx%d" % max(((w, h) for _, w, h, *_ in r["images"]), key=lambda x: x[0] * x[1])
    notes = [f"{s}: {n}" for s, r in got.items() for n in r["note"]]
    a, b = got.get("nxg", {}), got.get("lr", {})
    pairs = match(a.get("images", []), b.get("images", []))
    textures = [(scene, k, name, *(f"{t[1]}x{t[2]}" if t else "" for t in (x, y)), *(t[3] if t else "" for t in (x, y)),
                 *(t[4] if t else "" for t in (x, y)), change(x, y)) for k, (name, x, y) in enumerate(pairs)]
    if len(sides) == 2:
        kinds = collections.Counter(t[-1] for t in textures)
        row.update(textures_same=kinds["same image"] + kinds["same size"] + kinds["same size, other format"],
                   textures_smaller=kinds["smaller"], textures_larger=kinds["larger"],
                   textures_only_nxg=kinds["only nxg"], textures_only_lr=kinds["only lr"])
        differs = []
        if "mesh" in a and "mesh" in b:
            counts = [(x["draws"], x["triangles"], x["vertices"]) for x in (a, b)]
            row["geometry"] = ("identical" if a["mesh"] == b["mesh"] else
                               "lr empty" if not b["draws"] else "nxg empty" if not a["draws"] else
                               "same counts, other bytes" if counts[0] == counts[1] else
                               "same triangles, other vertices or draws" if counts[0][1] == counts[1][1] else
                               "fewer triangles" if counts[1][1] < counts[0][1] else "more triangles")
            if row["geometry"] != "identical":
                row["geometry_changed"] = what = changed(a["buffers"], b["buffers"])
                tag = "geometry"
                if row["geometry"] == "same counts, other bytes":  # the same shape, or not: by what the bytes are
                    if what == "normal_w":
                        row["geometry"], tag = "same, but the fourth byte of the normals", "normal byte"
                    elif set(what.split()) <= {"normal_w", "colour", "colour2"}:
                        row["geometry"], tag = "same shape, other vertex colours", "vertex colours"
                    elif what == "draw fields":
                        row["geometry"], tag = "same buffers, other draw fields", "draw fields"
                    else:
                        row["geometry"] = "same counts, other shape"
                differs.append(tag)
            if a["elements"] != b["elements"]:
                differs.append("vertex format")
        if kinds["smaller"] or kinds["larger"]:
            differs.append("texture size")
        if kinds["only nxg"] or kinds["only lr"]:
            differs.append("texture list")
        if kinds["same size"] or kinds["same size, other format"]:
            differs.append("texture pixels")
        if "names" in a and "names" in b:
            gone, more = a["names"] - b["names"], b["names"] - a["names"]
            row["objects_only_nxg"] = ", ".join(f"{n} x{c}" if c > 1 else n for n, c in sorted(gone.items()))
            row["objects_only_lr"] = ", ".join(f"{n} x{c}" if c > 1 else n for n, c in sorted(more.items()))
            if gone or more or a["placed"] != b["placed"] or a["sprites"] != b["sprites"]:
                differs.append("objects")
        if "materials" in a and "materials" in b:
            differs += ["materials"] * (a["materials"] != b["materials"]) + ["shader cache"] * (a["shaders"] != b["shaders"])
        if a["light_volumes"] != b["light_volumes"]:
            differs.append("lighting volumes")
        row["differs"] = ", ".join(differs)
    row["note"] = "; ".join(notes)
    return row, textures


def rows(progress=False):
    found = scenes()
    for n, (scene, sides) in enumerate(found.items(), 1):
        yield compare(scene, sides)
        if progress and n % 100 == 0:
            print(n, "/", len(found), flush=True)


def summary(table):
    both = [r for r in table if r["sides"] == "both"]
    print(len(table), "scenes:", len(both), "on both sides,", sum(r["sides"] == "lr only" for r in table), "lr only,",
          sum(r["sides"] == "nxg only" for r in table), "nxg only;", sum(1 for r in table for s in SIDES if r.get(f"{s}_bytes", "") != ""),
          "files")
    print("of the pairs, differ in:", dict(collections.Counter(w for r in both for w in r["differs"].split(", ") if w)))
    print("geometry:", dict(collections.Counter(r.get("geometry", "not read") for r in both)))
    for s in SIDES:
        print(s, "exported by:", dict(collections.Counter(r.get(f"{s}_by", "") for r in table if f"{s}_bytes" in r).most_common(4)),
              "from", min(r[f"{s}_exported"] for r in table if r.get(f"{s}_exported")), "to",
              max(r[f"{s}_exported"] for r in table if r.get(f"{s}_exported")))
    for s in SIDES:
        print(s, {n: sum(r.get(f"{s}_{n}") or 0 for r in both) for n in ("bytes", "triangles", "vertices", "textures", "texture_pixels")})
    print("notes:", sum(bool(r["note"]) for r in table), "scenes with a part not read")


def main():
    guard.limit(minutes=60)
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command not in ("list", "table"):
        sys.exit(__doc__)
    table, textures = [], []
    for row, tex in rows(progress=True):
        table.append(row)
        textures += tex
    if command == "table":
        folder = Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / "extracted" / "misc")
        folder.mkdir(parents=True, exist_ok=True)
        for name, head, body in (("scene_pairs.tsv", COLUMNS, [[r.get(c, "") for c in COLUMNS] for r in table]),
                                 ("scene_pair_textures.tsv", TEXTURE_COLUMNS, textures)):
            (folder / name).write_text("\n".join("\t".join(str(x) for x in r) for r in [head, *body]) + "\n",
                                       encoding="utf-8")
            print(folder / name, len(body), "rows")
    summary(table)


if __name__ == "__main__":
    main()
