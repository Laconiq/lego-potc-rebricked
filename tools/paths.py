"""The paths of every level, as tables: camera rails, AI routes, splines. Notes: docs/paths.md.

    python tools/paths.py table <folder>
    python tools/paths.py splines <archive path of a .gsc>

- paths.tsv: one row per path: level, file, kind, the path's place in the file, name, point count, length (of the
  straight lines through its points), closed or not, who uses it, and the values the file holds for the whole path;
- path_points.tsv: one row per point: position, and the values the file holds for that point (handles of a knot,
  radius of a wander point, angle of a door point, distance, angles and times of a camera shot);
- camera_socks.tsv: one row per setting of each camera zone (`sock_start NN` ... `sock_end` of a level's text
  files), the zone being what follows the rails `sock_<role>_NN`;
- path_kinds.tsv: every kind of path found, with counts, laid out here or not, and where it is read.

Kinds laid out: camera_rail and scene_spline (the spline list of a scene, .gsc), crawly_spline, led_spline, wander,
ai_link and locator_set (level editor files, .led), door_path, minicut, tightrope and zipup (.giz), compass_trail
(by reference to collectibles.tsv).
"""
import json
import re
import struct
import sys
from pathlib import Path

import guard

import dat
import led
import level_tables
import nu20

# the rails of a camera zone, in the order of the game's own list of prefixes (0xe09fdc, 12 pointers)
SOCK_ROLES = ("cam", "a", "b", "c", "d", "mid", "left", "right", "look", "lateral", "trackin", "limit")
RAIL = re.compile(r"sock_(%s)_(\d+)$" % "|".join(SOCK_ROLES), re.I)
# the splines the game looks for by name in a level (the list at 0xe1b5a8, given to 0x7f29e0)
GAME_SPLINES = ("start", "start_cam", "point_cam", "finish_line", "cam_start", "split", "map_cam", "map_look",
                "e1_entrance", "e2_entrance", "e3_entrance", "e4_entrance", "e5_entrance", "e6_entrance",
                "jabba_entrance1", "custom_cam", "turn_around_flying_outer", "turn_around_flying_inner",
                "turn_around_water_outer", "turn_around_water_inner", "turn_around_swim", "custard", "bonus_zone_1",
                "bonus_zone_2", "bonus_zone_3", "bonus_zone_4", "bonus_zone_5", "mission_cam", "campos", "camlook")
# the words of a `sock_start` block (the game's table at 0xe0a010, 70 rows {name, function})
SOCK_WORDS = ("circuit", "current_speed", "mid_range_inner", "mid_range_outer", "mid_force_yscale", "mid_force",
              "mid_force_down", "cam_scale_lateral", "cam_look_ratio", "cam_look_ratio_y", "split_cam_look_ratio",
              "split_cam_look_ratio_y", "campos_seek", "camang_seek", "cam_segments_ahead", "cam_lateral_ratio",
              "cam_vertical_ratio", "cam_offset", "cam_x_offset", "cam_y_offset", "cam_z_offset", "veh_offset",
              "veh_x_offset", "veh_y_offset", "veh_z_offset", "look_damp", "veh_look_damp", "look_ahead",
              "veh_look_ahead", "pull_back", "veh_pull_back", "split_cam_offset", "split_cam_x_offset",
              "split_cam_y_offset", "split_cam_z_offset", "cam_raise_in_y", "cam_rail_offset", "cam_arena_offset",
              "offset_blend_ratio", "offset_blend_x_ratio", "offset_blend_y_ratio", "offset_blend_z_ratio",
              "split_offset_blend_ratio", "split_offset_blend_x_ratio", "split_offset_blend_y_ratio",
              "split_offset_blend_z_ratio", "cam_dist_to_target_xz", "cam_pullback_yref", "cam_offset_y_rail",
              "cam_dist_to_target", "veh_cam_dist_to_target", "split_cam_dist_to_target_xz",
              "split_cam_dist_to_target", "cam_dist_ratio", "split_cam_dist_ratio", "ignore_socks", "y_limits",
              "turn_off", "name", "tagname", "drawname", "move_angle", "cam_behind_setting", "cam_blend_time",
              "cam_1player_zoom", "cam_pullback_ratio", "cam_pullback_ratio_xz", "split_cam_pullback_ratio",
              "split_cam_pullback_ratio_xz")
