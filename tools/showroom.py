"""Place game actors in the Port Royal courtyard in a local development copy.

python -B tools/showroom.py --list
python -B tools/showroom.py --prop cannon --pair cannon
python -B tools/showroom.py Pig LEGO_Chicken Goat Donkey RideBarrel LEGO_Parrot
python -B tools/showroom.py Tarantula TarantulaBad --angle 20 --pair eyes
"""

import guard

guard.limit()

import argparse
import hashlib
import math
import os
import re
import shutil
import struct
import time
from pathlib import Path

import dat

ROOT = Path(__file__).resolve().parents[1]
ROOM = ROOT / "build" / "courtyard"
TOKEN = hashlib.sha256(str(ROOM).encode()).hexdigest()[:8]
EXE = ROOM / f"LEGOPiratesLab{TOKEN}.exe"
LEVEL = "1-1PortRoyal_C"
BASE = "levels/1-theblackpearl/1-1portroyal/1-1portroyal_c/"
PRIVATE = {"GAME0.DAT"}  # Direct start bypasses levelstxt.pak in GAME4.
DEFAULT = ["Pig", "LEGO_Chicken", "Goat", "Donkey", "RideBarrel", "LEGO_Parrot"]
# Cast, yaw, horizontal spacing, depth and actions for close-ups.
EQUIP = ("DontPutAwayItems", "GetDefaultItemOut")
PROPS = {
    "cannon": (["RideBarrel", "TurnCannon"], 115, 1.1, 14.67, ()),
    "bottle": (["MrGibbs"], -66, .6, 13.94, ("DontPutAwayItems", "AddItem item=GlassBottle", "GetDefaultItemOut")),
    "sword": (["JackSparrow_Captain"], -83, .6, 14.16, EQUIP),
    "pistol": (["Pintell"], 90, .6, 13.95, EQUIP),
}
# game.py launches dev.sh. Prefer Git Bash over the Windows WSL launcher.
git_bash = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin"
if (git_bash / "bash.exe").is_file():
    os.environ["PATH"] = str(git_bash) + os.pathsep + os.environ["PATH"]
os.environ["GAME"] = ROOM.as_posix()
import game


def catalog():
    """The game's spawn names differ from the model filenames, e.g. LEGO_Rat."""
    actors = {}
    for line in dat.load("chars/hgopathnames.txt").decode("latin1").splitlines():
        name, path = line.split(maxsplit=1)
        if "\\Faces\\" not in path and re.fullmatch(r"\w+", name, re.ASCII):
            actors[name.lower()] = (name, path.split("\\")[0])
    return actors


def package(path, changes):
    """Update named files in a generated PAK. Keep the original name table."""
    data = bytearray(dat.load(path))
    magic, count, size = struct.unpack_from("<3I", data)
    if magic != 0x1234567A or size != len(data):
        raise ValueError(f"Unknown package format in {path}")
    for i in range(count):
        entry = 24 + i * 28
        offset = struct.unpack_from("<I", data, entry)[0]
        name = data[offset : data.index(0, offset)].decode("ascii").lower().replace("\\", "/")
        if name in changes:
            value = changes.pop(name)
            struct.pack_into("<II", data, entry + 4, len(data), len(value))
            data.extend(value)
    if changes:
        raise ValueError(f"Files missing from {path}: {list(changes)}")
    struct.pack_into("<I", data, 8, len(data))
    return data


