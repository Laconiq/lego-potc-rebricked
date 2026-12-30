"""Reader of the game's cutscenes (.cu2). Format notes: docs/cutscenes.md.

A cutscene is one take: a little-endian memory image (pointers absolute, their base at 4) with the names of its
cast, its props and its actors, each with a placement and its own clips, and its cameras with their cuts. A clip is
the animation format of tools/an3.py, which reads it in place (an3.Clip(data, at)): Cutscene.clip gives one, and
its values(frame) every channel of every joint.

    python tools/cu2.py list                      every cutscene: frames, props, actors, cameras, cuts
    python tools/cu2.py show <archive path>       the cast of one, its cameras and its cuts
    python tools/cu2.py table <folder>            cutscenes.tsv, cast.tsv and cameras.tsv, for the extracted folder;
                                                  locators.tsv, actor_rows.tsv and texture_animations.tsv (the other
                                                  blocks of the file); and the lists: flags.tsv, lists.tsv, words.tsv,
                                                  frame_overrides.tsv
    python tools/cu2.py props                     where the game takes the props of the takes it plays from
"""
import math
import struct
import sys
from pathlib import Path

import numpy as np

import guard

RATE = 30.0
# What an entry of the last block is, by the flags of its kind (0x656b20 binds a kind, 0x65ac90 plays an entry): a
# particle effect by its name (0x62e420), a function of a table the game gives the player (0xf67450: none is given),
# a callback (0xf672c0: never set), a plain point, an effect scene of levels/vfx by its name (0x6479d0).
KINDS = {1: "particle", 2: "function", 4: "callback", 8: "point", 0x10: "vfx"}


