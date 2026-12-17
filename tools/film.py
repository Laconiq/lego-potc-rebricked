"""Before / after video of a release: films the scenes of release/scenes.json that have a "film" field, without a human.

    GAME=<isolated copy> python -B tools/film.py take [scene...]     films them (all by default), then edits
    python -B tools/film.py build [scene...]                         edits again from the last takes

Result in captures/film/ (never committed): rebricked-<version>.mp4, and sheet.jpg, three moments of every shot to look at.
"film" is the length of the shot in seconds. The camera is the one of the scene's image: past the opening cutscene, at rest.

The two sides come from two launches of the game. The original side is not the F9 toggle: it starts in original mode with the
mod's resolution, shadows, filtering and interface settings off. Characters and animals are therefore not in step.
Every image is drawn exactly 1/60 s after the previous one ("film" in src/film.h) and goes straight to ffmpeg: no stutter,
no window to keep in front, nothing recorded of the desktop.
Needs: ffmpeg in the PATH (winget install Gyan.FFmpeg), Pillow (pip install pillow numpy), and a development build in an isolated copy of the game.
"""
import os
import re
import subprocess
import sys
import time

import guard

guard.limit(gb=400, minutes=40)  # what goes through the pipe counts as written; the drop in free disk space stays the safeguard

import game  # noqa: E402
import media  # noqa: E402
import showcase  # noqa: E402
from PIL import Image  # noqa: E402

media.load()

OUT = media.ROOT / "captures" / "film"
W, H, FPS = 2560, 1440, 60
ORIGINAL = {"start": 0, "scale": 100, "shadowres": 0, "aniso": 0, "hud": 0, "hudsize": 100}


def scenes(names):
    wanted = [s for s in media.scenes(names) if s.get("film")]
    if not wanted:
        sys.exit('film.py: no scene with a "film" field')
    return wanted


def settings(side):
    """remaster/dev.ini of the copy: the mod's default settings, or what brings the original side closest to the real game."""
    ini = game.REMASTER / "dev.ini"
    values = "".join(f"{k}={v}\n" for k, v in (ORIGINAL if side == "original" else {}).items())
    ini.write_text(f"[remaster]\n{values}[dev]\n", encoding="latin1")


def settled():
    """The exposure follows the scene for a few seconds after a level starts: the film begins once it is stable."""
    read = lambda: [float(v) for v in media.live.peek("exposure.views", "f32", 2)[1].split()][1]
    seen, end = [], time.monotonic() + 20
    while time.monotonic() < end:
        seen = [*seen[-5:], read()]
        if len(seen) == 6 and max(seen) - min(seen) <= 0.01 * max(abs(max(seen)), 0.01):
            return
        time.sleep(0.5)


def record(s, side):
    out = OUT / f"{s['name']}_{side}.mp4"
    out.unlink(missing_ok=True)
    images, log = round(s["film"] * FPS), game.REMASTER / "remaster.log"
    name, start = f"{s['name']}-{side}", len(log.read_text(encoding="latin1"))
    game.ask(f"film {name} {FPS} {images}")
    encoder = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "bgr0", "-video_size", f"{W}x{H}", "-framerate", str(FPS),
                                "-i", rf"\\.\pipe\rebricked-{name}", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264",
                                "-preset", "veryfast", "-crf", "12", *BT709, str(out)], stderr=subprocess.PIPE, text=True)
    try:
        game.until(lambda: re.search(rf"film {re.escape(name)} (ok|FAILED)", log.read_text(encoding="latin1")[start:]), 60 + images, "film")
        error = encoder.communicate(timeout=60)[1].strip()
    finally:
        encoder.kill()
    got = count(out)
    if encoder.returncode or got != images:
        raise game.Refused(f"{got} images out of {images}. {error}")


