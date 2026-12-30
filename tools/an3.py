"""Reader of the game's animation clips (.an3, `ANI9`), following the game's own evaluator. Format notes: docs/an3.md.

A character's clips are packed in its .pac (tools/characters.py, fpk_read). Each clip is deflated ("Deflate_v1.0");
inflated, it is the big-endian memory image of the game's animation structure, with pointers stored relative to
their own position. The game evaluates it joint by joint (0x4dc3c0): three groups of three channels per joint,
translation, rotation (Euler angles) and scale.

    python tools/an3.py list <archive path of a .pac>
    python tools/an3.py dump <archive path of a .pac> <clip> [frame]
"""
import math
import struct
import sys

import numpy as np

GROUPS = ("translation", "rotation", "scale")
MASKS = (0x02, 0x01, 0x08)  # 0xa89e30: the bit of a joint's flags that says a group is animated
STREAM_BYTES = (3, 4, 4, 3, 4, 3, 4, 8, 4, 8, 4, 16)  # 0xa89e34: bytes a channel of that code takes in a block
PAIRS = (1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0)  # 0xa89e44: (scale, offset) pairs a channel of that code takes
ZERO, ONE = 14, 15


class Clip:
    def __init__(self, data, at=None):
        """data: the inflated clip (inflate() gives it), big-endian with pointers relative to their own place. With
        `at`, a clip as a cutscene holds it (tools/cu2.py): little-endian, at that offset of data, its pointers
        counted from its own start."""
        d = self.d = data
        little = self.little = at is not None
        e = self.e = "<" if little else ">"
        s = self.s = at if little else 4
        if (d[s + 1:s + 4] if little else d[s:s + 3]) not in (b"INA", b"ANI"):
            raise ValueError(f"not an animation: {d[s:s + 4]!r}")
        self.version = d[s if little else s + 3] - 0x30
        (self.joints, self.keys, self.block, self.frames, self.channels,
         self.start) = struct.unpack_from(e + "5Hh", d, s + 4)
        self.steps, self.flags = d[s + 0x11], d[s + 0x13]
        self.last_frame = struct.unpack_from(e + "H", d, s + 0x16)[0]
        self.minimum, self.step = struct.unpack_from(e + "2f", d, s + 0x1c)
        self.name = "" if little else d[0x54:d.index(b"\0", 0x54)].decode("latin-1")
        value = lambda a: struct.unpack_from(e + "I", d, a)[0]
        ptr = lambda a: ((s if little else a) + value(a)) if value(a) else None
        self.pairs_at, self.table_at, self.codes_at, self.stream_at, self.joint_flags_at = (
            ptr(s + a) for a in (0x24, 0x28, 0x2c, 0x30, 0x34))
        self.groups = min(self.channels // 3, 3)
        self.has_scale = self.groups == 3
        self.code_mask = 0x7FFF if self.flags & 0x20 else 0xFFFF
        self.rate, self.origin = struct.unpack_from(e + "2f", d, s + 0x48)
        # a clip of plain values has no flags (the split clip of a cutscene's camera block)
        self.joint_flags = (bytes(self.joints) if self.joint_flags_at is None
                            else d[self.joint_flags_at:self.joint_flags_at + self.joints])
        count = self.joints * self.channels
        self.all_codes = np.frombuffer(d, e + "u2", count, self.codes_at).reshape(self.joints, self.channels)
        self.codes = self.all_codes[:, :self.groups * 3].reshape(self.joints, -1, 3)
        # A channel that does not blend between two keys: the top bit of its code, or a byte after the codes.
        self.stepped = (self.all_codes & 0x8000 != 0) if self.flags & 0x20 else (np.frombuffer(
            d, "u1", count, self.codes_at + 2 * count).reshape(self.joints, self.channels) & 1 != 0)
        self.constants_at = (self.table_at or 0) + 2 * self.steps  # the constants follow the values of codes 8 and 10

    @classmethod
    def from_scene(cls, curve):
        """A curve of a scene (nu20.curve: the same fields, serialized one by one) as a clip: the memory image is
        rebuilt around them. The stream is padded by two blocks, which the last key reads past its end."""
        head = bytearray(0x74)
        head[0:4] = curve["tag"]
        struct.pack_into(">5Hh", head, 4, curve["joints"], curve["keys"], curve["block"], curve["frames"],
                         curve["channels"], curve["start"] - (curve["start"] & 0x8000) * 2)
        head[0x10:0x14] = bytes(curve["bytes_10"])
        struct.pack_into(">H", head, 0x16, curve["last_frame"])
        struct.pack_into(">2f", head, 0x1c, curve["minimum"], curve["step"])
        struct.pack_into(">2f", head, 0x48, curve["rate"], curve["origin"])
        body = bytearray()
        count = curve["joints"] * curve["channels"]
        parts = ((0x24, b"".join(struct.pack(">2f", *p) for p in curve["pairs"])),
                 (0x28, struct.pack(f">{len(curve['table'])}H", *curve["table"])),
                 (0x2c, struct.pack(f">{len(curve['codes'])}H", *curve["codes"]) + bytes(curve["stepped"])
                  + bytes(3 * count)),
                 (0x30, bytes(curve["stream"]) + bytes(2 * curve["block"] + 8)),
                 (0x34, bytes(curve["joint_flags"]) + bytes(curve["joints"])))
        for at, part in parts:
            body.extend(bytes(-len(body) % 4))
            struct.pack_into(">I", head, at, len(head) + len(body) - at)  # relative to its own place
            body.extend(part)
        return cls(bytes(4) + bytes(head) + bytes(body))

    def placement(self, frame):
        """0x4dc9e0: the one joint of a scene's curve at a frame, as (matrix, opacity). The matrix is the game's (row
        vectors, translation last); the caller adds the rest position of the object to its translation (0x49173e).
        The first key is frame 1. Rotation and scale only if the joint's flags say so; the translation is always
        the channels' (0 when it has no curve). The opacity is the tenth channel, x 1.01, kept within 0 to 1; a
        curve of nine channels is opaque."""
        v = self.values(frame - 1.0)[0]
        flags = self.joint_flags[0]
        m = np.eye(4)
        if flags & 0x01:
            m[:3, :3] = (MIRROR @ _axis(2, v[5]) @ _axis(1, v[4]) @ _axis(0, v[3]) @ MIRROR).T
        if flags & 0x08:
            m[:3, :3] *= v[6:9, None]
        m[3, :3] = (v[0], v[1], -v[2])
        return m, (min(max(v[9] * 1.01, 0.0), 1.0) if self.channels >= 10 else 1.0)

    def track(self, k, track, frame):
        """0x4e40a0: track k of a texture animation of a scene (nu20.texture_animations) at a frame, the first being
        1 as for `placement`: joint k of the curve, read `frame - start` frames in (the game's clock starts at 0 and
        it reads clock + 1 - start). Before its start a track that `wraps` is already in its loop, another waits on
        its first frame; past its length one that `loops` starts again, another stays on its last frame. For a
        texture the value is the index of the picture among the track's own (pictures), cut to a whole number
        (0x4e4263) and kept within them (0x4e43e2); for an offset it is the offset itself."""
        t, n = float(frame - track["start"]), float(track["length"])
        if n == 0:
            return None  # 0x4e415f: a track without length is never applied
        if track["wraps"] and t < 0:
            t = math.fmod(t, n) + n
        elif track["loops"] and t >= n:
            t = math.fmod(t, n)
        v = float(self.values(min(max(t, 0.0), n))[k, 0])
        if "pictures" not in track:
            return v
        return track["pictures"][min(max(int(v), 0), len(track["pictures"]) - 1)] if track["pictures"] else None

    def position(self, frame):
        """0x4daa10: a time in frames to a position in keys (the stream holds one block per four keys)."""
        if self.keys == 1:
            return 0.0
        if self.flags & 0x80:
            p = (frame - self.origin) * self.rate
        else:
            p = (frame - self.start) * (self.keys - 1)
            if self.frames > 1:
                p /= self.frames - 1
        return min(max(p, 0.0), float(self.keys - 1))

    def _pair(self, k):
        return struct.unpack_from(self.e + "2f", self.d, self.pairs_at + 8 * k)

    def _curve6(self, at, pair, i, t):
        """0x4da7a0: a byte key per block and four 6-bit positions between this key and the next block's."""
        d, size, e = self.d, self.block, self.e + "I"
        cur, nxt = struct.unpack_from(e, d, at)[0], struct.unpack_from(e, d, at + size)[0]
        a, b = cur & 0xFF, nxt & 0xFF
        s = lambda w, n: ((w >> 8) >> (6 * n) & 0x3F) / 63
        p = a + (b - a) * s(cur, i)
        if i < 3:
            q = a + (b - a) * s(cur, i + 1)
        else:
            c = struct.unpack_from(e, d, at + 2 * size)[0] & 0xFF
            q = b + (c - b) * s(nxt, 0)
        scale, offset = self._pair(pair)
        if i < 3:  # the game interpolates the position, then the value: the same thing
            return (a + (b - a) * (s(cur, i) + (s(cur, i + 1) - s(cur, i)) * t)) * scale + offset
        return (p + (q - p) * t) * scale + offset

    def _curve7(self, at, pair, i, t):
        """0x4da570: a 16-bit key per block and four 12-bit positions (the fourth in the top bits of the others)."""
        d, size, e = self.d, self.block, self.e
        w = struct.unpack_from(e + "4H", d, at)
        n = struct.unpack_from(e + "2H", d, at + size)
        a, b = w[0], n[0]
        s = [w[1] & 0xFFF, w[2] & 0xFFF, w[3] & 0xFFF, (w[1] >> 12) | (w[2] >> 12) << 4 | (w[3] >> 12) << 8]
        scale, offset = self._pair(pair)
        if i < 3:
            return (a + (b - a) * (s[i] + (s[i + 1] - s[i]) * t) / 4095) * scale + offset
        c = struct.unpack_from(e + "H", d, at + 2 * size)[0]
        p = a + (b - a) * s[3] / 4095
        q = b + (c - b) * (n[1] & 0xFFF) / 4095
        return (p + (q - p) * t) * scale + offset

    def _floats(self, at, i, t):
        """Code 11: a float per key."""
        a = struct.unpack_from(self.e + "f", self.d, at + 4 * i)[0]
        b = struct.unpack_from(self.e + "f", self.d, at + 4 * i + 4 if i < 3 else at + self.block)[0]
        return a + (b - a) * t

    def _step(self, at, i, wide=False):
        """Codes 8 and 10 (0x4dad71, 0x4dad90): a byte per key, the index of a 16-bit value in the table; code 10
        takes two of them as one 32-bit integer. Never blended."""
        a = self.table_at + 2 * self.d[at + i]
        if wide:
            hi, lo = struct.unpack_from(self.e + "hH", self.d, a)
            return hi << 16 | lo
        return struct.unpack_from(self.e + "h", self.d, a)[0]

    def _constant(self, code):
        if self.flags & 0x20:
            return code * self.step + self.minimum
        if self.flags & 0x10:
            return struct.unpack_from(self.e + "f", self.d, ((self.constants_at + 3) & ~3) - 0x40 + 4 * code)[0]
        return struct.unpack_from(self.e + "H", self.d, self.constants_at - 0x20 + 2 * code)[0] * self.step + self.minimum

    def values(self, frame):
        """(joints, channels) floats: every channel of every joint at a frame, in the order of the codes (0x4daac0).
        Every channel takes its bytes of the block whether its group is animated or not."""
        p = self.position(frame)
        key = int(math.floor(p))
        t, i, block = p - key, key & 3, key >> 2
        at = (self.stream_at or 0) + block * self.block  # no stream when every channel is constant
        pair = 0
        out = np.zeros((self.joints, self.channels), np.float64)
        for j in range(self.joints):
            for c in range(self.channels):
                code = int(self.all_codes[j, c]) & self.code_mask
                u = 0.0 if self.stepped[j, c] else t
                if code == 6:
                    v = self._curve6(at, pair, i, u)
                elif code == 7:
                    v = self._curve7(at, pair, i, u)
                elif code in (8, 10):
                    v = self._step(at, i, code == 10)
                elif code == 11:
                    v = self._floats(at, i, u)
                elif code == ZERO:
                    v = 0.0
                elif code == ONE:
                    v = 1.0
                elif code < 14:
                    raise NotImplementedError(f"channel code {code}")
                else:
                    v = self._constant(code)
                if code < 12:
                    at += STREAM_BYTES[code]
                    pair += code in (6, 7)
                out[j, c] = v
        return out

    def pose(self, frame):
        """0x4dc3c0: (joints, 3, 3) floats, the translation, Euler angles and scale of each joint at a frame. A group
        the joint's flags do not mark as animated is left at 0, 0, 0 (scale 1, 1, 1)."""
        v = self.values(frame)
        out = np.zeros((self.joints, 3, 3), np.float32)
        out[:, 2] = 1.0
        for g in range(self.groups):
            on = np.array([bool(f & MASKS[g]) for f in self.joint_flags])
            out[on, g] = v[on, g * 3:g * 3 + 3]
        return out

    def animated(self):
        """(joints, 3) booleans: which groups of each joint the clip drives (the others keep the rest pose)."""
        return np.array([[g < self.groups and bool(f & MASKS[g]) for g in range(3)] for f in self.joint_flags])

    def stats(self):
        import collections
        used = collections.Counter()
        for j in range(self.joints):
            for g in range(self.codes.shape[1]):
                if self.joint_flags[j] & MASKS[g]:
                    for c in self.codes[j, g]:
                        code = int(c) & self.code_mask
                        used[code if code < 16 else "constant"] += 1
        return used


def _axis(axis, angle):
    c, s = math.cos(angle), math.sin(angle)
    m = np.eye(3)
    i, k = ((1, 2), (2, 0), (0, 1))[axis]
    m[i, i] = m[k, k] = c
    m[i, k], m[k, i] = -s, s
    return m


MIRROR = np.diag([1.0, 1.0, -1.0])


def local_matrices(pose, animated, rest):
    """The pose of Clip.pose as one 4x4 matrix per joint, relative to its parent, in the skeleton's own convention
    (row vectors, nu20.skeletons' `rest`). The clip is in the exporter's right-handed space: z is negated and the
    Euler angles, applied x then y then z, are mirrored with it. Found by comparing the idle clip of the horse with
    its rest pose (translations equal to 1 mm, rotations close). A group the clip does not drive keeps the rest pose."""
    out = []
    for j, m in enumerate(rest):
        t, e, s = pose[j]
        local = np.array(m, dtype=np.float64)
        if animated[j, 1] or animated[j, 2]:
            r = (MIRROR @ _axis(2, e[2]) @ _axis(1, e[1]) @ _axis(0, e[0]) @ MIRROR).T if animated[j, 1] else \
                local[:3, :3] / np.linalg.norm(local[:3, :3], axis=1)[:, None]
            local[:3, :3] = r * (np.asarray(s, dtype=np.float64)[:, None] if animated[j, 2] else 1.0)
        if animated[j, 0]:
            local[3, :3] = (t[0], t[1], -t[2])
        out.append(local)
    return out


def inflate(data):
    """A packed clip to its bytes: a 0x24-byte head ("Deflate_v1.0", the inflated size at 0x20), then the stream."""
    import deflate_v1
    if data[4:7] == b"ANI":  # some .pac hold their clips as they are
        return data
    return deflate_v1.inflate(data)


def clips(pac):
    """{name: packed clip} of a character's .pac, in file order."""
    n = struct.unpack_from("<I", pac, 4)[0]
    out = {}
    for k in range(n):
        name_at, at, size = struct.unpack_from("<3I", pac, 24 + k * 28)
        name = pac[name_at:pac.index(b"\0", name_at)].decode("latin-1")
        if name.lower().endswith(".an3"):  # a pack also holds .cbs, .cd, .as and .wav files
            out[name] = pac[at:at + size]
    return out


if __name__ == "__main__":
    import dat
    np.set_printoptions(precision=4, suppress=True, linewidth=150)
    packed = clips(dat.load(sys.argv[2]))
    if sys.argv[1] == "list":
        for name, data in packed.items():
            c = Clip(inflate(data))
            print(f"{name:<40} {c.joints:3d} joints {c.keys:4d} keys {c.frames:4d} frames flags {c.flags:#04x} "
                  f"{dict(c.stats())}")
    elif sys.argv[1] == "dump":
        c = Clip(inflate(packed[sys.argv[3]]))
        print(c.pose(float(sys.argv[4]) if len(sys.argv) > 4 else 0.0))