class Cutscene:
    def __init__(self, data):
        d = self.d = data
        self._clips = {}
        self.version, self.base = struct.unpack_from("<2I", d, 0)
        self.names_at = self._ptr(0x0C)
        self.props = self._cast(self._ptr(0x14), 92, 76, None, 80)
        self.actors = self._cast(self._ptr(0x18), 100, 68, 72, 76)
        self.frames = max([x["frames"] for x in self.props + self.actors] or [0])
        self._cameras(self._ptr(0x10))
        self.locators = self._locators(self._ptr(0x1C))
        self.length = struct.unpack_from("<f", d, 8)[0]  # in frames; its last frame is the u16 at 0x42
        self.second_view = self._second_view(self._ptr(0x10))
        self.rows = self._rows(self._ptr(0x50))
        self.kinds, self.marks = self._marks(self._ptr(0x1C))
        self.texture_animations = self._texture_animations(self._ptr(0x60))

    def _second_view(self, at):
        """The step lists of the second view of the camera block, which no take turns on (`split`): its cuts
        (+0x24), its focus point (+0x2c) and its second focus point (+0x3c). 25 files have the first two, one step
        each (no camera, no point); two have the third."""
        if at is None:
            return {"cuts": [], "focus": [], "focus_b": []}
        return {"cuts": self._steps(self._ptr(at + 0x24)), "focus": self._steps(self._ptr(at + 0x2C)),
                "focus_b": self._steps(self._ptr(at + 0x3C))}

    def _rows(self, at):
        """The table the header points to at 0x50: one row per actor, in the order of the actors, 0x24 bytes (16
        in 1-2tortuga_midtro, an older file without the last three floats). A row: a number from 1 for a body that
        has a face among the actors (0 for every other actor), for a face the number of its body (0 for the others),
        the layers drawn (the bits a root clip of 12 channels animates), and three floats: 0.05 for a face, 1e30
        for none (inferred: half the size of a box around the actor over the take)."""
        if at is None or not self.actors:
            return []
        size = (self.names_at - at) // len(self.actors)
        out = []
        for i in range(len(self.actors)):
            e = at + size * i
            out.append({"number": self.d[e], "face_of": self.d[e + 3], "bytes": bytes(self.d[e + 1:e + 3]),
                        "layers": struct.unpack_from("<I", self.d, e + 8)[0],
                        "size": struct.unpack_from("<3f", self.d, e + 0x18) if size >= 0x24 else None})
        return out

    def _marks(self, at):
        """The last block of the file in full: (kinds, entries). The block is a pointer to the entries, a pointer to
        the kinds, and their two counts as bytes (+8, +9).

        A kind is 12 bytes: the offset of a name, flags (KINDS), and at +6 a u16 the game fills with what it found
        for the name (0xff in the file). An entry is 100 bytes and names its kind in the byte at 0x59:
        - point (the kind without a name, the first of every file): what a view focuses on (`locators`, `focus`);
        - particle: an effect of the particle files (tools/ptl.py), emitted at the entry's place while it is on;
        - vfx: an effect scene of levels/vfx (its name without the number that ends it), shown while it is on.
        An entry: flags (+0x58: 4 = `offset` is added to its place, 8 = on when it has no clip, 0x10 = emitted once,
        0x20 = one emitter kept while on), `amount` (+0x4c, used when it has no clip), `offset` (+0x40) and its clip
        (+0x50): translation, rotation, the amount, on (0 or 1) and, with nine channels, a scale; a point has five
        channels (translation, 1, 0). `target` is the four bytes at 0x5c of a point (1, 1, 2, 3 everywhere) with the
        byte at 0x5b (0): an actor, a joint and three parts for code that turns eyes to the point (0x65a440), which
        needs a function the game never sets (0xf6728c). `word_54` is not read by the code read (5 in 14 entries)."""
        if at is None:
            return [], []
        first, kinds_at = self._ptr(at), self._ptr(at + 4)
        kinds = []
        for i in range(self.d[at + 9] if kinds_at is not None else 0):
            offset, flags = struct.unpack_from("<IB", self.d, kinds_at + 12 * i)
            name = self._name(offset) if offset else ""
            kind = next((v for bit, v in KINDS.items() if flags & bit), "")
            cut = name.rfind("_")
            scene = name[:cut] if kind == "vfx" and cut >= 0 and name[cut + 1:cut + 2].isdigit() else name
            kinds.append({"name": name, "flags": flags, "kind": kind, "looked_up": scene})
        marks = []
        for i in range(self.d[at + 8] if first is not None else 0):
            e = first + 100 * i
            flags, kind = self.d[e + 0x58], self.d[e + 0x59]
            k = kinds[kind] if kind < len(kinds) else {"name": "", "flags": 0, "kind": "", "looked_up": ""}
            marks.append({"kind": k["kind"], "name": k["name"], "looked_up": k["looked_up"], "kind_index": kind,
                          "flags": flags, "once": bool(flags & 0x10), "emitter": bool(flags & 0x20),
                          "on_without_clip": bool(flags & 8),
                          "offset": struct.unpack_from("<3f", self.d, e + 0x40) if flags & 4 else None,
                          "amount": struct.unpack_from("<f", self.d, e + 0x4C)[0],
                          "word_54": struct.unpack_from("<I", self.d, e + 0x54)[0],
                          "target": bytes(self.d[e + 0x5B:e + 0x60]), "clip": self._ptr(e + 0x50)})
        return kinds, marks

    def effect(self, i, frame):
        """(on, amount, scale) of entry i of the last block at a frame, as the game reads them for a particle effect
        or an effect scene (0x656520, 0x656450): from the clip, its eighth channel rounded, its seventh and its ninth
        (1 without one); without a clip, bit 3 of the flags, the entry's own amount and 1. The game then plays
        nothing unless the amount is above 0.1 (0x656ce0, 0x656fa0); a particle amount below zero counts as that many
        times a number of the effect itself (the s16 at 0x12 of its record), an effect scene takes it without its
        sign. A particle entry emits that amount each frame, or once (`once`), or keeps one emitter (`emitter`)."""
        x = self.marks[i]
        if x["clip"] is None:
            return x["on_without_clip"], x["amount"], 1.0
        clip = self.clip(x["clip"])
        v = clip.values(frame)[0]
        if clip.channels < 8:  # the game reads four channels as translation and on; five is a point, never played
            return bool(round(float(v[3]))), None, 1.0
        return bool(round(float(v[7]))), float(v[6]), float(v[8]) if clip.channels > 8 else 1.0

    def _texture_animations(self, at):
        """The block the header points to at 0x60 (59 files): texture animations the take plays on its set, in the
        layout a scene keeps them in memory (tools/nu20.py texture_animations, version 4). The block is a u16
        version, a u16 count and a pointer to entries of 0x44 bytes: a hash (+0), a count of tracks (+0x18), the
        tracks (+0x1c, 12 bytes each: a value, s16 start and length in frames, playing, bit 0 loops and bit 1 wraps,
        changed, the target) and a clip of one joint per track (+0x20). When the take is bound to a scene the game
        pairs each entry with the entry of the same hash of that scene (0x6571d0) and each frame runs the scene's own
        update on them at the take's frame (0x65cf3a, 0x4e40a0)."""
        if at is None:
            return []
        version, count = struct.unpack_from("<2H", self.d, at)
        first = self._ptr(at + 4)
        out = []
        for i in range(count if version >= 4 and first is not None else 0):
            e = first + 0x44 * i
            tracks_at = self._ptr(e + 0x1C)
            tracks = []
            for j in range(struct.unpack_from("<H", self.d, e + 0x18)[0] if tracks_at is not None else 0):
                value, start, length, playing, bits, changed, target = struct.unpack_from(
                    "<f2h4B", self.d, tracks_at + 12 * j)
                tracks.append({"value": value, "start": start, "length": length, "playing": bool(playing),
                               "loops": bool(bits & 1), "wraps": bool(bits & 2), "changed": changed,
                               "target": target})
            out.append({"hash": struct.unpack_from("<I", self.d, e)[0],
                        "id": struct.unpack_from("<H", self.d, e + 4)[0], "tracks": tracks,
                        "clip": self._ptr(e + 0x20)})
        return out

    def planes(self, k, script=None):
        """(near, far) the game draws camera k with (0x7fcd0a to 0x7fd1cd), None where it keeps the level's own.
        Near: the camera's (+0x58) when above zero; else the list's `nearclip`, then `global_nearclip`, both cut to
        a whole number (0x6dae50), so every value the lists give (0.001 to 0.1) counts as none. Far: the camera's
        (+0x5c) when above zero; else the list's `farclip` when above zero, else `global_farclip` (1000)."""
        cam = self.cameras[k]
        near = cam["near"] if cam["near"] > 0 else None
        if near is None:
            near = float(int(list_number(script or {}, "nearclip") or 0.1)) or None
        far = cam["far"] if cam["far"] > 0 else None
        if far is None:
            far = float(int(list_number(script or {}, "farclip") or 0)) or 1000.0
        return near, far

    def _cameras(self, at):
        """The camera block: a count, the cameras (0x80 bytes: a matrix, whether a clip moves it and as which joint,
        the lens), a clip that moves them (one joint per moving camera), a clip of their lens values (7 channels, the
        focal length first, the f-stop third), the picture's proportions, and one set of step lists per view (two
        views, the second one empty in every file): the cuts, the frames at which the view changes and to which
        camera, and the two points the view focuses on, indices of `locators` (0xff: none). A take that follows
        another keeps its cuts, at frames below zero. `split` is the clip that turns the second view on."""
        self.cameras, self.cuts, self.camera_move, self.camera_lens, self.aspect = [], [], None, None, 0.0
        self.focus, self.focus_b, self.split, self.views = [], [], None, 0
        if at is None:
            return
        count = struct.unpack_from("<I", self.d, at)[0]
        first = self._ptr(at + 4)
        for i in range(count if first is not None else 0):
            e = first + 0x80 * i
            moves, number, joint = self.d[e + 0x40:e + 0x43]
            focal, f_stop, width, height = struct.unpack_from("<4f", self.d, e + 0x44)
            near, far = struct.unpack_from("<2f", self.d, e + 0x58)
            self.cameras.append({"matrix": np.frombuffer(self.d, "<f4", 16, e).reshape(4, 4).astype("f8"),
                                 "joint": joint if moves else None, "number": number,
                                 "focal": focal, "aperture": (width, height), "f_stop": f_stop,
                                 "fit": self.d[e + 0x54], "near": near, "far": far})
        self.camera_move, self.camera_lens = self._ptr(at + 8), self._ptr(at + 0x18)
        self.aspect = struct.unpack_from("<f", self.d, at + 0x1c)[0]
        self.cuts = self._steps(self._ptr(at + 0x20))
        self.focus, self.focus_b = self._steps(self._ptr(at + 0x28)), self._steps(self._ptr(at + 0x38))
        self.split, self.views = self._ptr(at + 0x30), self.d[at + 0x4A]

    def _locators(self, at):
        """The last block of the file: the points a view can focus on. An entry is 100 bytes: a matrix, a clip at
        0x50 that moves it."""
        if at is None or self._ptr(at) is None:
            return []
        first = self._ptr(at)
        return [{"matrix": np.frombuffer(self.d, "<f4", 16, first + 100 * i).reshape(4, 4).astype("f8"),
                 "clip": self._ptr(first + 100 * i + 0x50)} for i in range(self.d[at + 8])]

    def locator(self, i, frame):
        """The place of a locator at a frame, in the game's space: the translation of its clip, counted from the
        place of its entry (0x656170)."""
        x = self.locators[i]
        p = x["matrix"][3, :3].copy()
        if x["clip"] is not None:
            v = self.clip(x["clip"]).values(frame)[0]
            p += (v[0], v[1], -v[2])
        return p

    def film(self, k):
        """The width in mm of the film camera k shows from left to right (0x92cd80); the height is that width over
        the proportions of the window. It is the width of the film for a camera whose fit is 0 or 1, the height of
        the film times the proportions of the file for 2 or 3: in a 16/9 window a 16/9 file then shows the whole
        height of its film (checked in game). The film back is in inches."""
        cam = self.cameras[k]
        return (cam["aperture"][1] * self.aspect if cam["fit"] > 1 else cam["aperture"][0]) * 25.4

    def lens(self, k, frame):
        """(focal length in mm, f-stop, distance of the focus) of camera k at a frame, as the game draws them
        (0x659520, 0x7f99f0). The distance is that of the first focus point of the frame, along the view; None
        without one, and the game then draws no blur (it sets the f-stop to 64). An f-stop under 0.1 is no blur
        either."""
        cam = self.cameras[k]
        m, focal = self.view(k, frame)
        f_stop = cam["f_stop"]
        if cam["joint"] is not None and self.camera_move is not None and self.camera_lens is not None:
            f_stop = self.clip(self.camera_lens).values(frame)[cam["joint"]][2]
        i = self.step(self.focus, frame, 0xFF)
        if i >= len(self.locators) or self.locators[i]["clip"] is None:
            return focal or 35.0, 64.0, None
        return focal or 35.0, f_stop, float((self.locator(i, frame) - m[3, :3]) @ m[2, :3])

    def clip(self, at):
        """The clip at an offset (an entry's root or clip "at", camera_move, camera_lens), read by tools/an3.py."""
        import an3
        if at is None:
            return None
        if at not in self._clips:
            self._clips[at] = an3.Clip(self.d, at)
        return self._clips[at]

    def shapes(self, entry):
        """The blend shape animation of an actor (tools/cbs.py Shapes): of a face, 19 targets; of a body, its two
        hands. None when it has none."""
        import cbs
        return None if entry.get("shapes_at") is None else cbs.Shapes(self.d, entry["shapes_at"], self.base)

    @staticmethod
    def matrix(v):
        """Nine channels of a clip (translation, Euler angles, scale; six: no scale) as a matrix of the game: row
        vectors, like the placements. The clip is in the exporter's space (tools/an3.py local_matrices)."""
        import an3
        m = np.eye(4)
        m[:3, :3] = (an3.MIRROR @ an3._axis(2, v[5]) @ an3._axis(1, v[4]) @ an3._axis(0, v[3]) @ an3.MIRROR).T
        if len(v) >= 9:
            m[:3, :3] *= np.asarray(v[6:9], dtype=np.float64)[:, None]
        m[3, :3] = v[0], v[1], -v[2]
        return m

    @staticmethod
    def placement(clip, v, prop=None):
        """The matrix of the object a one-joint clip moves, from its channels: 9, 10 or 11 channels have a scale;
        6, 7, 12 and 13 have none. An actor's root clip holds its place in the level. A prop's clip counts its
        translation from the place of its entry (0x6573c0 adds the last row of the entry's matrix): give the entry
        as `prop`."""
        m = Cutscene.matrix(v[:9] if clip.channels in (9, 10, 11) else v[:6])
        if prop is not None:
            m[3, :3] += prop["matrix"][3, :3]
        return m

    @staticmethod
    def shown(clip, v, frame=None, body=None):
        """Whether the object a one-joint clip moves is drawn at a frame. Its clip says so in the channel after its
        placement (the seventh without scale, the tenth with; 1 when it has none), and a clip only lasts from its
        origin to its last frame: the same character comes back as another entry for its next stretch. An actor
        lasts as long as its body clip."""
        at = 9 if clip.channels in (9, 10, 11) else 6
        if clip.channels > at and not v[at] > 0:
            return False
        span = body or clip
        return frame is None or span.keys == 1 or span.origin <= frame <= max(span.last_frame, span.origin + span.keys - 1)

    def drawn(self, entry, frame):
        """Whether a prop is drawn at a frame by its own step list (an egg only while it breaks, a hat until it
        is on a head); a prop without a list always is."""
        return bool(self.step(entry.get("switch") or [], frame, 1))

    @staticmethod
    def layers(clip, v):
        """The layers of the character drawn, one bit each (-1: all), for a root clip of 12 or 13 channels; None
        otherwise."""
        return int(v[11]) if clip.channels >= 12 else None

    def camera(self, frame):
        """The index of the camera that films a frame: the last cut of the list that is not after it."""
        return self.step(self.cuts, frame, 0 if self.cameras else None)

    def view(self, k, frame):
        """(matrix, focal length in mm) of camera k at a frame. The matrix is in the game's space, row vectors, like
        the placements of the cast."""
        cam = self.cameras[k]
        m, focal = cam["matrix"].copy(), cam["focal"]
        if cam["joint"] is not None and self.camera_move is not None:
            m = self.matrix(self.clip(self.camera_move).values(frame)[cam["joint"]][:6])
            if self.camera_lens is not None:
                focal = self.clip(self.camera_lens).values(frame)[cam["joint"]][0]
        return m, focal

    def _steps(self, at):
        """A step list: u16 count, u16 last frame, a pointer to the frames (f32) and one to a byte each: the value
        from that frame on. The cuts are one (the camera), a prop has one (drawn or not)."""
        if at is None:
            return []
        n = struct.unpack_from("<H", self.d, at)[0]
        frames, values = self._ptr(at + 4), self._ptr(at + 8)
        return list(zip(struct.unpack_from(f"<{n}f", self.d, frames), self.d[values:values + n]))

    @staticmethod
    def step(steps, frame, default=None):
        """The value of a step list at a frame: that of the last step of the list that is not after it."""
        live = [v for f, v in steps if f <= frame] or [v for f, v in steps[:1]]
        return live[-1] if live else default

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
                    "shapes": size == 100 and self._ptr(e + shapes) is not None,
                    "shapes_at": self._ptr(e + shapes) if size == 100 else None,
                    "switch": self._steps(self._ptr(e + shapes)) if size == 92 else []}
            item["frames"] = max([c["frames"] for c in (item["root"], item["clip"]) if c] or [0])
            out.append(item)
        return out


