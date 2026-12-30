"""What the levels place and wire, laid out as tables: gizmos, doors, level editor objects, sounds on objects.

    python tools/level_tables.py list              every side file of the levels: read or not, and why
    python tools/level_tables.py table <folder>    the tables below, for the extracted folder

- files.tsv             every .giz, .led, .sfx, .git, .por, .anm, .dno: its size, and whether a table holds it
- gizmo_types.tsv       per .giz, each gizmo type with the number of its templates
- gizmo_instances.tsv   the instances of a .giz: name, type, template, position
- gizmo_placed.tsv      the names followed by a position inside the templates (ledges, pickups, obstacles...): found
                        by their pattern, not by the record layout of each type
- doors.tsv             the doors: name, level they lead to, trigger and arrival points
- objects.tsv           the objects of the level editor files (.led): locators, areas, sounds, lights, particles, AI
- object_sounds.tsv     the sounds a .sfx ties to the named objects of a scene

Formats: docs/level-files.md. The readers of .giz sections, instances and .led are those of tools/seamless_patch.py
and tools/led.py, made for the harbor; this runs them on every level.
"""
import json
import re
import struct
import sys
from pathlib import Path

import guard

KINDS = (".giz", ".led", ".sfx", ".git", ".por", ".anm", ".dno")
# The end of a door record: the arrival point, -2.0, a u8, the name (u8 length with its zero), the trigger point,
# 10 zero bytes (tools/level.py, door_records). The middle of a record varies with what the door asks for.
DOOR_END = re.compile(rb"(.{12})\x00\x00\x00\xc0.([\x01-\x40])([ -~]*?)\x00(.{12})\x00{10}", re.S)
NAME = re.compile(rb"[A-Za-z][A-Za-z0-9_]*")


def giz_sections(giz):
    """(version, [(type, payload)], offset of the instance list) of a .giz. Versions 7 to 15 have no second u32."""
    version = struct.unpack_from("<I", giz, 0)[0]
    o, out = (8 if version >= 16 else 4), []
    while o + 4 <= len(giz):
        n = struct.unpack_from("<I", giz, o)[0]
        name = giz[o + 4:o + 4 + n]
        if not n or n > 40 or not NAME.fullmatch(name):
            break
        size = struct.unpack_from("<I", giz, o + 4 + n)[0]
        out.append((name.decode(), giz[o + 8 + n:o + 8 + n + size]))
        o += 8 + n + size
    if struct.unpack_from("<I", giz, o)[0] != 0:
        raise ValueError(f"sections end at {o:#x} of {len(giz):#x}")
    return version, out, o + 4


def count(payload):
    """The number of templates of a section: u32 version and u32 count, or u8 and u16 (seamless_patch.giz_sections)."""
    if len(payload) < 8:
        return 0
    n = struct.unpack_from("<I", payload, 4)[0] if struct.unpack_from("<I", payload)[0] < 256 \
        else struct.unpack_from("<H", payload, 1)[0]
    return n if n <= len(payload) else ""  # ShadowEditor starts another way: no count


def doors(payload):
    """(count the section gives, [door]) of a Door section, cut at the end of each record."""
    out, o = [], 8
    for m in DOOR_END.finditer(payload):
        if m.group(2)[0] != len(m.group(3)) + 1 or m.start() < o:
            continue
        points = payload[o + 17]
        q = o + 23 + (16 * points - 2 if points else 0)
        target = payload[q:payload.index(b"\0", q)].decode("latin-1") if q < m.start() else ""
        out.append({"name": m.group(3).decode("latin-1"), "target": target, "path_points": points,
                    "trigger": struct.unpack("<3f", m.group(4)), "arrive": struct.unpack("<3f", m.group(1))})
        o = m.end()
    return struct.unpack_from("<I", payload, 4)[0], out, o == len(payload)


def placed(payload):
    """[(name, x, y, z)]: the names of a section followed by a world position (seamless_patch.move_placed)."""
    import seamless_patch as sp
    out = []
    for m in sp.NAMED.finditer(payload):
        if m.group(1)[0] != len(m.group(2)) + 1 or m.end() + 12 > len(payload):
            continue
        x, y, z = struct.unpack_from("<3f", payload, m.end())
        if all(v == 0 or 1e-3 < abs(v) < 2000 for v in (x, y, z)) and (x, y, z) != (0, 0, 0):
            out.append((m.group(2).decode("latin-1"), x, y, z))
    return out


def object_sounds(sfx):
    """[(object, sound, kind, a, b)] of a .sfx: version 5, the objects with their number of sounds, then the sounds."""
    version, objects, sounds = struct.unpack_from("<3I", sfx, 0)
    if version != 5:
        raise ValueError(f"version {version}")
    o, owners = 12, []
    for _ in range(objects):
        n = struct.unpack_from("<H", sfx, o)[0]
        name = sfx[o + 2:o + 2 + n].decode("latin-1")
        owners += [name] * struct.unpack_from("<H", sfx, o + 2 + n)[0]
        o += 4 + n
    out = []
    for k in range(sounds):
        n = struct.unpack_from("<H", sfx, o)[0]
        kind, a, b = struct.unpack_from("<Bff", sfx, o + 2 + n)
        out.append((owners[k] if k < len(owners) else "", sfx[o + 2:o + 2 + n].decode("latin-1"), kind, a, b))
        o += 11 + n
    if o != len(sfx) or len(owners) != sounds:
        raise ValueError(f"read to {o} of {len(sfx)}, {len(owners)} owners for {sounds} sounds")
    return out