SUBFOLDERS = ("tech", "ai", "freeplay")  # folders of a level that hold its side files
TEXT_KINDS = (".txt", ".scp", ".git", ".giz", ".led")


def scene_splines(d):
    """[(name, [(x, y, z)])] of a scene (.gsc): its spline list, which follows the textures.

    The list is read by 0x4d18f0, an item by 0x4ce290: a key, then an array of float3 points. The key is a u32 from
    NU20 version 12 (a u16 before), the offset of the item's name in the scene's name table (`NTBL`). The list comes
    after the three arrays of `TXGH` (docs/nu20.md); a u16 array and `BNDS` follow it, which is checked here."""
    nu = d.index(b"02UN")
    version = struct.unpack_from(">I", d, nu + 4)[0]
    table_at = d.index(b"LBTN", nu)
    table = d[table_at + 12:table_at + 12 + struct.unpack_from(">I", d, table_at + 8)[0]]
    r = nu20.Reader(d, nu20.find_chunk(d, "TXGH", nu20.TXGH_VERSIONS))
    textures = r.chunk("TXGH")
    r.raw(4 * r.u32())
    r.array(lambda: nu20.texture_entry(r, textures))
    r.array(r.u32)
    items = r.array(lambda: (r.u32() if version >= 12 else r.u16(),
                             r.array(lambda: struct.unpack(">3f", r.raw(12)))))
    new, count, ref = r.header()
    if new:
        r.raw(2 * count)
    if r.raw(4) != b"SDNB":
        raise ValueError(f"the spline list does not end at BNDS ({r.p - 4:#x})")
    out = []
    for key, points in items:
        if not isinstance(points, list):
            raise ValueError("a spline that refers to another array")
        out.append((table[key:table.index(b"\0", key)].decode("latin-1"), points))
    return out


def socks(text):
    """[(number, [(word, value)])] of the `sock_start <number>` ... `sock_end` blocks of a level text file, as the
    game's reader takes them (0x69a590): a word is looked up only inside a block."""
    out, block = [], None
    for line in text.splitlines():
        line = re.split(r"//|;", line)[0].strip()
        words = line.split(None, 1)
        if not words:
            continue
        low = words[0].lower()
        if block is None:
            if low == "sock_start":
                block = []
                out.append((words[1].strip() if len(words) > 1 else "", block))
        elif low == "sock_end":
            block = None
        else:
            block.append((low, words[1].strip() if len(words) > 1 else ""))
    return out


def level_dir(path):
    """The folder of the level a file belongs to: its own, or the one above `tech`, `ai` or `freeplay`."""
    parts = path.lower().split("/")[:-1]
    while len(parts) > 1 and parts[-1] in SUBFOLDERS:
        parts.pop()
    return "/".join(parts)


def length(points, closed=False):
    points = [p[:3] for p in points]
    if closed and len(points) > 1:
        points = points + points[:1]
    return sum(sum((a - b) ** 2 for a, b in zip(p, q)) ** 0.5 for p, q in zip(points, points[1:]))


def short(v):
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, (list, tuple)):
        return [short(x) for x in v]
    if isinstance(v, dict):
        return {k: short(x) for k, x in v.items()}
    return v


def packed(values):
    return json.dumps(short(values), separators=(",", ":"), ensure_ascii=True) if values else ""