def paths():
    import dat
    return sorted(k for k in dat.A if k.endswith(".cu2"))


def scripts():
    """What the game's lists (cut/<film>/<level>.txt) say of each cutscene they play, by the archive path of its
    file: {"level": the set it plays in, "commonobject": its prop scenes, "next_playcutscene", "name_tag",
    "trackbank", ...}, every value a list. A cutscene no list names is never played."""
    import dat
    out = {}
    for p in sorted(dat.A):
        if not (p.startswith("cut/") and p.endswith(".txt")):
            continue
        cur = None
        for line in dat.load(p).decode("latin-1").splitlines():
            words = line.split("//")[0].split(None, 1)
            if not words:
                continue
            key, value = words[0].lower(), words[1].strip().strip('"') if len(words) > 1 else ""
            if key == "cutscene_start":
                cur = {}
            elif key == "cutscene_end" and cur is not None:
                folder = cur["dir"][0].lower().replace("\\", "/")
                out[f"cut/{folder}/{cur['file'][0].lower()}_pc.cu2"] = cur
                cur = None
            elif cur is not None:
                cur.setdefault(key, []).append(value)
    return out


def list_number(script, word):
    """The number a `nearclip` or `farclip` line of a list gives on PC, or None: the line counts when nothing
    follows the number or when `nxg` does (0x6b6ee0, 0x6b6f30); the last line that counts wins. A number the list
    writes between angle brackets is left out: how the game reads it is not known."""
    out = None
    for value in script.get(word, []):
        words = value.replace('"', " ").split()
        if not words or (len(words) > 1 and words[1].lower() != "nxg"):
            continue
        try:
            out = float(words[0])
        except ValueError:
            pass
    return out