def _short(v):
    """A field's value for a table cell: numbers rounded, a long list cut to its length."""
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, bytes):
        return v.hex()
    if isinstance(v, (list, tuple)):
        return f"{len(v)} values" if len(v) > 16 else [_short(x) for x in v]
    if isinstance(v, dict):
        return {k: _short(x) for k, x in v.items() if not k.startswith("_")}
    return v


def led_objects(data):
    """[(class, name, position or None, other fields)] of a .led, children included (class "Parent/Child")."""
    import led
    out = []

    def walk(cls, objs):
        for x in objs:
            base = x.get("Placeable") if isinstance(x.get("Placeable"), dict) else {}
            name = base.get("Name") or x.get("Name") or x.get("ObjectName") or ""
            if not name and x.get("_prm"):
                name = (led.prm_text(x) or [""])[0]
            matrix = base.get("Mtx") or x.get("Local Mtx")
            position = matrix[12:15] if matrix else x.get("Position")
            if not (isinstance(position, list) and len(position) >= 3):
                position = None
            rest = {}
            for k, v in x.items():
                if k.startswith("_") or k in ("Placeable", "Name", "ObjectName", "Local Mtx") or (k == "Position" and position):
                    continue
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    walk(f"{cls}/{k}", v)
                else:
                    rest[k] = _short(v)
            out.append((cls, name, position[:3] if position else None, rest))

    for cls, objs in led.Led(data).lists:
        walk(cls, objs)
    return out


def paths():
    import dat
    return sorted(k for k in dat.A if k.endswith(KINDS))


def table(out):
    import dat
    import seamless_patch as sp
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t = {"files": ["file\tkind\tbytes\tresult"],
         "gizmo_types": ["file\tversion\ttype\ttemplates\tbytes"],
         "gizmo_instances": ["file\tname\ttype\ttemplate\tx\ty\tz"],
         "gizmo_placed": ["file\ttype\tname\tx\ty\tz"],
         "doors": ["file\tname\ttarget\ttrigger_x\ttrigger_y\ttrigger_z\tarrive_x\tarrive_y\tarrive_z\tpath_points"],
         "objects": ["file\tclass\tname\tx\ty\tz\tfields"],
         "object_sounds": ["file\tobject\tsound\tkind\ta\tb"]}
    xyz = lambda p: "\t".join(f"{v:.3f}" for v in p)
    for k in paths():
        data, kind, result = dat.load(k), k[k.rindex("."):], "read"
        try:
            if kind == ".giz":
                version, sections, at = giz_sections(data)
                for name, payload in sections:
                    t["gizmo_types"].append(f"{k}\t{version}\t{name}\t{count(payload)}\t{len(payload)}")
                    if name == "Door":
                        n, found, whole = doors(payload)
                        for d in found:
                            t["doors"].append(f"{k}\t{d['name']}\t{d['target']}\t{xyz(d['trigger'])}\t{xyz(d['arrive'])}"
                                              f"\t{d['path_points']}")
                        if n != len(found) or not whole:
                            result = f"read; {len(found)} doors of {n}"
                    elif name in sp.PLACED:
                        for name_, x, y, z in placed(payload):
                            t["gizmo_placed"].append(f"{k}\t{name}\t{name_}\t{x:.3f}\t{y:.3f}\t{z:.3f}")
                records = data[at:-1]
                for s, e, name, type_, template, after in (sp.giz_instances(records) if records else []):
                    t["gizmo_instances"].append(f"{k}\t{name}\t{type_}\t{template}\t"
                                                f"{xyz(struct.unpack_from('<3f', records, after))}")
            elif kind == ".led":
                for cls, name, position, rest in led_objects(data):
                    t["objects"].append(f"{k}\t{cls}\t{name}\t{xyz(position) if position else chr(9) * 2}\t"
                                        f"{json.dumps(rest, ensure_ascii=True, separators=(',', ':'))}")
            elif kind == ".sfx":
                for row in object_sounds(data):
                    t["object_sounds"].append(f"{k}\t{row[0]}\t{row[1]}\t{row[2]}\t{row[3]:.6g}\t{row[4]:.6g}")
            elif kind == ".git":
                result = "text"
            elif kind == ".dno":
                result = "not laid out: collision, read by tools/terr.py"
            else:
                result = "not read"
        except (ValueError, struct.error, IndexError, StopIteration, KeyError, TypeError, UnicodeDecodeError) as e:
            result = f"not read: {type(e).__name__} {str(e)[:80]}"
        t["files"].append(f"{k}\t{kind[1:]}\t{len(data)}\t{result}")
    for name, lines in t.items():
        (out / f"{name}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {name: len(lines) - 1 for name, lines in t.items()}


if __name__ == "__main__":
    guard.limit()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "table":
        print(table(sys.argv[2]))
    elif cmd == "list":
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            table(folder)
            sys.stdout.write((Path(folder) / "files.tsv").read_text(encoding="utf-8"))