class Tables:
    def __init__(self):
        self.paths = ["level\tfile\tkind\tpath\tname\tpoints\tlength\tclosed\tused_by\tvalues"]
        self.points = ["file\tkind\tpath\tname\tpoint\tx\ty\tz\tvalues"]
        self.socks = ["level\tfile\tsock\tsetting\tvalue\tknown_word\trails"]
        self.kinds = {}       # kind -> [paths, points, set of files]
        self.unread = []      # (file, what, why)
        self.number = {}      # file -> paths so far

    def add(self, file, kind, name, points, closed="", used_by="", values=None, point_values=None, measure=True):
        """One path. points: [(x, y, z) or None for a point without a position]."""
        n = self.number[file] = self.number.get(file, 0) + 1
        known = [p for p in points if p is not None]
        size = f"{length(known, closed == 1):.3f}" if measure and len(known) == len(points) and points else ""
        self.paths.append(f"{level_dir(file).rsplit('/', 1)[-1]}\t{file}\t{kind}\t{n}\t{name}\t{len(points)}\t{size}\t"
                          f"{closed}\t{used_by}\t{packed(values)}")
        for i, p in enumerate(points):
            xyz = "\t".join(f"{v:.4f}" for v in p[:3]) if p is not None else "\t\t"
            self.points.append(f"{file}\t{kind}\t{n}\t{name}\t{i}\t{xyz}\t"
                               f"{packed(point_values[i]) if point_values else ''}")
        k = self.kinds.setdefault(kind, [0, 0, set()])
        k[0] += 1
        k[1] += len(points)
        k[2].add(file)


def corpus():
    """{level folder: [(file, lower-case text)]} of the text, script, logic, gizmo and editor files of each level,
    and [(file, text)] of the scripts every level shares (`scripts/`)."""
    by_level, shared = {}, []
    for k in sorted(dat.A):
        low = k.lower()
        if not low.endswith(TEXT_KINDS):
            continue
        if low.startswith("levels/"):
            by_level.setdefault(level_dir(k), []).append((k, dat.load(k).decode("latin-1").lower()))
        elif low.startswith("scripts/") and low.endswith(".scp"):
            shared.append((k, dat.load(k).decode("latin-1").lower()))
    return by_level, shared


def named_in(name, files, skip="", limit=6):
    """The files whose content holds the name as a whole word."""
    word = re.compile(r"(?<![a-z0-9_])" + re.escape(name.lower()) + r"(?![a-z0-9_])")
    found = [k.rsplit("/", 1)[-1] for k, text in files if k != skip and word.search(text)]
    return found[:limit] + ([f"+{len(found) - limit}"] if len(found) > limit else [])


def script_users(name, files):
    """The scripts that give the name to a spline command: `Wander <name>`, `wander=<name>`, `spline=<name>`, or
    `SetSplineFromArea=<start of the name>`."""
    n = re.escape(name.lower())
    exact = re.compile(r"(?:\bwander[ \t]+\"?|wander=|spline=)" + n + r"(?![a-z0-9_])")
    out = []
    for k, text in files:
        if not k.lower().endswith(".scp"):
            continue
        if exact.search(text):
            out.append(k)
        else:
            for area in re.findall(r"setsplinefromarea=(\w+)", text):
                if name.lower().startswith(area) and name.lower() != area:
                    out.append(f"{k} (SetSplineFromArea={area})")
                    break
    return out


def scenes(t, by_level):
    """The spline list of every scene: camera rails by their name, the others as scene splines."""
    sock_files = {}
    for folder, files in by_level.items():
        for k, text in files:
            if k.lower().endswith(".txt") and "sock_start" in text:
                blocks = socks(dat.load(k).decode("latin-1"))
                sock_files.setdefault(folder, []).append((k, blocks))
    rails = {}  # (level folder, sock number) -> {role}
    for k in sorted(dat.A):
        if not k.lower().endswith(".gsc"):
            continue
        try:
            found = scene_splines(dat.load(k))
        except (ValueError, struct.error, EOFError, IndexError) as e:
            t.unread.append((k, "scene spline list", str(e)[:80]))
            continue
        folder = level_dir(k)
        for name, points in found:
            m = RAIL.match(name)
            closed = int(len(points) > 2 and points[0] == points[-1])
            if m:
                number = int(m.group(2))
                rails.setdefault((folder, number), set()).add(m.group(1).lower())
                users = [f.rsplit("/", 1)[-1] for f, blocks in sock_files.get(folder, [])
                         if any(s.isdigit() and int(s) == number for s, _ in blocks)]
                t.add(k, "camera_rail", name, points, closed, f"sock {number:02d}: " + ", ".join(users)
                      if users else "", {"role": m.group(1).lower(), "sock": number})
            else:
                low = name.lower()
                if low in GAME_SPLINES:
                    users = "the game's list of level splines"
                elif re.fullmatch(r"customiser_spline\d+", low):
                    users = "the character customiser (customiser_spline%i)"
                elif re.fullmatch(r"mapspline_film\d+", low):
                    users = "the map (MapSpline_Film%i)"
                else:
                    users = ", ".join(named_in(name, by_level.get(folder, [])))
                t.add(k, "scene_spline", name, points, closed, users)
    for folder, files in sorted(sock_files.items()):
        for k, blocks in files:
            for number, settings in blocks:
                have = ",".join(sorted(rails.get((folder, int(number)), ()))) if number.isdigit() else ""
                for word, value in settings or [("", "")]:
                    t.socks.append(f"{folder.rsplit('/', 1)[-1]}\t{k}\t{number}\t{word}\t{value}\t"
                                   f"{int(word in SOCK_WORDS) if word else ''}\t{have}")


