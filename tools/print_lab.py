"""Project PC object prints for the workshop and the approved HD pack."""
if __name__ == "__main__":
    import guard
    guard.limit()

import argparse
import hashlib
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

import animals
import dat

OUT = Path(__file__).resolve().parents[1] / "captures" / "atelier-objets"
# First two axes are screen right and up. A capital letter negates an axis.
GROUPS = {
    "xy": "goldcup hipflask gobletwood telescope chair harp candlestick smallbarrel woodenglass "
          "rowingboat:1 keynormal oilcan:1 smallbowl guardspear daveykey "
          "tools:0 tools:1 tools:2 tools:3 rumbarrel carrot tools:5 tools:6 tools:7 goldweapons:1",
    "XY": "apple",
    "zy": "cup mug dagger teapot swordnorrington chickenleg tools:4 daveypipe",
    "xz": "crossbow teagueguitar trumpet hookhand",
    "xZ": "tableround tablesquare",
    "zx": "pan rowingboat:0", "XZ": "ladder",
    "Xy": "hatbicorner hatnorrington hatbigpirate hattricorner",
}
PARTS = {item.replace(":", "_"): (item.split(":")[0], int(item.split(":")[-1]) if ":" in item else 0, axes)
         for axes, items in GROUPS.items() for item in items.split()}
NAMES = [*PARTS, "seagull"]
SHELLS = {"smallbarrel", "goldcup", "gobletwood", "woodenglass", "cup", "mug", "rowingboat_1"}
FRONT = {"rumbarrel", "tablesquare", "tableround", "teagueguitar", "hatbicorner", "hattricorner",
         "hatnorrington", "hatbigpirate"}


