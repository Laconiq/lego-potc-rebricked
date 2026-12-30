"""Reader of the game's blend shape animations (.cbs): what moves a face (blinks, mouths) or the hands during a clip.

A character's .pac holds them beside its clips: `IDLE1_face_DEF.cbs` goes with `IDLE1_DEF.an3`. Deflated like a
clip ("Deflate_v1.0"); inflated, a big-endian memory image whose pointers share one base (the first pointer, at 4).
Format notes: docs/an3.md, "Blend shape animations".

    python tools/cbs.py list <archive path of a .pac>
    python tools/cbs.py dump <archive path of a .pac> <name>
    python tools/cbs.py table <folder>      blend_shapes.tsv: every file of the game, the action that names it and
                                            the parts of the models it moves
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
        # which part of the model each object moves: its number among the parts that have blend shapes, in the
        # file's own list when it has one (some files list their two hands as 1, 0), otherwise its place.
        # `scene` is the count the list was numbered in: 2 for two hands, 47 in the files that also carry the two
        # hands of the skeleton pirates as 45 and 46 (never animated). A cutscene has no list.
        self.scene, listed, _, list_at = struct.unpack_from(e + "I2HI", d, start + 0x18) if packed else (0, 0, 0, 0)
        self.listed = list(d[list_at - base:list_at - base + listed]) if list_at and listed else None
        self.order = self.listed if self.listed and len(self.listed) == self.objects else list(range(self.objects))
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
        """{target: [(frame, weight)]} of one object (the face has one; the hands two), by its place in the file:
        `order[obj]` says which part of the model that is."""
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


def bindings(animation_set, names):
    """{clip: blend shape file}, both as the pack names them in lower case, for the clips an action of the
    animation set (the .as beside the pack, tools/animset.py) gives a blend shape file to. The game pairs the two
    by their place in the action: "Joint Animation File N" with "Blend Shape Animation File N" (0x544ce0), each
    name followed by the set's suffix ("", "_DEF" or "_IMP": 0xdf9524) and by "_ps3.an3" or ".cbs". Which suffix a
    set uses is not read here: the one that gives a file of the pack is taken. names: the files of the pack."""
    import animset
    names = {n.lower() for n in names}
    out = {}
    for entry in animset.AnimSet(animation_set).entries:
        for n in range(1, 10):
            clip, shapes = (entry.get(f"{kind} Animation File {n}", "") for kind in ("Joint", "Blend Shape"))
            for suffix in ("_DEF", "", "_IMP") if clip and shapes else ():
                pair = f"{clip}{suffix}_ps3.an3".lower(), f"{shapes}{suffix}.cbs".lower()
                if pair[0] in names and pair[1] in names:
                    out.setdefault(*pair)
                    break
    return out


def bound(pac, data=None):
    """bindings() of a pack by its archive path: {} when it has no animation set beside it."""
    import dat
    name = pac[:-4] + ".as"
    if not pac.lower().endswith(".pac") or name not in dat.A:
        return {}
    data = dat.load(pac) if data is None else data
    count = struct.unpack_from("<I", data, 4)[0] if len(data) >= 24 else 0
    names = [data[at:data.index(b"\0", at)].decode("latin-1")
             for at in (struct.unpack_from("<I", data, 24 + k * 28)[0] for k in range(count))]
    try:
        return bindings(dat.load(name), names)
    except (struct.error, IndexError, UnicodeDecodeError, ValueError):
        return {}


def slots(model):
    """The parts of a character file (.ghg) that blend shape animations move, in the order an object of a file
    numbers them: [(layer, name of its first part, {target counts of its draws})], one per layer that holds a part
    with blend shapes, in the order of the layers. The two hand layers of a minifig each hold the hand and the hand
    of the skeleton pirates (a definition shows one of them): one entry each, the left hand first."""
    import nu20
    draws, _ = nu20.meshes(model)
    specials = nu20.special_draws(nu20.display(model))
    name = nu20.names(model)
    skeletons = nu20.skeletons(model)
    out = []
    for layer, first, rigid, skinned in skeletons[0]["layers"] if skeletons else ():
        counts, part = set(), None
        for _, _, special in skeletons[0]["parts"][first:first + rigid + skinned]:
            offset, pairs = specials[special]
            found = {len(t) for t in (nu20.morph_targets(draws[di]) for di, _ in pairs) if t}
            if found and part is None:
                part = name(offset)
            counts |= found
        if counts:
            out.append((layer, part, counts))
    return out


def drives(shapes, parts):
    """For each object of a blend shape animation, the layer of `parts` (slots() of a model) it moves, or None:
    its number is past the model's parts (the hands of the skeleton pirates in a list of 47, the second object of
    a goat's file), or the part has more targets than the file. A file that has not the target count of any part
    it names moves nothing: it is left from another rig (six, seven or eight grips for a hand that has four)."""
    named = [parts[n] if n < len(parts) else None for n in shapes.order]
    fits = any(p and shapes.targets in p[2] for p in named)
    return [p[0] if fits and p and min(p[2]) <= shapes.targets else None for p in named]


def table(folder):
    """blend_shapes.tsv: one row per .cbs of the game. Returns the number of rows and of files applied."""
    import pathlib
    import an3
    import chardef
    import dat
    paths = sorted(dat.A)
    packs = [p for p in paths if p.endswith(".pac")]
    by_name = {}
    for p in packs:
        by_name.setdefault(p.rsplit("/", 1)[-1][:-4], []).append(p)
    models, parts = {}, {}  # pack -> the character files whose definitions list it (as tools/extract_fbx.py does)
    for cd in (p for p in paths if p.endswith(".cd")):
        try:
            d = chardef.Definition(dat.load(cd))
        except ValueError:
            continue
        model = chardef.archive_path(d.model, "_nxg.ghg")
        if model not in dat.A:
            continue
        family = "/".join(cd.split("/")[:2]) + "/sharedanims/"
        for named in (by_name.get(s.lower(), []) for s in d.anim_sets):
            for p in [q for q in named if q.startswith(family)] or named:
                models.setdefault(p, set()).add(model)
    common = {}
    for p, found in models.items():
        for model in found:
            common.setdefault(p.split("/")[1], {}).setdefault(model, 0)
            common[p.split("/")[1]][model] += 1

    def beside(pac):
        """The model of a pack no definition lists (`models` is 0 in its rows): the character file of its
        folder, otherwise the one most definitions of its family use (the minifig for chars/minifigs)."""
        here = [p for p in paths if p.endswith("_nxg.ghg") and p.rsplit("/", 1)[0] == pac.rsplit("/", 1)[0]]
        family = common.get(pac.split("/")[1], {})
        return here or sorted(family, key=family.get)[-1:]

    rows = [["pack", "file", "kind", "frames", "objects", "targets", "object_list", "animated", "actions", "clip",
             "models", "drives"]]
    applied = 0
    for pac in packs:
        data = dat.load(pac)
        packed = files(data)
        if not packed:
            continue
        clips = {n.lower() for n in an3.clips(data)}
        named = {}
        for clip, name in bound(pac, data).items():
            named.setdefault(name, []).append(clip)
        for name, body in packed.items():
            s = Shapes(inflate(body))
            low = name.lower()
            kind = "face" if "_face" in low else "hands" if "_hands" in low else "body"
            users = named.get(low, [])
            clip = users[0] if users else next((c for c in clips if partner(c) == low), "")
            moved = sum(1 for o in range(s.objects) if s.keys(o))
            if kind == "face":
                # a face is a character of its own; no action names its files, they go with the clip of their name
                what = "the face (by its clip's name)" if clip else "nothing: no clip of its name in the pack"
            elif not users:
                what = "nothing: no action names it"
            else:
                seen = []
                for model in sorted(models.get(pac) or beside(pac)):
                    if model not in parts:
                        parts[model] = slots(dat.load(model))
                    hit = [x for x in drives(s, parts[model]) if x]
                    text = " + ".join(hit) if hit else "nothing: no part of the model with its target count"
                    if text not in seen:
                        seen.append(text)
                real = [t for t in seen if not t.startswith("nothing")]
                what = " | ".join(real or seen)
            applied += not what.startswith("nothing")
            rows.append([pac, name, kind, f"{s.frames:g}", s.objects, s.targets,
                         " ".join(map(str, s.listed)) if s.listed is not None else "", moved, len(users), clip,
                         len(models.get(pac, ())), what])
    out = pathlib.Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    (out / "blend_shapes.tsv").write_text("\n".join("\t".join(map(str, r)) for r in rows) + "\n", encoding="utf-8")
    return len(rows) - 1, applied


if __name__ == "__main__":
    import dat
    import guard
    guard.limit()
    if sys.argv[1] == "table":
        print("blend shape animations %d, applied %d" % table(sys.argv[2]))
        sys.exit()
    packed = files(dat.load(sys.argv[2]))
    for name, data in packed.items():
        if sys.argv[1] == "dump" and name != sys.argv[3]:
            continue
        s = Shapes(inflate(data))
        print(f"{name:<40} {s.frames:6.1f} frames {s.objects} x {s.targets} targets, animated {sorted(s.curves)}")
        if sys.argv[1] == "dump":
            for k, v in sorted(s.curves.items()):
                print(k, [(f, round(w, 3)) for f, w in v])
