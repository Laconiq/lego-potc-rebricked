"""Drives the game from the command line; every command answers, with a result or with an error (exit code 1).

  python tools/game.py start [level=Hub_A] [key=value...]   launches the game (muted) and waits until a character can be played
  python tools/game.py load                                 after "start level=": title screen, then the saved game
  python tools/game.py state                                level, position, studs...
  python tools/game.py press <button>[+button...] [frames]  a b x y start back lb rb ls rs up down left right
  python tools/game.py move <direction> [seconds]           forward back left right, or two numbers from -1 to 1
  python tools/game.py shot <name>                          captures/<name>.jpg
  python tools/game.py vars [text]                          script variables (those whose name contains the text)
  python tools/game.py var <name> [value]                   reads, or changes, one of them
  python tools/game.py goto <level>                         changes level without restarting
  python tools/game.py tp <x> <y> <z>                       moves the character
  python tools/game.py studs [number]                       reads or sets the studs owned
  python tools/game.py give bricks <number>                 gold bricks, up to that number
  python tools/game.py give level <1-2Tortuga>              story of that level completed, which opens the next one
  python tools/game.py give character <name>                names: chars/collection.txt (tools/dat.py cat)
  python tools/game.py give hat|nohat <fastdig>             Red Hat bought, or taken back; "var cheat_fastdig 1" puts it on sale
  python tools/game.py save                                 saves, and waits for the file; then tools/saves.sh save <name>
  python tools/game.py peek <name|address> [type] [count]   memory, by the names of docs/memory/symbols.tsv (tools/re/live.py)
  python tools/game.py levels [text]                        names of the levels
  python tools/game.py wait <name> <value> [seconds]        until a variable, or a word of "state", has that value
  python tools/game.py join                                 player 2 joins on the second virtual controller (split screen)
  python tools/game.py leave                                player 2 drops out
  python tools/game.py raw <command>                        any command of remaster/cmd.txt (README.md)
  python tools/game.py stop

GAME=<folder>: isolated copy of the game, as for dev.sh. Without it, the Steam-installed game, never while the player is in a game.
Needs a development build of the mod and separate saves, which tools/dev.sh start always gives.
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUTTONS = {"up": 1, "down": 2, "left": 4, "right": 8, "start": 0x10, "back": 0x20, "ls": 0x40, "rs": 0x80,
           "lb": 0x100, "rb": 0x200, "a": 0x1000, "b": 0x2000, "x": 0x4000, "y": 0x8000}
MOVES = {"forward": (0, 1), "back": (0, -1), "left": (-1, 0), "right": (1, 0)}


class Refused(Exception):
    pass


def folder():
    if os.environ.get("GAME"):
        return Path(subprocess.run(["cygpath", "-w", os.environ["GAME"]], capture_output=True, text=True).stdout.strip()
                    if os.environ["GAME"].startswith("/") else os.environ["GAME"])
    return next(Path("S:/SteamLibrary/steamapps/common").glob("LEGO*Pirates*"))


GAME = folder()
REMASTER = GAME / "remaster"


def running():
    exe = next(GAME.glob("LEGOPirates*.exe")).name
    out = subprocess.run(["tasklist", "/nh", "/fo", "csv", "/fi", f"IMAGENAME eq {exe}"], capture_output=True, text=True, errors="replace").stdout
    return exe.lower() in out.lower()


def ask(command, seconds=15):
    """Sends a command and returns its answer. Raises Refused with the reason given by the game."""
    if not running():
        raise Refused("the game is not running (game.py start)")
    log = REMASTER / "remaster.log"
    if log.exists() and "the player's own" in log.read_text(errors="replace")[:200]:
        raise Refused("the player is in a game, nothing was sent")
    number, answer = str(time.time_ns()), REMASTER / "answer.txt"
    answer.unlink(missing_ok=True)
    tmp = REMASTER / "ask.tmp"
    tmp.write_text(f"{number} {command}", encoding="latin1")
    tmp.replace(REMASTER / "ask.txt")
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            got, state, text = answer.read_text(encoding="latin1").split(" ", 2)
            if got == number:
                if state != "ok":
                    raise Refused(text.strip())
                return text.strip()
        except (OSError, ValueError):
            pass
        time.sleep(0.02)
    (REMASTER / "ask.txt").unlink(missing_ok=True)
    raise Refused(f"no answer in {seconds:g} s to: {command} " + ("(loading, or a build without drive.h?)" if running() else "(the game closed)"))


def words(text):
    return dict(w.split("=", 1) for w in text.split() if "=" in w)


def state():
    return words(ask("state"))


def variables():
    return words(ask("vars"))


def until(test, seconds, what):
    """Repeats a reading until it suits; the game does not answer during a load."""
    end, last, check, seen = time.monotonic() + seconds, "", time.monotonic() + 2, running()
    while time.monotonic() < end:
        try:
            got = test()
            if got:
                return got
        except Refused as e:
            last = f" ({e})"
        if time.monotonic() > check:  # a game that closes will not answer any more: no need to wait for the end
            check, was = time.monotonic() + 2, seen
            seen = running()
            if was and not seen:
                last = " (the game closed)"
                break
        time.sleep(0.1)
    raise Refused(f"{what}: not reached in {seconds:g} s{last}")


def playable(level, seconds):
    """The level is displayed and its character has landed: same position over a few frames."""
    def test():
        a = state()
        if a["level"].lower() != level.lower() or "x" not in a:
            return None
        if a.get("riding") == "1":  # a swinging cage or a mount never stands still
            return a
        time.sleep(0.3)
        b = state()
        return b if all(abs(float(a[k]) - float(b[k])) < 0.01 for k in "xyz" if k in b) and b["frame"] != a["frame"] and "x" in b else None
    return until(test, seconds, f"character ready in {level}")


def dev(*args):
    r = subprocess.run(["bash", str(ROOT / "tools/dev.sh").replace("\\", "/"), *args], capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise Refused((r.stderr or r.stdout).strip() or f"dev.sh {args[0]}: code {r.returncode}")
    return r.stdout.strip()


def start(args):
    if running():
        raise Refused("the game is already running (game.py stop)")
    options = dict(a.split("=", 1) for a in args)
    dev("start", *(f"{k}={v}" for k, v in {"pad": "1", "pads": "0", **options}.items()))
    until(lambda: running(), 20, "game launched")
    until(lambda: ask("ping", 2), 90, "first image")
    level = options.get("level") or ini("level")
    if not level:
        return ask("state")
    ask("state")
    return show(playable(level, 120))


def ini(key):
    m = re.search(rf"(?m)^{key}=(.*?)\r?$", (REMASTER / "dev.ini").read_text(errors="replace"))
    return m[1] if m else ""


def show(values):
    return " ".join(f"{k}={v}" for k, v in values.items())


def pad(buttons=0, lx=0.0, ly=0.0, frames=25):
    ask(f"pad {buttons:x} {int(lx * 32000)} {int(ly * 32000)} 0 0 {frames}", 10 + frames / 20)


def press(names, frames=25):
    unknown = [n for n in names.split("+") if n not in BUTTONS]
    if unknown:
        raise Refused(f"unknown button: {unknown[0]} (known: {' '.join(BUTTONS)})")
    pad(sum(BUTTONS[n] for n in names.split("+")), frames=frames)


def hold(names, frames=30000):
    """Keeps buttons down without waiting, e.g. to stay underwater during a capture. hold("") releases them."""
    command = REMASTER / "cmd.txt"
    until(lambda: not command.exists(), 10, "previous command read")
    tmp = REMASTER / "c.tmp"
    tmp.write_text(f"pad {sum(BUTTONS[n] for n in names.split('+')) if names else 0:x} 0 0 0 0 {frames if names else 1}", encoding="latin1")
    tmp.replace(command)
    until(lambda: not command.exists(), 10, "buttons held")


def move(args):
    if args[0] in MOVES:
        (x, y), rest = MOVES[args[0]], args[1:]
    else:
        try:
            x, y, rest = float(args[0]), float(args[1]), args[2:]
        except (ValueError, IndexError):
            raise Refused(f"unknown direction: {args[0]} (known: {' '.join(MOVES)})") from None
    seconds = float(rest[0]) if rest else 1.0
    end = time.monotonic() + seconds
    while time.monotonic() < end:  # by short presses: their length is counted in frames, whose rate varies
        pad(0, max(-1, min(1, x)), max(-1, min(1, y)), 10)
    return ask("state")


def shot(name):
    if not re.fullmatch(r"[\w-]+", name):
        raise Refused("expected name: letters, digits, - and _")
    png = REMASTER / "shots" / ask(f"shot {name}", 20)
    out = ROOT / "captures" / f"{name}.jpg"
    out.parent.mkdir(exist_ok=True)
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(png), "-vf", "scale='min(1280,iw)':-1", "-q:v", "3", str(out)], capture_output=True, text=True)
    if r.returncode:
        raise Refused(f"ffmpeg: {r.stderr.strip()}")
    return str(out)


def saved():
    """Date of the most recent save of the profile in use."""
    p = Path(ini("profile") or REMASTER / "profile") / "DisneyInteractiveStudios/LEGOPirates/SavedGames"
    return max((f.stat().st_mtime_ns for f in p.rglob("*SaveGameData")), default=0)


def save():
    before = saved()
    ask("save")
    if not before:  # new game: the game asks where to save; the first slot, empty like the others
        until(lambda: state()["menu"] == "SaveSlotsPage", 10, "choice of the slot")
        for _ in range(5):
            now = state()["menu"]
            if now == "none":
                break
            press("a", 10)
            try:
                until(lambda: state()["menu"] != now, 3, "next page")
            except Refused:
                pass
    until(lambda: saved() != before and state()["menu"] == "none", 30, "file written")
    return "saved"


def load():
    """From the title screen. With a save in the profile, the main menu opens on "Load game"."""
    if not saved():
        raise Refused("no save in the profile (tools/saves.sh load <name>, game closed)")
    s = state()
    if s["level"] not in ("none", "titles", "1-MainIntro"):
        raise Refused(f"already in a game, in {s['level']} (game.py stop, then start level=)")
    until(lambda: state()["level"] != "none", 60, "title screen")
    if state()["level"] == "1-MainIntro":  # the opening film, which no button skips
        ask("goto titles")
    end, n = time.monotonic() + 180, 0
    while time.monotonic() < end:
        try:
            s = state()
            if s["level"] not in ("none", "titles", "1-MainIntro"):
                return show(playable(s["level"], 60))
            if s["level"] != "none":  # "a" chooses; in front of the menu, "start" and "y" skip the films
                press("a" if s["menu"] not in ("none", "0xbd64d0") else ("start", "a", "y")[n % 3], 8)
                n += 1
                now = s["menu"]
                try:
                    until(lambda: state()["menu"] != now, 1.5, "next menu")
                except Refused:
                    pass
        except Refused:  # no answer during the load
            if not running():
                raise
    raise Refused("saved game not reached in 180 s")


def goto(level):
    names = {n.lower(): n for n in ask("levels").split()}
    if level.lower() not in names:
        near = [n for n in names.values() if level.lower() in n.lower()]
        raise Refused(f"unknown level: {level}" + (f" (close: {' '.join(near[:8])})" if near else " (game.py levels)"))
    ask(f"goto {names[level.lower()]}")
    return show(playable(level, 120))


def wait(name, value, seconds="30"):
    def test():
        got = state().get(name)
        if got is None:
            got = words(ask(f"var {name}"))[name]
        return f"{name}={got}" if got.lower() == value.lower() else None
    ask("state") if name in state() else ask(f"var {name}")
    return until(test, float(seconds), f"{name}={value}")


def main(args):
    if not args or args[0] in ("-h", "--help", "help"):
        return __doc__
    c, a = args[0], args[1:]
    few = {"press": 1, "move": 1, "shot": 1, "var": 1, "goto": 1, "tp": 3, "wait": 2, "raw": 1, "give": 2, "peek": 1}
    if len(a) < few.get(c, 0):
        raise Refused(f"{c}: missing argument (game.py help)")
    if c == "start":
        return start(a)
    if c == "stop":
        dev("stop")
        until(lambda: not running(), 20, "game closed")
        return "stopped"
    if c == "state":
        return ask("state")
    if c == "press":
        press(a[0].lower(), int(a[1]) if len(a) > 1 else 25)
        return ask("state")
    if c == "move":
        return move(a)
    if c == "shot":
        return shot(a[0])
    if c in ("vars", "levels"):
        return "\n".join(w for w in ask(c).split() if not a or a[0].lower() in w.lower()) or "none"
    if c in ("var", "studs", "tp"):
        for n in a[1 if c == "var" else 0:]:
            try:
                float(n)
            except ValueError:
                raise Refused(f"{c}: not a number: {n}") from None
        return ask(" ".join([c, *a]))
    if c in ("join", "leave"):
        return ask(c)
    if c == "load":
        return load()
    if c == "save":
        return save()
    if c == "give":
        return ask(" ".join(["give", *a[:2]]))
    if c == "goto":
        return goto(a[0])
    if c == "wait":
        return wait(*a[:3])
    if c == "peek":
        sys.path.insert(0, str(ROOT / "tools/re"))
        sys.modules["game"] = sys.modules[__name__]  # one Refused for both
        import live
        return "{:#x}: {}".format(*live.peek(a[0], a[1] if len(a) > 1 else None, int(a[2], 0) if len(a) > 2 else 1))
    if c == "raw":
        return ask(" ".join(a))
    raise Refused(f"unknown command: {c} (game.py help)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        print(main(sys.argv[1:]))
    except Refused as e:
        sys.exit(f"game.py: {e}")
