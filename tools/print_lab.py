"""Project PC object prints for the workshop and the approved HD pack."""
if __name__ == "__main__":
    import guard
    guard.limit()

import argparse
import hashlib
import io
import json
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
SHELLS = {"smallbarrel", "goldcup", "gobletwood", "woodenglass", "cup", "mug", "rowingboat_1"}
FRONT = {"rumbarrel", "tablesquare", "tableround", "teagueguitar", "hatbicorner", "hattricorner",
         "hatnorrington", "hatbigpirate"}


def extract(name):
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


def record(m):
    return f"{m['key']} {m['name']} " + " ".join(f"{x:.10g}" for x in m["constants"])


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
        prepared[name] = (record(model), ink, depth)
    for name, (_, ink, depth) in prepared.items():
        (folder / (name + ".png")).write_bytes(ink)
        (folder / (name + "-depth.png")).write_bytes(depth)
    return [row for row, _, _ in prepared.values()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="Only update these models")
    args = parser.parse_args()
    folder = OUT / "models"
    folder.mkdir(exist_ok=True, parents=True)
    prints = OUT / "prints"
    prints.mkdir(exist_ok=True)
    for name in args.names or PARTS:
        model, depth = extract(name)
        (prints / f"{name}-depth.png").write_bytes(depth)
        (folder / f"{name}.json").write_bytes(serialize(model))
        print(name, model["key"])
    if all((folder / f"{name}.json").exists() for name in PARTS):
        models = [json.loads((folder / f"{name}.json").read_bytes()) for name in PARTS]
        rows = [record(m) for m in models]
        (OUT / "candidates.txt").write_text("\n".join(rows) + "\n", encoding="ascii")
        brief = [{k: v for k, v in m.items() if k not in ("xyz", "normals", "rgb", "faces", "uv")} for m in models]
        (OUT / "measurements.json").write_text(json.dumps(brief, indent=2), encoding="ascii")


if __name__ == "__main__":
    main()