BT709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def count(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return int(r.stdout.strip().strip(",") or 0)


def shoot(s, side):
    if not game.running():
        settings(side)
        game.start([f"level={s['level']}", "window=1600", "windowed=1", "stillcamera=1"])
        media.resize((W, H))
    elif game.state()["level"].lower() != s["level"].lower() or s.get("steps"):
        game.goto(s["level"])
    if game.state()["remaster"] != ("1" if side == "rebricked" else "0"):
        raise game.Refused(f"the game is not in {side} mode")
    media.ready()
    for step in s.get("steps", []):
        game.main(step.split())
    media.ready()
    game.ask("hud on" if s.get("hud") else "nohud")
    media.resize((W, H))  # a click or a window manager may have changed it since the last shot
    settled()
    at, began = media.camera(), time.monotonic()
    record(s, side)
    print(f"{s['name']} {side}: {s['film']} s filmed in {time.monotonic() - began:.0f} s, camera", *(f"{v:.2f}" for v in at), flush=True)


def take(wanted):
    failed = set()
    for side in ("original", "rebricked"):
        for s in wanted:
            for attempt in (1, 2):
                try:
                    shoot(s, side)
                    break
                except (game.Refused, OSError, subprocess.SubprocessError) as e:
                    print(f"{s['name']} {side}: {'FAILED' if attempt == 2 else 'tried again'}, {e}", flush=True)
                    if attempt == 2:
                        failed.add(s["name"])
                    if game.running():  # a fresh game next
                        game.main(["stop"])
        if game.running():
            game.main(["stop"])
    return failed


def label(text, fill, ink, right):
    """A tag of the images, alone on a transparent picture of the size of the film, twice as large as on a 1280 pixel image."""
    im = Image.new("RGBA", (W // 2, H // 2))
    showcase.tag(im, text, (W // 2 - 40 if right else 40, H // 2 - 30), fill, ink, "rb" if right else "lb")
    path = OUT / f"tag_{text.lower()}.png"
    im.resize((W, H), Image.LANCZOS).save(path)
    return path, im.getbbox()[0 if right else 2] * 2


def build(wanted):
    """One shot after the other, each edited on its own: all at once would not fit in memory."""
    before, left = label("ORIGINAL", showcase.DARK, (235, 235, 235), False)
    after, right = label("REBRICKED", showcase.GOLD, (20, 16, 8), True)
    shots = []
    for s in wanted:
        shots.append(OUT / f"{s['name']}.mp4")
        edit(s, shots[-1], before, left, after, right)
    names, out = OUT / "shots.txt", OUT / f"rebricked-{media.version()}.mp4"
    names.write_text("".join(f"file '{f.name}'\n" for f in shots), encoding="utf-8")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(names), "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
    wanted_images, got = sum(round(s["film"] * FPS) for s in wanted), count(out)
    if got != wanted_images:
        sys.exit(f"film.py: {got} images in the film instead of {wanted_images}")
    return out


def edit(s, out, before, left, after, right):
    """The original, then a curtain that opens from right to left on Rebricked. left, right: where each tag ends, so that the curtain hides it."""
    long = s["film"]
    start, sweep = long * .22, long * .4
    cut = f"{W}*(1-clip((t-{start:.3f})/{sweep:.3f},0,1))"  # place of the curtain
    tag = ["-loop", "1", "-framerate", str(FPS), "-i"]
    graph = [f"[0]fps={FPS},settb=1/{FPS},setpts=N[o]",
             f"[1]fps={FPS},trim=start_frame={round(start * FPS)},settb=1/{FPS},setpts=N[r]",
             f"[o][r]xfade=transition=wipeleft:duration={sweep:.3f}:offset={start:.3f}[x]",
             f"color=0xf5f5f5:size=6x{H}:rate={FPS}:duration={long}[l]",
             f"[x][l]overlay=x='{cut}-3':y=0:enable='between(t,{start:.3f},{start + sweep:.3f})'[y]",
             f"[y][2]overlay=enable='gt({cut},{left + 12})':shortest=1[z]",
             f"[z][3]overlay=enable='lt({cut},{right - 12})':shortest=1,format=yuv420p[v]"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(OUT / f"{s['name']}_original.mp4"), "-i", str(OUT / f"{s['name']}_rebricked.mp4"), *tag, str(before),
                    *tag, str(after), "-filter_complex", ";".join(graph), "-map", "[v]", "-frames:v", str(round(long * FPS)), "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-maxrate", "80M", "-bufsize", "160M", *BT709, str(out)], check=True)


def sheet(wanted, film):
    """Original, curtain half open, Rebricked: one line per shot."""
    img, at = Image.new("RGB", (1920, 360 * len(wanted)), (25, 25, 25)), 0
    for y, s in enumerate(wanted):
        for x, part in enumerate((.1, .42, .9)):
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at + s['film'] * part:.3f}", "-i", str(film), "-frames:v", "1", "-vf", "scale=640:-1", "-f", "rawvideo",
                                "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
            img.paste(Image.frombytes("RGB", (640, 360), r.stdout), (x * 640, y * 360))
        at += s["film"]
    img.save(OUT / "sheet.jpg", quality=90)
    return OUT / "sheet.jpg"


def main(args):
    if not args or args[0] not in ("take", "build"):
        sys.exit(__doc__)
    wanted, failed = scenes(args[1:]), set()
    OUT.mkdir(parents=True, exist_ok=True)
    if args[0] == "take":
        if not os.environ.get("GAME"):
            sys.exit("film.py: GAME=<isolated copy> is required, the installed game stays Bastien's")
        if game.running():
            sys.exit("film.py: the copy of the game is already running (game.py stop)")
        failed = take(wanted)
        wanted = [s for s in wanted if s["name"] not in failed]
    if wanted:
        film = build(wanted)
        print(film, f"{sum(s['film'] for s in wanted)} s", f"{film.stat().st_size / 1e6:.0f} MB", sheet(wanted, film), sep="\n")
    if failed:
        sys.exit(f"film.py: {len(failed)} shot(s) failed: {', '.join(sorted(failed))}")


if __name__ == "__main__":
    main(sys.argv[1:])
