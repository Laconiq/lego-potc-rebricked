"""A level of its own, made in Blender (#177): the files of a new level, from a template level's.

tools/blender_editor.py `level` calls files() with what it reads from the .blend; docs/blender-editor.md ("A level of
its own") is the step-by-step. The template is Hub_D, the custom character room: a small level with one scene, a
ground, a camera scene and doors. The new level takes its name with the same number of letters (Hub_R), so that every
path inside the copied files is renamed in place.

What comes from Blender and what from the template:

- **scene** (`<name>_nxg.gsc`): Hub_D's scene with every triangle of every draw made degenerate (its index buffers
  zeroed, so it draws nothing), and the room added to some of its draws (nu20.extend_draw), one per Blender material:
  their textures are replaced by the material's image, their specular map by black and their normal map by a flat one.
  The small scenes of the game whose draws sit in material blocks have no UV or baked light (debug stand-ins) and a
  scene of icon draws draws nothing (docs/blender-editor.md, "What did not work"), so a scene is not written from
  nothing yet. The light is baked into the vertices (key 6), from the .blend's sun.
- **light** (`<name>_lighting.led`): Hub_A's (the harbor by day). With Hub_D's, a dark room lit by candles, the room
  came out nearly black whatever its vertex colours.
- **ground** (`<name>_terr.dno`): written from nothing (terr.build), with its tree, in Hub_D's file.
- **camera** (`<name>_cam_nxg.gsc`): the .blend's rails (sock_a_NN, sock_b_NN, sock_cam_NN), in Hub_D's file; their
  settings are the `sock_start NN` blocks of `<name>.txt`, Hub_D's (01 and 02).
- **doors** (`tech/<name>_tech.giz`): two doors at the .blend's Door empty, in a .giz with only a Door section, one
  to Hub_A (the harbor by day), one to Hub_A_Freeplay (by night). Each has the name of the door of that harbor that
  leads here: the player comes in on the path of the door of the same name.
- **logic** (`tech/<name>_tech.git`): turns on the day door by day and the night door by night (day_night_git).
- `<name>.led`, `<name>_terr_nxg.gsc`, `<name>.txt`, `<name>.dno`, the AI files: Hub_D's, renamed.
- a row of `levels/levels.txt` (`levels.txt.row`), appended by tools/props.py to the levels.txt of the PATCH.DAT or
  the game (rows are never inserted: the save counts levels by their row), and the level in the HUB area of
  `levels/areas.txt` (`areas.txt.area`): a level in no area loads, but with no character in it.
"""
import re
import struct

import numpy as np

import dat
import nu20
import terr

TEMPLATE = ("Hub_D", "levels/hub/hub_d")
# Hub_D materials whose draw can take a Blender material: opaque, one stream with baked light (key 6), placed once in
# a material block, and textures of their own (none shared between two of these)
SLOTS = [7, 12, 13, 17, 34]
LIGHTING = "levels/hub/hub_a/hub_a_lighting.led"
COLOUR, LIGHT = 255, 255  # vertex colour and full baked light, out of 255
COPIED = ["{n}.led", "{n}_terr_nxg.gsc", "{n}.txt", "{n}.dno", "{n}_ai.led", "{n}_ai_graph.led",
          "ai/script.txt", "ai/ai.pak", "ai/party.scp", "ai/hubparty.scp", "ai/playercontrol.scp"]


def renamed(b, old, new):
    """b with old renamed new, as written, in upper and in lower case (same length: nothing else moves)."""
    if len(old) != len(new):
        raise ValueError("the new level's name must have as many letters as the template's")
    for o, n in ((old, new), (old.upper(), new.upper()), (old.lower(), new.lower())):
        b = b.replace(o.encode(), n.encode())
    return b


def emptied(d):
    """The scene with every index of every index buffer set to 0: each triangle degenerate, nothing drawn, every size
    kept (vertex buffers, display list, materials and textures stay)."""
    b = bytearray(d)
    draws, _ = nu20.meshes(d)
    for ib in {id(m["ib"]): m["ib"] for m in draws}.values():
        b[ib["at"]:ib["at"] + ib["count"] * ib["size"]] = bytes(ib["count"] * ib["size"])
    return bytes(b)


