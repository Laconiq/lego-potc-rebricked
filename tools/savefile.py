"""A save of the game, read only: what a slot's file holds and how far the player is. Notes: docs/save.md.

    python tools/savefile.py list <save>             header, checksums, counts per category, percentage
    python tools/savefile.py table <save> <folder>   one TSV per category

<save> is a GAME1.LEGOPiratesSaveGameData file, or a folder that holds one (the first found is read). The file is only
ever opened for reading: this tool has no way to write a save. Work on a copy of the player's save anyway.

Level and area names come from the game's own tables when the game is installed (tools/dat.py); without it the rows
keep their numbers. Texts typed by the player (customiser names) are never shown, only whether they are there.
"""
import csv
import re
import struct
import sys
from pathlib import Path

import guard

HEADER = 0x2028           # 'HMGR' header, written by 0x46c7a0
BLOCK = 0xDD50            # one copy of the data: 0x10 of block header, 0xb540 common part, 0x2800 left to the game
SAVE = 0xB140             # the block the game plays on (0xf7db84), memset at 0x89d14c
LEVELS, LEVEL, LEVEL_SLOTS = 0x18, 0x34, 600
AREAS, AREA, AREA_SLOTS = 0x79F8, 0x14, 72
EPISODES, EPISODE, EPISODE_SLOTS = 0x7F98, 0x18, 8
BRICK_BITS, HATS_FOUND, HATS_BOUGHT = 0x8070, 0x8078, 0x8080
STUDS, PROGRESS = 0x80A0, 0x80A8
CUSTOM, CUSTOM_SIZE, CUSTOM_SLOTS, CUSTOM_NAME = 0x80BC, 0x46C, 10, 0x454
HUB_BRICKS, HUB_BRICK_SLOTS = 0xAD44, 0x14
ON_SALE, OWNED, CHARACTERS = 0xAD58, 0xADB0, 704
END_MARK = 0x075BCD15     # written after the game's own part (0x825310)
# the 27 script variables kept after the block, in the order of the exe's table at 0xc8f468
VARIABLES = ("cheat_disguises", "cheat_fastdig", "cheat_fastfix", "cheat_extratoggle", "cheat_fastbuild",
             "cheat_character_studs", "cheat_doomedrecovery", "cheat_stud_magnet", "cheat_breatheunderwater",
             "cheat_regenerate_hearts", "cheat_powerbrick_detector", "cheat_minikit_detector", "cheat_extrahearts",
             "cheat_always_score_multiply", "cheat_invincibility", "cheat_scorex2", "cheat_scorex4", "cheat_scorex6",
             "cheat_scorex8", "cheat_scorex10", "DoorToC", "DoorToB", "DoorToClips", "DoorToCustard", "DoorToBonus",
             "DoorChrome", "DoorTNTBarrel")
# completion points per thing done, set at 0x40cd60 and counted by 0x89c7a0
POINTS = {"story": 6, "true_pirate": 2, "minikit": 3, "treasure": 1, "hat_found": 2, "hat_bought": 1,
          "hub_brick": 2, "character": 1}


def checksum(data):
    """The game's hash (0x480b0c): FNV-1 started at 0xffffffff, complemented at the end."""
    value = 0xFFFFFFFF
    for byte in data:
        value = (value * 0x1000193 & 0xFFFFFFFF) ^ byte
    return value ^ 0xFFFFFFFF


def bits(data):
    return sum(bin(byte).count("1") for byte in data)


def wide(data, offset):
    """A header string: UTF-16 up to its zero. What follows the zero is memory the game did not clear: never shown."""
    text = data[offset:offset + 0x800].decode("utf-16-le", "replace")
    return text.split("\0", 1)[0]


def find(path):
    path = Path(path)
    if path.is_dir():
        found = sorted(path.rglob("*SaveGameData"))
        if not found:
            sys.exit(f"savefile.py: no *SaveGameData file under {path}")
        path = found[0]
    return path


