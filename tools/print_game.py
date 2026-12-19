"""Private in-engine prop tests. Run in a separate worktree after building the development DLL."""

import guard

guard.limit()
import argparse
import hashlib
import json
import numpy as np
from PIL import Image
from pathlib import Path
import re
import shutil
import time
import showroom as s
import print_lab
from showroom import dat, game

SLOTS = ["PlayerItems3", "PlayerItems2", "Cakes", "Hanging", "Lights_Sm2", "Compass"]
ITEMS = ["GlassBottle", "MugPI", "CupPI", "OldBottle", "StoolPI", "ApplePI"]
SCRIPTS = ["barrel", "crab", "windowguard", "dauntguards2", "rifletroops", "level2"]


def assemble(names):
    if not 1 <= len(names) <= 6 or len(set(names)) != len(names):
        raise ValueError(names)
    files = s.scene(["MrGibbs"] * len(names), -5, 0.47, 14.43, s.PROPS["bottle"][-1])
    ai = s.BASE + "ai/"
    path = "levels/builder/builderdefault/playeritemtypes.txt"
    original = dat.load(path)
    types = original
    bottle = re.search(rb'item_type "GlassBottle".*?\r\n\}', original, re.S)[0]
    slots = {}
    for j, name in enumerate(names):
        model = MODELS[name]
        archive = model["path"]
        slot = slots.setdefault(archive, "builder_" + SLOTS[j].lower())
        raw = dat.load(archive)
        if hashlib.sha256(raw).hexdigest() != model["archiveSHA256"]:
            raise ValueError(f"Re-export changed archive {archive}")
        labels = raw[raw.index(b"default_string") + 15 : raw.index(b"HGXT") - 4].split(b"\0")
        label = labels[model["batch"] if name.startswith(("tools_", "rowingboat_", "goldweapons_")) else 0]
        print(name, label)
        files[f"levels/builder/{slot}/{slot}_nxg.gsc"] = raw
        item = ITEMS[j].encode()
        target = re.search(rb'item_type "' + item + rb'".*?\r\n\}', original, re.S)[0]
        scale = 0.18 / max(h - l for l, h in zip(*model["bounds"]))
        replacement = bottle.replace(b'obj "GlassBottle"', b'obj "' + label + b'"').replace(
            b'"GlassBottle"', b'"' + item + b'"'
        )
        replacement = replacement.replace(b"scale 1", f"scale {scale:.5f}".encode())
        types = types.replace(target, replacement)
        script = SCRIPTS[j]
        loc = f'locator=Locator{6 + j:03}" "type=MrGibbs" "script='.encode()
        files[ai + "level.scp"] = files[ai + "level.scp"].replace(loc + b'Barrel"', loc + script.encode() + b'"')
        files[ai + script + ".scp"] = files[ai + "barrel.scp"].replace(b"item=GlassBottle", b"item=" + item)
    files[path] = types
    files[ai + "ai.pak"] = s.package(
        ai + "ai.pak", {k.split("/")[-1]: v for k, v in files.items() if k.endswith(".scp")}
    )
    extra = b"".join(f'level "{slot}"\r\n'.encode() for slot in slots.values())
    for p in ("levels/1-theblackpearl/1-1portroyal/legosets.txt", s.BASE + "tech/legosets.txt"):
        files[p] = dat.load(p) + extra
    return files


def setup(names):
    if game.running():
        raise RuntimeError("busy")
    if not (s.ROOT / ".git").is_file() or (s.ROOT / "build/ui").exists():
        raise ValueError("Use a dedicated linked worktree without a local HD pack")
    if b"prop reset" not in (s.ROOT / "build/d3d9.dll").read_bytes():
        raise ValueError("Rebuild the private proxy with /DPRINT_STAGE")
    s.setup()
    s.prepare(assemble(names))
    hats = game.REMASTER / "ui/hats"
    hats.mkdir(parents=True, exist_ok=True)
    if hats.resolve() != hats or any(p.stat().st_nlink != 1 or p.is_symlink() for p in hats.iterdir()):
        raise ValueError("Use private copies for showroom prints")
    for name in names:
        for ext in (".png", "-depth.png"):
            shutil.copyfile(ROOT / "prints" / (name + ext), hats / (name + ext))
        if name == "seagull":
            # Use the UVs covered by the review digest, including both lower LODs.
            model = json.loads((ROOT / "models/seagull.json").read_bytes())
            print_lab.write_uv(model, hats)
    rows = (ROOT / "candidates.txt").read_text().splitlines()
    (hats / "index.txt").write_text("".join(l + "\n" for l in rows if l.split()[4] in names))


def start():
    print(game.start([f"level={s.LEVEL}", "stillcamera=1", "window=1280", "dump=0"]))
    if "separate saves:" not in (game.REMASTER / "remaster.log").read_text(errors="replace")[:256]:
        raise RuntimeError("profile")
    game.ask("nohud")
    game.ask("tp -6.84 .84 15.10")
    time.sleep(1.7)
    game.ask("still on")  # the game, the sea, the wind and the clouds stopped, without motion blur


