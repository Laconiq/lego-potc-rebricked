"""What the levels place and wire, laid out as tables: gizmos, doors, level editor objects, sounds on objects.

    python tools/level_tables.py list              every side file of the levels: read or not, and why
    python tools/level_tables.py table <folder>    the tables below, for the extracted folder

- files.tsv             every .giz, .led, .sfx, .git, .por, .anm, .dno: its size, and whether a table holds it
- gizmo_types.tsv       per .giz, each gizmo type with the number of its templates
- gizmo_instances.tsv   the instances of a .giz: name, type, template, position
- gizmo_placed.tsv      the names followed by a position inside the templates (ledges, pickups, obstacles...): found
                        by their pattern, not by the record layout of each type
- obstacles.tsv         the obstacles field by field: place, box, scene objects, sounds, debris
- gizmo_records.tsv     the records of the types whose layout is known (LAYOUTS), field by field
- gizmo_templates.tsv   the groups of scene objects of the ComplexGizmo sections, with their parts
- doors.tsv             the doors: name, level they lead to, trigger and arrival points
- objects.tsv           the objects of the level editor files (.led): locators, areas, sounds, lights, particles, AI
- object_sounds.tsv     the sounds a .sfx ties to the named objects of a scene
- object_effects.tsv    the particle effects a .anm puts on the named objects of a scene
- collision.tsv         the meshes of a .dno: counts and box (the faces: tools/terr.py)
- collision_names.tsv   the objects a .dno names
- collision_shapes.tsv  every shape of a .dno (box, sphere, capsule, cylinder, hull, rope, mesh): its object, its
                        place, its size (tools/dno.py)
- collision_joints.tsv  the joints of a .dno: the two objects each one holds together
- rooms.tsv             the rooms of a .por: the box of each and the openings it has
- room_openings.tsv     the openings between two rooms: their plane and their outline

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


def count(payload, kind=""):
    """The number of templates of a section: u32 version and u32 count, or u8 and u16 (seamless_patch.giz_sections)."""
    if kind == "ShadowEditor":  # settings, no record
        return ""
    if len(payload) < 8:
        return 0
    n = struct.unpack_from("<I", payload, 4)[0] if struct.unpack_from("<I", payload)[0] < 256 \
        else struct.unpack_from("<H", payload, 1)[0]
    return n if n <= len(payload) else ""


def gizmo_end(payload, at, version=17):
    """The part every gizmo record ends with, as the game reads it (0x75fa80, after the type's own reader; `version`
    is the .giz file's): its name (u8 length, text), its position, a u8 of flags (a u32 up to file version 7), a u16
    (a u8 in versions 9 to 13, nothing before), a u8 (from version 13), a u32, then what it rides (0x73e690): a u8, 1
    for a scene object (then its name and a vec3, its place on it), 3 for a character (then its name and a u8),
    and a last u8 (from version 12).
    Returns (name, position, the bytes between, the object or "", its offset or None, offset after)."""
    n = payload[at]
    raw = payload[at + 1:at + 1 + n]
    if len(raw) != n or not all(c == 0 or 32 <= c < 127 for c in raw):
        raise ValueError(f"no name at {at}")
    at += 1 + n
    position = struct.unpack_from("<3f", payload, at)
    at += 12
    size = (1 if version > 7 else 4) + (2 if version > 13 else 1 if version > 8 else 0) + (version > 12) + 4
    rest, rides = payload[at:at + size], payload[at + size]
    at += size + 1
    on, offset = "", None
    if rides in (1, 3) and payload[at]:  # a character: by the name the level gives it (three plugs)
        n = payload[at]
        on = payload[at + 1:at + 1 + n].split(b"\0")[0].decode("latin-1")
        if rides == 1:
            offset = struct.unpack_from("<3f", payload, at + 1 + n)
        at += n + (12 if rides == 1 else 1)
    at += rides in (1, 3)
    if version > 11:
        at += 1
    if at > len(payload):
        raise ValueError(f"gizmo end past the section at {at}")
    return raw.split(b"\0")[0].decode("latin-1"), position, tuple(rest), on, offset, at


def doors(payload, file_version=17):
    """The records of a Door section of version 9, as the game reads them (0x731c50, tools/re/emu_giz.py):
    "point" (a vec3), "turn" (two angles, 65536 a turn), "path" (the points walked through it: u16, vec3, u16),
    "targets" (three levels it can lead to, the first the usual one), "text" (`None` mostly), "flags", "characters"
    (those it asks for), "arrive" (where the player comes out), then "name" and "trigger" (the gizmo itself)."""
    version, count = struct.unpack_from("<II", payload, 0)
    if version != 9:
        raise ValueError(f"door section of version {version}")
    at, out = 8, []

    def take(fmt):
        nonlocal at
        v = struct.unpack_from("<" + fmt, payload, at)
        at += struct.calcsize("<" + fmt)
        return v

    def fixed():
        nonlocal at
        at += 32
        return payload[at - 32:at].split(b"\0")[0].decode("latin-1")

    for _ in range(count):
        r = {"point": take("3f")}
        on, *r["turn"] = take("BHH")
        points = take("I")[0]
        if points > 64:
            raise ValueError(f"{points} path points at {at}")
        r["path"] = [take("H3fH") for _ in range(points)]
        r["targets"] = [fixed(), fixed(), fixed()]
        r["flags"] = (on, *take("BBI"))
        r["text"] = fixed()
        r["characters"] = [fixed() for _ in range(take("H")[0])]
        r["arrive"] = take("3f")
        r["rest"] = take("HHB")
        r["name"], r["trigger"], _, r["on"], _, at = gizmo_end(payload, at, file_version)
        out.append(r)
    if at != len(payload):
        raise ValueError(f"doors end at {at} of {len(payload)}")
    return out


def obstacles(payload, file_version=17):
    """The records of a GizObstacle section of version 35, field by field, as the game reads them (0x6db7d0, run in
    tools/re/emu_giz.py). A record: "centre" and "size" (two vec3 around two floats: its box), "objects" (the scene
    objects it is made of: name, two floats, two numbers), "texts" (five names: two sounds, two others, a debris
    or effect), "name" and "position" (the gizmo itself), and under "rest" the numbers between, unnamed.
    The older versions of levels/builder (29, 32, 33, 34) are the same record with narrower or missing numbers."""
    version, count = struct.unpack_from("<BH", payload, 0)
    if version not in (29, 32, 33, 34, 35):
        raise ValueError(f"obstacle section of version {version}")
    at, out = 3, []

    def take(fmt):
        nonlocal at
        v = struct.unpack_from("<" + fmt, payload, at)
        at += struct.calcsize("<" + fmt)
        return v

    def text():
        nonlocal at
        n = payload[at]
        s = payload[at + 1:at + 1 + n]
        at += 1 + n
        if n and s[-1:] != b"\0":
            raise ValueError(f"no text at {at - 1 - n}")
        return s[:-1].decode("latin-1")

    for _ in range(count):
        r = {"centre": take("3f")}
        rest = [take("2f")]
        r["size"] = take("3f")
        rest += [take("HIIBB"), take("5f"), take("B")]
        list_version, n = take("BB")
        if list_version != 3:
            raise ValueError(f"object list of version {list_version} at {at}")
        r["objects"] = [(text(), *take("ffIH")) for _ in range(n)]
        rest += [take("3f"), take("BIHH" if version >= 34 else "BHHH"), take("3f"), take("f")]
        if version >= 35:
            rest.append(take("H"))
        r["texts"] = [text(), text(), text()]
        rest.append(take("HH" if version >= 34 else "II"))
        r["texts"].append(text())
        rest.append(take("BBB"))
        r["texts"].append(text())
        r["name"], r["position"], end, r["on"], r["offset"], at = gizmo_end(payload, at, file_version)
        r["rest"] = rest + [end]
        out.append(r)
    if at != len(payload):
        raise ValueError(f"obstacles end at {at} of {len(payload)}")
    return out


# The record of a gizmo type, by section version, in the order the game reads it (the type's reader run in
# tools/re/emu_giz.py): f f32, I u32, H u16, B u8, T a text (u8 length with its zero, the characters), U a text with
# a u32 length, <n>s that many bytes, O a scene object it hangs from (a text, then a vec3 and a u16 angle when the text is not empty), { } a list (a u8
# count, then the group that many times), L a list of scene objects (u8 version, then { T f f I H }). Every
# record then ends with the part gizmo_end reads. PREAMBLE: bytes between the count and the first record.
BLOWUP = "T T f f f f f B T T T T T T T T T I I I B B T B f f B B H "  # the part every version of a Blowup has
LAYOUTS = {
    ("Ladder", 5): "16s H B B",
    ("Zipup", 12): "f f f f f f f f f H H B B B B B B B B B B H H H B B",
    ("Tube", 13): "H f f f B B B B B B f B",
    ("Pole", 2): "H f f f B T B f f f B",
    ("Pole", 3): "H f f f B T B f f f B f f f",
    ("TightRope", 9): "T f f f f f f f f f f f f H H H H B B B B T T H H",
    ("Techno", 11): "H T B U B f f f f",
    ("Ledge", 9): "H B T T H H O",
    ("Grapple", 15): "T f f f H f B f H B T B B T B B",
    ("GizmoPickup", 13): "B B B H f",
    ("MiniCut", 4): "T B f f f f f { T f f f f H H H f f } B",
    ("GizSwitch", 18): "H L T f f f f f f B B B B B B B B B B B B T T B f f f B B",
    ("GizSwitch", 19): "H L T f f f f f f f B B B B B B B B B B B B B T T B f f f B B",
    ("GizSpellIt", 7): "f " * 12 + "B { T f f f } H B f f f f f f f H H f f f f f B H B",
    ("GizItem", 7): "H H H T T H B",
    ("Plug", 17): "H H H H H f f f B B B",
    ("GizTurret", 10): "T B { T f f I B B } " + "f " * 12 + "I " * 7 + "{ f f f } f f f f f f H H H f f f f B B H T B B B T H",
    ("GizmoGroup", 2): "H f f T I T I T I",
    ("Teleport", 4): "H B T { T }",
    ("GizHint", 7): "f f f f f f f f f f T T T T f f f f f",
    ("SecurityDoor", 6): "H T B",
    ("Socket", 2): "B",
    ("PushBlocks2", 2): "T B H",
    ("LightBeam", 14): "H H H H H H H f f f f H",
    ("GizCutscene", 2): "{ T T } B " + "T I I " * 8 + "B B",
    ("GizDig", 24): "f f f f f L f T B H H H f f f f B B H T",
    ("GizDig", 23): "f f f f f L f T B H H H f f f f B B H",
    ("GizTurret", 9): "T B { T f f I B B } " + "f " * 12 + "I " * 7  # as version 10, which only keeps the last text
                      + "{ f f f } f f f f f f H H H f f f f B B H T B B B T H",
    ("Blowup", 17): BLOWUP + "T T T f f B f f",
    ("Blowup", 16): BLOWUP + "T f f B f f",
    ("Blowup", 14): BLOWUP + "T f f B f T",
    ("Blowup", 12): BLOWUP + "T f f B",
    # No reader in the game (its exe has no such type name, and the file loader 0x775410 drops a section whose type
    # it does not know): one record in buildertreesbasic, split by eye.
    ("GizBuildit", 14): "B H f f I B B f 21s f I B",
}


PREAMBLE = {"GizmoPickup": 28}  # seven f32, the same in every file: 0, 10, 1, 100, 5, -6, -6


def complex_gizmos(payload, file_version=17):
    """(templates, placed) of a ComplexGizmo section, version 4 or 5: a group of scene objects the level moves, breaks
    or shows as one. A template is a name, a place, a u32 (1) and its parts (object name, u32 of flags); then each
    placed one (the game's reader: 0x71dc70): a u16 of flags, its template, a u32 (from version 4), and the end
    every gizmo record has."""
    version, count = struct.unpack_from("<II", payload, 0)
    if version not in (4, 5):
        raise ValueError(f"ComplexGizmo section of version {version}")
    at = 8

    def text():
        nonlocal at
        n = payload[at]
        raw = payload[at + 1:at + 1 + n]
        if len(raw) != n or not all(c == 0 or 32 <= c < 127 for c in raw):
            raise ValueError(f"no text at {at}")
        at += 1 + n
        return raw.split(b"\0")[0].decode("latin-1")

    templates, placed = [], []
    for _ in range(count):
        name = text()
        x, y, z, number, parts = struct.unpack_from("<3f2I", payload, at)
        at += 20
        template = {"name": name, "position": (x, y, z), "number": number, "parts": []}
        for _ in range(parts):
            part = text()
            template["parts"].append((part, struct.unpack_from("<I", payload, at)[0]))
            at += 4
        templates.append(template)
    count = struct.unpack_from("<I", payload, at)[0]
    at += 4
    for _ in range(count):
        flags = struct.unpack_from("<H", payload, at)[0]
        at += 2
        template = text()
        number = struct.unpack_from("<I", payload, at)[0]
        name, position, _, on, _, at = gizmo_end(payload, at + 4, file_version)
        placed.append({"name": name, "position": position, "values": [flags, template, number], "on": on})
    if at != len(payload):
        raise ValueError(f"ComplexGizmo section ends at {at} of {len(payload)}")
    return templates, placed


def shadow_settings(payload):
    """The numbers of a ShadowEditor section (four files of levels/builder, version 13, 70 bytes): u8 version, u8 1,
    a vec3 (a direction: the light's, (-2, -10, -2) or the same of length 1), 12 f32, a u32 (0 or 1), an f32 (15).
    The game has no reader for this type: split by eye, from the values."""
    if len(payload) != 70 or payload[0] != 13:
        raise ValueError(f"ShadowEditor section of version {payload[0]}, {len(payload)} bytes")
    return list(struct.unpack_from("<B15fIf", payload, 1))


def giz_header(payload):
    """(version, record count, where the records start) of a section: two u32, or a u8 and a u16 for the types
    written like the obstacles (GizDig, GizSpellIt, GizHint, GizTurret, GizmoGroup, GizBuildit)."""
    if len(payload) >= 8:
        version, count = struct.unpack_from("<II", payload, 0)
        if version < 64 and count < 5000:
            return version, count, 8
    return *struct.unpack_from("<BH", payload, 0), 3


def type_records(kind, payload, file_version=17):
    """[{"name", "position", "values"}] of a section whose type is in LAYOUTS, read to the section's last byte."""
    version, count, at = giz_header(payload)
    layout = LAYOUTS.get((kind, version))
    if layout is None:
        raise ValueError(f"{kind} section of version {version}")
    at, out = at + PREAMBLE.get(kind, 0), []

    def text(size="B"):
        nonlocal at
        n = struct.unpack_from("<" + size, payload, at)[0]
        at += struct.calcsize(size)
        s = payload[at:at + n]
        at += n
        if len(s) != n or not all(c == 0 or 32 <= c < 127 for c in s):
            raise ValueError(f"no text at {at - n}")
        return s.split(b"\0")[0].decode("latin-1")  # most end with a zero, a few do not

    def fields(tokens):
        nonlocal at
        values, k = [], 0
        while k < len(tokens):
            token = tokens[k]
            k += 1
            if token in "TU":
                values.append(text("B" if token == "T" else "I"))
            elif token == "O":
                values.append(text())
                if values[-1]:
                    values.append(struct.unpack_from("<fffH", payload, at))
                    at += 14
            elif token in "{L":  # a list: a u8 count, then the group to the matching brace that many times
                if token == "L":
                    group = ["T", "f", "f", "I", "H"]
                    values.append(payload[at])  # the list's version
                    at += 1
                else:
                    depth, end = 1, k
                    while depth:
                        depth += {"{": 1, "}": -1}.get(tokens[end], 0)
                        end += 1
                    group, k = tokens[k:end - 1], end
                n = payload[at]
                at += 1
                values.append([fields(group) for _ in range(n)])
            elif token.endswith("s"):
                values.append(payload[at:at + int(token[:-1])].hex())
                at += int(token[:-1])
            else:
                values.append(struct.unpack_from("<" + token, payload, at)[0])
                at += struct.calcsize(token)
        return values

    for _ in range(count):
        values = fields(layout.split())
        name, position, _, on, offset, at = gizmo_end(payload, at, file_version)
        out.append({"name": name, "position": position, "values": values, "on": on, "offset": offset})
    if at != len(payload):
        raise ValueError(f"{kind} records end at {at} of {len(payload)}")
    return out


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


def portals(data):
    """A .por: the rooms of a level and the openings between them, which the game uses to draw only the rooms that
    can be seen (docs/level-files.md). Big-endian, read as the game does (0x4cec90). Returns (name, rooms, openings):
    a room is {"matrix": 4x4 rows (a box: its half sizes on the diagonal, its centre in the last row), "radius",
    "planes": its faces as (nx, ny, nz, d), "portals": the openings it has}; an opening is {"rooms": the two it
    joins, "plane", "corners": its outline}."""
    size, version, magic, kind = struct.unpack_from(">II4sI", data, 0)
    if magic != b"TROP" or kind != 2:
        raise ValueError(f"not a portal file: {magic!r} {kind}")
    at = 16

    def take(fmt):
        nonlocal at
        v = struct.unpack_from(">" + fmt, data, at)
        at += struct.calcsize(">" + fmt)
        return v

    openings = []
    for _ in range(take("I")[0]):
        first, corners, *plane, a, b, flag, one = take("IH4fHHBI")
        openings.append({"first": first, "count": corners, "plane": plane, "rooms": (a, b), "flag": flag})
    rooms = []
    for _ in range(take("I")[0]):
        matrix = take("16f")
        first_plane, first_portal, radius, one, _, plane_count, portal_count, _ = take("IIffHxBBB")
        rooms.append({"matrix": [matrix[i:i + 4] for i in range(0, 16, 4)], "radius": radius,
                      "first_plane": first_plane, "plane_count": plane_count,
                      "first_portal": first_portal, "portal_count": portal_count})
    planes = [take("4f") for _ in range(take("I")[0])]
    corners = [take("3f") for _ in range(take("I")[0])]
    lists = take(f"{take('I')[0]}H")
    order = take(f"{take('I')[0]}H")
    count, _, length = take("III")      # the openings again; the second is the name's length, or 0 without a name
    name = data[at:at + length].split(b"\0")[0].decode("latin-1")
    at += length
    if at != len(data):
        raise ValueError(f"portal file ends at {at} of {len(data)}")
    for o in openings:
        o["corners"] = corners[o["first"]:o["first"] + o["count"]]
    for r in rooms:
        r["planes"] = planes[r["first_plane"]:r["first_plane"] + r["plane_count"]]
        r["portals"] = list(lists[r["first_portal"]:r["first_portal"] + r["portal_count"]])
    return name, rooms, openings


def collision_names(data):
    """(version, names) of a .dno: the names its objects and joints carry (tools/dno.py reads the whole file)."""
    import dno
    d = dno.read(data)
    return d["version"], d["names"]


def object_effects(data):
    """A .anm (one file, buildercore): the particle effects that play on named objects of the scene.
    Returns (object, [(effect, number, on, (x, y, z))]): where each effect sits on the object. u32 version (6),
    u32 count; an object is a 20-byte name, u32 effect count, 20 zero bytes, its effects, 12 zero bytes; an
    effect is a 16-byte name, u32 number (the same for one name: 60 SPARK1, 39 BULLET_SPARK), u32 1, 3 f32,
    4 bytes."""
    version, count = struct.unpack_from("<II", data, 0)
    if version != 6:
        raise ValueError(f"effect file version {version}")
    at, out = 8, []
    for _ in range(count):
        name = data[at:at + 20].split(b"\0")[0].decode("latin-1")
        n = struct.unpack_from("<I", data, at + 20)[0]
        at += 44
        effects = []
        for _ in range(n):
            number, on, x, y, z = struct.unpack_from("<II3f", data, at + 16)
            effects.append((data[at:at + 16].split(b"\0")[0].decode("latin-1"), number, on, (x, y, z)))
            at += 40
        at += 12
        out.append((name, effects))
    if at != len(data):
        raise ValueError(f"effect file ends at {at} of {len(data)}")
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
         "obstacles": ["file\tname\tx\ty\tz\tcentre_x\tcentre_y\tcentre_z\tsize_x\tsize_y\tsize_z\tobjects\tsound_a\tsound_b"
                       "\ttext_c\ttext_d\tdebris"],
         "gizmo_records": ["file\ttype\tname\tx\ty\tz\tvalues\trides"],
         "gizmo_templates": ["file\ttemplate\tx\ty\tz\tnumber\tparts"],
         "doors": ["file\tname\ttarget\ttrigger_x\ttrigger_y\ttrigger_z\tarrive_x\tarrive_y\tarrive_z\tpath_points"
                   "\ttarget_b\ttarget_c\tcharacters\tturn_degrees\tflags"],
         "objects": ["file\tclass\tname\tx\ty\tz\tfields"],
         "object_sounds": ["file\tobject\tsound\tkind\ta\tb"],
         "object_effects": ["file\tobject\teffect\tnumber\tx\ty\tz"],
         "collision": ["file\tmesh\tvertices\tfaces\tleaves\tsurface_types\tmin_x\tmin_y\tmin_z\tmax_x\tmax_y\tmax_z"],
         "collision_names": ["file\tname"],
         "collision_shapes": ["file\tshape\tkind\tobject\tmotion\tx\ty\tz\tsize_x\tsize_y\tsize_z\tradius\titem"
                              "\tdetail"],
         "collision_joints": ["file\tname\tkind\tobject_a\tobject_b"],
         "rooms": ["file\troom\tx\ty\tz\thalf_x\thalf_y\thalf_z\tradius\tfaces\topenings"],
         "room_openings": ["file\topening\troom_a\troom_b\tnx\tny\tnz\td\tcorners"]}
    xyz = lambda p: "\t".join(f"{v:.3f}" for v in p)
    for k in paths():
        data, kind, result = dat.load(k), k[k.rindex("."):], "read"
        try:
            if kind == ".giz":
                version, sections, at = giz_sections(data)
                for name, payload in sections:
                    t["gizmo_types"].append(f"{k}\t{version}\t{name}\t{count(payload, name)}\t{len(payload)}")
                    if name == "GizObstacle":
                        try:
                            for r in obstacles(payload, version):
                                t["obstacles"].append(f"{k}\t{r['name']}\t{xyz(r['position'])}\t{xyz(r['centre'])}\t"
                                                      f"{xyz(r['size'])}\t{','.join(o[0] for o in r['objects'])}\t"
                                                      + "\t".join(r["texts"]))
                        except (ValueError, struct.error) as e:
                            result = f"read; obstacles not laid out: {str(e)[:60]}"
                    if name == "ShadowEditor":
                        t["gizmo_records"].append(f"{k}\t{name}\t\t\t\t\t"
                                                  + json.dumps([_short(v) for v in shadow_settings(payload)],
                                                               separators=(",", ":")) + "\t")
                    if name in {kind_ for kind_, _ in LAYOUTS} and count(payload):
                        try:
                            for r in type_records(name, payload, version):
                                t["gizmo_records"].append(f"{k}\t{name}\t{r['name']}\t{xyz(r['position'])}\t"
                                                          + json.dumps([_short(v) for v in r["values"]], separators=(",", ":"))
                                                          + "\t" + r["on"])
                        except (ValueError, struct.error) as e:
                            result = f"read; {name} not laid out: {str(e)[:60]}"
                    if name == "ComplexGizmo":
                        try:
                            templates, placed_ = complex_gizmos(payload, version)
                            for r in templates:
                                t["gizmo_templates"].append(f"{k}\t{r['name']}\t{xyz(r['position'])}\t{r['number']}\t"
                                                            + ",".join(f"{part}:{flags:x}" for part, flags in r["parts"]))
                            for r in placed_:
                                t["gizmo_records"].append(f"{k}\t{name}\t{r['name']}\t{xyz(r['position'])}\t"
                                                          + json.dumps(r["values"], separators=(",", ":")) + "\t" + r["on"])
                        except (ValueError, struct.error) as e:
                            result = f"read; {name} not laid out: {str(e)[:60]}"
                    if name == "Door" and len(payload) > 8:
                        for d in doors(payload, version):
                            t["doors"].append(f"{k}\t{d['name']}\t{d['targets'][0]}\t{xyz(d['trigger'])}\t"
                                              f"{xyz(d['arrive'])}\t{len(d['path'])}\t{d['targets'][1]}\t"
                                              f"{d['targets'][2]}\t{','.join(d['characters'])}\t"
                                              f"{d['turn'][0] * 360 / 65536:.1f}\t"
                                              + ",".join(map(str, d["flags"])))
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
            elif kind == ".por":
                _, rooms, openings = portals(data)
                for n, r in enumerate(rooms):
                    m = r["matrix"]
                    half = [sum(v * v for v in row[:3]) ** 0.5 for row in m[:3]]
                    t["rooms"].append(f"{k}\t{n}\t{xyz(m[3][:3])}\t{xyz(half)}\t{r['radius']:.3f}\t{len(r['planes'])}\t"
                                      + ",".join(map(str, r["portals"])))
                for n, o in enumerate(openings):
                    t["room_openings"].append(f"{k}\t{n}\t{o['rooms'][0]}\t{o['rooms'][1]}\t{xyz(o['plane'])}\t"
                                              + " ".join(",".join(f"{v:.3f}" for v in c) for c in o["corners"]))
            elif kind == ".anm":
                for name, effects in object_effects(data):
                    for effect, number, on, position in effects or [("", "", "", ())]:
                        t["object_effects"].append(f"{k}\t{name}\t{effect}\t{number}\t"
                                                   + (xyz(position) if position else chr(9) * 2))
            elif kind == ".git":
                result = "text"
            elif kind == ".dno":
                import dno
                d = dno.read(data)
                t["collision_names"] += [f"{k}\t{name}" for name in d["names"]]
                for n, m in enumerate(d["meshes"]):
                    t["collision"].append(f"{k}\t{n}\t{m['vertices']}\t{m['faces']}\t{m['leaves']}\t{m['surfaces']}\t"
                                          f"{xyz(m['min'])}\t{xyz(m['max'])}")
                for n, s in enumerate(d["shapes"]):
                    item = d[dno.ITEMS[s["kind"]]][s["item"]] if s["kind"] in dno.ITEMS else None
                    detail = {4: lambda: f"{len(item['corners'])} corners, {len(item['faces'])} faces",
                              5: lambda: f"{item['vertices']} vertices, {item['faces']} faces",
                              6: lambda: f"{len(item['points'])} points"}.get(s["kind"], lambda: "")()
                    t["collision_shapes"].append(
                        f"{k}\t{n}\t{dno.KINDS.get(s['kind'], s['kind'])}\t" + "\t".join(dno.owner(d, s))
                        + f"\t{xyz(dno.matrix(d, s)[3, :3])}\t{xyz(s['size'])}\t"
                        + (f"{s['radius']:.3f}" if s["radius"] != -1 else "") + "\t"
                        + (str(s["item"]) if item is not None else "") + "\t" + detail)
                for j in d["joints"]:
                    t["collision_joints"].append(
                        f"{k}\t{d['names'][j['name']] if j['name'] != dno.NONE else ''}\t{j['kind']}\t"
                        + "\t".join(dno.owner(d, {"object": o})[0] for o in j["objects"]))
            else:
                result = "not read"
        except (ValueError, struct.error, IndexError, StopIteration, KeyError, TypeError, UnicodeDecodeError) as e:
            result = f"not read: {type(e).__name__} {str(e)[:80]}"
        t["files"].append(f"{k}\t{kind[1:]}\t{len(data)}\t{result}")
    listed = out / "files.tsv"  # the rows tools/scripts.py adds for the .scp and .as files stay
    if listed.exists():
        t["files"] += [x for x in listed.read_text(encoding="utf-8").splitlines() if x.split("\t")[1:2] in (["scp"], ["as"])]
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
