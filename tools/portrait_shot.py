"""Portrait studio (#164): renders characters' portraits in game, alone, facing the camera, without animation.

    python -B tools/portrait_shot.py JackSparrow_Captain [more names...]   choose an expression and render
    python -B tools/portrait_shot.py --again MrGibbs                       the same pose again, the same images
    python -B tools/portrait_shot.py --gallery                             only the comparison page
    python -B tools/portrait_shot.py --stop

Uses the private Port Royal copy of tools/showroom.py, the development DLL (build.bat) and the local HD pack (build/ui,
here or in the main checkout). Each character stands alone at the same spot, under the same frozen light, in its bind
pose ("portrait pose on" in src/portrait.h). The clock is stepped a fixed amount between samples; the sample whose face
lines are closest to today's portrait (or to the samples' median) is kept: no blink, no grimace. Each instant is taken
on black and on white: the difference gives the exact coverage of every edge, hair and feathers included.

Writes in captures/portraits/shots/: <name>.png (512 px, HD pack), <name>.dds and <name>-128.png (the game's 128 px icon,
DXT5, and how it decodes), <name>-shot.png (the whole frame), <name>-samples.png, <name>.pose (the pose kept, for
--again), <name>.json and index.html. Game content: never commit them. See "Portrait studio" in docs/characters.md.
"""
import guard

guard.limit()

import argparse
import hashlib
import io
import json
import re
import subprocess
import time
from operator import itemgetter

import numpy as np
import patchdat
import ui_hd
from PIL import Image, ImageDraw, ImageFilter

import showroom as s
from showroom import game

# The camera preset: the same framing and light for every character. Distances are game units (a minifig is 0.3 tall).
PRESET = {
    "level": s.LEVEL,
    "spot": [-6.77, 14.67],  # x, z of the locator; the character stands a little in front of it
    "distance": 0.9,         # from the head, straight ahead
    "above": 0.03,           # camera height above the head's pivot
    "window": [3200, 1800],  # the shot's size (the scene is drawn 1.5 times larger, then reduced)
    "samples": 12,           # expression samples
    "step": 0.41,            # seconds of game time between samples
    # The portrait: a square of the shot around the head's pivot, fitted on Jack, Barbossa and Gibbs's original HD
    # portraits, then the game's lower circle (centre and radius in 512 px portrait space).
    "crop": {"size": 540, "dx": 20, "dy": -150},
    "circle": [256, 255, 189],
}
OUT = s.ROOT / "captures/portraits/shots"
FRAMES = 0.25                # seconds for a change to reach the screen
PORTRAIT, NATIVE = 512, 128  # HD pack size, the game's own icon size


def roots():
    """This checkout, then the main one: extracted/ and build/ui are not versioned."""
    common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=s.ROOT, capture_output=True, text=True)
    return [s.ROOT, (s.ROOT / common.stdout.strip()).resolve().parent]


def current(name):
    """The portrait a player sees today: the local HD pack (README) if built, else the game's, upscaled."""
    for folder in ("build/ui", f"extracted/ui/{ui_hd.MODEL}"):
        for root in roots():
            path = root / folder / f"portraits-{name.lower()}.png"
            if path.is_file():
                return path
    return None


def pivot(meta, width, height):
    """Where the head's pivot falls in the shot. The camera looks straight ahead: projection from the game's matrix."""
    (cx, cy, cz), (hx, hy, hz) = meta["camera"], meta["head"]
    depth = hz - cz
    return width / 2 + (hx - cx) * 1.42903 * width / 2 / depth, height / 2 - (hy - cy) * 2.5405 * height / 2 / depth


def features(portrait):
    """The face's printed lines (eyes, brows, mouth), without its shading: the light differs from the game's portraits."""
    grey = portrait.convert("RGBA").getchannel("A").point(lambda a: 255 if a > 128 else 0)
    face = Image.composite(portrait.convert("L"), Image.new("L", portrait.size, 128), grey).crop((150, 170, 362, 360))
    sharp, soft = np.asarray(face, np.float32), np.asarray(face.filter(ImageFilter.GaussianBlur(6)), np.float32)
    lines = sharp - soft
    return lines / (lines.std() + 1)