def placeable(obj):
    p = obj["Placeable"]
    return p["Name"], p["Mtx"][12:15]


def editor(t, by_level, shared):
    """The paths of the level editor files (.led): crawly splines, splines, wanders, links and locator sets."""
    for k in sorted(dat.A):
        if not k.lower().endswith(".led"):
            continue
        try:
            lists = dict(led.Led(dat.load(k)).lists)
        except (ValueError, struct.error, IndexError, StopIteration) as e:
            t.unread.append((k, "level editor file", str(e)[:80]))
            continue
        folder = level_dir(k)
        spawners = lists.get("CrawlySpawner", [])
        for cls, kind in (("CrawlySpline", "crawly_spline"), ("Spline", "led_spline")):
            for obj in lists.get(cls, []):
                name, origin = placeable(obj)
                knots = obj["Knots"]
                users = [placeable(s)[0] for s in spawners if s["Crawly Spline Name"] == name and name]
                values = {a: v for a, v in obj.items() if a not in ("_head", "_prm", "Placeable", "Knots")}
                values["origin"] = origin
                t.add(k, kind, name, [x["Pos"][:3] for x in knots], int(obj["Closed"] != 0),
                      "spawners: " + ", ".join(users) if users else "", values,
                      [{"in": x["In"][:3], "out": x["Out"][:3]} for x in knots])
        for obj in lists.get("Wander", []):
            name, pts = obj["Name"], obj["Points"]
            users = script_users(name, by_level.get(folder, []) + shared)
            users = [u.replace(folder + "/", "") if u.lower().startswith(folder + "/") else u for u in users]
            t.add(k, "wander", name, [x["Pos"] for x in pts], "", ", ".join(users),
                  {"render_flags": obj["Render Flags"]}, [{"radius": x["Radius"]} for x in pts])
        locators = lists.get("Locator", [])
        by_id = {}
        for loc in locators:
            by_id.setdefault(loc["SaveID"], loc)
        for obj in lists.get("Link", []):
            ends = [by_id.get(obj["FromSaveID"]), by_id.get(obj["ToSaveID"])]
            values = {a: v for a, v in obj.items() if a not in ("_head", "_prm", "Name")}
            t.add(k, "ai_link", obj["Name"], [e["Position"] if e else None for e in ends], "", "", values,
                  [{"locator": e["Name"]} if e else {} for e in ends])
        for obj in lists.get("Locator Set", []):
            members = [by_id.get(i) for i in obj["Indices"]]
            t.add(k, "locator_set", obj["Name"], [m["Position"] if m else None for m in members], "",
                  ", ".join(named_in(obj["Name"], by_level.get(folder, []), skip=k)),
                  {"position": obj["Position"][:3], "flags": obj["Flags"]},
                  [{"locator": m["Name"], "save_id": i} if m else {"save_id": i}
                   for m, i in zip(members, obj["Indices"])], measure=False)