def fades(script, frames):
    """The fades a list asks for: (first frame, last frame, "in" or "out", (r, g, b), circular). `fade_at_start`
    and `fade_at_end` take a duration in seconds (0.6 without one, 0x748fd0 and 0x7490f0), then `circular` (an
    iris) or `rgb` and a colour; `fade_screen a b c d` fades out from frame a to b and in from c to d (0x748e30).
    The colour is black unless the line gives one."""
    out = []
    for key in ("fade_at_start", "fade_at_end"):
        for value in script.get(key, []):
            words, seconds, colour, circular = value.replace('"', " ").split(), 0.6, (0, 0, 0), False
            while words:
                word = words.pop(0).lower()
                if word == "circular":
                    circular = True
                elif word == "rgb":
                    colour, words = tuple(int(float(x)) for x in words[:3]), words[3:]
                else:
                    try:
                        seconds = float(word)
                    except ValueError:
                        pass
            n = seconds * RATE
            out.append((0.0, n, "in", colour, circular) if key == "fade_at_start"
                       else (frames - n, float(frames), "out", colour, circular))
    for value in script.get("fade_screen", []):
        try:
            a, b, c, d = (float(x) for x in value.split()[:4])
        except ValueError:
            continue  # fewer than four frames: the game drops the line
        out += [(a, b, "out", (0, 0, 0), False), (c, d, "in", (0, 0, 0), False)]
    return sorted(out)