def scene(names, angle, spacing, depth=14.67, actions=()):
    # Two rows of three fit between the steps and the broken masonry.
    # Preserve the original locator records and their references in the level.
    path = BASE + LEVEL.lower()
    led = bytearray(dat.load(path + "_ai.led"))

    def place(slot, x, z):
        label = f"Locator{slot:03}"
        marker = label.encode() + b"\0"
        if led.count(marker) != 1:
            raise ValueError(f"Expected a unique locator {label}")
        offset = led.index(marker) + len(marker)
        for word in (0, 15, 31):  # position and translations of both matrices
            struct.pack_into("<3f", led, offset + 4 * word, x, 0.85, z)
        return label

    columns = min(3, len(names))
    create = []
    for i, name in enumerate(names):
        x = -6.77 + spacing * (i % columns - (columns - 1) / 2)
        z = (depth if len(names) <= 2 else 14.32) + 1.38 * (i // columns)
        loc = place(6 + i, x, z)
        create.append(f'CreateCreatures "groupsize=1" "locator={loc}" "type={name}" "script=Barrel"')
    yaw = math.radians(angle)
    target = place(24, -6.77 - 20 * math.sin(yaw), 14.5 - 20 * math.cos(yaw))

    def state(name, actions):
        return "\r\n".join(
            [f"State {name}", "{", "Conditions", "{", "}", "Actions", "{", *actions, "}", "}", ""]
        ).encode("ascii")

    # Use an existing script slot so that the compiled level still refers to
    # the same script IDs. The level switches to Idle to prevent respawning.
    script = state("Base", [*create, "SetState Idle"]) + state("Idle", [])
    pose = state("Base", ["IgnoreAsTarget", "SetInvulnerable", *actions, f"Face locator={target} hold"])
    # Keep one controllable camera target without party AI attacking the exhibits.
    party = state("InActive", ['if IAm "Lego_Dog" == 1', "Activate", "endif"]) + state("Base", [])
    changes = {"level.scp": script, "barrel.scp": pose, "party.scp": party}
    txt = dat.load(path + ".txt")
    residents = {name.lower() for name in re.findall(rb'character\s+"([^"]+)"', txt, re.IGNORECASE)}
    extra = b"".join(
        f'character "{name}" resident\r\n'.encode("ascii")
        for name in dict.fromkeys(names)
        if name.lower().encode() not in residents
    )
    return {
        path + "_ai.led": led,
        path + ".txt": extra + txt,
        BASE + "ai/level.scp": script,
        BASE + "ai/barrel.scp": pose,
        BASE + "ai/party.scp": party,
        BASE + "ai/ai.pak": package(BASE + "ai/ai.pak", changes),
    }


def setup(private=PRIVATE, ui=None):
    """Build an isolated game once. Never open a shared archive for writing. ui: the HD pack to show, build/ui by default."""
    proxy = ROOT / "build/d3d9.dll"
    if not proxy.is_file() or b"animals on" not in proxy.read_bytes():
        raise ValueError("Build the development DLL with build.bat first")
    if ROOM.resolve() != ROOM or ROOM.resolve() == dat.G.resolve():
        raise ValueError("The studio must be a private build directory")
    marker = ROOM / ".studio"
    if ROOM.exists() and (not marker.is_file() or marker.read_text() != TOKEN):
        raise ValueError(f"Not a showroom directory: {ROOM}")
    if not ROOM.exists():
        ROOM.mkdir(parents=True)
        marker.write_text(TOKEN)
    if any(p != EXE for p in ROOM.glob("LEGOPirates*.exe")):
        raise ValueError("Unexpected game executable in the showroom directory")
    if EXE.exists() and game.running():
        raise game.Refused("Stop this studio first with showroom.py --stop")
    for src in dat.G.iterdir():
        if not src.is_file() or src.name.lower() == "d3d9.dll":
            continue
        if src.suffix.lower() in {".dll", ".exe"} and src.name.lower() not in {
            "legopirates.exe",
            "rldata.dll",
        }:
            continue
        dest = EXE if src.name.lower() == "legopirates.exe" else ROOM / src.name
        if dest.exists():
            continue
        if src.suffix.lower() == ".dat" and src.name not in private:
            dest.hardlink_to(src)
        else:
            tmp = dest.with_suffix(dest.suffix + ".part")
            if tmp.is_file():
                tmp.unlink()  # Incomplete private copy after an interrupted first run
            with tmp.open("xb") as out, src.open("rb") as original:
                shutil.copyfileobj(original, out, 2**20)
            tmp.rename(dest)
    remaster = ROOM / "remaster"
    remaster.mkdir(exist_ok=True)
    shutil.copyfile(proxy, ROOM / "d3d9.dll")
    shutil.copytree(ROOT / "shaders", remaster / "shaders", dirs_exist_ok=True)
    (remaster / "remaster.ini").write_text("[remaster]\nstart=1\nui=1\n")
    # The local HD pack is read-only to the renderer. Share it without
    # duplicating its PNGs each time a scene is assembled.
    ui = ui or ROOT / "build/ui"
    if ui.is_dir():
        for p in ui.rglob("*"):
            if not p.is_file():
                continue
            dest = remaster / "ui" / p.relative_to(ui)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                if dest.samefile(p):
                    continue
                dest.unlink()
            dest.hardlink_to(p)


def prepare(files):
    """Rebuild the private directory tables from the originals every time.

    Variants occupy a bounded tail after the original bytes. Even when the
    scene changes frequently the archives do not grow with each invocation.
    """
    for key in files:
        if dat.A[key][0].name not in PRIVATE:
            raise ValueError(f"Unexpected game archive for {key}")
    for name in sorted(PRIVATE):
        source = dat.G / name
        dest = ROOM / name
        if (
            dest.resolve() != dest
            or dest.samefile(source)
            or dest.stat().st_nlink != 1
            or dest.stat().st_size < source.stat().st_size
        ):
            raise ValueError(f"Expected a full private copy of {name}")
        with source.open("rb") as src:
            offset, size = struct.unpack("<II", src.read(8))
            src.seek(offset)
            table = bytearray(src.read(size))
        end = (source.stat().st_size + 2047) // 2048 * 2048
        with dest.open("r+b") as out:
            for path, data in files.items():
                archive, ref = dat.A[path]
                if archive != source:
                    continue
                record = struct.pack("<4I", *ref)
                if table.count(record) != 1 or table.index(record) % 16 != 8:
                    raise ValueError(f"Unknown directory entry for {path}")
                if len(data) > 2**20:
                    raise ValueError(f"Unexpected file size for {path}")
                struct.pack_into("<4I", table, table.index(record), end >> 8, len(data), len(data), 0)
                out.seek(end)
                out.write(data)
                end = (out.tell() + 2047) // 2048 * 2048
            out.seek(offset)
            out.write(table)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("actors", nargs="*", help="One to six actor names, in row order")
    parser.add_argument("--list", action="store_true", help="List candidate actors from this game build")
    parser.add_argument("--stop", action="store_true")
    parser.add_argument(
        "--angle", type=float, help="Degrees from facing the camera towards the left"
    )
    parser.add_argument("--spacing", type=float, help="Horizontal spacing in game units")
    parser.add_argument("--prop", choices=PROPS, help="Show a prop with its carrier or the cannon and barrel")
    parser.add_argument("--pair", help="Save two screenshots with the prints off and on")
    args = parser.parse_args()
    actors = catalog()
    if args.list:
        for group in sorted({kind for _, kind in actors.values()}):
            print(group, ":", ", ".join(sorted(n for n, kind in actors.values() if kind == group)))
        return
    if args.stop:
        if not EXE.is_file() or list(ROOM.glob("LEGOPirates*.exe")) != [EXE]:
            parser.error("No studio in this worktree")
        game.dev("stop")
        return
    if args.pair and not re.fullmatch("[a-zA-Z0-9_-]{1,40}", args.pair):
        parser.error("Use a short file name for --pair")
    if len(args.actors) > 6 or any(a.lower() not in actors for a in args.actors):
        parser.error("Choose up to six names from --list")
    if args.prop and args.actors:
        parser.error("Choose either --prop or a list of actors")
    if args.prop:
        names, angle, spacing, depth, actions = PROPS[args.prop]
    else:
        names = [actors[a.lower()][0] for a in args.actors] or DEFAULT
        angle, spacing, depth, actions = 64, 1.10 if len(names) <= 2 else 0.70, 14.67, ()
    if args.angle is not None:
        angle = args.angle
    if args.spacing is not None:
        spacing = args.spacing
    if not math.isfinite(angle) or not 0.25 <= spacing <= 1.4:
        parser.error("Use a finite angle and spacing between 0.25 and 1.4")
    if args.pair and not (ROOT / "build/ui/animals/index.txt").is_file():
        parser.error("Build the animal prints with python -B tools/animals.py first")
    files = scene(names, angle, spacing, depth, actions)
    if args.prop:
        for path in ("levels/1-theblackpearl/1-1portroyal/legosets.txt", BASE + "tech/legosets.txt"):
            files[path] = dat.load(path) + b'level "Builder_PlayerItems3"\r\n'
    setup()
    prepare(files)
    print(game.start([f"level={LEVEL}", "stillcamera=1", "window=1440", "dump=0"]))
    if "separate saves:" not in (game.REMASTER / "remaster.log").read_text(errors="replace")[:256]:
        raise game.Refused("Missing isolated profile")
    game.ask("nohud")
    game.ask("tp -6.84 .84 15.10")
    time.sleep(1.7)
    if args.pair:
        shots = ROOT / "captures"
        shots.mkdir(exist_ok=True)
        game.ask("still on")
        try:
            for mode in ("off", "on"):
                game.ask("animals " + mode)
                file = game.ask(f"shot {args.pair}_{mode}")
                if file != f"{args.pair}_{mode}.png":
                    raise game.Refused(file)
                print(shutil.copyfile(game.REMASTER / "shots" / file, shots / file))
        finally:
            game.ask("animals on")
            game.ask("still off")


if __name__ == "__main__":
    main()