def names():
    """([level file names], [area names]) by number, from the installed game's tables; two empty lists without it."""
    try:
        import dat
        levels = dat.load("levels/levels.txt").decode("latin-1")
        areas = dat.load("levels/areas.txt").decode("latin-1")
    except Exception:  # no game here, or archives this reader does not know: the rows keep their numbers
        return [], []
    word = lambda block, key: (re.search(rf'(?mi)^\s*{key}\s+"([^"]*)"', block) or [None, ""])[1]
    kept = [b for b in re.findall(r"(?ms)^\s*level_start\b(.*?)^\s*level_end\b", levels)
            if not re.search(r"(?m)^\s*test_level\b", b)]
    level_names = [word(b, "file") for b in kept]
    known = {n.lower() for n in level_names}
    area_names = []
    for b in re.findall(r"(?ms)^\s*area_start\b(.*?)^\s*area_end\b", areas):
        inside = [n.lower() for n in re.findall(r'(?mi)^\s*level\s+"([^"]*)"', b)]
        if (word(b, "dir") and word(b, "file") and any(n in known for n in inside)
                and not re.search(r"(?m)^\s*test_area\b", b)):
            area_names.append((re.search(r"(?m)^\s*name\s+(\S+)", b) or [None, word(b, "file")])[1])
    return level_names, area_names