# The words the game knows in a cutscene list, in the order of its table (0xe0cda0: name, function), each with its
# function and what that function does with the line. A field is one of the block's record (0xcc bytes, 0xf6d09c
# while its block is read); "" where the function was not read.
WORDS = (
    ("cutscene_start", 0x77ad20, "a new record: fpsec 30, no level, no next level, flags +0xca = 0x30"),
    ("cutscene_end", 0x7487f0, "the record joins the game's list and takes its number (+0x16)"),
    ("path", 0x6b6cd0, "+0x0c name: the folder under cut/"), ("dir", 0x6b6cd0, "+0x0c name: the folder under cut/"),
    ("name", 0x6b6d00, "+0x08 name: the file, without _pc.cu2"),
    ("file", 0x6b6d00, "+0x08 name: the file, without _pc.cu2"),
    ("level", 0x6b6d30, "+0x10 u16 level number; also +0x24 while no next_playlevel was given"),
    ("can_be_gizcutscene", 0x6b6e50, "+0xc9 bits 0 and 1"), ("trackbank", 0x6db050, "+0xb8 the track bank found"),
    ("movie", 0x6b7030, "+0x12 u8 a number found by name (0x85c670)"),
    ("common_object", 0x715de0, "one more prop scene, CommonObjects\\<name>.gsc"),
    ("commonobject", 0x715de0, "one more prop scene, CommonObjects\\<name>.gsc"),
    ("allowed_in_freeplay", 0x6b7060, "+0xca bit 2"), ("play_once", 0x6b7070, "+0xca bit 3"),
    ("play_always_in_area", 0x6b7080, "+0xca bit 4 cleared"),
    ("disable_rigid_postrender", 0x6b7090, "+0xca bit 5 cleared"),
    ("disable_rigid_callbacks", 0x6b7090, "+0xca bit 5 cleared"),
    ("name_tag", 0x6b70a0, "+0x18 a text by its label"), ("tag_name", 0x6b70a0, "+0x18 a text by its label"),
    ("fpsec", 0x6db090, "+0x14 u16 frames per second, rounded"), ("in_game", 0x6b6fc0, "+0xc9 bit 0"),
    ("level_intro", 0x6b6fd0, "+0xca bit 1"), ("looping", 0x6b6fe0, "+0xc9 bit 3"),
    ("titles_cutscene", 0x6b6ff0, "+0xc9 bits 4 and 5, +0xca bit 4 cleared"),
    ("disable_borders", 0x6b7020, "+0xc9 bit 5"), ("next_playlevel", 0x6b6d80, "+0x24 u16 level number"),
    ("next_playcutscene", 0x6b6dc0, "+0x20 name"), ("dynamicload_cutscenesequence", 0x6b6df0, "+0x2c name"),
    ("arrival_door", 0x6b6e20, "+0x28 name"), ("play_sfx", 0x749220, ""),
    ("lsv_scale", 0x6b6f70, "+0x38 f32, 0 when not above a threshold"),
    ("camera_blur_exposure", 0x6b6e80, "+0x3c f32"), ("character_blur_exposure", 0x6b6ea0, "+0x40 f32"),
    ("stop_debris", 0x6b6e60, "+0x44 f32"), ("disable_debris", 0x715d50, ""),
    ("fade_screen", 0x748e30, "two fades, out then in"), ("fadescreen", 0x748e30, "two fades, out then in"),
    ("fade_at_start", 0x748fd0, "a fade in"), ("fade_at_end", 0x7490f0, "a fade out"),
    ("subtitle", 0x749430, "a text on screen: text or text_char, colour, align, start_time, end_time, pos"),
    ("cutsceneplayerobj", 0x748840, ""), ("cutsceneplayer_obj", 0x748840, ""),
    ("dont_draw_special", 0x748d60, "a name added to the list at +0xa8"),
    ("dont_draw_gizmo", 0x748bb0, "a name added to the list at +0x84"),
    ("dont_draw_gizmo_type", 0x748c80, "a bit per gizmo type (0x6cda10 finds it by name) at +0xb4"),
    ("dont_draw_any_gizmos", 0x7489a0, "+0xc9 bit 6; after `except` names for the list at +0x90, after "
                                       "`except_instancesof` names for the list at +0x9c"),
    ("dont_draw_any_ropes", 0x6b6ec0, "+0xc9 bit 7"), ("draw_krawlies", 0x6b6ed0, "+0xca bit 0"),
    ("nearclip", 0x6b6ee0, "+0x30 f32, unless a word other than nxg follows"),
    ("farclip", 0x6b6f30, "+0x34 u16, unless a word other than nxg follows"),
    ("txt_file", 0x6db0e0, "outside a block: reads that list; force_gizcutscenes sets +0xc9 bit 1 of its blocks"),
    ("rigid_callbacks_start", 0x749ac0, ""),
    ("global_nearclip", 0x6db1c0, "f32 at +0xa8 of the cutscene player"),
    ("global_farclip", 0x6db1e0, "u16 at +0xac of the cutscene player"), ("enable_auto_dump", 0x7e5ed0, ""),
)
MAIN, OVERRIDES = "cut/cutscenes_main.txt", "cut/frateoverrides.txt"


def lines():
    """Every line of the text files under cut/ that is not a comment, as (list, line number, cutscene, word, value):
    the cutscene is the archive path of the .cu2 its block names, "" outside a block. The value is what follows the
    word, without the quotes when it is one quoted name. cut/frateoverrides.txt is not a list: overrides()."""
    import dat
    for p in sorted(dat.A):
        if not (p.startswith("cut/") and p.endswith(".txt")) or p == OVERRIDES:
            continue
        block = None
        for n, line in enumerate(dat.load(p).decode("latin-1").splitlines(), 1):
            words = line.split("//")[0].split(None, 1)
            if not words or words[0].startswith(";"):
                continue
            key, value = words[0].lower(), " ".join(words[1].split()) if len(words) > 1 else ""
            if value.count('"') == 2 and value[0] == value[-1] == '"':
                value = value[1:-1]
            if key == "cutscene_start":
                block = []
            elif key == "cutscene_end" and block is not None:
                named = {k: v for _, k, v in block}
                folder = named.get("dir", "").lower().replace(chr(92), "/")
                path = f"cut/{folder}/{named.get('file', '').lower()}_pc.cu2"
                yield from ((p, m, path, k, v) for m, k, v in block)
                block = None
            elif block is not None:
                block.append((n, key, value))
            else:
                yield p, n, "", key, value


