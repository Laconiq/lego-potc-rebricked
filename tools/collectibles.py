"""The collectibles of every level as tables: ships in a bottle, compass treasures, red hats, gold bricks.

    python tools/collectibles.py list [folder]     totals per kind against the game's own counts
    python tools/collectibles.py table <folder>    the two tables below

<folder> holds the tables of tools/level_tables.py (gizmo_records.tsv, gizmo_instances.tsv) and, for the `waits_for`
column, those of tools/logic.py (logic_chains.tsv): run them first. Default: extracted/levels.

- collectibles.tsv         one row per place a collectible can be taken: kind, film, area, level, zone (the `_a`
                           part), its number in the area, name, position, the gizmo that holds it, where it is
                           drawn, a trail's icon, what the files say it needs, what the level's logic waits for
                           before showing it
- collectible_totals.tsv   counts per level, per area, per film and per kind, with the game's own count

How each kind is stored, what is read in the game's code and what is inferred: docs/collectibles.md.
"""
import collections
import json
import re
import sys
from pathlib import Path

import guard

# The game's own counts (docs/save.md, "What counts, and for how much").
GAME = {"ship_in_bottle": 200, "compass_treasure": 160, "red_hat": 20, "gold_brick": 85}
# The letter of a GizmoPickup record for each kind (docs/level-files.md, `type`).
LETTERS = {"m": "ship_in_bottle", "r": "red_hat", "G": "gold_brick"}
TOKEN = re.compile(r'"[^"]*"|\S+')
COLUMNS = ("kind", "film", "area", "level", "zone", "number", "name", "alternatives", "counts", "x", "y", "z",
           "holder", "drawn_at", "icon", "starts", "needs", "waits_for", "file")


def words(line):
    """The words of a line of a game text file, comments (`;`, `//`) and quotes left out."""
    line = re.split(r";|//", line)[0]
    return [w.strip('"') for w in TOKEN.findall(line)]


def blocks(text, start, end):
    """The blocks of a text file between two keywords: a list of lists of words."""
    out, block = [], None
    for line in text.splitlines():
        w = words(line)
        if not w:
            continue
        low = w[0].lower()
        if low == start:
            block = []
        elif low == end:
            if block is not None:
                out.append(block)
            block = None
        elif block is not None:
            block.append(w)
    return out


def text(path):
    import dat
    return dat.load(path).decode("latin-1") if path in dat.A else ""


def slash(s):
    return s.replace("\\", "/").lower()


class Game:
    """What the game's own lists say: the levels (levels.txt), the areas (areas.txt), the films (episodes.txt)."""

    def __init__(self):
        self.levels = {}      # lower name -> {"name", "giz", "flags"}
        self.by_giz = {}      # giz path -> level name, the first level that loads it
        for block in blocks(text("levels/levels.txt"), "level_start", "level_end"):
            row = {w[0].lower(): (w[1] if len(w) > 1 else "") for w in block}
            if "file" not in row or "test_level" in row:
                continue
            giz = f"levels/{slash(row.get('common_dir') or row.get('dir', ''))}/" \
                  f"{(row.get('common_file') or row['file']).lower()}.giz"
            self.levels[row["file"].lower()] = {"name": row["file"], "giz": giz, "flags": set(row)}
            self.by_giz.setdefault(giz, row["file"])
        self.areas = []       # the areas the game keeps, in the file's order
        self.area_of = {}     # lower level name -> area
        for block in blocks(text("levels/areas.txt"), "area_start", "area_end"):
            row = {w[0].lower(): (w[1] if len(w) > 1 else "") for w in block}
            if "test_area" in row or not row.get("dir") or not row.get("file"):
                continue
            area = {"name": row.get("name", ""), "file": row["file"], "dir": "levels/" + slash(row["dir"]),
                    "flags": set(row), "film": "",
                    "levels": [w[1] for w in block if w[0].lower() == "level" and len(w) > 1]}
            if not any(x.lower() in self.levels for x in area["levels"]):
                continue
            self.areas.append(area)
            for level in area["levels"]:
                if "guest" not in [w[-1].lower() for w in block if w[0].lower() == "level" and w[1] == level]:
                    self.area_of.setdefault(level.lower(), area)
        for n, block in enumerate(blocks(text("levels/episodes.txt"), "episode_start", "episode_end"), 1):
            for w in block:
                if w[0].lower() == "area" and len(w) > 1:
                    for area in self.areas:
                        if area["file"].lower() == w[1].lower():
                            area["film"] = str(n)

    def place(self, level):
        """(film, area file, level name, zone) of a level by name, whatever its case."""
        row = self.levels.get(level.lower())
        name = row["name"] if row else level
        area = self.area_of.get(level.lower())
        if not area:
            return "", "", name, ""
        zone = name[len(area["file"]) + 1:].lower() if name.lower().startswith(area["file"].lower() + "_") else ""
        return area["film"], area["file"], name, zone


