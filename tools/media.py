"""Before / after images of a release: replays the scenes of release/scenes.json in the game, without a human.

    GAME=<isolated copy> python -B tools/media.py take [scene...]    plays the scenes (all of them by default), then builds
    python -B tools/media.py build [scene...]                        builds again from the last captures: crop, split
    python -B tools/media.py pick <scene> <number>                   uses another take, seen in captures/media/<scene>_takes.jpg
    python -B tools/media.py sheet [scene...]                        captures/media/sheet.jpg, to look at everything at once
    python -B tools/media.py publish [scene...]                      once looked at: copies the images to media/, the single set
                                                                     shown by the README, the release notes and Nexus Mods
    python -B tools/media.py check                                   media/ is complete, shown everywhere, and of this version

For each scene, in captures/media/ (never committed): <name>_original.jpg and <name>_rebricked.jpg, the same instant, at most 1920
pixels wide ("Add comparison" on Nexus Mods), and <name>.jpg, the split image of tools/showcase.py.
A scene that fails is tried again once in a fresh game, then named; it does not stop the others; the exit code is then 1.

Fields of a scene: name, level, shows (what the image proves, a line of the patch notes), and optionally
  steps   commands of tools/game.py played once the level is ready: ["move forward 2", "press y"]
  hold    buttons kept down from then on until the last capture: "b" to stay underwater
  hud     true: interface shown; hidden by default
  takes   number of captures, a few seconds apart, when characters are the subject: their pose changes all the time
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


def load():
    """What "check" and "publish" do without: the game and Pillow."""
    global game, live, showcase, Image, ImageDraw
    import game
    sys.path.insert(0, str(ROOT / "tools/re"))
    import live
    import showcase
    from PIL import Image, ImageDraw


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
    game.ask("size {} {}".format(*size))
    last = lambda: re.findall(r"^image (\d+x\d+)", log.read_text(encoding="latin1"), re.M)[-1:]
    game.until(lambda: last() == ["{}x{}".format(*size)], 30, "image size")


def camera():
    """Where the rendered view stands, cutscenes included."""
    return [float(v) for v in live.peek("camera.position", count=3)[1].split()]


def ready(seconds=120):
    """Past the opening cutscene, with the camera at rest: its path is the same at every launch, so is where it ends."""
    end, at, since = time.monotonic() + seconds, None, 0
    while time.monotonic() < end:
        if live.peek("cutscene.playing")[1] != "0":
            game.press("start", 8)  # offers to skip
            game.press("y", 8)  # skips
            at = None
            continue
        now = camera()
        if at is None or max(abs(a - b) for a, b in zip(now, at)) > 0.005:
            at, since = now, time.monotonic()
        elif time.monotonic() - since > 2:
            return
        time.sleep(0.1)
    raise game.Refused(f"camera still moving, or cutscene still playing, after {seconds} s")


def take(s):
    """The scene is never paused: the pause menu moves the view of some levels. "pair" stops the clock for its two captures."""
    if not game.running():
        launch(s["level"])
    elif game.state()["level"].lower() != s["level"].lower() or s.get("steps"):
        game.goto(s["level"])
    ready()
    for step in s.get("steps", []):
        game.main(step.split())
    if s.get("hold"):
        ready()  # a button pressed before the character lands, or floats, does nothing
        game.hold(s["hold"])
    ready()
    game.ask("hud on" if s.get("hud") else "nohud")
    print(f"{s['name']}: camera", *(f"{v:.2f}" for v in camera()), flush=True)
    for n in range(1, s.get("takes", 1) + 1):
        pair(s, n)
    if s.get("hold"):
        game.hold("")
    choose(s, 1)


def press_again(s):
    """A dive held down ends by itself after 8 seconds: pressed again, it starts over."""
    if s.get("hold"):
        game.hold("")
        time.sleep(0.1)  # a few frames, for the game to see the buttons up
        game.hold(s["hold"])


def pair(s, n):
    shots, log = game.REMASTER / "shots", game.REMASTER / "remaster.log"
    name, wide, start = f"{s['name']}-{n}", s.get("layout") == "wide", len(log.read_text(encoding="latin1"))
    for f in shots.glob(f"{name}_*.png"):
        f.unlink()
    resize(SIZE)  # a click or a window manager may have changed it since the last capture
    press_again(s)
    game.ask(f"pair {name}")
    pressed = time.monotonic()

    def done():
        nonlocal pressed
        if s.get("hold") and time.monotonic() - pressed > 4:  # the exposure can take longer to settle than a dive lasts
            press_again(s)
            pressed = time.monotonic()
        return f"pair {name} ok" in log.read_text(encoding="latin1")[start:]
    game.until(done, 60, "both captures")
    if wide:
        game.ask("clock 0.01")  # nearly the same instant, in the other size
        try:
            resize(SIZE_21_9)
            time.sleep(2)  # the scene is drawn again at the new size
        finally:
            game.ask("clock 1")
        game.ask(f"shot {name}_wide", 20)
        resize(SIZE)
    OUT.mkdir(parents=True, exist_ok=True)
    for i in (0, 1, "wide") if wide else (0, 1):
        im = Image.open(shots / f"{name}_{i}.png").convert("RGB")
        if im.size != (SIZE_21_9 if i == "wide" else SIZE):
            raise game.Refused("the game's window was resized during the capture, {}x{}".format(*im.size))
        im.save(OUT / f"{name}_{i}.png")


def choose(s, n):
    """Makes take n the one that "build" uses."""
    files = sorted(OUT.glob(f"{s['name']}-{n}_*.png"))
    if not files:
        raise OSError(f"no take {n}")
    for f in files:
        shutil.copyfile(f, OUT / f.name.replace(f"-{n}_", "_"))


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


def takes(s):
    """captures/media/<name>_takes.jpg: every take of a scene, numbered, to pick from."""
    rows = []
    for n in range(1, s["takes"] + 1):
        choose(s, n)
        build(s)
        rows.append(Image.open(OUT / f"{s['name']}.jpg").copy())
    img = Image.new("RGB", (rows[0].width, rows[0].height * len(rows)))
    for y, im in enumerate(rows):
        img.paste(im, (0, y * im.height))
        ImageDraw.Draw(img).text((12, y * im.height + 8), f"take {y + 1}", fill=(255, 255, 0), font_size=40)
    img.save(OUT / f"{s['name']}_takes.jpg", quality=85)
    choose(s, 1)
    build(s)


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
    if not args or args[0] not in ("take", "build", "pick", "sheet", "publish", "check"):
        sys.exit(__doc__)
    if args[0] == "check":
        return check()
    if args[0] == "publish":
        return publish(scenes(args[1:]))
    if args[0] == "take" and not os.environ.get("GAME"):
        sys.exit("media.py: GAME=<isolated copy> is required, the installed game stays Bastien's")
    if args[0] == "pick":
        s = scenes(args[1:2])[0]
        choose(s, int(args[2]))
        return print(f"{s['name']}: take {args[2]}, {build(s)}")
    wanted, failed = scenes(args[1:]), []
    for s in wanted if args[0] != "sheet" else ():
        for attempt in (1, 2) if args[0] == "take" else (2,):
            try:
                if args[0] == "take":
                    take(s)
                    if s.get("takes"):
                        takes(s)
                print(f"{s['name']}: {build(s)}", flush=True)
                break
            except (game.Refused, OSError, subprocess.SubprocessError) as e:
                print(f"{s['name']}: {'FAILED' if attempt == 2 else 'tried again'}, {e}", flush=True)
                if attempt == 2:
                    failed.append(s["name"])
                if args[0] == "take" and game.running():  # a fresh game next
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
        load()
    main(sys.argv[1:])
