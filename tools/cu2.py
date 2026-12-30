"""Reader of the game's cutscenes (.cu2). Format notes: docs/cutscenes.md.

A cutscene is one take: a little-endian memory image (pointers absolute, their base at 4) with the names of its
cast, its props and its actors, each with a placement and its own clips, and its cameras with their cuts. A clip is
the animation format of tools/an3.py, which reads it in place (an3.Clip(data, at)): Cutscene.clip gives one, and
its values(frame) every channel of every joint.

    python tools/cu2.py list                      every cutscene: frames, props, actors, cameras, cuts
    python tools/cu2.py show <archive path>       the cast of one, its cameras and its cuts
    python tools/cu2.py table <folder>            cutscenes.tsv, cast.tsv and cameras.tsv, for the extracted folder
    python tools/cu2.py props                     where the game takes the props of the takes it plays from
"""
import math
import struct
import sys
from pathlib import Path

import numpy as np

import guard

RATE = 30.0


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
              "\tprop_scenes"]
    played = scripts()
    cast = ["cutscene\tkind\tname\tx\ty\tz\tjoints\tkeys\tframes\tface_animation\tdrawn\tmodel"]
    anywhere = everywhere()
    views = ["cutscene\tframe\tcamera\tmoves\tx\ty\tz\tlook_x\tlook_y\tlook_z\tfocal_mm\tvertical_fov\tfit\tf_stop"
             "\tfocus\tfocus_distance\tnear\tfar"]
    for k in paths():
        c = Cutscene(dat.load(k))
        scenes.append(f"{k}\t{c.frames}\t{c.frames / RATE:.1f}\t{len(c.props)}\t{len(c.actors)}\t{len(c.cameras)}"
                      f"\t{len(c.cuts)}\t{int(k in played)}\t" + "\t".join(
                          ",".join(played.get(k, {}).get(key, [])) for key in
                          ("level", "next_playcutscene", "name_tag", "trackbank", "commonobject")))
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
                         + ("\t" if distance is None else "") + f"\t{cam['near']:g}\t{cam['far']:g}")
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
