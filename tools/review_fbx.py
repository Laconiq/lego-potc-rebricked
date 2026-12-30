"""Contact sheets of the extracted FBX files, to look at every model: what a file holds is what its picture shows.

    python -B tools/review_fbx.py [--fbx <folder>] [--only <regex>] [--jobs 8] [--per 48]

Each FBX is read back in an empty Blender scene and rendered once (a character in its rest pose); the pictures are
put on sheets of 48 under <folder>/review/, with review.tsv: per file its meshes, vertices, materials, images, bones,
actions and shape keys, and what the picture measures (how much of it the model covers, how much of that is white).
A file already rendered and not changed since is kept (its result line under tiles/ says so). A file Blender stops
on is tried once more alone, then reported, and the command exits 1. --only renders the files it matches again, changed or not, and
nothing else: the sheets and review.tsv are still written for every file, from the pictures already there.
"""
import os
import pathlib
import sys

try:
    import bpy
except ImportError:
    bpy = None

SIZE = 256


def render(jobs):
    import math
    from mathutils import Vector
    for fbx, png in jobs:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        try:
            bpy.ops.import_scene.fbx(filepath=fbx)
        except Exception as e:  # the importer's own failures: reported, the next file goes on
            print("REVIEW", fbx, "failed", repr(e)[:120], sep="\t", flush=True)
            continue
        sc = bpy.context.scene
        for o in sc.objects:
            if o.type == "ARMATURE":
                o.data.pose_position = "REST"
        bpy.context.view_layer.update()
        ms = [o for o in sc.objects if o.type == "MESH"]
        if not ms:
            print("REVIEW", fbx, "empty", sep="\t", flush=True)
            continue
        boxes = [[o.matrix_world @ Vector(c) for c in o.bound_box] for o in ms]
        centres = [sum(b, Vector()) / 8 for b in boxes]
        hidden = 0
        level = "scenes" in pathlib.PurePath(fbx).parts and "levels" in pathlib.PurePath(fbx).parts
        if level and len(ms) > 60:  # its sky dome and far sea would shrink the rest to a dot
            cut = len(centres) // 20
            extent = max(sorted(c[i] for c in centres)[-cut - 1] - sorted(c[i] for c in centres)[cut] for i in range(3))
            for o, b in zip(ms, boxes):
                if max(max(p[i] for p in b) - min(p[i] for p in b) for i in range(3)) > 0.8 * extent:
                    o.hide_render = True
                    hidden += 1
            shown = [(o, b, c) for o, b, c in zip(ms, boxes, centres) if not o.hide_render]
            near = [x for x in shown if all(
                sorted(c[i] for c in centres)[cut] - extent * 0.1 <= x[2][i] <=
                sorted(c[i] for c in centres)[-cut - 1] + extent * 0.1 for i in range(3))]
            pts = [p for _, b, _ in (near or shown) for p in b]
        else:
            pts = [p for b in boxes for p in b]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        centre, size = (lo + hi) / 2, max((hi - lo).length, 1e-4)
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
        sc.camera = cam
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = size * 1.02
        cam.data.clip_start, cam.data.clip_end = size * 0.001, size * 20
        d = Vector((0.7, -1.0, 0.5)).normalized()
        cam.location = centre + d * size * 4
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        sun.data.energy = 3
        sc.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(50), 0, math.radians(30))
        world = bpy.data.worlds.new("w")
        sc.world = world
        world.use_nodes = True
        back = world.node_tree.nodes["Background"]
        back.inputs[0].default_value, back.inputs[1].default_value = (0.35, 0.37, 0.42, 1), 1.2
        sc.render.engine = "BLENDER_EEVEE"
        sc.render.resolution_x = sc.render.resolution_y = SIZE
        sc.view_settings.view_transform = "Standard"
        sc.render.filepath = png
        bpy.ops.render.render(write_still=True)
        plain = sum(1 for m in bpy.data.materials if m.users and m.node_tree and not any(
            n.type == "TEX_IMAGE" and n.image for n in m.node_tree.nodes))
        print("REVIEW", fbx, "ok", len(ms), sum(len(o.data.vertices) for o in ms),
              sum(1 for m in bpy.data.materials if m.users), plain, sum(1 for i in bpy.data.images if i.size[0]),
              sum(len(o.data.bones) for o in sc.objects if o.type == "ARMATURE"),
              sum(1 for a in bpy.data.actions if not a.name.startswith("Key")),
              max((len(o.data.shape_keys.key_blocks) - 1 for o in ms if o.data.shape_keys), default=0),
              hidden, round(size, 3), sep="\t", flush=True)