def seagull():
    """One plate across all three PC morph meshes. The two remaining LODs are Wii-only."""
    levels = []
    for lod, wings in [("hi", (328, 444, 84)), ("med", (271, 350, 48)), ("lo", (60, 92, 32))]:
        path = f"levels/krawlies/krawly_seagull/krawly_seagull_{lod}_nxg.gsc"
        data = dat.load(path)
        p = data.index(b"HSEM") + 12
        count = struct.unpack_from(">I", data, p + 12)[0]
        if data[p:p+26] != struct.pack(">5I6B", 1, 1, 2, count, 2, 1, 8, 0, 2, 9, 4):
            raise ValueError(f"{path}: expected packed normals and colors")
        attr = np.frombuffer(data, "u1", count * 8, p + 26).reshape(count, 8)
        p += 26 + count * 8
        frames = struct.unpack_from(">I", data, p + 4)[0]
        step = 23 + count * 8
        header = struct.pack(">5I3B", 0, 1, 2, count, 1, 0, 6, 0)
        p += 4
        poses = np.ndarray((frames, count, 4), ">f2", data, p + 23, (step, 8, 2)).astype("f")
        if any(data[i:i+23] != header for i in range(p + step, p + frames * step, step)) or not (
            data[p+4:p+23] == header[4:] and np.isfinite(poses).all() and (poses[:, :, 3] == 1).all()
        ):
            raise ValueError(f"{path}: invalid morph stream")
        p += frames * step
        size = struct.unpack_from(">I", data, p + 12)[0]
        faces = np.frombuffer(data, ">u2", size, p + 20).reshape(-1, 3)
        if faces.min() != 0 or faces.max() != count - 1:
            raise ValueError(f"{path}: unexpected index range")

        # Bake side UVs from Idle and both wing islands from Fly with the wings open.
        # The same vertex indices survive every pose, including the turn of the head.
        idle = poses[-1, :, :3]
        uv = np.column_stack(((idle[:, 2] + .14) * 3.3, (.17 - idle[:, 1]) * 3.3))
        left, right, span = wings
        for start in (left, right):
            part = slice(start, start + span)
            fly = poses[0, part]
            uv[part] = np.column_stack((abs(fly[:, 0]) * 5.2, .825 + fly[:, 2] * 4.4))
        if (uv.min() < 0 or uv.max() > 1 or np.any(np.ptp((uv[:, 1] > .6)[faces].astype(int), axis=1))):
            raise ValueError(f"{path}: UV island crosses a face")
        digest = 14695981039346656037
        for byte in attr[:, [0, 1, 2, 3, 6, 5, 4, 7]].tobytes():
            digest = ((digest ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
        level = dict(path=path, archiveSHA256=hashlib.sha256(data).hexdigest(),
                     key=f"0 {count} {len(faces)} {digest:016x}", frames=frames, uv=uv.tolist())
        if lod == "hi":
            basis = np.eye(3)[[2, 1, 0]] * [[1], [1], [-1]]
            identity = np.eye(4)[:3]
            projection = identity.copy()
            projection[2] = [0, 0, 0, .5]
            model = dict(name="seagull", batch=0, axes="zy", **level,
                         bounds=[idle.min(0).tolist(), idle.max(0).tolist()],
                         constants=np.r_[identity.ravel(), projection.ravel(), 1].tolist(),
                         xyz=(idle @ basis.T).tolist(), faces=faces.tolist(),
                         normals=((attr[:, :3] / 127 - 1) @ basis.T).tolist(),
                         rgb=(attr[:, 4:7] * 2).tolist())
        else:
            levels.append(level)
    model["lods"] = levels
    png = io.BytesIO()
    Image.new("L", (32, 32), 128).save(png, format="PNG")
    return model, png.getvalue()


def extract(name):
    if name == "seagull":
        return seagull()
    asset, index, axes = PARTS[name]
    path = f"commonobjects/cut_{asset}_nxg.gsc"
    previous = animals.paths.get(name)
    animals.paths[name] = path
    try:
        mesh = animals.mesh(name)
    finally:
        if previous is None:
            del animals.paths[name]
        else:
            animals.paths[name] = previous
    a, faces = mesh[index]
    if set(a) != {0, 1, 2} or a[0].shape[1] != 3:
        raise ValueError(f"{path} needs a different vertex decoder")
    start, stop = int(faces.min()), int(faces.max()) + 1
    pos, normal, rgba = (a[k][start:stop] for k in range(3))
    if not np.isfinite(pos).all() or start < 0 or stop > len(a[0]):
        raise ValueError(path)
    data = np.hstack((pos.astype("<f4").view("u1"), rgba[:, [2, 1, 0, 3]].astype("u1")))
    digest = 14695981039346656037
    for byte in data.tobytes():
        digest = ((digest ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    basis = np.array([np.eye(3)["xyz".index(c.lower())] * (-1 if c.isupper() else 1) for c in axes])
    basis = np.vstack([basis, np.cross(*basis)])
    points = pos @ basis.T
    lo, hi = points.min(0), points.max(0)
    # Inset by 1% at each edge to protect the last texel at lower mips.
    scale = np.array([.98, -.98, 0]) / (hi - lo)
    projection = np.column_stack((np.diag(scale), .5 - (hi + lo) * scale / 2))
    model = np.column_stack((basis, np.zeros(3)))
    uv = (points * scale + projection[:, 3])[:, :2]
    fold = 1
    depth = np.full((32, 32), 128, dtype=np.uint8)
    if name in SHELLS:
        # Fold the depth coordinate *after* raster interpolation. Both shells
        # compete for the same texel. Never fold the vertices of a crossing face.
        fold = -1
        model[2, 3] = -(hi[2] + lo[2]) / 2
        model = model[[2, 0, 1]]
        projection = projection[:, [2, 0, 1, 3]]
        projection[2] = [1.32 / (hi[2] - lo[2]), 0, 0, .1]
        z = (points[:, 2] + model[0, 3]) * projection[2, 0]
        layers = [animals.depth_buffer(np.c_[uv, .1 + side * z][faces - start]) for side in (-1, 1)]
        depth = np.maximum(*layers)
    elif name in FRONT:
        scale[2] = .92 / (hi[2] - lo[2])
        projection[2] = [0, 0, scale[2], .04 - lo[2] * scale[2]]
        depth = animals.depth_buffer((points * scale + projection[:, 3])[faces - start])
    png = io.BytesIO()
    Image.fromarray(depth).save(png, format="PNG")
    key = f"{start} {len(pos)} {len(faces)} {digest:016x}"
    return dict(name=name, path=path, batch=index, axes=axes, key=key,
                archiveSHA256=hashlib.sha256(dat.load(path)).hexdigest(),
                batches=[dict(faces=len(f), attrs=list(attrs)) for attrs, f in mesh],
                bounds=[pos.min(0).tolist(), pos.max(0).tolist()],
                constants=np.r_[model.ravel(), projection.ravel(), fold].tolist(),
                xyz=points.tolist(), normals=((normal[:, :3] / 127 - 1) @ basis.T).tolist(),
                rgb=np.minimum(255, rgba[:, :3] * 2).astype(int).tolist(),
                faces=(faces - start).tolist(), uv=uv.tolist()), png.getvalue()


def serialize(model):
    return json.dumps(model, separators=(",", ":")).encode("ascii")


def write_uv(m, folder):
    """Write the reviewed per-vertex stream for each animated mesh."""
    for level in [m, *m["lods"]]:
        filename = f"{m['name']}-{len(level['uv'])}.uv"
        (folder / filename).write_bytes(np.asarray(level["uv"], dtype="<f4").tobytes())


def records(m):
    for level in [m, *m.get("lods", [])]:
        yield f"{level['key']} {m['name']} " + " ".join(f"{x:.10g}" for x in m["constants"])


def approved_prints(folder):
    """Reconstruct masks from the PC archives and verify the exact reviewed inputs before publishing."""
    root = Path(__file__).resolve().parents[1] / "assets/print-lab"
    approved = json.loads((root / "approved.json").read_bytes())
    prepared = {}
    for name, revision in approved.items():
        model, depth = extract(name)
        ink = (root / "approved" / (name + ".png")).read_bytes()
        if hashlib.sha256(serialize(model) + ink + depth).hexdigest() != revision:
            raise ValueError(f"{name}: PC geometry, ink or depth differs from the approved revision")
        prepared[name] = (model, ink, depth)
    for name, (model, ink, depth) in prepared.items():
        if "lods" in model:
            write_uv(model, folder)
        (folder / (name + ".png")).write_bytes(ink)
        (folder / (name + "-depth.png")).write_bytes(depth)
    return [row for model, _, _ in prepared.values() for row in records(model)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="Only update these models")
    args = parser.parse_args()
    folder = OUT / "models"
    folder.mkdir(exist_ok=True, parents=True)
    prints = OUT / "prints"
    prints.mkdir(exist_ok=True)
    for name in args.names or NAMES:
        model, depth = extract(name)
        (prints / f"{name}-depth.png").write_bytes(depth)
        (folder / f"{name}.json").write_bytes(serialize(model))
        print(name, model["key"])
    if all((folder / f"{name}.json").exists() for name in NAMES):
        models = [json.loads((folder / f"{name}.json").read_bytes()) for name in NAMES]
        rows = [row for m in models for row in records(m)]
        (OUT / "candidates.txt").write_text("\n".join(rows) + "\n", encoding="ascii")
        brief = [{k: v for k, v in m.items() if k not in ("xyz", "normals", "rgb", "faces", "uv", "lods")} for m in models]
        (OUT / "measurements.json").write_text(json.dumps(brief, indent=2), encoding="ascii")


if __name__ == "__main__":
    main()