def pair(name):
    for v, t in [("a", "off"), ("b", "on")]:
        game.ask("animals " + t)
        time.sleep(0.12)
        f = game.ask("shot print_" + v)
        shutil.copyfile(game.REMASTER / "shots" / f, DEST / (name + "-" + v + ".png"))
    shutil.copyfile(game.REMASTER / "remaster.log", DEST / (name + ".log"))


def position(name, angle, tilt, size, center=(-6.928, 1.265, 13.87)):
    m = MODELS[name]
    basis = np.array([np.eye(3)["xyz".index(c.lower())] * (-1 if c.isupper() else 1) for c in m["axes"]])
    basis = np.vstack([basis, np.cross(*basis)])
    lo, hi = np.array(m["bounds"])
    a, t = np.radians([angle, tilt])
    cam = np.array([[0.96215, 0, 0.27253], [-0.03888, 0.98977, 0.13725], [-0.26974, -0.14265, 0.95231]])
    turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    pitch = np.array([[1, 0, 0], [0, np.cos(t), np.sin(t)], [0, -np.sin(t), np.cos(t)]])
    mat = basis.T @ np.diag([-1, 1, -1]) @ turn @ pitch @ cam * (size / max(hi - lo))
    pose = np.vstack([mat, center - (hi + lo) / 2 @ mat])
    game.ask("prop " + name + " " + " ".join("%.8g" % x for x in pose.ravel()))
    time.sleep(0.15)


def angles(name):
    if name == "seagull":
        return [(-52, -10, .46), (-24, -60, .46)]
    if name.startswith("table"):
        return [(0, 57, 0.365), (-28, 27, 0.355)]
    if name == "hatnorrington":
        return [(-25, 0, 0.60), (-57, -18, 0.61)]
    if name == "apple":
        return [(14, -12, 0.432), (-40, -23, 0.432)]
    if name == "oilcan_1":
        return [(14, -12, 0.58), (-40, -23, 0.58)]
    if name == "hatbigpirate":
        return [(-26, -6, 0.43), (-58, -14, 0.43)]
    m = MODELS[name]
    dims = np.subtract(*m["bounds"][::-1])
    width, height = (dims["xyz".index(axis)] for axis in m["axes"].lower())
    size = 0.432 if name in EXTRAS else 0.46
    if width / max(dims) >= 0.9:
        size = min(0.69, 0.445 * max(dims) / height)
    if name == "smallbowl":
        return [(14, -35, size), (-40, -49, size)]
    return [(14, -12, size), (-40, -23, size)]


EXTRAS = "apple carrot daveypipe hookhand rowingboat_0 tools_4 tools_5 tools_6 tools_7 goldweapons_1 dagger daveykey".split()


def revision(name):
    h = hashlib.sha256()
    for path in (f"models/{name}.json", f"prints/{name}.png", f"prints/{name}-depth.png"):
        h.update((ROOT / path).read_bytes())
    return h.hexdigest()


def record(name, expected):
    shots, changed = [], []
    for i in range(2):
        log = (DEST / f"{name}-{i}.log").read_text(errors="replace")
        hit = re.search(rf"proof {name} ps=(?!b1052c499248b10e)([a-f0-9]+) stride=(\d+) index=(\d+)", log)
        if not hit or "separate saves:" not in log[:256] or f"hat print {name}: loaded" not in log:
            raise RuntimeError(f"No verified colour pass for {name}")
        frames = []
        for v in "ab":
            path = DEST / f"{name}-{i}-{v}.png"
            shots.append(hashlib.sha256(path.read_bytes()).hexdigest())
            with Image.open(path) as im:
                if im.size != (1600, 900):
                    raise ValueError(f"Unexpected frame size for {path}")
                frames.append(np.array(im, dtype=np.int16)[100:800, 560:1040, :3])
        changed.append(int((np.max(abs(frames[0] - frames[1]), axis=2) > 25).sum()))
    if min(changed) < 500 or len(set(shots)) != 4 or revision(name) != expected:
        raise RuntimeError(f"Check both captures and revision of {name} {changed}")
    proof = dict(
        revision=expected,
        shader=hit[1],
        stride=int(hit[2]),
        index=int(hit[3]),
        angles=angles(name),
        changed=changed,
        shots=shots,
        level=s.LEVEL,
    )
    (DEST / (name + ".json")).write_text(json.dumps(proof, indent=2))
    print(name, hit[1], changed)


def capture(names):
    versions = {name: revision(name) for name in names}
    if game.running():
        raise RuntimeError("Private studio is already running")
    setup(names)
    try:
        start()
        game.ask("prop reset")
        for name in names:
            for i, pose in enumerate(angles(name)):
                position(name, *pose)
                pair(f"{name}-{i}")
            record(name, versions[name])
    finally:
        if game.running():
            game.dev("stop")
        time.sleep(1)