def slot(d, material):
    """(draw index, 4x4 row placement) of the draw a material is drawn with, in the material blocks."""
    disp = nu20.display(d)
    commands = nu20.placement_commands(disp)
    first_special = next(i for i, (op, _, _) in enumerate(disp["commands"]) if op == 0x87)
    for c, (di, mi, ma, _) in zip(commands, nu20.placements(disp)):
        if ma == material and c < first_special:
            return di, nu20.matrix4(disp["matrices"][mi])
    raise ValueError(f"material {material} is not drawn")


def image(d, k, rgb):
    """Texture k of the scene replaced by rgb (h, w, 3, 0-255), at its own size and mip count (DXT1)."""
    dds = nu20.textures(d)[k]["dds"]
    h, w, mips = *struct.unpack_from("<II", dds, 12), max(1, struct.unpack_from("<I", dds, 28)[0])
    if dds[84:88] != b"DXT1" or h != w:
        raise ValueError(f"texture {k}: {w} x {h} {dds[84:88]}, a square DXT1 is needed")
    return nu20.replace_image(d, k, dds[:128] + nu20.dxt1_mips(rgb, w, mips))


def flat(colour):
    return np.full((4, 4, 3), colour, np.float32)


def scene(template, parts):
    """The level's scene: template's (a scene's bytes) emptied, then for each part {rgb, pos, nor, uv, tris, light} (game
    space; light: (n, 3) 0-1) one slot's draw grown with it and its textures replaced."""
    d = emptied(template)
    umtl = nu20.materials(d)["materials"]
    if len(parts) > len(SLOTS):
        raise ValueError(f"{len(parts)} materials, {len(SLOTS)} slots in the template")
    for part, material in zip(parts, SLOTS):
        k, place = slot(d, material)
        inv = np.linalg.inv(place)
        pos = (np.c_[part["pos"], np.ones(len(part["pos"]))] @ inv)[:, :3]
        nor = part["nor"] @ inv[:3, :3]
        nor /= np.linalg.norm(nor, axis=1, keepdims=True)
        # as bright as Hub_D's own: its colours (key 2) are about 0.7 and its baked light (key 6) 0.4 to 0.65; 1 and 1
        # came out four times too bright in game. Key 2's alpha (1 to 9 there) is the template draw's.
        alpha = np.median(nu20.geometry(d, nu20.meshes(d)[0][k])[2][:, 3])
        light = np.clip(np.rint(np.asarray(part["light"]) * LIGHT), 0, 255)
        bgra = np.c_[light[:, ::-1], np.full(len(light), 255)]
        colour = np.tile([COLOUR, COLOUR, COLOUR, alpha], (len(light), 1))
        d = nu20.extend_draw(d, k, pos, nor, part["uv"], part["tris"], {2: colour, 6: bgra})
        tex = nu20.look(umtl[material])["textures"]
        d = image(d, tex["colour"], part["rgb"])
        if "specular" in tex:
            d = image(d, tex["specular"], flat(0))
        if "normal" in tex:
            d = image(d, tex["normal"], flat((128, 128, 255)))
    return d


def camera(template, rails):
    """A camera scene (template's bytes) holding only rails = [(name, points (n, 3))] (format: seamless_patch.splines)."""
    import seamless_patch as sp
    _, l, h, end = sp.splines(template)
    table = b"default_string\0"
    at = {}
    for name, _ in rails:
        at[name] = len(table)
        table += name.encode("latin1") + b"\0"
    body = b"".join(struct.pack(">II", at[n], len(p)) + np.asarray(p, ">f4").tobytes() for n, p in rails)
    out = (template[:l + 8] + struct.pack(">I", len(table)) + table + template[template.index(b"\0\0\0\x01HGXT", l):h + 20]
           + struct.pack(">I", len(rails)) + body + template[end:])
    return struct.pack(">I", struct.unpack_from(">I", template)[0] + len(out) - len(template)) + out[4:]


