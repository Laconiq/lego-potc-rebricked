"""Reader of the game's particle files (.ptl) and brick debris files (.par). Format notes: docs/particles.md.

A .ptl holds effect types (stuff/general.ptl: 356 of them, in named groups) and, in a level, the emitters placed
in it, each naming a type. The layout is the one the game's reader follows at version 58 (0x645330 for the file,
0x62f150 for a type), and the field names are the ones the game gives them in its level editor classes.

A .par holds the debris types (the brick models that fly off, and the effect that goes with them) the same way.

    python tools/ptl.py list                      every .ptl and .par: types, emitters
    python tools/ptl.py show <effect name>        one type of stuff/general.ptl, every field
    python tools/ptl.py table <folder>            effects, curves, emitters, events, parts, part_emitters (.tsv)
"""
import struct
import sys
from pathlib import Path

import guard

VERSION = 58
GENERAL = "stuff/general.ptl"

# One type, in file order: (name, struct format). "u_<offset in the game's structure>" is a field read but not named.
HEAD = [
    ("name", "16s"), ("group", "B"), ("particles_per_second", "H"), ("u_10", "H"), ("u_14", "f"),
    ("on_time", "f"), ("random_on_time", "f"), ("off_time", "f"), ("random_off_time", "f"),
    ("u_28", "B"), ("flag_a", "B"), ("flag_b", "B"), ("flag_c", "B"), ("u_29", "B"), ("sheet", "B"), ("flag_d", "B"),
    ("u_2c", "f"), ("cut_on_rad", "f"), ("cut_off_rad", "f"), ("draw_cut_off_rad", "f"), ("sound_cut_off_rad", "f"),
    ("camera_cut_off_rad", "f"), ("emitter_vel", "f"), ("emitter_variation", "3f"), ("random_start", "3f"),
    ("start_velocity", "3f"), ("gravity", "f"), ("particle_life", "f"), ("u_74", "B"), ("u_75", "B"),
    ("u_80", "f"), ("u_78", "f"), ("u_7c", "f"),
    ("jibber_x_freq", "f"), ("jibber_x_amp", "f"), ("jibber_y_freq", "f"), ("jibber_y_amp", "f"),
    ("colour", "64s"), ("alpha", "16f"), ("curve_f4", "16f"), ("u_114", "f"), ("u_118", "f"),
    ("min_size", "f"), ("max_size", "f"), ("width", "16f"), ("height", "16f"),
    ("min_rotation", "f"), ("max_rotation", "f"), ("rotation", "16f"), ("tile", "4f"), ("curve_1a4", "16f"),
    ("flag_e", "B"), ("flag_f", "B"), ("flag_g", "B"), ("flag_h", "B"),
    ("u_1e0", "f"), ("u_1e4", "f"), ("u_1e8", "f"), ("u_1dc", "f"), ("flag_i", "B"),
    ("u_1ec", "f"), ("u_1f0", "f"), ("u_1f4", "f"),
    ("curve_1f8", "16f"), ("curve_218", "16f"), ("curve_238", "16f"), ("sound_count", "I"),
]
TAIL = [
    ("number_of_ghosts", "B"), ("ghost_separation", "f"), ("u_1c7", "B"), ("u_2b0", "f"), ("u_2ac", "f"),
    ("flag_j", "B"), ("particle_drag", "f"), ("flag_k", "B"), ("flag_l", "B"), ("flag_m", "B"), ("u_1ca", "16s"),
]
TILE_BIAS = 524288.0  # the tile's corners are stored as 2^19 + pixels
CURVES = ("alpha", "curve_f4", "width", "height", "rotation", "curve_1a4", "curve_1f8", "curve_218", "curve_238")
HEAD_FORMAT = "<" + "".join(f for _, f in HEAD)
TAIL_FORMAT = "<" + "".join(f for _, f in TAIL)

# One placed emitter (81 bytes). Only the position and the type are named by what they hold.
EMITTER = "<3f4hhf16siifhhffhhBBBhhf"


def _text(raw):
    return raw.split(b"\0")[0].decode("latin-1")


def _unpack(fields, fmt, data, at):
    values = iter(struct.unpack_from(fmt, data, at))
    out = {}
    for name, f in fields:
        n = int(f[:-1] or 1) if f[-1] != "s" else 1
        v = [next(values) for _ in range(n)]
        out[name] = v[0] if n == 1 else v
    return out


def keys(curve):
    """[(time, value)] of a curve of 8 keys, up to its last key: the game stops at the first time that goes back."""
    pairs = list(zip(curve[0::2], curve[1::2]))
    out = pairs[:1]
    for t, v in pairs[1:]:
        if t <= out[-1][0]:
            break
        out.append((t, v))
    return out


def colours(raw):
    """[(time, r, g, b, fourth byte)] of the 8 colour keys, cut the same way."""
    out = []
    for k in range(8):
        t, r, g, b, x = struct.unpack_from("<f4B", raw, k * 8)
        if out and t <= out[-1][0]:
            break
        out.append((t, r, g, b, x))
    return out