def supercounters(area_text):
    """The supercounters of an area's text file: each a list of (pickup, level, gizmo it is drawn at). The game's
    reader is 0x865060; a counter holds 25 pickups at most."""
    out = []
    for block in blocks(area_text, "supercounter_start", "supercounter_end"):
        members = []
        for w in block:
            if w[0].lower() == "pickup" and len(w) > 1:
                given = {w[i].lower(): w[i + 1] for i in range(2, len(w) - 1, 2)}
                members.append((w[1], given.get("in_level", ""), given.get("draw_at_gizmo", "")))
        out.append(members)
    return out


def trails(compass_text):
    """The trails of an area's compass.txt, in the file's order: name, icon, level, waypoints, the flags given. The
    game's reader is 0x80f060; it keeps eight trails."""
    out = []
    for block in blocks(compass_text, "trail_start", "trail_end"):
        trail = {"name": "", "icon": "", "level": "", "waypoints": [], "flags": []}
        for w in block:
            low = w[0].lower()
            if low in ("name", "icon", "level") and len(w) > 1:
                trail[low] = w[1]
            elif low == "waypoint" and len(w) > 1:
                trail["waypoints"].append(w[1])
            elif low in ("freeplay", "only_in_current_level", "checkrouteavailability", "off_at_start"):
                trail["flags"].append(low)
        out.append(trail)
    return out


def rows_of(path):
    """A table of another tool as dicts, or nothing when it is not there."""
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, line.split("\t"))) for line in lines[1:]]


class Tables:
    """The gizmos of the level tables, by file and name, and what the logic waits for before each effect."""

    def __init__(self, folder):
        folder = Path(folder)
        self.missing = [n for n in ("gizmo_records", "gizmo_instances", "logic_chains")
                        if not (folder / f"{n}.tsv").exists()]
        self.pickups = collections.defaultdict(list)  # giz -> [record]
        self.where = collections.defaultdict(dict)    # giz -> lower name -> (type, x, y, z)
        for r in rows_of(folder / "gizmo_instances.tsv"):
            self.where[r["file"]].setdefault(r["name"].lower(), (f"{r['type']} {r['name']} ({r['template']})",
                                                                 r["x"], r["y"], r["z"]))
        for r in rows_of(folder / "gizmo_records.tsv"):
            self.where[r["file"]].setdefault(r["name"].lower(), (f"{r['type']} {r['name']}", r["x"], r["y"], r["z"]))
            if r["type"] == "GizmoPickup":
                fields = json.loads(r["fields"])
                self.pickups[r["file"]].append({"name": r["name"], "x": r["x"], "y": r["y"], "z": r["z"],
                                                "letter": fields.get("type", ""), "flags": fields.get("flags", 0),
                                                "rides": r.get("rides", "")})
        self.chains = collections.defaultdict(list)   # folder of the level -> [(effect, waits_for)]
        for r in rows_of(folder / "logic_chains.tsv"):
            self.chains[level_folder(r["file"])].append((r["effect"], r["waits_for"]))

    def waits(self, giz, *effects):
        """What the logic of a level waits for before one of these effects, without repeats."""
        wanted = [e.lower() for e in effects]
        out = []
        for effect, waits_for in self.chains.get(level_folder(giz), ()):
            if effect.lower() in wanted and waits_for and waits_for not in out:
                out.append(waits_for)
        return " | ".join(out)


def level_folder(path):
    """The folder of the level a tech file belongs to."""
    folder = path.rsplit("/", 1)[0]
    return folder[:-5] if folder.endswith("/tech") else folder


def special(game, giz):
    """The `specialminikit` lines of a level's own text file: pickup name -> the scene object it is drawn at."""
    folder = level_folder(giz)
    out = {}
    for line in text(f"{folder}/{folder.rsplit('/', 1)[1]}.txt").splitlines():
        w = words(line)
        if w and w[0].lower() in ("specialminikit", "specialminikits"):
            given = {w[i].lower(): w[i + 1] for i in range(1, len(w) - 1) if w[i].lower() in ("pickup", "at_object",
                                                                                               "at_gizmo")}
            if "pickup" in given:
                out[given["pickup"].lower()] = given.get("at_object") or given.get("at_gizmo", "")
    return out