def overrides():
    """The rows of cut/frateoverrides.txt, a file the game does not open (docs/cutscenes.md): (line number, cutscene,
    "char" or "rigid", name, setting). A `cutscene` line names the take the next lines are for; # starts a comment."""
    import dat
    cutscene = ""
    for n, line in enumerate(dat.load(OVERRIDES).decode("latin-1").splitlines(), 1):
        words = line.split("#")[0].split()
        if len(words) >= 2 and words[0].lower() == "cutscene":
            cutscene = words[1]
        elif len(words) >= 2 and words[0].lower() in ("char", "rigid"):
            yield n, cutscene, words[0].lower(), words[1], " ".join(words[2:])


def list_tables(out):
    """flags.tsv (every line of a block of the lists), lists.tsv (every line outside a block: the list of the lists
    and its two settings), words.tsv (the words the game knows, with the lines that use each) and
    frame_overrides.tsv. Returns their row counts and the words used that the game does not know."""
    import collections
    import dat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    known, used, blocks = {w for w, _, _ in WORDS}, collections.Counter(), collections.Counter()
    flags, lists = ["cutscene\tlist\tline\tword\tvalue\tknown"], ["list\tline\tword\tvalue\toption\tblocks\tknown"]
    rows = list(lines())
    for p, n, cutscene, key, value in rows:
        used[key] += 1
        if cutscene and key == "file":
            blocks[p] += 1
    for p, n, cutscene, key, value in rows:
        if cutscene:
            flags.append(f"{cutscene}\t{p}\t{n}\t{key}\t{value}\t{int(key in known)}")
            continue
        name, _, option = value.replace('"', " ").strip().partition(" ")
        count = ""
        if key == "txt_file":
            name = name.lower().replace("\\", "/")
            count = blocks[name] if name in dat.A else "no file"
        lists.append(f"{p}\t{n}\t{key}\t{name}\t{option.strip()}\t{count}\t{int(key in known)}")
    words = ["word\tfunction\tdoes\tlines"] + [f"{w}\t{at:#x}\t{does}\t{used[w]}" for w, at, does in WORDS]
    takes = {k.rsplit("/", 1)[-1][:-len("_pc.cu2")] for k in paths()}
    frames = ["line\tcutscene\tkind\tname\tsetting\tcutscene_file"] + [
        f"{n}\t{c}\t{kind}\t{name}\t{setting}\t{int(c.lower() in takes)}" for n, c, kind, name, setting in overrides()]
    for name, table in (("flags", flags), ("lists", lists), ("words", words), ("frame_overrides", frames)):
        (out / f"{name}.tsv").write_text("\n".join(table) + "\n", encoding="utf-8")
    return len(flags) - 1, len(lists) - 1, len(words) - 1, len(frames) - 1, sorted(set(used) - known)


def levels():
    """The rows of levels/levels.txt by the name of their file, lower case: {"dir": [...], "common_dir": [...], ...}."""
    import dat
    out, cur = {}, None
    for line in dat.load("levels/levels.txt").decode("latin-1").splitlines():
        words = line.split("//")[0].split(None, 1)
        if not words:
            continue
        key, value = words[0].lower(), words[1].strip().strip('"') if len(words) > 1 else ""
        if key == "level_start":
            cur = {}
        elif key == "level_end" and cur is not None:
            if "file" in cur:
                out[cur["file"][0].lower()] = cur
            cur = None
        elif cur is not None:
            cur.setdefault(key, []).append(value)
    return out


_objects, _levels = {}, []
BUILDER_DEFAULT, THINGS = "levels/builder/builderdefault/builderdefault_nxg.gsc", "stuff/things_nxg.gsc"


def scene_objects(scene):
    """The names, lower case, of the objects of a scene that a prop can be bound to (its "specials")."""
    if scene not in _objects:
        import dat
        import nu20
        try:
            data = dat.load(scene)
            name = nu20.names(data)
            _objects[scene] = [name(o).lower() for o, _ in nu20.special_draws(nu20.display(data))]
        except (ValueError, KeyError, IndexError):
            _objects[scene] = []
    return _objects[scene]


def prop_scenes(script):
    """The scenes the game searches for the props of a take, in its order (0x6daf70), as (kind, archive path): the
    set and the common scene of its level, BuilderDefault, stuff/things, the other builder scenes, and last the prop
    scenes of the take's own list. The first scene that has an object of the prop's name gives it; a prop no scene
    has is not drawn. The other scenes of the set's folder come last: the game has one more scene of the level that
    is not identified."""
    import dat
    if not _levels:
        _levels.append(levels())
    scene = lambda folder, file: f"levels/{folder.lower().replace(chr(92), '/')}/{file.lower()}_nxg.gsc"
    out = []
    for name in script.get("level", []):
        row = _levels[0].get(name.lower())
        if row is None:
            continue
        out.append(("set", scene(row["dir"][0], row["file"][0])))
        if "common_dir" in row and "common_file" in row:
            out.append(("level", scene(row["common_dir"][0], row["common_file"][0])))
    sets = [path for _, path in out]
    out += [("builder", BUILDER_DEFAULT), ("things", THINGS)]
    out += [("builder", p) for p in sorted(dat.A) if p.startswith("levels/builder/") and p.endswith("_nxg.gsc")]
    out += [("list", f"commonobjects/{x.lower()}_nxg.gsc") for x in script.get("commonobject", [])]
    out += [("level", p) for p in sorted(dat.A) for s in sets[:1]
            if p.startswith(s.rsplit("/", 1)[0] + "/") and p.endswith("_nxg.gsc")]
    seen = set()
    return [(k, p) for k, p in out if p in dat.A and not (p in seen or seen.add(p))]