class Ptl:
    def __init__(self, data):
        self.version = struct.unpack_from("<I", data, 0)[0]
        if not 48 <= self.version <= VERSION:
            raise ValueError(f"version {self.version}")
        at = 4
        count = struct.unpack_from("<I", data, at)[0]
        self.groups = [_text(data[at + 4 + 16 * k:at + 20 + 16 * k]) for k in range(count)]
        at += 4 + 16 * count
        count = struct.unpack_from("<I", data, at)[0]
        at += 4
        if count and self.version != VERSION:  # the five files of versions 52 and 54 hold no type
            raise ValueError(f"types of version {self.version}, not {VERSION}")
        self.types = []
        for _ in range(count):
            t = _unpack(HEAD, HEAD_FORMAT, data, at)
            at += struct.calcsize(HEAD_FORMAT)
            t["sounds"] = []
            for _ in range(t.pop("sound_count")):
                name, a, b = struct.unpack_from("<16sif", data, at)
                t["sounds"].append((_text(name), a, b))
                at += 24
            t.update(_unpack(TAIL, TAIL_FORMAT, data, at))
            at += struct.calcsize(TAIL_FORMAT)
            for k in ("name", "u_1ca"):
                t[k] = _text(t[k])
            t["tile"] = [x - TILE_BIAS for x in t["tile"]]
            t["group_name"] = self.groups[t["group"]] if t["group"] < len(self.groups) else ""
            self.types.append(t)
        self.emitters = []
        if at < len(data):  # only a level's file goes on: the game does not read emitters from the shared ones
            count = struct.unpack_from("<I", data, at)[0]
            at += 4
            for _ in range(count):
                v = struct.unpack_from(EMITTER, data, at)
                at += struct.calcsize(EMITTER)
                self.emitters.append({"position": v[0:3], "angles": v[3:7], "type": _text(v[9]), "rest": v[7:9] + v[10:]})
        if at != len(data):
            raise ValueError(f"read to {at:#x} of {len(data):#x}")


# One part type of a .par (513 bytes, version 20; the game's reader is 0x6379a0). No field is named by the game:
# the names are what the 119 types of stuff/general.par show, "u_<offset in the file>" the rest.
PART = [
    ("name", "16s"), ("model_flags", "8s"), ("models", "128s"), ("u_152", "B"), ("values", "29f"),
    ("effect", "16s"), ("u_285", "16s"), ("u_301", "16s"), ("u_317", "2f"), ("u_325", "16s"), ("effect_2", "16s"),
    ("u_357", "80s"), ("u_437", "4s"), ("u_441", "6f"), ("u_465", "16s"), ("u_481", "16s"), ("u_497", "8s"),
    ("u_505", "2f"),
]
PART_FORMAT = "<" + "".join(f for _, f in PART)
PART_EMITTER = "<3f16s5h"


class Par:
    """A .par: the brick debris types (which models fly off, with which effect) and the emitters placed in a level."""

    def __init__(self, data):
        self.version, count = struct.unpack_from("<2I", data, 0)
        if self.version != 20:
            raise ValueError(f"version {self.version}")
        at = 8
        self.types = []
        for _ in range(count):
            t = _unpack(PART, PART_FORMAT, data, at)
            at += struct.calcsize(PART_FORMAT)
            # A model name of 16 letters has no ending zero: each is cut at its own 16 bytes.
            t["models"] = [m for m in (_text(t["models"][16 * k:16 * k + 16]) for k in range(8)) if m]
            for k in ("name", "effect", "effect_2", "u_285", "u_301", "u_325", "u_465", "u_481"):
                t[k] = _text(t[k])
            self.types.append(t)
        count = struct.unpack_from("<I", data, at)[0]
        at += 4
        self.emitters = []
        for _ in range(count):
            v = struct.unpack_from(PART_EMITTER, data, at)
            at += struct.calcsize(PART_EMITTER)
            self.emitters.append({"position": v[0:3], "type": _text(v[3]), "angles": v[4:7], "rest": v[7:]})
        # 2-1pelegosto_b counts 6 emitters and holds 40: the game reads 6, the others are left from an older save.
        self.stale = (len(data) - at) // struct.calcsize(PART_EMITTER)
        if at + self.stale * struct.calcsize(PART_EMITTER) != len(data):
            raise ValueError(f"read to {at:#x} of {len(data):#x}")


def paths(ext=".ptl"):
    import dat
    return sorted(k for k in dat.A if k.endswith(ext))


def events():
    """[(event, effect)] of stuff/particleeffecttypes.txt: which effect the game plays for what."""
    import dat
    out = []
    for line in dat.load("stuff/particleeffecttypes.txt").decode("latin-1").splitlines():
        words = line.split(";")[0].split()
        if len(words) >= 2:
            out.append((words[0], words[1]))
    return out


