"""Walks the player through waypoints: walkto.py [-q] x z [x z ...] (GAME=<game folder> as for game.py).

The stick is camera-relative and the camera turns along its rails, so before each short press the camera is read from the
game's memory (docs/memory/symbols.tsv, `camera`: position at +0xf0, point looked at +0x130) and the world direction
to the waypoint is turned into a stick direction: stick right is (fz, -fx) for a camera looking along (fx, fz).
It never learns the angle from the motion: a player who rubs a wall moves along the wall, not where the stick points.
It stops with exit code 1 when the player no longer moves (a wall, a step), and says where. -q: only the last line.
"""
import math
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "re"))
import guard; guard.limit()
import game
import live


def floats(address):
    return struct.unpack("<3f", live.read(address, 12))


def player():
    return floats(live.u32(0xf772f0) + 0x24)


def stick(dx, dz):
    """The stick direction that moves the player along (dx, dz) in the world, for the camera as it is now."""
    cam = live.u32(0xf79308)
    (cx, _, cz), (lx, _, lz) = floats(cam + 0xf0), floats(cam + 0x130)
    fx, fz = lx - cx, lz - cz
    n = math.hypot(fx, fz) or 1.0
    fx, fz = fx / n, fz / n
    return dx * fz - dz * fx, dx * fx + dz * fz


def walk(points, frames=6, reach=0.08, quiet=False):
    """Walks through points = [(x, z)]; returns (x, y, z, reached)."""
    x, y, z = player()
    for tx, tz in points:
        still = 0
        for _ in range(400):
            x, y, z = player()
            d = math.hypot(tx - x, tz - z)
            if d < reach:
                break
            sx, sy = stick((tx - x) / d, (tz - z) / d)
            game.pad(0, sx, sy, frames)
            x2, y2, z2 = player()
            still = still + 1 if math.hypot(x2 - x, z2 - z) < 0.004 else 0
            if still > 6:
                return x2, y2, z2, False
        if not quiet:
            print(f"{x:.2f} {y:.2f} {z:.2f}", flush=True)
    x, y, z = player()
    return x, y, z, True


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "-q"]
    pts = list(map(float, args))
    x, y, z, ok = walk(list(zip(pts[::2], pts[1::2])), quiet="-q" in sys.argv)
    if not ok:
        print(f"stuck at {x:.2f} {y:.2f} {z:.2f}")
        sys.exit(1)
    print(f"reached {x:.2f} {y:.2f} {z:.2f}")