def main():
    import argparse
    import pathlib
    import re
    import subprocess
    from concurrent.futures import ThreadPoolExecutor
    import guard
    guard.limit(gb=80, space=20, minutes=360)
    import numpy as np
    from PIL import Image, ImageDraw
    ap = argparse.ArgumentParser()
    ap.add_argument("--fbx", default=str(pathlib.Path(__file__).resolve().parent.parent / "extracted" / "fbx"))
    ap.add_argument("--only")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--per", type=int, default=48)
    ap.add_argument("--blender", default=r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
    a = ap.parse_args()
    root = pathlib.Path(a.fbx).resolve()  # Blender reads a relative render path from its own folder: no picture
    out = root / "review"
    files = sorted(f for f in root.rglob("*.fbx")
                   if "review" not in f.relative_to(root).parts and len(f.relative_to(root).parts) > 1)
    tile = lambda f: out / "tiles" / f.relative_to(root).with_suffix(".png")
    line = lambda f: out / "tiles" / f.relative_to(root).with_suffix(".txt")
    if a.only:  # these files again, and only these: the others keep their picture, their row and their place
        todo = [f for f in files if re.search(a.only, f.relative_to(root).as_posix())]
    else:
        # the result line is the proof that a file was rendered: an empty file has a line and no picture, and a
        # Blender stopped half way leaves pictures without their line
        todo = [f for f in files if not line(f).exists() or line(f).stat().st_mtime < f.stat().st_mtime]
    todo.sort(key=lambda f: -f.stat().st_size)
    chunks = [todo[i::a.jobs] for i in range(a.jobs)]
    lost = []

    def blender(part):
        for f in part:
            tile(f).parent.mkdir(parents=True, exist_ok=True)
            for old in (tile(f), line(f)):  # a file that now fails or comes out empty must not keep its old picture
                old.unlink(missing_ok=True)
        args = [x for f in part for x in (str(f), str(tile(f)))]
        r = subprocess.run([a.blender, "-b", "--factory-startup", "--python", __file__, "--", *args],
                           capture_output=True, text=True, errors="replace")
        for row in r.stdout.splitlines():
            if row.startswith("REVIEW\t"):
                cells = row.split("\t")
                line(pathlib.Path(cells[1])).write_text("\t".join(cells[2:]), encoding="utf-8")
        return [f for f in part if not line(f).exists()]

    def run(chunk):
        # a fresh Blender now and then: reading many files in one grows it. At most 40 files and 1 GB of FBX
        parts, size = [[]], 0
        for f in chunk:
            if parts[-1] and (len(parts[-1]) == 40 or size + f.stat().st_size > 1 << 30):
                parts.append([])
                size = 0
            parts[-1].append(f)
            size += f.stat().st_size
        for part in parts:
            missed = blender(part)
            for f in missed:  # Blender stopped before this file (out of memory, killed): once more, alone
                if blender([f]):
                    lost.append(f)
            print(f"rendered {len(part) - len(missed)} of {len(part)} ({part[0].relative_to(root).as_posix()} ...)"
                  + (f", {len(missed)} again alone" if missed else ""), flush=True)

    if a.only and not todo:
        sys.exit(f"--only {a.only}: no file matches under {root}")
    print(f"{len(files)} files, {len(todo)} to render", flush=True)
    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(run, [c for c in chunks if c]))
    rows = []
    groups = {}
    for f in files:
        rel = f.relative_to(root)
        groups.setdefault(rel.parts[0] if rel.parts[0] != "scenes" else f"scenes_{rel.parts[1]}", []).append(f)
    for old in out.glob("*.png"):
        old.unlink()
    for group, members in sorted(groups.items()):
        for n in range(0, len(members), a.per):
            part = members[n:n + a.per]
            cols = 8
            sheet = Image.new("RGB", (cols * SIZE, ((len(part) + cols - 1) // cols) * (SIZE + 30)), (20, 20, 24))
            draw = ImageDraw.Draw(sheet)
            for i, f in enumerate(part):
                x, y = (i % cols) * SIZE, (i // cols) * (SIZE + 30)
                rel = f.relative_to(root).as_posix()
                stats = line(f).read_text(encoding="utf-8").split("\t") if line(f).exists() else ["not rendered"]
                cover = white = 0.0
                if tile(f).exists():
                    img = Image.open(tile(f)).convert("RGB")
                    sheet.paste(img, (x, y))
                    px = np.asarray(img, np.int16).reshape(-1, 3)
                    obj = px[np.abs(px - px[0]).max(1) > 10]
                    cover = len(obj) / len(px)
                    white = float(((obj.min(1) > 215) & (obj.max(1) - obj.min(1) < 14)).mean()) if len(obj) else 0.0
                else:
                    draw.text((x + 8, y + 100), stats[0][:40], fill=(255, 120, 120))
                draw.text((x + 3, y + SIZE + 2), f.stem[:40], fill=(235, 235, 235))
                draw.text((x + 3, y + SIZE + 15), f"#{n + i + 1}  {f.stat().st_size / 1e6:.1f} MB", fill=(150, 150, 160))
                rows.append((rel, f"{group}_{n // a.per + 1:02d}.png", i + 1, f"{f.stat().st_size / 1e6:.2f}",
                             f"{cover:.3f}", f"{white:.3f}", *stats))
            sheet.save(out / f"{group}_{n // a.per + 1:02d}.png")
    head = ("file", "sheet", "tile", "MB", "covered", "white", "result", "meshes", "vertices", "materials",
            "plain_materials", "images", "bones", "actions", "shape_keys", "hidden_large", "size")
    (out / "review.tsv").write_text("\n".join("\t".join(map(str, r)) for r in [head, *rows]), encoding="utf-8")
    print("sheets", len(list(out.glob("*.png"))), "in", out)
    if lost:
        sys.exit(f"{len(lost)} files not rendered, Blender stopped on each twice: run again\n  "
                 + "\n  ".join(f.relative_to(root).as_posix() for f in lost))


if __name__ == "__main__":
    if bpy is not None:
        args = sys.argv[sys.argv.index("--") + 1:]
        render(list(zip(args[0::2], args[1::2])))
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        main()