def prop_sources(c, script):
    """{prop name, lower case: (kind, scene)} for the props of a take that the game finds a model for."""
    wanted, out = {x["name"].lower() for x in c.props}, {}
    for kind, path in prop_scenes(script):
        for name in wanted.intersection(scene_objects(path)) if len(out) < len(wanted) else ():
            out.setdefault(name, (kind, path))
    return out


def everywhere():
    """{object name, lower case: the first scene of the archives that has it}, to say why a prop has no model."""
    import dat
    out = {}
    for path in sorted(p for p in dat.A if p.endswith("_nxg.gsc")):
        for name in scene_objects(path):
            out.setdefault(name, path)
    return out


def table(out):
    import dat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    scenes = ["cutscene\tframes\tseconds\tprops\tactors\tcameras\tcuts\tplayed\tlevel\tnext\tname_tag\ttrack_bank"
              "\tprop_scenes\tlength\tpoints\tparticles\tvfx\ttexture_animations"]
    played = scripts()
    cast = ["cutscene\tkind\tname\tx\ty\tz\tjoints\tkeys\tframes\tface_animation\tdrawn\tmodel"]
    anywhere = everywhere()
    views = ["cutscene\tframe\tcamera\tmoves\tx\ty\tz\tlook_x\tlook_y\tlook_z\tfocal_mm\tvertical_fov\tfit\tf_stop"
             "\tfocus\tfocus_distance\tnear\tfar\tsecond_focus\texporter_focus\tstrength\tnear_drawn\tfar_drawn"]
    for k in paths():
        c = Cutscene(dat.load(k))
        scenes.append(f"{k}\t{c.frames}\t{c.frames / RATE:.1f}\t{len(c.props)}\t{len(c.actors)}\t{len(c.cameras)}"
                      f"\t{len(c.cuts)}\t{int(k in played)}\t" + "\t".join(
                          ",".join(played.get(k, {}).get(key, [])) for key in
                          ("level", "next_playcutscene", "name_tag", "trackbank", "commonobject"))
                      + f"\t{c.length:g}\t" + "\t".join(str(sum(x["kind"] == kind for x in c.marks))
                                                         for kind in ("point", "particle", "vfx"))
                      + f"\t{len(c.texture_animations)}")
        for frame, camera in c.cuts:
            if camera >= len(c.cameras):
                continue
            m, _ = c.view(camera, max(frame, 0.0))
            cam = c.cameras[camera]
            focal, f_stop, distance = c.lens(camera, max(frame, 0.0))
            fov = math.degrees(2 * math.atan(c.film(camera) * 9 / 16 / 2 / focal))  # in a 16/9 window
            focus = c.step(c.focus, max(frame, 0.0), 0xFF)
            views.append(f"{k}\t{frame:g}\t{camera}\t{int(cam['joint'] is not None)}\t"
                         + "\t".join(f"{x:.3f}" for x in (*m[3, :3], *m[2, :3])) + f"\t{focal:g}\t{fov:.1f}"
                         f"\t{cam['fit']}\t{f_stop:g}\t" + ("" if distance is None else f"{focus}\t{distance:.3f}")
                         + ("\t" if distance is None else "") + f"\t{cam['near']:g}\t{cam['far']:g}"
                         + "\t" + "\t".join(_cut_extras(c, camera, max(frame, 0.0), played.get(k))))
        sources = prop_sources(c, played[k]) if k in played else {}
        for kind, items in (("prop", c.props), ("actor", c.actors)):
            for x in items:
                clip = x["clip"] or x["root"] or {"joints": 0, "keys": 0}
                p = x["matrix"][3, :3]
                # the scene the game takes a prop from; without one, "-" and the scene that has the name, if any
                model = ""
                if kind == "prop" and k in played:
                    model = sources.get(x["name"].lower(), ("", "-" + anywhere.get(x["name"].lower(), "")))[1]
                cast.append(f"{k}\t{kind}\t{x['name']}\t{p[0]:.3f}\t{p[1]:.3f}\t{p[2]:.3f}\t{clip['joints']}\t"
                            f"{clip['keys']}\t{x['frames']}\t{int(x['shapes'])}\t"
                            + " ".join(f"{f:g}:{v}" for f, v in x["switch"]) + f"\t{model}")
    (out / "cutscenes.tsv").write_text("\n".join(scenes) + "\n", encoding="utf-8")
    (out / "cast.tsv").write_text("\n".join(cast) + "\n", encoding="utf-8")
    (out / "cameras.tsv").write_text("\n".join(views) + "\n", encoding="utf-8")
    return len(scenes) - 1, len(cast) - 1, len(views) - 1


def _cut_extras(c, camera, frame, script):
    """The last columns of cameras.tsv for a cut: the second focus point, the two lens channels nothing was read
    from (the second, which the game skips, and the last, a strength), and the planes the game draws with (blank:
    the level's own)."""
    second = c.step(c.focus_b, frame, 0xFF)
    cam = c.cameras[camera]
    lens = ("", "")
    if cam["joint"] is not None and c.camera_move is not None and c.camera_lens is not None:
        v = c.clip(c.camera_lens).values(frame)[cam["joint"]]
        lens = (f"{v[1]:g}", f"{v[6]:g}")
    near, far = c.planes(camera, script)
    return ("" if second >= len(c.marks) or not c.focus_b else str(second), *lens,
            "" if near is None else f"{near:g}", "" if far is None else f"{far:g}")