def framed(shot, meta):
    """The 512 px portrait: the preset's square, reduced with premultiplied alpha, under the game's lower circle."""
    c = PRESET["crop"]
    px, py = pivot(meta, *shot.size)
    half = c["size"] / 2
    box = tuple(round(v) for v in (px + c["dx"] - half, py + c["dy"] - half, px + c["dx"] + half, py + c["dy"] + half))
    im = shot.crop(box).convert("RGBa").resize((PORTRAIT, PORTRAIT), Image.Resampling.LANCZOS).convert("RGBA")
    pixels = np.asarray(im).copy()
    cx, cy, r = PRESET["circle"]
    yy, xx = np.mgrid[0:PORTRAIT, 0:PORTRAIT]
    inside = np.clip(r + .5 - np.hypot(xx + .5 - cx, yy + .5 - cy), 0, 1)
    keep = np.where(yy + .5 < cy, 1, inside)
    pixels[..., 3] = (pixels[..., 3] * keep).round().astype(np.uint8)
    return Image.fromarray(pixels, "RGBA")


def native(portrait):
    """The game's own 128 px icon, block compressed as it ships, and how it decodes."""
    pixels = np.array(portrait.convert("RGBa").resize((NATIVE, NATIVE), Image.Resampling.BOX).convert("RGBA"))
    ui_hd.extend_color(pixels[:, :, :3], pixels[:, :, 3] < 16)  # no dark rim from the transparent RGB
    data = io.BytesIO()
    Image.fromarray(pixels).save(data, "DDS", pixel_format="DXT5")
    with Image.open(io.BytesIO(data.getvalue())) as decoded:
        return data.getvalue(), decoded.convert("RGBA")


def ask(command):
    return game.ask(command)


def start(name, added=False):
    """The character alone in the courtyard, through PATCH.DAT: the game's archives stay linked, never written.
    A character the mod adds (tools/characters.py) comes with the mod's roster files, as the game reads them."""
    files = s.scene([name], 0, 0.6, PRESET["spot"][1])
    if added:
        import characters
        files = characters.build_files() | files
    # The mod's HD textures (prints on hats and clothes) belong in the portrait: the local pack, here or in the main checkout.
    s.setup(private=(), ui=next((r / "build/ui" for r in roots() if (r / "build/ui").is_dir()), None))
    patch = game.REMASTER / "PATCH.DAT"
    if patch.resolve() != patch:
        raise ValueError("Unexpected PATCH.DAT")
    patch.write_bytes(patchdat.build(files))
    print(game.start([f"level={s.LEVEL}", "stillcamera=1", "window=1440", "dump=0"]))
    if "separate saves:" not in (game.REMASTER / "remaster.log").read_text(errors="replace")[:256]:
        raise game.Refused("Missing isolated profile")
    ask("nohud")
    ask("tp -9 .84 12")  # the player out of the way
    time.sleep(2.5)       # time to turn toward the camera


def survey():
    """Where the character stands and where its head pivots, from the draws near the spot."""
    log = game.REMASTER / "remaster.log"
    mark = log.stat().st_size
    x, z = PRESET["spot"]
    ask(f"portrait on {x} 1.0 {z - .2} .6")
    ask("portrait why")
    time.sleep(1)
    lines = log.read_bytes()[mark:].decode("latin1").splitlines()
    feet, head = None, None
    for i, line in enumerate(lines):
        m = re.match(r"portrait why keep .* read=(\d) .* m=.*\|(-?[\d.]+) (-?[\d.]+) (-?[\d.]+)$", line)
        if not m or i + 1 >= len(lines):
            continue
        skinned = "skinned=1" in lines[i + 1]
        at = [float(v) for v in m.groups()[1:]]
        if skinned and (feet is None or at[1] < feet[1]):
            feet = at
        if not skinned and m.group(1) == "0" and (head is None or at[1] > head[1]):
            head = at
    ask("portrait off")
    if not feet or not head:
        raise game.Refused("No character found at the spot, see remaster.log")
    return feet, head