def gizmos(t):
    """The paths of the gizmo files (.giz): the points walked through a door, the shots of a small cutscene, the two
    ends of a tightrope and the three points of a zip line."""
    for k in sorted(dat.A):
        if not k.lower().endswith(".giz"):
            continue
        try:
            version, sections, _ = level_tables.giz_sections(dat.load(k))
        except (ValueError, struct.error) as e:
            t.unread.append((k, "gizmo file", str(e)[:80]))
            continue
        for kind, payload in sections:
            try:
                if kind == "Door" and len(payload) > 8:
                    for d in level_tables.doors(payload, version):
                        t.add(k, "door_path", d["name"], [p[1:4] for p in d["path"]], "",
                              f"door to {d['targets'][0]}" if d["targets"][0] else "door",
                              {"use_point_angle": d["use_point_angle"], "each_player_own_point": int(d["flags"] & 0x20 != 0)},
                              [{"angle_degrees": p[4] * 360 / 65536, "unnamed": p[0]} for p in d["path"]])
                elif kind in ("MiniCut", "TightRope", "Zipup") and level_tables.count(payload):
                    for r in level_tables.type_records(kind, payload, version):
                        v = r["values"]
                        if kind == "MiniCut":
                            shots = v["shots"]
                            t.add(k, "minicut", r["name"], [s["target"] for s in shots], "", "",
                                  {a: x for a, x in v.items() if a not in ("shots", "name")},
                                  [{a: x for a, x in s.items() if a != "target"} for s in shots])
                        elif kind == "TightRope":
                            t.add(k, "tightrope", r["name"], [v["end_a"], v["end_b"]], "", "",
                                  {a: x for a, x in v.items() if a not in ("end_a", "end_b", "name")},
                                  [{"end": "a", "object": v.get("end_a_object", "")},
                                   {"end": "b", "object": v.get("end_b_object", "")}])
                        else:
                            t.add(k, "zipup", r["name"], [v["end_a"], v["hook"], v["end_b"]], "", "",
                                  {a: x for a, x in v.items() if a not in ("end_a", "hook", "end_b")},
                                  [{"role": "end_a"}, {"role": "hook"}, {"role": "end_b"}])
            except (ValueError, struct.error, KeyError) as e:
                t.unread.append((k, f"{kind} records", str(e)[:80]))


def trails(t):
    """The compass trails, by reference: their waypoints are gizmos, laid out in collectibles.tsv."""
    import collectibles
    for k in sorted(dat.A):
        if k.lower().endswith("/compass.txt"):
            for trail in collectibles.trails(dat.load(k).decode("latin-1")):
                n = t.number[k] = t.number.get(k, 0) + 1
                t.paths.append(f"{level_dir(k).rsplit('/', 1)[-1]}\t{k}\tcompass_trail\t{n}\t{trail['name']}\t"
                               f"{len(trail['waypoints'])}\t\t\tcollectibles.tsv (level {trail['level']})\t"
                               + packed({"waypoints": trail["waypoints"], "flags": trail["flags"]}))
                c = t.kinds.setdefault("compass_trail", [0, 0, set()])
                c[0] += 1
                c[1] += len(trail["waypoints"])
                c[2].add(k)