def door_records(giz):
    """(start, end, [records]) of the Door section of a .giz: u32 4, `Door`, u32 size, then u32 version (9), u32 count
    and the records. A record: 3 floats (the trigger's size: width, height, depth), a u8 flag, the u16 heading (yaw,
    see yaw()), two u16, the path (u8 count, 5 zero bytes, each point x y z and a u16, with a u16 index of the next
    point but after the last), the target level (zero-terminated; empty for a board; a target is in a 16-byte field,
    padded with leftovers), three (level, character) pairs, `None`, 29 bytes, the arrival point, -2.0, a u8, the name
    (u8 length with its zero), the trigger point, 10 zero bytes."""
    s = giz.index(b"\x04\x00\x00\x00Door")
    size = struct.unpack_from("<I", giz, s + 8)[0]
    p, o, out = giz[s + 12:s + 12 + size], 8, []
    while o < len(p):
        r = {"start": o}
        r["size"] = struct.unpack_from("<3f", p, o)
        r["flags"] = p[o + 12:o + 17]
        n, o = p[o + 17], o + 23
        r["path"] = []
        for i in range(n):
            r["path"].append((struct.unpack_from("<3f", p, o), struct.unpack_from("<H", p, o + 12)[0]))
            o += 14 if i == n - 1 else 16
        e = p.index(b"\0", o)
        r["target"], o = p[o:e], e + 1
        e = p.index(b"None\0", o)
        r["pairs"], o = p[o:e], e + 5
        r["mid"], o = p[o:o + 29], o + 29
        r["arrive"], r["u8"] = struct.unpack_from("<3f", p, o), p[o + 16]
        n = p[o + 17]
        r["name"], o = p[o + 18:o + 17 + n], o + 18 + n
        r["trigger"], o = struct.unpack_from("<3f", p, o), o + 22
        r["end"] = o
        out.append(r)
    if o != len(p) or struct.unpack_from("<I", p, 4)[0] != len(out):
        raise ValueError("Door section not understood")
    return s, s + 12 + size, out


def door_record(r):
    """The bytes of a record of door_records."""
    path = b"".join(struct.pack("<3fH", *pt, a) + (struct.pack("<H", i + 1) if i < len(r["path"]) - 1 else b"")
                    for i, (pt, a) in enumerate(r["path"]))
    name = r["name"] + b"\0"
    return (struct.pack("<3f", *r["size"]) + r["flags"] + bytes([len(r["path"])]) + bytes(5) + path + r["target"] + b"\0"
            + r["pairs"] + b"None\0" + r["mid"] + struct.pack("<3ff", *r["arrive"], -2.0) + bytes([r["u8"]])
            + bytes([len(name)]) + name + struct.pack("<3f", *r["trigger"]) + bytes(10))


def yaw(way_out):
    """The u16 heading of a door (bytes 1-2 of its flags; 65536 a turn) whose way out is way_out (game x, y, z): a
    player leaves by it walking that way. atan2(x, z): Hub_A's BSTART_Day (out towards -x, to B) has 0xc000, its
    CTOA_Day (towards +x, to C) 0x4000. With the template's heading, a door on another wall never fired."""
    return int(round(np.degrees(np.arctan2(way_out[0], way_out[2])) / 360 * 65536)) & 0xFFFF


def door(template, name, target, trigger, size, arrive, path):
    """A record from one of template's (a record of door_records, its pairs and 29 bytes kept), turned the way out:
    from its path's first point (where a player coming in stands) to the trigger. Its first flag byte is kept, the
    other two u16 after the heading (small in the game, tilts perhaps) are zeroed."""
    r = dict(template)
    out = np.asarray(trigger, "f8") - np.asarray(path[0], "f8")
    # a target sits in a 16-byte field (the name, its zero, then whatever the editor left there), and what follows the
    # field is at a fixed place: the template's bytes are kept after it (with the target written straight after a
    # target of another length, the record was out of step and the level holding it closed the game on loading)
    if not template["target"] or len(target) > 15:
        raise ValueError("a door to a level is made from a door to a level, and a level name has 15 letters at most")
    field = (template["target"] + b"\0" + template["pairs"])
    field = target.encode("latin1").ljust(16, b"\0") + field[16:]
    r["pairs"] = field[len(target) + 1:]
    r.update(name=name.encode("latin1"), target=target.encode("latin1"), trigger=tuple(trigger), size=tuple(size),
             arrive=tuple(arrive), path=[(tuple(p), 0) for p in path],
             flags=template["flags"][:1] + struct.pack("<HH", yaw(out), 0))
    return r


