"""Prepare the HD pack's minifigure accessories and approved object prints."""

import shutil
from pathlib import Path

import dat
import numpy as np
from PIL import Image

ART = Path(__file__).resolve().parents[1] / "assets/hats"
FIGURE = "chars/minifigs/super_characters/super_minifig/super_minifig_nxg.ghg"
HATS = "chars/minifigs/super_characters/hat/hat_"

# PC draw range and fingerprint, print frame (left, top, width in mm, tilt),
# then the vertex and index offsets in the original file and the vertex stride.
# The shared tricorn has identical geometry but two different diffuse textures.
PARTS = {
    "sparrow": ("7106 2522 3612 8103669c715da918", (-120, 437, 240, .12), (FIGURE, 4914416, 1464436, 28)),
    "braids": ("13284 1477 2315 0e4d1a58eeaae698", (-152, 360, 304, .12), (FIGURE, 5854007, 1363648, 32)),
    "blackbeard": ("482 349 504 db2f0c87026b76c6", (-120, 104, 240, .13), (HATS + "blackbeard_nxg.gsc", 12177, 28617, 24)),
    "davyjones": ("482 349 504 db2f0c87026b76c6", (-120, 104, 240, .13), (HATS + "daveyjones_nxg.gsc", 12002, 28442, 24)),
    "barbossa": ("1485 1064 1251 6fc626ed3c913212", (-135, 122, 240, .24), (HATS + "barbossa_nxg.gsc", 30117, 70633, 20)),
    "redcoat": ("814 743 768 2281de0340337361", (-110, 70, 220, .22), (HATS + "redcoat_nxg.gsc", 16695, 40747, 20)),
    "blade": ("26005 122 112 c9e401b824ac662e", (-210, 335, 440, 0), None),
    "hilt": ("26127 336 354 ed43a21d53ad355a", (-90, 100, 200, .22), None),
}


def mesh(key, source):
    path, vb, ib, stride = source
    data = dat.load(path)
    _, vertices, triangles, digest = key.split()
    # Convert the archive's position and RGBA to the little-endian stream used by D3D.
    dtype, count = (">f2", 4) if stride >= 28 else (">f4", 3)
    raw = np.frombuffer(data, "u1", int(vertices) * stride, vb).reshape(-1, stride)
    size = count * np.dtype(dtype).itemsize
    pos = raw[:, :size].copy().view(dtype).astype(dtype[1:])
    color = raw[:, size + 4 : size + 8][:, [2, 1, 0, 3]]
    fingerprint = 14695981039346656037
    for byte in np.hstack((pos.view("u1"), color)).tobytes():
        fingerprint = ((fingerprint ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    faces = np.frombuffer(data, ">u2", int(triangles) * 3, ib).reshape(-1, 3)
    if fingerprint != int(digest, 16) or faces.max() >= len(pos):
        raise ValueError(f"Unexpected PC mesh in {path} at {vb}")
    return pos[:, :3].astype("f") * 1000, faces


def build(dest, depth_buffer):
    from print_lab import approved_prints
    folder = dest / "hats"
    folder.mkdir(exist_ok=True, parents=True)
    records = []
    for name, (key, frame, source) in PARTS.items():
        art = ART / (name + ".png")
        with Image.open(art) as ink:
            if ink.mode != "RGBA" or ink.size != (1024, 768):
                raise ValueError(art)
            ink.verify()
        left, top, width, tilt = frame
        height = width * .75
        projection = np.array([
            [1 / width, 0, 0],
            [0, -1 / height, 0],
            [0, -tilt / height, 0],
            [-left / width, top / height, .5],
        ])
        if source:
            points, faces = mesh(key, source)
            distance = tilt * points[:, 1] - points[:, 2]
            span = np.ptp(distance)
            projection[:, 2] = [0, tilt * .92 / span, -.92 / span, .04 - .92 * distance.min() / span]
            uv = np.c_[points, np.ones(len(points))] @ projection
            depth = depth_buffer(uv[faces])
        else:
            # Both faces of the sword take the same engraving.
            depth = np.full((32, 32), 128, dtype="uint8")
        params = np.r_[(np.eye(4)[:3] * 1000).ravel(), projection.T.ravel(), 1]
        records.append(f"{key} {name} " + " ".join(f"{x:.9g}" for x in params))
        Image.fromarray(depth).save(folder / (name + "-depth.png"))
        shutil.copyfile(art, folder / art.name)
    import teague
    import teague_art
    records.append(teague.teague_hat.print_record(teague.hat('E3'), teague_art.render() / 'plumes.png', folder))
    records.extend(approved_prints(folder))
    (folder / "index.txt").write_text("\n".join(records) + "\n", encoding="ascii")
    print(f"{len(records)} prints in {folder}")
