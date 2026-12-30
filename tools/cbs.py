"""Reader of the game's blend shape animations (.cbs): what moves a face (blinks, mouths) or the hands during a clip.

A character's .pac holds them beside its clips: `IDLE1_face_DEF.cbs` goes with `IDLE1_DEF.an3`. Deflated like a
clip ("Deflate_v1.0"); inflated, a big-endian memory image whose pointers share one base (the first pointer, at 4).
Format notes: docs/an3.md, "Blend shape animations".

    python tools/cbs.py list <archive path of a .pac>
    python tools/cbs.py dump <archive path of a .pac> <name>
"""
import struct
import sys


class Shapes:
    def __init__(self, data, at=None, base=0):
        """data: the inflated file (an3.inflate gives it). With `at`, the same structure as a cutscene holds it
        (tools/cu2.py): little-endian, from its length on, at that offset of data, its pointers minus `base`; there
        a curve is marked by bit 1 of its flag and a key is four floats."""
        d = self.d = data
        e = ">" if at is None else "<"
        if at is None:
            version, base = struct.unpack_from(">2I", d, 0)
            if version not in (2, 3):
                raise ValueError(f"blend shape animation version {version}")
            start = 0x10
        else:
            start = at
        packed = at is None
        at = lambda p: p - base if p else None
        self.frames = struct.unpack_from(e + "f", d, start)[0]
        self.objects, self.targets, self.u18, self.u1a = struct.unpack_from(e + "4H", d, start + 4)
        table, flags, _ = (at(p) for p in struct.unpack_from(e + "3I", d, start + 0xc))
        count = self.objects * self.targets
        self.flags = d[flags:flags + count]
        self.curves = {}  # (object, target) -> [(frame, weight)]
        self.constants = {}  # (object, target) -> the weight of a target held through the clip
        for k, p in enumerate(struct.unpack_from(f"{e}{count}I", d, table)):
            if not self.flags[k] & (2 if packed else 1):  # not a curve: the weight itself, as a float
                weight = struct.unpack("<f", struct.pack("<I", p))[0]
                if weight:
                    self.constants[divmod(k, self.targets)] = weight
                continue
            c = at(p)
            _, index, keys = (at(q) for q in struct.unpack_from(e + "3I", d, c))
            # the keys run from their own start to the first of the two tables that follow them
            end = min(at(q) for q in struct.unpack_from(e + "2I", d, c))
            if not packed:
                # a key: its frame (from 1), 1 / the frames to the next key, its weight, the weight gained per frame
                # up to the next key (so the line between two keys)
                rows = struct.iter_unpack("<4f", d[keys:keys + (end - keys) // 16 * 16])
                self.curves[divmod(k, self.targets)] = [(frame, weight) for frame, _, weight, _ in rows]
                continue
            _, scale = struct.unpack_from(e + "2f", d, keys)
            words = struct.unpack_from(f"{e}{(end - keys - 8) // 4}I", d, keys + 8)
            out, turn = [], 0
            for w in words:  # a key: its weight in 16 bits, a byte not read (its slope?), the low byte of its frame
                if out and (w & 0xFF) + turn < out[-1][0]:
                    turn += 256
                out.append(((w & 0xFF) + turn, (w >> 16) * scale))
            self.curves[divmod(k, self.targets)] = out

    def keys(self, obj=0):
        """{target: [(frame, weight)]} of one object (the face has one; the hands two)."""
        out = {t: v for (o, t), v in self.curves.items() if o == obj}
        out.update({t: [(0, w)] for (o, t), w in self.constants.items() if o == obj})
        return out


def inflate(data):
    """Most are deflated like a clip; 224 are stored as they are."""
    import an3
    return an3.inflate(data) if data[:7] == b"Deflate" else data


def files(pac):
    """{name: packed file} of the .cbs of a character's .pac."""
    out = {}
    if len(pac) < 24:
        return out
    for k in range(struct.unpack_from("<I", pac, 4)[0]):
        name_at, at, size = struct.unpack_from("<3I", pac, 24 + k * 28)
        name = pac[name_at:pac.index(b"\0", name_at)].decode("latin-1")
        if name.lower().endswith(".cbs"):
            out[name] = pac[at:at + size]
    return out


def partner(clip, kind="face"):
    """The name, in lower case, of the blend shape animation that goes with a clip: Idle1_DEF_ps3.an3 ->
    idle1_face_def.cbs (the two differ in case)."""
    stem = clip.lower()
    stem = stem[:-4] if stem.endswith(".an3") else stem
    stem = stem[:-4] if stem.endswith("_ps3") else stem
    head, _, tail = stem.rpartition("_")
    return f"{head}_{kind}_{tail}.cbs" if head else f"{stem}_{kind}.cbs"


if __name__ == "__main__":
    import dat
    packed = files(dat.load(sys.argv[2]))
    for name, data in packed.items():
        if sys.argv[1] == "dump" and name != sys.argv[3]:
            continue
        s = Shapes(inflate(data))
        print(f"{name:<40} {s.frames:6.1f} frames {s.objects} x {s.targets} targets, animated {sorted(s.curves)}")
        if sys.argv[1] == "dump":
            for k, v in sorted(s.curves.items()):
                print(k, [(f, round(w, 3)) for f, w in v])