def block_tables(out):
    """locators.tsv (every entry of the last block: the points a view focuses on, the particle effects and the
    effect scenes of the take), actor_rows.tsv (the row of each actor in the table at 0x50 of the header) and
    texture_animations.tsv (a row per track of the block at 0x60). Returns their row counts."""
    import dat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    marks = ["cutscene\tindex\tkind\tname\tlooked_up\tflags\tplays\tx\ty\tz\tchannels\tkeys\tfirst_frame"
             "\tlast_frame\tamount\tamount_max\tscale\tfirst_on\tlast_on\tframes_on\tfocus_steps\toffset\tword_54"]
    rows = ["cutscene\tindex\tname\tnumber\tface_of\tlayers\tsize_x\tsize_y\tsize_z"]
    tracks = ["cutscene\tentry\thash\ttrack\ttarget\tstart\tlength\tplaying\tloops\twraps\tkeys"]
    # a track's target, as tools/nu20.py TEXTURE_TARGETS: the picture of a texture slot, or the u or v offset of a layer
    targets = {**{n: f"picture{n}" for n in range(1, 11)}, **{n: f"u{n - 11}" for n in range(11, 15)},
               **{n: f"v{n - 15}" for n in range(15, 19)}}
    for k in paths():
        c = Cutscene(dat.load(k))
        named = [v for _, v in c.focus + c.focus_b + c.second_view["focus"] + c.second_view["focus_b"]]
        for i, x in enumerate(c.marks):
            clip = c.clip(x["clip"])
            first = clip.origin if clip else 0.0
            p = c.locator(i, first)
            on, amount, scale = c.effect(i, first)
            played, most = [], amount
            if clip is not None and x["kind"] != "point":
                # on: its switch, and an amount the game plays (above 0.1; below zero is a multiple, also played)
                for frame in range(int(clip.origin), int(max(clip.last_frame, clip.origin + clip.keys - 1)) + 1):
                    a, b, _ = c.effect(i, frame)
                    most = max(most, b)
                    if a and (b < 0 or b > 0.1):
                        played.append(frame)
            elif clip is None and on and (amount < 0 or amount > 0.1):
                played = [0, c.frames]
            plays = "" if x["kind"] != "particle" else "once" if x["once"] else "emitter" if x["emitter"] else "rate"
            marks.append(
                f"{k}\t{i}\t{x['kind']}\t{x['name']}\t{x['looked_up']}\t{x['flags']:#x}\t{plays}\t"
                + "\t".join(f"{v:.3f}" for v in p) + "\t"
                + ("\t\t\t" if clip is None else f"{clip.channels}\t{clip.keys}\t{clip.origin:g}\t{clip.last_frame}")
                + ("\t\t\t\t\t\t" if x["kind"] == "point" else
                   f"\t{amount:g}\t{most:g}\t{scale:g}\t" + ("\t\t0" if not played else
                                                            f"{played[0]}\t{played[-1]}\t"
                                                            + str(len(played) if clip is not None else "")))
                + f"\t{named.count(i) if x['kind'] == 'point' else ''}\t"
                + ("" if x["offset"] is None else " ".join(f"{v:g}" for v in x["offset"])) + f"\t{x['word_54']}")
        for i, (actor, row) in enumerate(zip(c.actors, c.rows)):
            size = ("", "", "") if row["size"] is None else (f"{v:g}" for v in row["size"])
            rows.append(f"{k}\t{i}\t{actor['name']}\t{row['number']}\t{row['face_of']}\t{row['layers']:#x}\t"
                        + "\t".join(size))
        for i, entry in enumerate(c.texture_animations):
            clip = c.clip(entry["clip"])
            for j, t in enumerate(entry["tracks"]):
                tracks.append(f"{k}\t{i}\t{entry['hash']:#010x}\t{j}\t{targets.get(t['target'], t['target'])}\t"
                              f"{t['start']}\t{t['length']}\t{int(t['playing'])}\t{int(t['loops'])}\t"
                              f"{int(t['wraps'])}\t{clip.keys if clip else ''}")
    for name, table in (("locators", marks), ("actor_rows", rows), ("texture_animations", tracks)):
        (out / f"{name}.tsv").write_text("\n".join(table) + "\n", encoding="utf-8")
    return len(marks) - 1, len(rows) - 1, len(tracks) - 1


if __name__ == "__main__":
    guard.limit()
    import dat
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for k in paths():
            c = Cutscene(dat.load(k))
            print(f"{c.frames:5d} frames {len(c.props):3d} props {len(c.actors):3d} actors {len(c.cameras):3d} cameras "
                  f"{len(c.cuts):3d} cuts  {k}")
    elif cmd == "show":
        c = Cutscene(dat.load(sys.argv[2]))
        print("version", hex(c.version), "frames", c.frames)
        for kind, items in (("prop", c.props), ("actor", c.actors)):
            for x in items:
                clip = x["clip"]
                print(f"{kind:5} {x['name']:28} at {x['matrix'][3, :3].round(2).tolist()}",
                      f"{clip['joints']} joints, {clip['keys']} keys" if clip else "", "face" if x["shapes"] else "")
        for frame, camera in c.cuts:
            if camera >= len(c.cameras):
                print(f"cut at {frame:6g}: no camera")
                continue
            m, focal = c.view(camera, max(frame, 0.0))
            print(f"cut at {frame:6g}: camera {camera:2d} at {m[3, :3].round(2).tolist()} focal {focal:g} mm")
    elif cmd == "table":
        print("cutscenes, cast rows, cuts:", table(sys.argv[2]))
        print("locators, actor rows, texture animation tracks:", block_tables(sys.argv[2]))
        print("list lines in blocks, outside, words, frame overrides, unknown words:", list_tables(sys.argv[2]))
    elif cmd == "props":
        import collections
        played, count, anywhere = scripts(), collections.Counter(), everywhere()
        for k in paths():
            if k not in played:
                continue
            c = Cutscene(dat.load(k))
            sources = prop_sources(c, played[k])
            for x in c.props:
                kind = sources.get(x["name"].lower(), ("none",))[0]
                count[kind] += 1
                if kind == "none":
                    print(f"{k}\t{x['name']}\t{anywhere.get(x['name'].lower(), '')}")
        print(", ".join(f"{n} {kind}" for kind, n in count.most_common()))
