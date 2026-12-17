"""Prepare animal, prop and minifigure prints in the HD pack from the PC models and original artwork."""

import argparse
import math
import re
import shutil
import struct
from pathlib import Path

import dat
import hats
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "assets/animals"

paths = {
    k.split("/")[-1][:-8]: k
    for k in sorted(dat.A)
    if k.startswith("chars/creatures/") and k.endswith("_nxg.ghg") and not re.search("heart|fountainhand", k)
}


def parts(name):
    """Decode the mesh streams and index ranges between MESH and UMTL."""
    d = dat.load(paths[name])
    start = d.index(b"HSEM") + 12
    end = d.index(b"LTMU")
    U = lambda p: struct.unpack_from(">I", d, p)[0]
    ib = None
    rx = rb"\x00\x00[\x00-\x09][\x01\x02](?:\xc0\x00..\x00\x00\x00\x01\x00\x00\x00\x00|\x00\x00\x00\x01\x00\x00\x00[\x01\x02]\x00...\x00\x00\x00[\x01-\x09]\x00[\x03\x06]\x00)"
    skip = start
    for m in re.finditer(rx, d[start:end], re.DOTALL):
        i = m.start() + start
        if i < skip:
            continue
        ns = d[i + 3]
        fl = d[i + 2]
        p = i + 4
        at = {}
        ref = 0
        for s in range(ns):
            if d[p] == 192:
                ref = U(p) & 65535
                p += 8
            else:
                assert U(p) == 1, (p, d[p : p + 24])
                n = U(p + 8)
                l = U(p + 12)
                assert 0 < l < 10
                a = np.frombuffer(d, "u1", l * 3, p + 16).reshape(-1, 3)
                stride = int(a[-1, 2]) + {6: 8, 3: 12}.get(a[-1, 1], 4)
                p += 16 + 3 * l
                for key, fmt, off in a:
                    t = {6: ">f2", 3: ">f4", 5: ">f2"}.get(fmt, "u1")
                    count = {6: 4, 3: 3, 5: 2}.get(fmt, 4)
                    at[int(key)] = np.ndarray(
                        (n, count), t, d, p + int(off), (stride, np.dtype(t).itemsize)
                    ).astype("f")
                p += stride * n
            assert U(p) in (0, 1), (p, d[p : p + 24])
            p += 4
        p += 4
        if U(p) == 1:
            assert U(p + 12) == 2
            ib = np.frombuffer(d, ">u2", U(p + 8), p + 16).astype(int)
            p += 16 + len(ib) * 2
        else:
            assert d[p] == 192, (i, d[p : p + 24])
            p += 8
        off, c, b = struct.unpack_from(">3I", d, p)
        f = ib[off : off + c] + b
        skip = p + 12
        yield i, ref, at, f, fl


extras = ["turtle", "rideonsnail", "minikit_serpent", "minikit_krakken", "ridebarrel"]
for k in extras:
    paths[k] = f"chars/vehicles/{k}/{k}_nxg.ghg"


def mesh(name):
    """Resolve shared vertex streams in draw order and skip shadow batches."""
    tabs = []
    refs = {}
    result = []
    for i, r, a, f, fl in parts(name):
        if fl:
            continue
        if not r:
            if 1 not in a:
                continue
            tab = [a, 0, None]
            tabs.append(tab)
        else:
            if r not in refs:
                match = [t for t in tabs if t[1] == f.min() and t[2] is None and len(t[0][0]) > f.max()]
                if not match:
                    continue
                tab = match[-1]
                tab[2] = r
                refs[r] = tab
            tab = refs[r]
            a = tab[0]
        tab[1] = f.max() + 1
        result.append((a, f.reshape(-1, 3)))
    return result