def door_walks(trigger, inside):
    """(arrive, path) of a door at trigger, inside being where a player who comes in by it stands: arrive, the point
    a player who leaves walks to, half a metre beyond the trigger (BSTART_Day's of Hub_A: 3.7 m beyond, through the
    wall); path, the walk of a player who comes in, from inside 30 cm further in (it must start off the trigger,
    0.7 m away for BSTART_Day, or the player leaves again)."""
    trigger, inside = np.asarray(trigger, "f8"), np.asarray(inside, "f8")
    into = (inside - trigger) / np.linalg.norm(inside - trigger)
    return tuple(trigger - 0.5 * into), [tuple(inside), tuple(inside + 0.3 * into)]


def with_doors(giz, records):
    """giz with its Door section holding records (and nothing else of the section)."""
    s, e, _ = door_records(giz)
    body = struct.pack("<II", 9, len(records)) + b"".join(door_record(r) for r in records)
    return giz[:s + 8] + struct.pack("<I", len(body)) + body + giz[e:]


def door_giz(template, records):
    """A .giz with a Door section only: template's header (u32 version 17, u32 0), the section, an empty list of
    instances (u32 0, then the zero byte that ends the list)."""
    s, e, _ = door_records(template)
    section = with_doors(template[s:e], records)
    return template[:8] + section + struct.pack("<I", 0) + b"\0"


def add_door(giz, record):
    """giz with one more door, after its others (their bytes kept)."""
    s, e, records = door_records(giz)
    body = giz[s + 12:e]
    body = struct.pack("<II", 9, len(records) + 1) + body[8:] + door_record(record)
    return giz[:s + 8] + struct.pack("<I", len(body)) + body + giz[e:]


def day_night_git(day, night):
    """The level logic (`<name>_tech.git`, text, format in docs/seamless-harbor.md "Level logic") that turns on the
    doors of day (names) and turns off those of night by day, and the other way by night. As Hub_A's and Hub_D's: a
    loop per side, started by its group (Collapse), waits for the message `CurrentDayNight` (declared in hub.txt, set
    by the clock rooms: 0 by day, 1 by night) on its output (0 or 1), then sets the doors."""
    def box(i, parents, child, name, body):
        lines = [f"\tBoxID {i}"] + [f"\tParent {p} {s}" for p, s in parents] + [f"\tChild {child}",
                 f"\tx {1000 * (i % 4):.6f}", f"\ty {1000 * (i // 4):.6f}", f'\tName "{name}"'] + body
        return "FlowBox {\n" + "\n".join(lines) + "\n}\n"

    def doors(on, off):
        return ["\tAction {"] + [f'\t\tActivateGizmo "type=Door" "name={n}" "{v}"'
                                 for names, v in ((off, "FALSE"), (on, "TRUE")) for n in names] + ["\t}"]

    out = ["GitOptions {\n\tCameraPos 0.000000 0.000000 1000.000000\n}\n",
           "Collapse {\n\tBoxID -1\n\tChild 0\n\tChild 4\n\tx 0.000000\n\ty 2000.000000\n\tName \"DayNight Doors\"\n}\n"]
    for side, (on, off) in enumerate(((day, night), (night, day))):
        a = 4 * side  # start (empty action), message, doors, loop
        out += [box(a, [(-1, 0), (a + 3, 0)], a + 1, f"Start {side + 1}", ["\tAction {", "\t}"]),
                box(a + 1, [(a, 0)], a + 2, f"msg_CurrentDayNight_{side + 1}",
                    ["\tNum_Gizmos 1", "\tGizmo {", '\t\tType "Message"', '\t\tName "msg_CurrentDayNight"', "\t}"]),
                box(a + 2, [(a + 1, side)], a + 3, ("Day", "Night")[side] + " Doors", doors(on, off)),
                box(a + 3, [(a + 2, 0)], a, f"Loop {side + 1}", ["\tCondition {", "\t\tType Loop", "\t}"])]
    return "\n".join(out).encode()


