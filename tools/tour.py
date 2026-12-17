"""Tours the levels: original / remaster pairs at the start of each one and at places far from it.

  python -B tools/tour.py [level...] [--places 2] [--out tour]

Without level: every playable scene. GAME=<folder>: isolated copy, as for dev.sh. The game is started once, then changes level by
itself; if it closes or no longer answers, it is started again and the tour goes on. Results in captures/<out>/: one image per
place, original above and remaster below, one sheet per level (<level>_sheet.jpg), and tour.tsv: level, place, position, frames per
second as logged, waters and errors of remaster.log. A level already in tour.tsv is skipped: delete its lines to do it again.
"""
import argparse
import math
import re
import struct
import subprocess
import sys
import time

import guard

guard.limit(gb=6, minutes=240)

import dat  # noqa: E402
import game  # noqa: E402
import lz2k  # noqa: E402

LEVELS = """Hub_A Hub_B Hub_C Hub_D Hub_Sunrise Hub_Sunset
1-1PortRoyal_A 1-1PortRoyal_B 1-1PortRoyal_C 1-2Tortuga_A 1-2Tortuga_B 1-2Tortuga_C 1-3PearlvInter_A 1-3PearlvInter_B 1-3PearlvInter_C 1-3PearlvInter_D
1-4JacksIsland_A 1-4JacksIsland_B 1-4JacksIsland_C 1-4JacksIsland_Sunset 1-5IslaDeMuerta_A 1-5IslaDeMuerta_B 1-5IslaDeMuerta_C 1-5IslaDeMuerta_D
2-1Pelegosto_A 2-1Pelegosto_B 2-1Pelegosto_C 2-2Upriver_A 2-2Upriver_B 2-2Upriver_C 2-3DutchmanKey_A 2-3DutchmanKey_B 2-3DutchmanKey_C 2-3DutchmanKey_D
2-4IslaCruces_A 2-4IslaCruces_B 2-4IslaCruces_C 2-4IslaCruces_D 2-5Kraken_A 2-5Kraken_B 2-5Kraken_C
3-1Singapore_A 3-1Singapore_B 3-1Singapore_C 3-2Locker_A 3-2Locker_B 3-2Locker_C 3-3DutchmanEscape_A 3-3DutchmanEscape_B 3-3DutchmanEscape_C 3-3DutchmanEscape_D
3-4ShipwreckCove_A 3-4ShipwreckCove_B 3-4ShipwreckCove_C 3-5Maelstrom_A 3-5Maelstrom_B 3-5Maelstrom_C 3-5Maelstrom_D
4-1London_A 4-1London_B 4-1London_C 4-1London_D 4-1London_E 4-2QueenAnn_A 4-2QueenAnn_B 4-2QueenAnn_C 4-2QueenAnn_IntroA 4-2QueenAnn_IntroB 4-3WhiteCap_A 4-3WhiteCap_B
4-4PoncedeLeon_A 4-4PoncedeLeon_B 4-4PoncedeLeon_C 4-5Fountain_A 4-5Fountain_B 4-5Fountain_C 4-5Fountain_D 4-5Fountain_E TheRide_A TheRide_B TheRide_C""".split()
LOG = game.REMASTER / "remaster.log"
SHOTS = game.REMASTER / "shots"


def places(level):
    """Named positions of a level (<level>_ai.led): a name, then three floats."""
    out = []
    for path in dat.A:
        if path.rsplit("/", 1)[-1].lower() in (f"{level.lower()}_ai.led", f"{level.lower()}_tech_ai.led"):
            data = dat.rd(path)[0]
            if data[:4] == b"LZ2K":
                data = lz2k.decompress(data, dat.A[path][1][2])
            for m in re.finditer(rb"[A-Za-z][\w ]{2,30}\0", data):
                if m.end() + 12 <= len(data):
                    at = struct.unpack("<3f", data[m.end():m.end() + 12])
                    if any(at) and all(abs(v) < 300 and (v == 0 or abs(v) > 1e-3) for v in at):
                        out.append((m[0][:-1].decode(), at))
    return out


def position():
    s = game.state()
    return tuple(float(s[k]) for k in "xyz") if "x" in s else None