def animation_triggers():
    """{effect name in upper case: how many animation triggers play it}, from the animation sets (tools/animset.py)."""
    import animset
    import dat
    out = {}
    for k in animset.paths():
        try:
            triggers = animset.rows(k, animset.AnimSet(dat.load(k)))[1]
        except (struct.error, IndexError, UnicodeDecodeError, ValueError):
            continue
        for t in triggers:
            if t[2] == "Particle" and len(t) > 5:
                out[t[5].upper()] = out.get(t[5].upper(), 0) + 1
    return out


def _number(v):
    return f"{v:.6g}" if isinstance(v, float) else str(v)


def table(out):
    import dat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    general = Ptl(dat.load(GENERAL))
    used = {}
    for event, effect in events():
        used.setdefault(effect.upper(), []).append(event)
    scalar = [n for n, f in HEAD + TAIL if f[-1] != "s" and n not in CURVES and n not in ("group", "sound_count")]
    played = animation_triggers()
    rows = ["\t".join(["effect", "group"] + scalar + ["u_1ca", "colours", "sounds", "events", "animation_triggers"])]
    curves = ["effect\tcurve\tkey\ttime\tvalue"]
    for t in general.types:
        cells = [t["name"], t["group_name"]]
        for n in scalar:
            v = t[n]
            cells.append(" ".join(_number(x) for x in v) if isinstance(v, list) else _number(v))
        cells += [t["u_1ca"],
                  " ".join(f"{c[0]:.3g}:{c[1]:02x}{c[2]:02x}{c[3]:02x}{c[4]:02x}" for c in colours(t["colour"])),
                  " ".join(f"{s[0]}:{s[1]}:{s[2]:.3g}" for s in t["sounds"]),
                  " ".join(used.get(t["name"].upper(), [])), str(played.get(t["name"].upper(), 0))]
        rows.append("\t".join(cells))
        for c in CURVES:
            for k, (time, value) in enumerate(keys(t[c])):
                curves.append(f"{t['name']}\t{c}\t{k}\t{time:.6g}\t{value:.6g}")
    placed = ["file\ttype\tin_general\tx\ty\tz\tangles\trest"]
    names = {t["name"].upper() for t in general.types}
    for k in paths():
        for e in Ptl(dat.load(k)).emitters:
            p = e["position"]
            placed.append(f"{k}\t{e['type']}\t{int(e['type'].upper() in names)}\t{p[0]:.3f}\t{p[1]:.3f}\t{p[2]:.3f}\t"
                          f"{' '.join(map(str, e['angles']))}\t{' '.join(_number(x) for x in e['rest'])}")
    known = ["event\teffect\tin_general"] + [f"{a}\t{b}\t{int(b.upper() in names)}" for a, b in events()]
    parts = ["file\tpart\tmodels\tmodel_flags\teffect\tin_general\teffect_2\tu_152\tvalues\tu_317\tu_437\tu_441\tu_497\tu_505"]
    part_emitters = ["file\ttype\tx\ty\tz\tangles\trest"]
    for k in paths(".par"):
        par = Par(dat.load(k))
        for t in par.types:
            line = lambda v: " ".join(_number(x) for x in v)
            parts.append("\t".join([k, t["name"], " ".join(t["models"]), t["model_flags"].hex(), t["effect"],
                                    str(int(t["effect"].upper() in names)) if t["effect"] else "", t["effect_2"],
                                    str(t["u_152"]), line(t["values"]), line(t["u_317"]), t["u_437"].hex(),
                                    line(t["u_441"]), t["u_497"].hex(), line(t["u_505"])]))
        for e in par.emitters:
            p = e["position"]
            part_emitters.append(f"{k}\t{e['type']}\t{p[0]:.3f}\t{p[1]:.3f}\t{p[2]:.3f}\t"
                                 f"{' '.join(map(str, e['angles']))}\t{' '.join(map(str, e['rest']))}")
    tables = (("effects", rows), ("curves", curves), ("emitters", placed), ("events", known), ("parts", parts),
              ("part_emitters", part_emitters))
    for name, lines in tables:
        (out / f"{name}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {name: len(lines) - 1 for name, lines in tables}


if __name__ == "__main__":
    guard.limit()
    import dat
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for k in paths():
            p = Ptl(dat.load(k))
            print(f"{len(p.types):4d} types {len(p.emitters):3d} emitters  {k}")
        for k in paths(".par"):
            p = Par(dat.load(k))
            print(f"{len(p.types):4d} types {len(p.emitters):3d} emitters  {k}" + (f"  ({p.stale} more, not counted)" if p.stale else ""))
    elif cmd == "show":
        for t in Ptl(dat.load(GENERAL)).types:
            if t["name"].upper() == sys.argv[2].upper():
                for n, v in t.items():
                    if n == "colour":
                        v = colours(v)
                    elif n in CURVES:
                        v = keys(v)
                    elif isinstance(v, bytes):
                        v = v.hex()
                    print(f"{n:22} {v}")
    elif cmd == "table":
        print(table(sys.argv[2]))