def not_laid_out():
    """The kinds of path counted and left to another table: (kind, paths, files, where, note)."""
    graphs = nodes = graph_files = animations = animation_files = cameras = camera_files = 0
    for k in sorted(dat.A):
        if not k.lower().endswith(".led"):
            continue
        lists = dict(led.Led(dat.load(k)).lists)
        g = lists.get("ConvexGraph", [])
        graphs += len(g)
        nodes += sum(len(x["Nodes"]) for x in g)
        graph_files += bool(g)
        animations += len(lists.get("Animation 2.0", []))
        animation_files += bool(lists.get("Animation 2.0"))
        cameras += len(lists.get("Camera", []))
        camera_files += bool(lists.get("Camera"))
    counts, files = {}, {}
    for k in sorted(dat.A):
        if k.lower().endswith(".giz"):
            for kind, payload in level_tables.giz_sections(dat.load(k))[1]:
                if kind in ("Ledge", "Ladder", "Pole", "Tube", "Grapple", "GizFlock"):
                    counts[kind] = counts.get(kind, 0) + (level_tables.count(payload, kind) or 0)
                    files[kind] = files.get(kind, 0) + 1
    out = [("walk_graph", graphs, graph_files, "*_ai_graph.led (class ConvexGraph)",
            f"the ground characters walk on, as convex nodes ({nodes}) and their edges: a mesh, not a path; read "
            "whole by tools/led.py"),
           ("led_animation", animations, animation_files, ".led (class Animation 2.0)",
            "keyframe tracks that move editor objects: keys, not points; read whole by tools/led.py"),
           ("led_camera", cameras, camera_files, ".led (class Camera)",
            "a camera placed in a level, one position and a field of view: objects.tsv"),
           ("scene_animation", "", "", ".gsc (ANI9 curves in ALA3)",
            "the curves that move the objects of a scene: docs/nu20.md; not counted here"),
           ("cutscene_camera", "", "", "cutscene files",
            "the cameras of the cutscenes are animated in the cutscene's own files (tools/cu2.py); not counted here")]
    notes = {"Ledge": "a ledge is one gizmo with a heading and its two neighbours by name: a chain, in "
                      "gizmo_records.tsv",
             "Ladder": "one position, a heading and a number of rungs: gizmo_records.tsv",
             "Pole": "one position, a heading and a length: gizmo_records.tsv",
             "Tube": "one position, a heading, a length and a radius: gizmo_records.tsv",
             "Grapple": "one position and a rope length: gizmo_records.tsv",
             "GizFlock": "the section is in 4 files and holds no record"}
    for kind in ("Ledge", "Ladder", "Pole", "Tube", "Grapple", "GizFlock"):
        out.append((kind.lower(), counts.get(kind, 0), files.get(kind, 0), f".giz (section {kind})", notes[kind]))
    return out


WHERE = {"camera_rail": (".gsc (spline list)", "splines named sock_<role>_<NN>; the zone NN is in camera_socks.tsv"),
         "scene_spline": (".gsc (spline list)", "every other spline of a scene; used_by is a search by name"),
         "crawly_spline": (".led (class CrawlySpline)", "where small creatures run; knots with their handles"),
         "led_spline": (".led (class Spline)", "a plain editor spline; knots with their handles"),
         "wander": (".led (class Wander)", "points with a radius, walked by characters through their script"),
         "ai_link": (".led (class Link)", "an edge between two locators, by their SaveID"),
         "locator_set": (".led (class Locator Set)", "a named set of locators, by their SaveID: an order, no length"),
         "door_path": (".giz (section Door)", "the points walked through a door"),
         "minicut": (".giz (section MiniCut)", "the shots of a small cutscene: the point is the camera's target"),
         "tightrope": (".giz (section TightRope)", "the two ends of a rope"),
         "zipup": (".giz (section Zipup)", "a zip line: end, hook, end"),
         "compass_trail": ("compass.txt", "by reference: waypoints are gizmos, positions in collectibles.tsv")}


def table(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    t = Tables()
    by_level, shared = corpus()
    scenes(t, by_level)
    editor(t, by_level, shared)
    gizmos(t)
    trails(t)
    kinds = ["kind\tpaths\tpoints\tfiles\tstatus\tsource\tnote"]
    for kind, (paths, points, files) in t.kinds.items():
        status = "by reference" if kind == "compass_trail" else "laid out"
        kinds.append(f"{kind}\t{paths}\t{points}\t{len(files)}\t{status}\t{WHERE[kind][0]}\t{WHERE[kind][1]}")
    for kind, paths, files, source, note in not_laid_out():
        kinds.append(f"{kind}\t{paths}\t\t{files}\tnot laid out\t{source}\t{note}")
    for file, what, why in t.unread:
        kinds.append(f"unread\t\t\t1\tnot decoded\t{file}\t{what}: {why}")
    for name, rows in (("paths", t.paths), ("path_points", t.points), ("camera_socks", t.socks),
                       ("path_kinds", kinds)):
        (folder / f"{name}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return len(t.paths) - 1, len(t.points) - 1, len(t.socks) - 1, len(kinds) - 1, len(t.unread)


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) == 3 and sys.argv[1] == "table":
        print("paths, points, sock settings, kinds, files not read:", table(sys.argv[2]))
    elif len(sys.argv) == 3 and sys.argv[1] == "splines":
        for name, points in scene_splines(dat.load(sys.argv[2])):
            print(name, len(points), f"{length(points):.3f}")
    else:
        sys.exit(__doc__)