def shot(label):
    time.sleep(FRAMES)
    file = ask(f"shot {label}")
    with Image.open(game.REMASTER / "shots" / file) as im:
        return np.asarray(im.convert("RGB"), dtype=np.float32)


def cover(black, white, black_bg, white_bg):
    """Coverage and colour from the same instant on two backgrounds, against the backgrounds alone."""
    span = np.maximum(white_bg - black_bg, 1)
    alpha = np.clip(1 - ((white - black) / span).mean(axis=2, keepdims=True), 0, 1)
    colour = np.where(alpha > 1 / 255, (black - (1 - alpha) * black_bg) / np.maximum(alpha, 1 / 255), 0)
    return np.concatenate([np.clip(colour, 0, 255), alpha * 255], axis=2).round().astype(np.uint8)


def take(name, again=False):
    """again: draw the pose kept last time (<name>.pose) instead of choosing one: the same images, byte for byte."""
    kept = OUT / f"{name}.pose"
    if again and not kept.is_file():
        raise game.Refused(f"No {kept.name} yet: shoot {name} once without --again")
    # The head's pivot moves with the idle animation: the pose kept last time comes with the camera placed for it.
    feet, head = itemgetter("feet", "head")(json.loads((OUT / f"{name}.json").read_text())) if again else survey()
    d, w = PRESET["distance"], PRESET["window"]
    camera = [feet[0], head[1] + PRESET["above"], head[2] - d]
    cut = d + .35  # the key: everything farther than the character's back is background
    ask(f"seam cam {camera[0]:.4f} {camera[1]:.4f} {camera[2]:.4f} 0 0")
    ask(f"portrait on {feet[0]:.4f} {head[1] - .12:.4f} {feet[2]:.4f} .45")
    ask("still on")
    ask("portrait pose on")
    ask("portrait shadows off")  # studio light: no hat brim shadow over the face
    ask(f"size {w[0]} {w[1]}")
    time.sleep(1.5)
    ask(f"portrait key 0 0 0 0.001")
    black_bg = shot("bg_black")
    ask(f"portrait key 1 1 1 0.001")
    white_bg = shot("bg_white")
    if again:
        (game.REMASTER / "shots" / kept.name).write_bytes(kept.read_bytes())
        ask(f"portrait pose load shots\\{kept.name}")
    samples = []
    for i in range(1 if again else PRESET["samples"]):
        if i:
            ask(f"clock step {PRESET['step']}")
        ask(f"portrait key 0 0 0 {cut}")
        black = shot(f"{name}_b{i}")
        ask(f"portrait key 1 1 1 {cut}")
        white = shot(f"{name}_w{i}")
        samples.append(cover(black, white, black_bg, white_bg))
        if not again:
            ask(f"portrait pose save shots\\{name}_{i}.pose")
            time.sleep(FRAMES)
    meta = dict(preset=PRESET, character=name, feet=feet, head=head, camera=camera, key=cut)
    # The expression: the sample closest to the game's own portrait when there is one, else to the samples' median,
    # which leaves out blinks and grimaces. Compared on the face, the middle of the portrait.
    portraits = [framed(Image.fromarray(smp, "RGBA"), meta) for smp in samples]
    stack = np.stack([features(p) for p in portraits])
    model = None if again else current(name)
    if model:
        with Image.open(model) as ref:
            target = features(ref.convert("RGBA").resize((PORTRAIT, PORTRAIT)))
    else:
        target = np.median(stack, axis=0)
    score = [float(np.abs(f - target).mean()) for f in stack]
    best = int(np.argmin(score))
    OUT.mkdir(parents=True, exist_ok=True)
    if not again:
        kept.write_bytes((game.REMASTER / "shots" / f"{name}_{best}.pose").read_bytes())
    Image.fromarray(samples[best], "RGBA").save(OUT / f"{name}-shot.png")
    portrait = portraits[best]
    portrait.save(OUT / f"{name}.png")
    dds, decoded = native(portrait)
    (OUT / f"{name}.dds").write_bytes(dds)
    decoded.save(OUT / f"{name}-128.png")
    sheet(portraits, best).save(OUT / f"{name}-samples.png")
    meta.update(kept=best, chosen_against="the kept pose" if again else model.name if model else "median", scores=[round(v, 2) for v in score],
                sha256={f.name: hashlib.sha256(f.read_bytes()).hexdigest()
                        for f in (OUT / f"{name}-shot.png", OUT / f"{name}.png", OUT / f"{name}.dds", kept)})
    (OUT / f"{name}.json").write_text(json.dumps(meta, indent=2))
    print(OUT / f"{name}.png", "sample", best, "of", len(samples), "against", meta["chosen_against"])
    return meta