def row(name, folder):
    """The levels.txt row of the new level: its own folder and tech folder, a hub (no story, no completion), unlit
    like the harbor and Hub_D, with no background level."""
    win = folder.replace("/", "\\")
    return (f"level_start\r\ndir \"{win}\"\r\nfile \"{name}\"\r\ncommon_dir \"{win}\\TECH\"\r\n"
            f"common_file \"{name}_TECH\"\r\nhub_level\r\nunlit\r\nno_background_levels\r\nlevel_end\r\n")


def files(name, parts, polygons, rails, doors):
    """{archive path: bytes} of the new level (name: as many letters as Hub_D), in levels/hub/<name>/.
    parts: scene(); polygons: terr.build; rails: camera(); doors: [door()] for the room's .giz (with a door to a
    _Freeplay level, a .git switches the doors by day and night: day_night_git)."""
    old, src = TEMPLATE
    folder = f"Hub/{name}"
    dst = f"levels/{folder.lower()}"
    out = {}
    for f in COPIED:
        out[f"{dst}/{f.format(n=name.lower())}"] = renamed(dat.load(f"{src}/{f.format(n=old.lower())}"), old, name)
    # the light of the harbor by day: Hub_D's is a dark room lit by candles (point lights placed in it, an exposure
    # set for the dark), and the room came out nearly black with it
    out[f"{dst}/{name.lower()}_lighting.led"] = dat.load(LIGHTING)
    out[f"{dst}/{name.lower()}_nxg.gsc"] = scene(dat.load(f"{src}/{old.lower()}_nxg.gsc"), parts)
    out[f"{dst}/{name.lower()}_terr.dno"] = terr.build(dat.load(f"{src}/{old.lower()}_terr.dno"), polygons)
    out[f"{dst}/{name.lower()}_cam_nxg.gsc"] = camera(dat.load(f"{src}/{old.lower()}_cam_nxg.gsc"), rails)
    out[f"{dst}/tech/{name.lower()}_tech.giz"] = door_giz(dat.load(f"{src}/tech/{old.lower()}_tech.giz"), doors)
    # a door to a night level is on by night only, the others by day only (as Hub_D's)
    night = [r["name"].decode("latin1") for r in doors if r["target"].endswith(b"_Freeplay")]
    if night:
        day = [r["name"].decode("latin1") for r in doors if not r["target"].endswith(b"_Freeplay")]
        out[f"{dst}/tech/{name.lower()}_tech.git"] = day_night_git(day, night)
    out["levels/levels.txt.row"] = row(name, folder).encode()  # appended by tools/props.py to the levels.txt in use
    out["levels/areas.txt.area"] = f"HUB {name}".encode()  # the area the level joins (in_area), by tools/props.py
    return out


def in_area(areas, area, name):
    """areas.txt with level name added at the end of area's levels: a level of no area loads, but the game makes
    no character in it (checked: player none, with Hub_D copied whole under another name). HUB is a hub area with
    no completion points: a level there counts nothing in the completion percentage."""
    t = areas.decode("latin1")
    i = t.index(f"name {area}\r\n")
    j = t.index("area_end", i)
    if f'level "{name}"\r\n' in t[i:j]:
        return areas
    k = t.rindex('level "', i, j)
    k = t.index("\r\n", k) + 2
    return (t[:k] + f'level "{name}"\r\n' + t[k:]).encode("latin1")


def with_row(levels, row_bytes):
    """levels.txt with a row appended, unless a row already names its file."""
    name = re.search(rb'file "([^"]+)"', row_bytes).group(0)
    if name in levels:
        return levels
    return levels.rstrip(b"\r\n") + b"\r\n" + row_bytes