def collect(folder="extracted/levels"):
    """Every row of collectibles.tsv as a dict, and the notes on what did not resolve."""
    game, tables = Game(), Tables(folder)
    notes = [f"{n}.tsv is missing in {folder}: run tools/level_tables.py and tools/logic.py first"
             for n in tables.missing]
    rows = []
    story = [a for a in game.areas if "minikit" in a["flags"]]

    def row(kind, level, number, name, giz="", record=None, **more):
        film, area, level_name, zone = game.place(level)
        r = dict.fromkeys(COLUMNS, "")
        r.update(kind=kind, film=film, area=area, level=level_name, zone=zone, number=number, name=name, file=giz)
        if record:
            r.update(x=record["x"], y=record["y"], z=record["z"], holder=f"GizmoPickup {record['name']}",
                     starts="hidden" if record["flags"] & 1 else "shown", drawn_at=record["rides"])
        r.update(more)
        rows.append(r)
        return r

    # Ships in a bottle: the pickups of letter `m`, the ones of a supercounter being one ship.
    for area in game.areas:
        counters = supercounters(text(f"{area['dir']}/{area['file'].lower()}.txt"))
        member = {}  # (lower level, lower pickup) -> (counter, gizmo it is drawn at)
        for n, members in enumerate(counters):
            for pickup, level, gizmo in members:
                member.setdefault((level.lower(), pickup.lower()), (n, gizmo))
        ships, number = [], {}
        for level in area["levels"]:
            if game.area_of.get(level.lower()) is not area or level.lower() not in game.levels:
                continue
            giz = game.levels[level.lower()]["giz"]
            if game.by_giz.get(giz, "").lower() != level.lower():
                continue
            drawn = special(game, giz)
            for record in tables.pickups.get(giz, ()):
                if LETTERS.get(record["letter"]) != "ship_in_bottle":
                    continue
                counter = member.get((level.lower(), record["name"].lower()))
                key = ("counter", counter[0]) if counter else (level.lower(), record["name"].lower())
                number.setdefault(key, len(number) + 1)
                ships.append((level, giz, record, counter, number[key], drawn.get(record["name"].lower(), "")))
        counts = "yes" if "minikit" in area["flags"] else "no"
        for level, giz, record, counter, n, drawn in ships:
            name = record["name"]
            more = {"counts": counts,
                    "waits_for": tables.waits(giz, f"GizmoPickup {name}", f"SetGizmoVisibility name={name} TRUE")}
            if counter:
                size = sum(1 for s in ships if s[3] and s[3][0] == counter[0])
                more["alternatives"] = f"supercounter {counter[0] + 1} of the area: one ship for its {size} pickups"
                more["drawn_at"] = counter[1]
            if drawn:
                more["drawn_at"] = drawn
            row("ship_in_bottle", level, n, name, giz, record, **more)
        for n, members in enumerate(counters):
            for pickup, level, _ in members:
                giz = game.levels.get(level.lower(), {}).get("giz", "")
                letters = [p["letter"] for p in tables.pickups.get(giz, ()) if p["name"].lower() == pickup.lower()]
                if not letters:
                    notes.append(f"{area['file']}: supercounter {n + 1} names the pickup {pickup} of {level}, "
                                 f"which the level does not have")
        if "minikit" in area["flags"] and len(number) != 10 and not tables.missing:
            notes.append(f"{area['file']}: {len(number)} ships in a bottle, the game shows 10 per area")

    # Compass treasures: the trails of each area's compass.txt, the last waypoint being the treasure's place.
    for area in game.areas:
        for n, trail in enumerate(trails(text(f"{area['dir']}/compass.txt")), 1):
            level = trail["level"]
            giz = game.levels.get(level.lower(), {}).get("giz", "")
            end = trail["waypoints"][-1] if trail["waypoints"] else ""
            found = tables.where.get(giz, {}).get(end.lower())
            if not found and not tables.missing:
                notes.append(f"{area['file']}: the waypoint {end} of the trail {trail['name']} is not in {level}")
            holder, x, y, z = found or (end, "", "", "")
            needs = []
            if "freeplay" in trail["flags"]:
                needs.append("free play")
            if "only_in_current_level" in trail["flags"]:
                needs.append("offered only in its own level")
            if "checkrouteavailability" in trail["flags"]:
                needs.append("offered only when a route leads there")
            if "off_at_start" in trail["flags"]:
                needs.append("off until the logic turns it on")
            name = trail["name"]
            row("compass_treasure", level, n, name, giz, counts="yes" if area in story else "no",
                x=x, y=y, z=z, holder=holder, needs="; ".join(needs),
                drawn_at=" > ".join(trail["waypoints"][:-1]),
                icon=trail["icon"],
                waits_for=tables.waits(giz, f"SetCompassTrailComplete name={name} TRUE",
                                       f"SetCompassTrailComplete name={name}"))

    # Red hats and the harbor's gold bricks: pickups of letters `r` and `G` in the levels of the harbor.
    import savefile
    hats = [v.lower() for v in savefile.VARIABLES[:20]]
    for area in game.areas:
        for level in area["levels"]:
            giz = game.levels.get(level.lower(), {}).get("giz", "")
            if game.by_giz.get(giz, "").lower() != level.lower() or game.area_of.get(level.lower()) is not area:
                continue
            for record in tables.pickups.get(giz, ()):
                kind, name = LETTERS.get(record["letter"]), record["name"]
                if kind == "red_hat":
                    known = name.lower() in hats
                    row(kind, level, hats.index(name.lower()) if known else "", name, giz, record,
                        counts="yes" if known else "no",
                        waits_for=tables.waits(giz, f"SetAIMessage Name={name} Val=1"))
                    if not known:
                        notes.append(f"{level}: the red hat {name} is not one of the 20 variables the save keeps")
                elif kind == "gold_brick":
                    of = game.levels.get(name.lower())
                    row(kind, level, "", f"harbor level {of['name'] if of else name}", giz, record,
                        counts="yes" if of and "has_goldbrick" in of["flags"] else "no",
                        waits_for=tables.waits(giz, f"GizmoPickup {name}"))

    # The other gold bricks are given, not picked up: one per rule the game's total counts (0x89c1c0).
    for area in game.areas:
        if area["flags"] & {"hub_area", "no_completion_points", "bonus_area"}:
            continue
        status = next((x for x in area["levels"] if x.lower().endswith("_status")), area["levels"][0])
        rules = ["area completed"]
        if "true_hero" in area["flags"]:
            rules.append("true pirate")
        if "minikit" in area["flags"]:
            rules += ["all ten ships in a bottle", "all eight compass treasures"]
        for rule in rules:
            r = row("gold_brick", status, "", rule, counts="yes", holder="given by the game, no gizmo")
            r["level"], r["zone"] = "", ""
    for n, r in enumerate([r for r in rows if r["kind"] == "gold_brick"], 1):
        r["number"] = n
    return rows, notes


