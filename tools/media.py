"""Before / after images of a release: replays the scenes of release/scenes.json in the game, without a human.

    GAME=<isolated copy> python -B tools/media.py take [scene...]    plays the scenes (all of them by default), then builds
    python -B tools/media.py build [scene...]                        builds again from the last captures: crop, split
    python -B tools/media.py sheet [scene...]                        captures/media/sheet.jpg, to look at everything at once
    python -B tools/media.py publish [scene...]                      once looked at: copies the images to media/, the single set
                                                                     shown by the README, the release notes and Nexus Mods
    python -B tools/media.py check                                   media/ is complete, shown everywhere, and of this version

For each scene, in captures/media/ (never committed): <name>_original.jpg and <name>_rebricked.jpg, the same instant, at most 1920
pixels wide ("Add comparison" on Nexus Mods), and <name>.jpg, the split image of tools/showcase.py.
A scene that fails is named and does not stop the others; the exit code is then 1.

Fields of a scene: name, level, shows (what the image proves, a line of the patch notes), and optionally
  steps   commands of tools/game.py played once the level is ready: ["move forward 2", "press y"]
  hud     true: interface shown, so captured while playing. By default the game is paused and the interface hidden
  layout  "side": the same view twice, for a detail; "wide": Rebricked in 16:9 above 21:9; by default one view cut in two
  crop    [x0, y0, x1, y1], fractions of the capture; split: place of the cut, 0 to 1
Needs a development build (tools/dev.sh build) in an isolated copy, which this command starts and stops.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT, SHOWN = ROOT / "captures" / "media", ROOT / "media"
SIZE, SIZE_21_9, WIDE = (2400, 1350), (2520, 1080), 1920


def scenes(names):
    every = json.loads((ROOT / "release/scenes.json").read_text(encoding="utf-8"))
    unknown = set(names) - {s["name"] for s in every}
    if unknown:
        sys.exit(f"media.py: unknown scene: {', '.join(sorted(unknown))}")
    return [s for s in every if not names or s["name"] in names]


def launch(level):
    game.start([f"level={level}", "window=1600", "windowed=1", "stillcamera=1"])
    resize(SIZE)


def resize(size):
    log = game.REMASTER / "remaster.log"
    seen = len(log.read_text(encoding="latin1"))
    game.ask("size {} {}".format(*size))
    game.until(lambda: "image {}x{}".format(*size) in log.read_text(encoding="latin1")[seen:], 30, "image size")


def paused():
    return game.state()["paused"] == "1"


def pause():
    """Opens the pause menu. Refused during a cutscene, which the same button then offers to skip: "y" confirms."""
    for _ in range(20):
        game.press("start")
        try:
            game.until(paused, 1, "pause")
            time.sleep(0.5)
            if paused():  # not a menu that the press has just closed
                return
            continue
        except game.Refused:
            game.press("y")
    raise game.Refused("pause: not reached, even after skipping cutscenes")


def resume():
    if paused():
        game.press("start")
        game.until(lambda: not paused(), 10, "end of the pause")


def take(s):
    if not game.running():
        launch(s["level"])
    elif game.state()["level"].lower() != s["level"].lower() or s.get("steps"):
        game.goto(s["level"])
    still = not s.get("hud")
    if s.get("steps") or not still:  # out of the opening cutscene first
        pause()
        resume()
    for step in s.get("steps", []):
        game.main(step.split())
    if still:
        pause()
    game.ask("photo on" if still else "hud on" if s.get("hud") else "nohud")
    shots, log = game.REMASTER / "shots", game.REMASTER / "remaster.log"
    for i in (0, 1):
        (shots / f"{s['name']}_{i}.png").unlink(missing_ok=True)
    game.ask(f"pair {s['name']}")
    game.until(lambda: f"pair {s['name']} ok" in log.read_text(encoding="latin1"), 60, "both captures")
    if s.get("layout") == "wide":
        resize(SIZE_21_9)
        time.sleep(2)  # the scene is drawn again at the new size
        game.ask(f"shot {s['name']}_wide", 20)
        resize(SIZE)
    if still:
        game.ask("photo off")
        resume()
    OUT.mkdir(parents=True, exist_ok=True)
    for i in (0, 1, "wide") if s.get("layout") == "wide" else (0, 1):
        Image.open(shots / f"{s['name']}_{i}.png").convert("RGB").save(OUT / f"{s['name']}_{i}.png")


def build(s):
    pair = [Image.open(OUT / f"{s['name']}_{i}.png") for i in (0, 1)]
    part = s.get("crop", (0, 0, 1, 1))
    showcase.W = min(WIDE, round(pair[0].width * (part[2] - part[0])))
    before, after, _ = showcase.shared(*pair, part, False)  # same instant, still camera: they already line up
    for im, side in ((before, "original"), (after, "rebricked")):
        im.save(OUT / f"{s['name']}_{side}.jpg", quality=92, optimize=True)
    layout = s.get("layout", "split")
    if layout == "wide":
        im = showcase.wide(pair[1], Image.open(OUT / f"{s['name']}_wide.png"))
    else:
        showcase.W = 798 if layout == "side" else 1280
        before, after, _ = showcase.shared(*pair, part, False)
        im = showcase.side(before, after) if layout == "side" else showcase.split(before, after, s.get("split", .5))
    im.save(OUT / f"{s['name']}.jpg", quality=88, optimize=True, progressive=True)
    return f"{im.width}x{im.height}"


def sheet(wanted):
    done = [s for s in wanted if (OUT / f"{s['name']}.jpg").exists()]
    img = Image.new("RGB", (1920, 380 * ((len(done) + 1) // 2)), (25, 25, 25))
    for i, s in enumerate(done):
        im = Image.open(OUT / f"{s['name']}.jpg")
        im.thumbnail((950, 360))
        x, y = i % 2 * 960, i // 2 * 380
        img.paste(im, (x, y))
        ImageDraw.Draw(img).text((x + 4, y + 362), f"{s['name']}  {s['level']}", fill=(255, 255, 0))
    img.save(OUT / "sheet.jpg", quality=88)
    return OUT / "sheet.jpg"


def version():
    return re.search(r'#define VERSION "([^"]+)"', (ROOT / "src/version.h").read_text(encoding="utf-8")).group(1)


def publish(wanted):
    missing = [s["name"] for s in wanted if not (OUT / f"{s['name']}.jpg").exists()]
    if missing:
        sys.exit(f"media.py: no capture yet for {', '.join(missing)} (media.py take)")
    for s in wanted:
        shutil.copyfile(OUT / f"{s['name']}.jpg", SHOWN / f"{s['name']}.jpg")
    if len(wanted) == len(scenes([])):  # only a whole set belongs to a version
        (SHOWN / "version.txt").write_text(version() + "\n", encoding="utf-8", newline="\n")
    print(f"media.py: {len(wanted)} image(s) in media/")


def check():
    names, files = {s["name"] for s in scenes([])}, {f.stem for f in SHOWN.glob("*.jpg")}
    wrong = [f"{n}: in release/scenes.json, not in media/" for n in sorted(names - files)]
    wrong += [f"{n}: in media/, not in release/scenes.json" for n in sorted(files - names)]
    for page in ("README.md", "release/nexus.md"):
        shown = set(re.findall(r"media/([\w-]+)\.jpg\)", (ROOT / page).read_text(encoding="utf-8")))
        wrong += [f"{n}: not shown in {page}" for n in sorted(names - shown)]
        wrong += [f"{n}: shown in {page}, unknown scene" for n in sorted(shown - names)]
    made = (SHOWN / "version.txt").read_text(encoding="utf-8").strip() if (SHOWN / "version.txt").exists() else "none"
    if made != version():
        wrong.append(f"images made for {made}, the version is {version()}: media.py take, look at them, then publish")
    if wrong:
        sys.exit("media.py: " + "\n  ".join(["the images are not ready", *wrong]))
    print(f"media.py: {len(names)} images, version {made}")


def main(args):
    if not args or args[0] not in ("take", "build", "sheet", "publish", "check"):
        sys.exit(__doc__)
    if args[0] == "check":
        return check()
    if args[0] == "publish":
        return publish(scenes(args[1:]))
    if args[0] == "take" and not os.environ.get("GAME"):
        sys.exit("media.py: GAME=<isolated copy> is required, the installed game stays Bastien's")
    wanted, failed = scenes(args[1:]), []
    for s in wanted if args[0] != "sheet" else ():
        try:
            if args[0] == "take":
                take(s)
            print(f"{s['name']}: {build(s)}", flush=True)
        except (game.Refused, OSError, subprocess.SubprocessError) as e:
            failed.append(s["name"])
            print(f"{s['name']}: FAILED, {e}", flush=True)
            if args[0] == "take" and game.running():  # the next scene starts from a fresh game
                game.main(["stop"])
    if args[0] == "take" and game.running():
        game.main(["stop"])
    print(sheet(wanted))
    if failed:
        sys.exit(f"media.py: {len(failed)} scene(s) failed: {', '.join(failed)}")


if __name__ == "__main__":
    import guard
    guard.limit(gb=4, minutes=40)
    if sys.argv[1:2] not in (["check"], ["publish"]):  # these two run without the game nor Pillow
        import game
        import showcase
        from PIL import Image, ImageDraw
    main(sys.argv[1:])