def capture_teague(names):
    """Capture a worn face and hat together. Actor definitions load once per process."""
    import patchdat
    import teague

    if ROOT != teague.OUT or not (s.ROOT / ".git").is_file() or (s.ROOT / "build/ui").exists():
        raise ValueError("Use captures/teague in a dedicated linked worktree without a local HD pack")
    if not set(names) <= {"C", "D", "E", "E2", "E3", "swap"}:
        raise ValueError("Choose C (stand-in), D, E, E2, E3 or swap")
    s.setup(private=())  # All changes go through PATCH.DAT, including the courtyard scripts.
    patch = game.REMASTER / "PATCH.DAT"
    if patch.resolve() != patch or patch.exists():
        raise ValueError("Use a showroom without a patch")
    cameras = {"front": "-6.77 1.15 14.13 0 0", "side": "-6.63 1.15 14.17 -31 0",
               "bust": "-6.77 1.12 13.92 0 0", "back": "-6.77 1.12 14.88 180 0",
               "left": "-7.17 1.13 14.4 90 0", "right": "-6.37 1.13 14.4 -90 0",
               "above": "-6.77 1.46 14.08 0 45", "full": "-6.77 1.06 13.66 0 0",
               "turn": "-6.38 1.06 13.77 -31 0", "rear": "-6.77 1.06 15.14 180 0",
               "chest": "-6.77 1.01 14.06 0 0", "seams": "-6.77 1.01 14.74 180 0"}
    for name in names:
        # Keep this last so the depth pass has the identical frozen camera.
        cameras["icon"] = "-6.77 1.18 13.99 0 0" if name == "E3" else "-6.77 1.15 14.04 0 0"
        files = teague.study(name) | s.scene(["Teague_Brethren"], 0, .6, 14.4)
        if name in ("E2", "E3"):
            teague.teague_hat.print_files(files[teague.HAT.replace("barbossa", "teague01")],
                                          teague.plate(name), game.REMASTER / "ui/hats")
        archive = patchdat.build(files)
        proof = dict(level=s.LEVEL, cameras=cameras, revision=hashlib.sha256(archive).hexdigest(), shots={})
        with patch.open("xb") as out:
            out.write(archive)
        try:
            start()
            for view, camera in cameras.items():
                game.ask("seam cam " + camera)
                time.sleep(.25)
                file = game.ask("shot teague_" + view)
                path = DEST / f"{name}-{view}.png"
                shutil.copyfile(game.REMASTER / "shots" / file, path)
                with Image.open(path) as frame:
                    if frame.size != (1600, 900):
                        raise ValueError(frame.size)
                proof["shots"][view] = hashlib.sha256(path.read_bytes()).hexdigest()
                if view in ("front", "side"):
                    game.ask("trace")
                    time.sleep(.3)
                    draws = (game.REMASTER / "trace.txt").read_text().splitlines()
                    draws = [line for line in draws if re.search(r" DIP (74|1251) ", line)]
                    (DEST / f"{name}-{view}.txt").write_text("\n".join(draws))
            if name in ("E2", "E3"):
                # Render a second pass of the frozen portrait for the alpha channel.
                shader = game.REMASTER / "shaders/clouds.hlsl"
                original = shader.read_bytes()
                try:
                    threshold = b".59" if name == "E3" else b".51"
                    shader.write_bytes(original.split(b"if (!mode.y)")[0] + b"return z < " + threshold + b" ? 1 : 0; }")
                    game.ask("reload")
                    time.sleep(.8)
                    matte = game.ask("shot matte")
                    shutil.copyfile(game.REMASTER / "shots" / matte, DEST / f"{name}-matte.png")
                    proof["shots"]["matte"] = hashlib.sha256((DEST / f"{name}-matte.png").read_bytes()).hexdigest()
                    proof["leather"] = hashlib.sha256(teague.plate(name).read_bytes()).hexdigest()
                finally:
                    shader.write_bytes(original)
            shutil.copyfile(game.REMASTER / "remaster.log", DEST / (name + ".log"))
            (DEST / (name + ".json")).write_text(json.dumps(proof, indent=2))
        finally:
            if game.running():
                game.dev("stop")
            patch.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--teague", action="store_true", help="Capture the courtyard actor in studies C, D, E, E2, E3 or swap")
    parser.add_argument("--lab", required=True, type=Path)
    parser.add_argument("names", nargs="+")
    args = parser.parse_args()
    ROOT = args.lab.resolve(strict=True)
    DEST = ROOT / "game"
    DEST.mkdir(exist_ok=True)
    if args.teague:
        capture_teague(args.names)
        raise SystemExit
    MODELS = {m["name"]: m for m in json.loads((ROOT / "measurements.json").read_bytes())}
    if set(args.names) - MODELS.keys() or len(set(args.names)) != len(args.names):
        parser.error("Use unique exported names")
    for i in range(0, len(args.names), 6):
        capture(args.names[i : i + 6])