def settled(seconds=4):
    """Waits until the character stands still; None if it keeps falling or is gone."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        a = position()
        time.sleep(0.25)
        b = position()
        if a and b and math.dist(a, b) < 0.02:
            return b
    return None


def pause(tries=8):
    """Opens the pause menu, skipping the cutscenes that refuse it; False if one never ends (it is captured as it runs)."""
    for _ in range(tries):
        game.press("start", 8)
        try:
            game.until(lambda: game.state()["paused"] == "1", 4, "pause")
            return True
        except game.Refused:
            if not game.running():
                raise
            game.press("a", 8)  # offers to skip
            game.press("y", 8)  # skips
    return False


def pair(name, folder):
    """Original and remaster of the same moment, one above the other: scene paused, menu and interface hidden."""
    files = [SHOTS / f"{name}_{i}.png" for i in (0, 1)]
    for f in files:
        f.unlink(missing_ok=True)
    paused = pause()
    game.ask("photo on" if paused else "nohud")
    start = LOG.stat().st_size
    game.ask(f"pair {name}")
    game.until(lambda: f"pair {name} ok" in news(start), 60, f"pair {name}")
    game.ask("photo off")
    if paused:
        game.press("start", 8)
        game.until(lambda: game.state()["paused"] == "0", 10, "game resumed")
    out = folder / f"{name}.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(files[0]), "-i", str(files[1]), "-filter_complex", "[0][1]vstack", "-q:v", "3", str(out)], check=True)
    for f in files:
        f.unlink(missing_ok=True)
    return out


def news(start):
    with open(LOG, "rb") as f:
        f.seek(start)
        return f.read().decode("latin1")


def visit(level, count, folder, report):
    start = LOG.stat().st_size if LOG.exists() else 0
    if not game.running():
        game.start([f"level={level}"])
        start = 0
    elif game.state()["level"].lower() != level.lower():
        game.goto(level)
    images, seen = [], [position()]
    candidates = places(level)

    def keep(place, at):
        name = re.sub(r"\W", "_", f"{level}_{len(images)}")
        images.append(pair(name, folder))
        speed = re.findall(r"([\d.]+) frames/s", news(start)) or ["-"]
        report.write(f"{level}\t{place}\t{' '.join(f'{v:.1f}' for v in at)}\t{speed[-1]}\t{images[-1].name}\n")
        report.flush()

    keep("start", seen[0])
    tries = 0
    while len(images) <= count and candidates and tries < 4 * count:
        tries += 1
        candidates.sort(key=lambda c: min(math.dist(c[1], s) for s in seen))
        place, at = candidates.pop()  # the farthest from what has been seen
        seen.append(at)
        if game.state()["level"].lower() != level.lower():  # a door was entered
            game.goto(level)
        game.ask("tp {} {} {}".format(at[0], at[1] + 0.3, at[2]))
        here = settled()
        if not here or math.dist(here, at) > 2.5:
            continue
        time.sleep(2)  # the camera catches up; out of the scenery, the game takes the character back meanwhile
        now = position()
        if now and math.dist(now, here) < 0.5:
            keep(place, here)
    log = news(start)
    errors = sorted(set(re.findall(r".*(?:ERROR|FAILED|kept original|hr=8).*", log)))
    waters = len(set(re.findall(r"water (\w{16}) recognized", log)))
    report.write(f"{level}\tend\t{len(images)} places\t{waters} waters\t{' | '.join(e.strip() for e in errors[:6]) or 'no error'}\n")
    report.flush()
    sheet = [a for i in images for a in ("-i", str(i))]
    n = len(images)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *sheet, "-filter_complex", "".join(f"[{i}]scale=800:-1[s{i}];" for i in range(n)) + "".join(f"[s{i}]" for i in range(n)) +
                    (f"hstack={n}" if n > 1 else "null"), "-q:v", "3", str(folder / f"{level}_sheet.jpg")], check=True)
    return f"{n} places, {waters} waters, {len(errors)} errors"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("levels", nargs="*")
    p.add_argument("--places", type=int, default=2)
    p.add_argument("--out", default="tour")
    a = p.parse_args()
    folder = game.ROOT / "captures" / a.out
    folder.mkdir(parents=True, exist_ok=True)
    table = folder / "tour.tsv"
    done = {line.split("\t")[0] for line in table.read_text().splitlines() if "\tend\t" in line} if table.exists() else set()
    with open(table, "a", encoding="utf-8", newline="\n") as report:
        for level in a.levels or LEVELS:
            if level in done:
                continue
            for attempt in (1, 2):
                try:
                    print(level, visit(level, a.places, folder, report), flush=True)
                    break
                except (game.Refused, subprocess.CalledProcessError, OSError, KeyError) as e:
                    print(level, f"attempt {attempt}: {e}", flush=True)
                    report.write(f"{level}\tfailed {attempt}\t{e}\n")
                    report.flush()
                    if game.running():
                        game.dev("stop")
                        game.until(lambda: not game.running(), 20, "game closed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