def geometry(name):
    """Select full-detail batches and recover rigid parts in the print pose."""
    m = mesh(name)
    d = dat.load(paths[name])
    header = d.index(b"LOGH") + 12
    count = struct.unpack_from(">I", d, header - 4)[0]
    j = header + count * 210
    q = j + 20 + 70 * struct.unpack_from(">I", d, j + 12)[0]

    links = [
        struct.unpack_from(">HH", d, q + 4 + 4 * i)
        for i in range(min(100, int.from_bytes(d[q : q + 4], "big")))
    ]
    matrices = []
    for k in range(count):
        matrices.append(np.linalg.inv(np.frombuffer(d, ">f", 16, j + 8 - 64 * count + k * 64).reshape(4, 4)))
    starts = [i for i, (a, f) in enumerate(m) if 5 not in a]
    # Rigid batches share one bind matrix per joint. Skinned positions
    # already use model space. Indices below refer to the PC draw order.
    ranges = {
        "rideonsnail": [0, 7, 8, 9, 10, 11],
        "turtle": starts,
        "minikit_krakken": starts,
        "minikit_serpent": [0],
        "crab_big": starts,
        "crab_rideon": starts,
        "piranha": [0, 8, 12, 13, 14, 17, 30],
        "octopus": [55 * k + t for k in range(4) for t in (0, 5, 9, 14, 19, 26, 32, 38, 44, 50)]
        + [220, 225, 227, 228, 230],
        "tentacle": list(range(0, 55, 5)),
        "crocodile": starts,
    }
    take = {
        "lego_dog": [3, 4, 5, 6],
        "lego_horse": [0, 1, 2],
        "donkey": range(3),
        "lego_chicken": [0, 1, 2, 3],
        "goat": range(4, 9),
        "lego_monkey": [6, 7, 8, 9, 10, 11, 12],
        "jackthemonkey": [11, 13, 14, 16, 19, 20, 22],
        "lego_parrot": range(3, 7),
        "cottonsparrot": range(3, 7),
        "shark": range(6),
        "lego_crocodile": [7, 8],
        "elephant": range(6),
        "pig": range(5),
        "pidgeon": [0],
        "rat": [0],
        "lego_crab": range(3),
        "starfish": [0],
        "lego_fish": [0],
        "tarantula": range(7),
        "tarantulabad": range(7),
    }
    special = {
        "lego_crocodile": {7: 5},
        "elephant": {0: 11, 1: 11},
        "pig": {},
        "lego_chicken": {0: 5, 1: 6},
        "shark": {0: 5},
        "lego_monkey": {5: 21},
        "jackthemonkey": {10: 21},
    }
    for i in take.get(name, range(len(m))):
        a, f = m[i]
        if name == "piranha" and i >= 36:
            break
        if name in ranges:
            z = np.searchsorted(ranges[name], i, "right") - 1
            b = links[z][0] if z < len(links) else 1
        else:
            b = special.get(name, {}).get(i, 255)
        M = matrices[b] if b < len(matrices) else np.eye(4)
        st = f.min()
        sl = slice(st, f.max() + 1)
        # Close the lower jaw to the angle used to draw the print.
        if name == "lego_crocodile" and b == 5:
            theta = np.deg2rad(21)
            bend = np.array(
                [[1, 0, 0], [0, np.cos(theta), np.sin(theta)], [0, -np.sin(theta), np.cos(theta)]]
            )
            M = M.copy()
            M[:3, :3] = M[:3, :3] @ bend
        # The game expands the console data to a single D3D stream. Hash the
        # little-endian half4 positions and BGRA swatches, ignoring skin indices.
        if a[0].shape[1] == 3:
            yield np.c_[a[0][sl], np.ones(sl.stop - st)], f - st, M, None
            continue
        raw = a[0][sl].astype("<f2").view("u1")
        color = a[2][sl][:, [2, 1, 0, 3]].astype("u1")
        digest = 14695981039346656037
        for byte in np.hstack((raw, color)).tobytes():
            digest = ((digest ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
        key = f"{st} {len(raw)} {len(f)} {digest:016x}"
        yield a[0][sl], f - st, M, key


angles = {
    "rideonsnail": (23, 11),
    "turtle": (36, 30),
    "minikit_serpent": (26, 18),
    "minikit_krakken": (88, 8),
    "kraken_tentacletemp": (35, 52),
    "lego_fish": (12, 10),
    "lego_chicken": (14, 12),
    "rat": (20, 20),
    "goat": (17, 12),
    "donkey": (16, 12),
    "lego_horse": (16, 14),
    "pig": (24, 16),
    "lego_dog": (21, 12),
    "lego_monkey": (26, 12),
    "jackthemonkey": (26, 12),
    "lego_parrot": (10, 8),
    "cottonsparrot": (10, 8),
    "pidgeon": (37, 30),
    "shark": (24, 18),
    "crocodile": (34, 32),
    "elephant": (24, 12),
    "piranha": (19, 13),
    "kraken_tentacle": (84, 4),
    "octopus": (118, 17),
    "crab_big": (72, 28),
    "crab_rideon": (13, 27),
    "lego_crab": (82, 40),
    "starfish": (35, 62),
    "tarantula": (60, 40),
    "tarantulabad": (60, 40),
    "kraken": (90, 86),
    "lego_crocodile": (24, 20),
    "tentacle": (65, 37),
}


def project(name, points):
    """Match the orthographic view in which the print was drawn."""
    az, el = np.deg2rad(angles.get(name, (22, 14)))
    front = np.array([np.cos(az) * np.cos(el), np.sin(el), -np.sin(az) * np.cos(el)])
    right = np.array([np.sin(az), 0, np.cos(az)])
    R = np.stack([right, np.cross(front, right), front], 1)
    if name == "kraken_tentacle":
        R[:, :2] = R[:, :2] @ np.array([[0.23, 0.973], [-0.973, 0.23]])
    A = points @ R
    scale = min(0.86 / np.ptp(A[:, 0]), 0.75 * 0.82 / np.ptp(A[:, 1]))
    factors = np.array([scale, scale / 0.75, 0.92 / np.ptp(A[:, 2])])
    center = np.array([0.50, 0.506, 0.5])
    if name in ["kraken_tentacle", "kraken_tentacletemp", "tentacle"]:
        factors[:2] *= 2.65
        center[1] = 0.5 + 0.006 * 2.65
    if name == "octopus":
        factors[:2] *= 2.15
        center[1] = 0.48 + (0.506 - 0.29) * 2.15
    return np.vstack([R * factors, center - (A.max(0) + A.min(0)) * 0.5 * factors])


def depth_buffer(triangles):
    """Front layer only. Keep prints off the far legs and behind other parts."""
    w, h = 512, 384
    depth = np.zeros((h, w))
    for p, q, r in triangles * [w, h, 1] - [0.5, 0.5, 0]:
        x, y, z = p
        dx, dy, dz = q - p
        ex, ey, ez = r - p
        area = dx * ey - dy * ex
        if abs(area) < 1e-8:
            continue
        left, right = max(0, math.ceil(min(x, q[0], r[0]))), min(w, math.floor(max(x, q[0], r[0])) + 1)
        top, bottom = max(0, math.ceil(min(y, q[1], r[1]))), min(h, math.floor(max(y, q[1], r[1])) + 1)
        if left >= right or top >= bottom:
            continue
        v, u = np.ogrid[top:bottom, left:right]
        a = ((u - x) * ey - (v - y) * ex) / area
        b = ((v - y) * dx - (u - x) * dy) / area
        patch = depth[top:bottom, left:right]
        np.maximum(patch, z + a * dz + b * ez, out=patch, where=(a >= 0) & (b >= 0) & (a + b <= 1))
    return np.rint(depth * 255).astype("uint8")


def props(folder, records, source):
    # Draw signatures measured on PC, followed by the print bounds in local units
    # (left, right, top, bottom). Only the barrel needs a separate visibility map.
    for name, key, left, right, top, bottom in (
        ("ridebarrel", "0 1392 1070 af8d15bdb9bece12", .055, .405, .16, -.16),
        ("turncannon", "5490 963 836 b5adb3bcda6562e1", -.23, .27, .066, -.066),
        ("cutlass", "10046 212 238 194c9c125a7c0a03", -.05, .05, .05, -.05),
        ("flintlock", "17262 236 332 aa77953589774d63", -.13, .03, .13, -.03),
        ("rum", "2095 145 196 7a7d5e052d3624ae", -.04, .04, .164, .054),
    ):
        path = source / (name + ".png")
        with Image.open(path) as ink:
            if ink.mode != "RGBA" or ink.size != (1024, 768):
                raise ValueError(path)
            ink.verify()
        barrel = name == "ridebarrel"
        model = np.eye(4)[:, [2, 0, 1, 3] if barrel else [0, 2, 1, 3]]
        if name == "turncannon":
            model[3, 0] = .1143  # center the bore
        projection = np.zeros((4, 3))
        projection[1, 0] = 1 / (right - left)
        projection[3, 0] = -left * projection[1, 0]
        projection[2, 1] = 1 / (bottom - top)
        projection[3, 1] = -top * projection[2, 1]
        projection[3, 2] = .5
        if barrel:
            projection[0, 2] = .45 / .155
            v, f = next((v, f) for v, f, _, part in geometry(name) if part == key)
            depth = depth_buffer(v[f] @ model @ projection)
        else:
            depth = np.full((32, 32), 128, dtype="uint8")
        if key in records:
            raise ValueError(f"Ambiguous prop part {key}")
        params = np.r_[model[:, :3].T.ravel(), projection.T.ravel(), -1 if barrel else 1]
        records[key] = name + " " + " ".join(f"{x:.9g}" for x in params)
        Image.fromarray(depth).save(folder / (name + "-depth.png"))
        shutil.copyfile(path, folder / path.name)


def build(dest, model_name):
    folder = dest / "animals"
    folder.mkdir(exist_ok=True, parents=True)
    records = {}
    for path in sorted(ART.glob("*.png")):
        name = path.stem
        with Image.open(path) as ink:
            if ink.mode != "RGBA" or ink.size != (1024, 768):
                raise ValueError(path)
            ink.verify()
        parts = list(geometry(name))
        triangles = np.concatenate([v[f] @ model for v, f, model, key in parts])
        projection = project(name, triangles.reshape(-1, 4)[:, :3])
        z = depth_buffer(triangles @ projection)
        # Match the reverse flank on side views. Front and top views already show both sides.
        mirror = (
            -1
            if angles.get(name, (22, 14))[0] < 45 and name not in ("starfish", "kraken_tentacletemp")
            else 1
        )
        for v, f, model, key in parts:
            if not key:
                continue
            params = np.r_[model[:, :3].T.ravel(), projection.T.ravel(), mirror]
            row = name + " " + " ".join(f"{x:.9g}" for x in params)
            if key in records and records[key] != row:
                # The monkeys share a head piece. The spiders share studs and
                # a shell. The renderer identifies its color by the index buffer.
                pair = (records[key].split()[0], name)
                if pair not in {("jackthemonkey", "lego_monkey"), ("tarantula", "tarantulabad")}:
                    raise ValueError(f"Ambiguous animal part {key}: {pair}")
                if records[key].split()[1:] != row.split()[1:]:
                    raise ValueError(f"Different projections for shared part {key}")
                continue
            records[key] = row
        Image.fromarray(z).save(folder / (name + "-depth.png"))
        shutil.copyfile(path, folder / path.name)
    props(folder, records, ROOT / "extracted/ui" / model_name / "prints")
    (folder / "index.txt").write_text(
        "".join(f"{key} {row}\n" for key, row in sorted(records.items())), encoding="ascii"
    )
    print(f"{len(records)} pieces in {folder}")
    hats.build(dest, depth_buffer)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="realesrgan-x4plus-anime")
    build(ROOT / "build/ui", parser.parse_args().model)
