"""Character animation sets (.as): the actions of a character, the clips behind each and what they trigger.

An .as is the same tree of chunks as a character definition (tools/chardef.py). One `Character Anim Entry` per
action names its clips (joint and blend shape files, up to nine picked at random), its frames, rate and blends, and
holds its triggers: foot steps, sounds, particles, effects, layers and attachments switched at given frames.

    python tools/animset.py <archive path of an .as>
    python tools/animset.py table <folder>        actions.tsv and triggers.tsv for every set of the game, and per
                                                  character its sets and its own sounds ("CHARSFX n")
"""
import struct
import sys
from pathlib import Path

import chardef
import guard
import led

DATA = {"SFX": ("SFX Name", "Character SFX Id", "SFX Chance (%)", "SFX Volume (%)"), "Particle": ("PTL Name",),
        "VFX": ("VFX Name",)}


class AnimSet:
    """entries: [dict of an action's fields, plus "triggers": [dict with "ranges": [(start, end)] and "data"]]."""

    def __init__(self, b):
        d = chardef.Definition.__new__(chardef.Definition)
        try:
            d._read(b)
        except KeyError:  # no `Character Definition` in an animation set: the classes are read by then
            pass
        self.b, self.sizes, self.classes = b, dict(d.types), dict(d.classes)
        # a field named "Base ..." is the parent class: its type number is that class's place in the class list
        self.parents = {name: d.classes[i][0] for i, (name, _) in enumerate(d.types) if i < len(d.classes)}
        lists = []
        for lo, ls, ln in led.chunks(b):
            if ln != "OLST":
                continue
            body = led.header(b, lo)[2]
            index = struct.unpack_from("<H", b, body)[0]
            if index < len(d.classes):
                lists.append((d.classes[index][0], [(mo, ms, mb) for mo, ms, mn, mb in led.inside(b, body + 4, lo + ls)]))
        inside = lambda cname, lo, hi: [m for c, ms in lists if c == cname for m in ms if lo < m[0] < hi]
        self.entries = []
        for cname, members in lists:
            if cname != "Character Anim Entry":
                continue
            for mo, ms, mb in members:
                entry = self._object(mb + 5, cname)
                entry["triggers"] = []
                for to, ts, tb in inside("Character Anim Trigger", mo, mo + ms):
                    trigger = self._object(tb + 5, "Character Anim Trigger")
                    trigger["ranges"] = [struct.unpack_from("<2h", b, rb + 5)
                                         for ro, rs, rb in inside("Character Anim Trigger Range", to, to + ts)]
                    entry["triggers"].append(trigger)
                self.entries.append(entry)

    def _object(self, o, cname, with_end=False):
        """The fields of an object in order, class objects included, up to the first of a type not read here."""
        b, out = self.b, {}
        for kind, name, many in self.classes.get(cname, ()):
            if name.startswith("Base ") and kind in self.parents:
                inherited, o = self._object(o, self.parents[kind], True)
                out.update(inherited)
            elif kind == "String":
                out[name], o = led.text(b, o)
            elif kind in chardef.NUMBERS:
                out[name] = struct.unpack_from("<" + {1: "B", 2: "h", 4: "i", 8: "q"}[self.sizes[kind]]
                                               if kind != "Float" else "<f", b, o)[0]
                o += self.sizes[kind]
            elif kind.startswith(("Colour", "Vec", "Mtx")):
                out[name] = list(struct.unpack_from(f"<{self.sizes[kind] // 4}f", b, o))
                o += self.sizes[kind]
            elif kind == "ClassObject":
                present, o = b[o], o + 1
                if present:
                    inner, o = led.text(b, o)
                    size, _, body = led.header(b, o)
                    out[name] = {"class": inner, **self._object(body + 5, inner)}
                    o += size
            else:
                break
        return (out, o) if with_end else out


def paths():
    import dat
    return sorted(k for k in dat.A if k.endswith(".as"))


def rows(path, s):
    """(action rows, trigger rows) of a set, as lists of cells."""
    actions, triggers = [], []
    for e in s.entries:
        files = [e.get(f"Joint Animation File {i}", "") for i in range(1, 10)]
        shapes = [e.get(f"Blend Shape Animation File {i}", "") for i in range(1, 10)]
        actions.append([path, e.get("Action", ""), " ".join(f for f in files if f), " ".join(f for f in shapes if f),
                        e.get("Entry Frame", ""), e.get("Exit Frame", ""), e.get("Frame Rate (FPS)", ""),
                        e.get("Blend In Time", ""), e.get("Blend Out Time", ""), e.get("Cycle", ""),
                        e.get("Active", "")])
        for t in e["triggers"]:
            data = t.get("Trigger Data", {})
            kind = t.get("Trigger Type", "")
            cells = [str(round(data[k], 2) if isinstance(data.get(k), float) else data.get(k, ""))
                     for k in DATA.get(kind, ())]
            triggers.append([path, e.get("Action", ""), kind, t.get("Name", ""),
                             " ".join(f"{a}-{z}" for a, z in t["ranges"]), *cells])
    return actions, triggers


def table(out):
    import dat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    actions = [["set", "action", "clips", "blend_shape_clips", "entry_frame", "exit_frame", "fps", "blend_in",
                "blend_out", "cycle", "active"]]
    triggers = [["set", "action", "type", "name", "frames", "what", "character_sfx", "chance", "volume"]]
    failed = []
    for k in paths():
        try:
            a, t = rows(k, AnimSet(dat.load(k)))
        except (struct.error, IndexError, UnicodeDecodeError, ValueError) as e:
            failed.append((k, repr(e)))
            continue
        actions += a
        triggers += t
    # what "CHARSFX n" means for each character, and the sets each one plays from: its definition says
    voices = [["character", "slot", "sound"]]
    sets = [["character", "animation_set"]]
    for k in sorted(x for x in dat.A if x.endswith(".cd")):
        try:
            d = chardef.Definition(dat.load(k))
        except ValueError as e:
            failed.append((k, repr(e)))
            continue
        voices += [[k, x.get("Char SFX Name", ""), x.get("SFX Name", "")] for x in d.lists.get("Character SFX", [])]
        sets += [[k, s] for s in d.anim_sets]
    for name, data in (("actions.tsv", actions), ("triggers.tsv", triggers), ("character_sfx.tsv", voices),
                       ("character_sets.tsv", sets)):
        (out / name).write_text("\n".join("\t".join(map(str, r)) for r in data) + "\n", encoding="utf-8")
    return len(actions) - 1, len(triggers) - 1, failed


if __name__ == "__main__":
    guard.limit()
    import dat
    if sys.argv[1] == "table":
        a, t, failed = table(sys.argv[2])
        print("actions", a, "triggers", t, "sets not read", len(failed), failed[:5])
    else:
        actions, triggers = rows(sys.argv[1], AnimSet(dat.load(sys.argv[1])))
        for r in actions:
            print(*r[1:], sep="\t")
        for r in triggers:
            print(*r[1:], sep="\t")