def sheet(portraits, best):
    tiles = []
    for i, im in enumerate(portraits):
        bg = Image.new("RGBA", im.size, (64, 64, 80, 255))
        bg.alpha_composite(im)
        bg = bg.convert("RGB").resize((im.width // 2, im.height // 2))
        if i == best:
            ImageDraw.Draw(bg).rectangle([0, 0, bg.width - 1, bg.height - 1], outline=(255, 200, 0), width=4)
        tiles.append(bg)
    out = Image.new("RGB", (sum(t.width for t in tiles), tiles[0].height))
    for i, t in enumerate(tiles):
        out.paste(t, (i * t.width, 0))
    return out


def gallery():
    """captures/portraits/shots/index.html: today's portrait, the render, and the render as the game shows it."""
    rows = []
    for meta_file in sorted(OUT.glob("*.json")):
        meta = json.loads(meta_file.read_text())
        name = meta["character"]
        now = current(name)
        if now:
            with Image.open(now) as im:
                im.convert("RGBA").resize((PORTRAIT, PORTRAIT)).save(OUT / f"{name}-current.png")
        with Image.open(OUT / f"{name}-128.png") as im:
            im.resize((PORTRAIT, PORTRAIT), Image.Resampling.NEAREST).save(OUT / f"{name}-128x4.png")
        cells = [f'<img src="{name}-current.png">' if now else "<i>none</i>", f'<img src="{name}.png">',
                 f'<img src="{name}-128x4.png">', f'<img class="hud" src="{name}-128.png">']
        rows.append(f"<tr><th>{name}<br><small>sample {meta['kept']}, against {meta['chosen_against']}</small></th>"
                    + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    (OUT / "index.html").write_text("""<!DOCTYPE html><meta charset="utf-8"><title>Portrait studio</title><style>
body{background:#2b2d3a;color:#ddd;font:14px sans-serif}td,th{padding:8px;text-align:center}img{width:256px;
background:repeating-conic-gradient(#555 0 25%,#777 0 50%) 0/32px 32px}img.hud{width:128px;image-rendering:auto}
</style><h1>Portrait studio</h1><p>Today's portrait, the new render (HD pack, 512 px), the render compressed as the
game's own 128 px DXT5 icon (shown 4x, then at its size).</p><table><tr><th></th><th>Today</th><th>Render 512</th>
<th>Game 128 DXT5</th><th>Actual size</th></tr>""" + "\n".join(rows) + "</table>")
    return OUT / "index.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--stop", action="store_true")
    parser.add_argument("--gallery", action="store_true", help="only rebuild the comparison page")
    parser.add_argument("--again", action="store_true", help="redraw the pose kept last time, without choosing")
    args = parser.parse_args()
    if args.stop:
        game.dev("stop")
        return
    if args.gallery:
        print(gallery())
        return
    import characters
    actors = s.catalog()
    added = {n.lower(): n for n, *_ in characters.NEW_DEFS}
    for name in args.names:
        if name.lower() not in actors and name.lower() not in added:
            parser.error(f"Unknown actor {name}, see showroom.py --list")
    for name in args.names:
        if game.running():
            game.dev("stop")
        real = added.get(name.lower()) or actors[name.lower()][0]
        start(real, name.lower() in added)
        take(real, args.again)
    if game.running():
        game.dev("stop")
    (game.REMASTER / "PATCH.DAT").unlink(missing_ok=True)
    if args.names:
        print(gallery())


if __name__ == "__main__":
    main()
