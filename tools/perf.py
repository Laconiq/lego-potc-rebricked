"""Measures the cost of the remaster: the same places in several settings, full screen, one launch of the game per setting.

  GAME=<isolated copy> python -B tools/perf.py <screen, e.g. 5120x1440> [level...] [--seconds 15] [--runs 2]

Close the other games and heavy programs first: nothing else may use the graphics card or the processor. The character stands at
the start of each level. Results in captures/perf.tsv and, as a table, on screen: frames per second, 1% slowest frame, and time of
the graphics card per frame. A number above the screen's refresh rate proves that vertical sync does not cap.

"original" is a launch with the original shaders, the screen's own resolution, the original shadows and interface: the F9 key alone
keeps the remaster's internal resolution and shadow size. The DLL is still there: it measures.
"""
import argparse
import re
import sys
import time

import guard

guard.limit(gb=4, minutes=90)

import game  # noqa: E402

ORIGINAL = {"start": 0, "scale": 100, "shadowres": 0, "aniso": 0, "hud": 0, "hudsize": 100}
REMASTER = {"start": 1, "shadowres": 2, "aniso": 1, "hud": 1, "hudsize": 80}
SETTINGS = {"original": ORIGINAL, **{f"remaster {s}%": {**REMASTER, "scale": s} for s in (100, 150, 200)}}
LEVELS = ["Hub_A", "1-1PortRoyal_A", "1-3PearlvInter_A", "2-1Pelegosto_A", "2-4IslaCruces_A", "4-5Fountain_A"]
LOG = game.REMASTER / "remaster.log"


def video(width, height):
    """Screen size and vertical sync, in the test profile's own pcconfig.txt. Returns the previous text."""
    path = game.REMASTER / "profile/DisneyInteractiveStudios/LEGOPirates/pcconfig.txt"
    old = text = path.read_text(encoding="latin1")
    for key, value in {"ScreenWidth": width, "ScreenHeight": height, "VerticalSync": 0}.items():
        text = re.sub(rf"(?m)^({key}\s+)\S+", rf"\g<1>{value}", text)
    path.write_text(text, encoding="latin1")
    return path, old


def settings(values):
    """Writes the player settings in the [remaster] section of dev.ini: dev.sh only fills [dev]. Returns the previous text."""
    path = game.REMASTER / "dev.ini"
    old = path.read_text(encoding="latin1")
    lines = [x for x in old.splitlines() if x.split("=")[0].strip() not in values]
    at = lines.index("[remaster]") + 1
    path.write_text("\n".join(lines[:at] + [f"{k}={v}" for k, v in values.items()] + lines[at:]) + "\n", encoding="latin1")
    return old


def measure(name, seconds):
    start = LOG.stat().st_size
    game.ask(f"bench {name} {seconds}")

    def over():
        with open(LOG, "rb") as f:
            f.seek(start)
            return re.search(rf"bench {name} frames=.*", f.read().decode("latin1"))
    found = game.until(over, seconds + 30, "measurement")
    return dict(re.findall(r"(\w+)=([\d.]+)", found[0]))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("screen")
    p.add_argument("levels", nargs="*")
    p.add_argument("--seconds", type=int, default=15)
    p.add_argument("--runs", type=int, default=2)
    a = p.parse_args()
    width, height = map(int, a.screen.split("x"))
    levels = a.levels or LEVELS
    if game.running():
        raise game.Refused("the game is already running")
    best = {}
    path, old = video(width, height)
    ini = settings({})
    out = game.ROOT / "captures/perf.tsv"
    out.parent.mkdir(exist_ok=True)
    try:
        with open(out, "a", encoding="utf-8", newline="\n") as report:
            for setting, values in SETTINGS.items():
                video(width, height)
                game.dev("set", "windowed=0", "window=0")
                settings({**values, "fpslimit": 0})
                game.start([f"level={levels[0]}"])
                if not values["aniso"]:
                    game.ask("set aniso 0")  # always on at launch
                if f"image {width}x{height} " not in LOG.read_text(encoding="latin1"):
                    raise game.Refused(f"the image is not {a.screen}, see {LOG}")
                for level in levels:
                    if game.state()["level"] != level:
                        game.goto(level)
                    time.sleep(8)  # opening camera movement and the last files
                    for run in range(a.runs):
                        m = measure(re.sub(r"\W", "_", f"{setting}_{level}_{run}"), a.seconds)
                        best.setdefault((level, setting), []).append(m)
                        report.write("\t".join([a.screen, setting, level, str(run), *(f"{k}={v}" for k, v in m.items())]) + "\n")
                        report.flush()
                        print(setting, level, m["fps"], "fps, card", m["gpu"], "ms", flush=True)
                game.dev("stop")
                game.until(lambda: not game.running(), 20, "game closed")
    finally:
        if game.running():
            game.dev("stop")
        path.write_text(old, encoding="latin1")
        (game.REMASTER / "dev.ini").write_text(ini, encoding="latin1")
    print("\n| Place | " + " | ".join(SETTINGS) + " |\n|---|" + "---|" * len(SETTINGS))
    for level in levels:
        cells = []
        for setting in SETTINGS:
            runs = best[level, setting]
            mean = {k: sum(float(r[k]) for r in runs) / len(runs) for k in ("fps", "p99", "gpu")}
            cells.append(f"{mean['fps']:.0f} ({1000 / mean['p99']:.0f}), card {mean['gpu']:.1f} ms")
        print(f"| {level} | " + " | ".join(cells) + " |")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except game.Refused as e:
        sys.exit(f"perf.py: {e}")