def totals(rows):
    """(scope, film, area, level, kind, count, places, game_count): a collectible with several places counts once,
    under the level that holds all of them or under `several`."""
    things = collections.defaultdict(set)  # (kind, film, area, number) -> levels
    places = collections.Counter()
    for r in rows:
        if r["counts"] != "yes":
            continue
        things[(r["kind"], r["film"], r["area"], r["number"])].add(r["level"])
        places[(r["kind"], r["film"], r["area"], r["level"])] += 1
    count = collections.Counter()
    for (kind, film, area, _), levels in things.items():
        level = next(iter(levels)) if len(levels) == 1 else "several"
        count[("level", film, area, level, kind)] += 1
        count[("area", film, area, "", kind)] += 1
        count[("film", film, "", "", kind)] += 1
        count[("game", "", "", "", kind)] += 1
    out = []
    order = {"level": 0, "area": 1, "film": 2, "game": 3}
    for (scope, film, area, level, kind), n in sorted(count.items(), key=lambda kv: (order[kv[0][0]], kv[0][1:])):
        if scope == "level":
            p = places[(kind, film, area, level)] if level != "several" else ""
        else:
            p = sum(v for (k, f, a, _), v in places.items()
                    if k == kind and (scope == "game" or f == film) and (scope != "area" or a == area))
        out.append((scope, film, area, level, kind, n, p, GAME[kind] if scope == "game" else ""))
    return out


def write(path, head, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(head) + "\n")
        for r in rows:
            f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
    return f"{Path(path).name}: {len(rows)} rows"


def table(out):
    out = Path(out)
    rows, notes = collect(out)
    done = [write(out / "collectibles.tsv", COLUMNS, [[r[c] for c in COLUMNS] for r in rows]),
            write(out / "collectible_totals.tsv",
                  ("scope", "film", "area", "level", "kind", "count", "places", "game_count"), totals(rows))]
    return "\n".join(done + notes)


def listing(folder):
    rows, notes = collect(folder)
    lines = [f"{'kind':18}{'found':>6}{'places':>8}{'game':>6}"]
    for scope, _, _, _, kind, n, places, game in totals(rows):
        if scope == "game":
            lines.append(f"{kind:18}{n:>6}{places:>8}{game:>6}" + ("" if n == game else "   DIFFERENT"))
    left = collections.Counter(r["kind"] for r in rows if r["counts"] != "yes")
    for kind, n in sorted(left.items()):
        lines.append(f"{kind}: {n} more places that the game does not count (the harbor, The Ride)")
    return "\n".join(lines + notes)


if __name__ == "__main__":
    guard.limit()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "table" and len(sys.argv) == 3:
        print(table(sys.argv[2]))
    elif cmd == "list" and len(sys.argv) <= 3:
        print(listing(sys.argv[2] if len(sys.argv) == 3 else "extracted/levels"))
    else:
        sys.exit(__doc__)