def read(path):
    """Everything this tool knows of a save file, as a dict. Offsets and what each was read from: docs/save.md."""
    with open(path, "rb") as file:  # read only, always
        data = file.read()
    if data[:4] != b"HMGR" or len(data) < HEADER + BLOCK:
        sys.exit(f"savefile.py: {path} is not a save of the game (no HMGR header, or too short)")
    version, header_size, _, _, extra = struct.unpack_from("<5I", data, 4)
    start = header_size + extra
    block = data[start:start + BLOCK]
    copies = [data[o:o + BLOCK] for o in range(start + BLOCK, len(data), BLOCK)]
    block_version, percent, percent_sum, data_sum = struct.unpack_from("<IfII", block)
    s = block[0x10:0x10 + SAVE]
    tail = block[0x10 + SAVE:]
    zero, tail_version, count = struct.unpack_from("<IIB", tail)
    values = tail[9:9 + count]
    save = {
        "path": str(path), "size": len(data), "header_version": version, "header_size": header_size,
        "title": wide(data, 0x28), "file_name": wide(data, 0x828), "saved": wide(data, 0x1828),
        "copies": 1 + len(copies), "copies_identical": all(c == block[:len(c)] for c in copies),
        "last_copy_bytes": len(copies[-1]) if copies else BLOCK,
        "block_version": block_version, "percent": percent,
        "percent_sum_ok": checksum(block[4:8]) == percent_sum, "data_sum_ok": checksum(block[0x10:]) == data_sum,
        "tail_version": tail_version, "end_mark_ok": struct.unpack_from("<I", tail, 9 + count)[0] == END_MARK,
        "variables": [(VARIABLES[i] if i < len(VARIABLES) else f"variable_{i}", v / 16) for i, v in enumerate(values)],
        "options": list(s[4:14]) + list(struct.unpack_from("<fI", s, 0x10)), "byte_1": s[1],
        "studs": struct.unpack_from("<Q", s, STUDS)[0],
        "points": struct.unpack_from("<H", s, PROGRESS)[0], "bricks": s[PROGRESS + 2],
        "points_total_reached": bool(s[PROGRESS + 3] & 1), "bricks_total_reached": bool(s[PROGRESS + 3] & 2),
        "play_time": struct.unpack_from("<f", s, 0x80B8)[0],
        "hats_found": [bool(s[HATS_FOUND + i // 8] >> i % 8 & 1) for i in range(64)],
        "hats_bought": [bool(s[HATS_BOUGHT + i // 8] >> i % 8 & 1) for i in range(64)],
        "brick_bits": bits(s[BRICK_BITS:BRICK_BITS + 8]),
        "hub_brick_bytes": sum(1 for b in s[HUB_BRICKS:HUB_BRICKS + HUB_BRICK_SLOTS] if b),
        "on_sale": [bool(s[ON_SALE + i // 8] >> i % 8 & 1) for i in range(CHARACTERS)],
        "owned": [s[OWNED + i] for i in range(CHARACTERS)],
    }
    save["levels"] = []
    for i in range(LEVEL_SLOTS):
        r = s[LEVELS + i * LEVEL:LEVELS + (i + 1) * LEVEL]
        flags = r[0x2B]
        save["levels"].append({
            "level": i, "used": any(r), "story_done": bool(flags & 1), "free_play_done": bool(flags & 2),
            "visited": bool(flags & 4), "hat_found": bool(flags & 0x10), "gold_brick": bool(flags & 0x20),
            "flag_40": bool(flags & 0x40), "byte_29": r[0x29], "byte_2a": r[0x2A],
            "minikits": r[0x28], "minikit_hashes": " ".join(f"{h:08x}" for h in struct.unpack_from("<10I", r) if h),
            "word_30": struct.unpack_from("<h", r, 0x30)[0], "word_32": struct.unpack_from("<h", r, 0x32)[0],
            "other_bytes": bits(r[0x2C:0x30])})
    save["areas"] = []
    for i in range(AREA_SLOTS):
        r = s[AREAS + i * AREA:AREAS + (i + 1) * AREA]
        save["areas"].append({
            "area": i, "used": any(r), "true_pirate_story": r[4], "true_pirate_free_play": r[5], "order": r[6],
            "minikits": r[7], "all_minikits": bool(r[9] & 1), "hat_found": bool(r[9] & 2), "flag_9_10": bool(r[9] & 0x10),
            "flag_9_40": bool(r[9] & 0x40), "four_items": r[0xA] & 0xF, "story_done": bool(r[0xA] & 0x10),
            "completed": bool(r[0xA] & 0x20), "flag_a_80": bool(r[0xA] & 0x80), "treasures": bits(r[0xE:0xF]),
            "treasure_bits": r[0xE], "float_10": struct.unpack_from("<f", r, 0x10)[0],
            "other_bytes": bits(r[0:4]) + bits(r[8:9]) + bits(r[0xB:0xE]) + bits(r[0xF:0x10])})
    save["episodes"] = [struct.unpack_from("<fIIIB", s, EPISODES + i * EPISODE) for i in range(EPISODE_SLOTS)]
    save["custom"] = []
    for i in range(CUSTOM_SLOTS):
        r = s[CUSTOM + i * CUSTOM_SIZE:CUSTOM + (i + 1) * CUSTOM_SIZE]
        save["custom"].append({"slot": i, "name": "present" if r[CUSTOM_NAME] else "empty",
                               "other_bytes_set": sum(1 for b in r[:CUSTOM_NAME] if b)})
    unread = (0, 2, 3, *range(0x8058, BRICK_BITS), *range(0x8088, STUDS), *range(0x80AC, 0x80B8),
              *range(0xACF4, HUB_BRICKS), *range(0xB070, SAVE))
    save["unread_bytes_set"] = sum(1 for o in unread if s[o])
    save["count"] = count_up(save)
    return save


def count_up(save):
    """What the save holds per category, and the completion points the game's recount (0x89c7a0) gives for it. The
    recount also reads the game's tables (which area is a story area, which roster line counts): here every record
    that is set counts, which is the same thing for the original 22 areas. Characters cannot be told from the save
    alone, so their points are what is left of the stored points."""
    areas, levels = save["areas"], save["levels"]
    c = {
        "areas completed": sum(a["completed"] for a in areas),
        "true pirate": sum(bool(a["true_pirate_story"] or a["true_pirate_free_play"]) for a in areas),
        "ships in a bottle": sum(a["minikits"] for a in areas),
        "areas with all ships in a bottle": sum(a["all_minikits"] for a in areas),
        "compass treasures": sum(a["treasures"] for a in areas),
        "areas with all compass treasures": sum(a["treasure_bits"] == 0xFF for a in areas),
        "red hats found": sum(save["hats_found"]) + sum(a["hat_found"] for a in areas) + sum(v["hat_found"] for v in levels),
        "red hats bought": sum(save["hats_bought"]),
        "gold bricks of the harbor": sum(v["gold_brick"] for v in levels) + save["brick_bits"],
        "characters owned": sum(1 for o in save["owned"] if o),
        "characters on sale": sum(save["on_sale"]),
        "levels visited": sum(v["visited"] for v in levels),
        "levels done in story": sum(v["story_done"] for v in levels),
        "levels done in free play": sum(v["free_play_done"] for v in levels),
        "ships in a bottle, by level": sum(v["minikits"] for v in levels),
    }
    points = {
        "areas completed": c["areas completed"] * POINTS["story"],
        "true pirate": c["true pirate"] * POINTS["true_pirate"],
        "areas with all ships in a bottle": c["areas with all ships in a bottle"] * POINTS["minikit"],
        "compass treasures": c["compass treasures"] * POINTS["treasure"],
        "red hats found": c["red hats found"] * POINTS["hat_found"],
        "red hats bought": c["red hats bought"] * POINTS["hat_bought"],
        "gold bricks of the harbor": c["gold bricks of the harbor"] * POINTS["hub_brick"],
    }
    bricks = (c["areas completed"] + c["true pirate"] + c["areas with all ships in a bottle"]
              + c["areas with all compass treasures"] + c["gold bricks of the harbor"] + save["hub_brick_bytes"])
    return {"counts": c, "points": points, "points_without_characters": sum(points.values()),
            "characters_counted": save["points"] - sum(points.values()), "bricks": bricks}


def show(save):
    yes = lambda ok: "ok" if ok else "WRONG"
    n = save["count"]
    total = round(save["points"] * 100 / save["percent"]) if save["percent"] > 0 else None
    print(f"{save['path']}: {save['size']} bytes")
    print(f"header    HMGR version {save['header_version']}, {save['header_size']:#x} bytes, title \"{save['title']}\", "
          f"file name \"{save['file_name']}\", saved {save['saved'] or '?'}")
    print(f"copies    {save['copies']} of {BLOCK:#x} bytes, the last one cut at {save['last_copy_bytes']:#x}: "
          f"{'all identical' if save['copies_identical'] else 'THEY DIFFER (the game reads the first)'}")
    print(f"block     version {save['block_version']}, percentage shown on the load screen {save['percent']:.1f}%")
    print(f"checksums percentage {yes(save['percent_sum_ok'])}, data {yes(save['data_sum_ok'])}, "
          f"end mark {yes(save['end_mark_ok'])} (game part version {save['tail_version']})")
    print(f"stored    {save['points']} completion points" + (f" of {total} (from the percentage)" if total else "")
          + f", {save['bricks']} gold bricks, totals reached: points {'yes' if save['points_total_reached'] else 'no'}, "
          f"bricks {'yes' if save['bricks_total_reached'] else 'no'}")
    print(f"studs     {save['studs']:,}")
    print()
    print(f"{'category':34} {'count':>6} {'points':>7}")
    for name, value in n["counts"].items():
        print(f"{name:34} {value:6} {n['points'].get(name, ''):>7}")
    print(f"{'characters counted (derived)':34} {n['characters_counted']:6} {n['characters_counted'] * POINTS['character']:7}")
    print()
    print(f"recount   {n['points_without_characters']} points without the characters; the stored {save['points']} leave "
          f"{n['characters_counted']} for the characters that count (one point each)")
    print(f"          {n['bricks']} gold bricks from the records, {save['bricks']} stored: "
          f"{'they agree' if n['bricks'] == save['bricks'] else 'THEY DIFFER'}")
    on = [name for name, value in save["variables"] if value]
    print(f"variables {len(save['variables'])} kept, {len(on)} not zero")
    print(f"customiser {sum(1 for c in save['custom'] if c['name'] == 'present')} of {len(save['custom'])} slots named "
          f"(names not shown)")
    print(f"unread    {save['unread_bytes_set']} bytes set in the parts of the block this tool does not read")


def table(save, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    level_names, area_names = names()

    def write(name, head, rows):
        with open(folder / name, "w", newline="", encoding="utf-8") as out:
            sheet = csv.writer(out, delimiter="\t", lineterminator="\n")
            sheet.writerow(head)
            sheet.writerows(rows)
        return len(rows)

    flag = lambda value: int(value) if isinstance(value, bool) else value
    n = save["count"]
    done = {}
    done["summary.tsv"] = write("summary.tsv", ("field", "value"), [
        (k, flag(save[k])) for k in ("size", "header_version", "header_size", "title", "file_name", "saved", "copies",
                                     "copies_identical", "block_version", "percent", "percent_sum_ok", "data_sum_ok",
                                     "end_mark_ok", "tail_version", "points", "bricks", "points_total_reached",
                                     "bricks_total_reached", "studs", "play_time", "byte_1", "unread_bytes_set")]
        + [(f"option_{i}", v) for i, v in enumerate(save["options"])])
    done["progress.tsv"] = write("progress.tsv", ("category", "count", "points"), [
        (k, v, n["points"].get(k, "")) for k, v in n["counts"].items()]
        + [("characters counted (derived)", n["characters_counted"], n["characters_counted"]),
           ("gold bricks from the records", n["bricks"], "")])
    keys = [k for k in save["areas"][0] if k != "used"]
    last = max([a["area"] for a in save["areas"] if a["used"]] + [len(area_names) - 1])
    done["areas.tsv"] = write("areas.tsv", ["name"] + keys, [
        [area_names[a["area"]] if a["area"] < len(area_names) else ""] + [flag(a[k]) for k in keys]
        for a in save["areas"][:last + 1]])
    keys = [k for k in save["levels"][0] if k != "used"]
    done["levels.tsv"] = write("levels.tsv", ["name"] + keys, [
        [level_names[v["level"]] if v["level"] < len(level_names) else ""] + [flag(v[k]) for k in keys]
        for v in save["levels"] if v["used"] or v["level"] < len(level_names)])
    done["characters.tsv"] = write("characters.tsv", ("number", "on_sale", "owned"), [
        (i, int(save["on_sale"][i]), save["owned"][i]) for i in range(CHARACTERS) if save["on_sale"][i] or save["owned"][i]])
    hats = max(20, max([i + 1 for i in range(64) if save["hats_found"][i] or save["hats_bought"][i]] + [0]))
    variables = dict(save["variables"])
    done["red_hats.tsv"] = write("red_hats.tsv", ("number", "variable", "found", "bought", "variable_value"), [
        (i, VARIABLES[i] if i < 20 else "", int(save["hats_found"][i]), int(save["hats_bought"][i]),
         variables.get(VARIABLES[i], "") if i < 20 else "") for i in range(hats)])
    done["variables.tsv"] = write("variables.tsv", ("variable", "value"), save["variables"])
    done["episodes.tsv"] = write("episodes.tsv", ("episode", "float_0", "word_4", "word_8", "word_c", "byte_10"), [
        (i, *row) for i, row in enumerate(save["episodes"])])
    done["customiser.tsv"] = write("customiser.tsv", ("slot", "name", "other_bytes_set"), [
        (c["slot"], c["name"], c["other_bytes_set"]) for c in save["custom"]])
    return done


if __name__ == "__main__":
    guard.limit()
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) == 3 and sys.argv[1] == "list":
        show(read(find(sys.argv[2])))
    elif len(sys.argv) == 4 and sys.argv[1] == "table":
        for name, rows in table(read(find(sys.argv[2])), sys.argv[3]).items():
            print(f"{name}: {rows} rows")
    else:
        sys.exit(__doc__)
