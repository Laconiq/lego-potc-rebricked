"""Reader of the game's cutscenes (.cu2). Format notes: docs/cutscenes.md.

A cutscene is one take: a little-endian memory image (pointers absolute, their base at 4) with the names of its
cast, its props and its actors, each with a placement and its own clips. The clips are version 8 of the format
that tools/an3.py reads at version 9, and their curves are not decoded yet: this reads who plays, where, how long.

    python tools/cu2.py list                      every cutscene: frames, props, actors
    python tools/cu2.py show <archive path>       the cast of one
    python tools/cu2.py table <folder>            cutscenes.tsv and cast.tsv, for the extracted folder
"""
import struct
import sys
from pathlib import Path

import numpy as np

import guard

RATE = 30.0


class Cutscene:
    def __init__(self, data):
        d = self.d = data
        self.version, self.base = struct.unpack_from("<2I", d, 0)
        self.names_at = self._ptr(0x0C)
        self.props = self._cast(self._ptr(0x14), 92, 76, None, 80)
        self.actors = self._cast(self._ptr(0x18), 100, 68, 72, 76)
        self.frames = max([x["frames"] for x in self.props + self.actors] or [0])

    def _ptr(self, o):
        v = struct.unpack_from("<I", self.d, o)[0]
        return v - self.base if self.base <= v < self.base + len(self.d) else None

    def _name(self, offset):
        at = self.names_at + offset - 1  # offsets count from one byte before the first name
        return self.d[at:self.d.index(b"\0", at)].decode("latin-1")

    def _clip(self, o):
        """(offset, joints, keys, last frame) of the clip an entry points to, or None."""
        p = None if o is None else self._ptr(o)
        if p is None:
            return None
        if self.d[p + 1:p + 4] != b"INA":
            raise ValueError(f"not a clip at {p:#x}")
        joints, keys = struct.unpack_from("<2H", self.d, p + 4)
        return {"at": p, "version": self.d[p] - 0x30, "joints": joints, "keys": keys,
                "frames": struct.unpack_from("<H", self.d, p + 0x16)[0]}

    def _cast(self, at, size, root, clip, shapes):
        if at is None:
            return []
        first, count = self._ptr(at), struct.unpack_from("<I", self.d, at + 4)[0]
        out = []
        for i in range(count):
            e = first + i * size
            item = {"name": self._name(struct.unpack_from("<I", self.d, e + 64)[0]),
                    "matrix": np.frombuffer(self.d, "<f4", 16, e).reshape(4, 4).astype("f8"),
                    "root": self._clip(e + root), "clip": self._clip(clip and e + clip),
                    "shapes": size == 100 and self._ptr(e + shapes) is not None}
            item["frames"] = max([c["frames"] for c in (item["root"], item["clip"]) if c] or [0])
            out.append(item)
        return out


def paths():
    import dat
    return sorted(k for k in dat.A if k.endswith(".cu2"))


def table(out):
    import dat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    scenes = ["cutscene\tframes\tseconds\tprops\tactors"]
    cast = ["cutscene\tkind\tname\tx\ty\tz\tjoints\tkeys\tframes\tface_animation"]
    for k in paths():
        c = Cutscene(dat.load(k))
        scenes.append(f"{k}\t{c.frames}\t{c.frames / RATE:.1f}\t{len(c.props)}\t{len(c.actors)}")
        for kind, items in (("prop", c.props), ("actor", c.actors)):
            for x in items:
                clip = x["clip"] or x["root"] or {"joints": 0, "keys": 0}
                p = x["matrix"][3, :3]
                cast.append(f"{k}\t{kind}\t{x['name']}\t{p[0]:.3f}\t{p[1]:.3f}\t{p[2]:.3f}\t{clip['joints']}\t"
                            f"{clip['keys']}\t{x['frames']}\t{int(x['shapes'])}")
    (out / "cutscenes.tsv").write_text("\n".join(scenes) + "\n", encoding="utf-8")
    (out / "cast.tsv").write_text("\n".join(cast) + "\n", encoding="utf-8")
    return len(scenes) - 1, len(cast) - 1


if __name__ == "__main__":
    guard.limit()
    import dat
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for k in paths():
            c = Cutscene(dat.load(k))
            print(f"{c.frames:5d} frames {len(c.props):3d} props {len(c.actors):3d} actors  {k}")
    elif cmd == "show":
        c = Cutscene(dat.load(sys.argv[2]))
        print("version", hex(c.version), "frames", c.frames)
        for kind, items in (("prop", c.props), ("actor", c.actors)):
            for x in items:
                clip = x["clip"]
                print(f"{kind:5} {x['name']:28} at {x['matrix'][3, :3].round(2).tolist()}",
                      f"{clip['joints']} joints, {clip['keys']} keys" if clip else "", "face" if x["shapes"] else "")
    elif cmd == "table":
        print("cutscenes, cast rows:", table(sys.argv[2]))
