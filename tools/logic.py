"""The gizmo logic of the levels (.git text files and the GizFlow of a _flow.led) laid out as tables.

    python tools/logic.py list              every .git and _flow.led: its boxes by kind, or why it holds none
    python tools/logic.py table <folder>    the tables below, next to those of tools/level_tables.py and
                                            tools/scripts.py (run both first)
    python tools/logic.py show <path>       one logic file box by box (archive path)

- logic_boxes.tsv        one row per box: kind (gizmo, timer, condition, action, collapse), name, place on the
                         editor's sheet, what it holds, its flags, how many wires come in and go out
- logic_wires.tsv        one row per wire: the box and the output it leaves (with the output's name in the game),
                         the box it enters
- logic_gizmos.tsv       one row per gizmo a box holds: driven by the box or only watched, where the level has it,
                         the script lines that name it
- logic_actions.tsv      one row per action line: its words, what it names (a gizmo, a message, a box, a
                         character...) and whether the level has it
- logic_chains.tsv       one row per effect (a gizmo a box drives, an action line): the gizmo outputs it waits
                         for, the boxes crossed on the way, and the scripts at the far end
- logic_unresolved.tsv   what leads nowhere: a wire from a box that is not there, a gizmo or a name the level does
                         not have, an output the gizmo type does not have, a message with one end only, a
                         condition or a timer whose result nothing uses
- files.tsv              the rows of the .git files get their box counts

Format, the game's reader and counts: docs/logic.md. A name is looked up as tools/scripts.py does (the gizmo tables
of the same level, its level editor objects, the shared sets it loads); the script ends come from script_refs.tsv.
"""
import collections
import re
import struct
import sys
from pathlib import Path

import guard

TOKEN = re.compile(r'(?:[^\s"{}]|"[^"]*"?)+|[{}]')
# The condition types, in the order of the game's table (0xe1a768): the number is the `Type` of a _flow.led.
CONDITIONS = ("All", "Any", "None", "Sum", "Loop", "Exactly")
# The flags of a gizmo box: the word of a .git (the game's table at 0xe1a878) and the field of a _flow.led.
FLAGS = (("StartInvisible", "Start Invisible"), ("FinishedInvisible", "End Invisible"),
         ("FinishedDeactive", "End Deactivate"), ("Reverse", "Reverse If Inputs False"),
         ("RevInvis", "Invisible If Inputs False"), ("OutputOnly", "Output Only"))
# What each output of a gizmo type is called by the game (the name function of each gizmo class, slot 34 of its
# table, run for outputs 0 to 8). A type that is not here has outputs without a known name.
OUTPUTS = {
    "GizObstacle": ("AtEnd", "NotAtStart", "Proximity", "AtStart", "PlayingForward", "Destroyed",
                    "WithinActiveFrames", "Interact Complete (Grappled/Whipped)"),
    "Blowup": ("BlownUp", "Punched", "HitCharacter", "Thrown"),
    "GizSwitch": ("Down", "Failing", "(unused)", "Pulling", "Output 4", "Output 5", "Output 6", "Output 7"),
    "GizDig": ("AtEnd", "NotAtStart", "AtStart"),
    "Door": ("Active", "Was Used", "Triggered", "Come out of", "Goal Level Loaded"),
    "Grapple": ("Active", "Occupied", "Occupied By 2"),
    "Ledge": ("CanUse", "Occupied", "MultiOccupied", "SetOccupied", "SetMultiOccupied"),
    "MiniCut": ("Played", "Playing"),
    "Plug": ("Plugged", "ID1", "ID2", "ID3", "ID4", "ID5", "NotPlugged"),
    "GizSpellIt": ("Finished", "Building"),
    "Techno": ("Active", "Special Button Down", "Got Handle"),
    "Teleport": ("Occupied", "Not Occupied", "In", "Out"),
    "TightRope": ("Active", "Occupied"),
    "Zipup": ("Active", "InUse"),
    "GizItem": ("Picked Up",), "GizmoPickup": ("Collected",), "GizTimer": ("Ping",), "LightBeam": ("Got Beam",),
    "Ladder": ("Active",), "Tube": ("Active",), "Pole": ("Active",), "GizHint": ("Played", "Active"),
    "SecurityDoor": ("Finished", "Failed Entry", "Entry Granted", "Success Trigger"),
    "GizTurret": ("destroyed", "fired"),
}
# The outputs of the boxes that hold no gizmo: only the timer's has a name in the game.
BOX_OUTPUTS = {"condition": (), "action": (), "collapse": (), "timer": ("Ping",)}
# What a word of an action names: (action, key) first, then the key alone. Keys in lower case.
ACTION_KINDS = {
    ("setaimessage", "name"): "message", ("turnonflowbox", "name"): "box", ("resetgizmotimer", "name"): "timer",
    ("activatechar", "name"): "character", ("krawlyspawnertoggle", "name"): "spawner",
    ("startspawner", "spawner"): "spawner", ("nodegroup", "name"): "node group",
    ("edgegroupflags", "name"): "node group", ("playledanimation", "name"): "led animation",
    ("playledanimationinstance", "name"): "led object", ("playledanimationinstance", "special"): "scene object",
    ("setledobjectvisible", "name"): "led object", ("setvisibility", "name"): "scene object",
    ("activatecompasstrail", "name"): "compass trail", ("setcompasstrailcomplete", "name"): "compass trail",
    ("setcompasswaypointcomplete", "name"): "compass trail", ("playcutscene", "name"): "cutscene",
    ("completelevel", "cutscene"): "cutscene", ("gotonewlevel", "level"): "level",
    ("startsound", "sound"): "led sound", ("stopsound", "sound"): "led sound", ("settrackbank", "bank"): "music",
    ("joint_setenabled", "joint"): "joint", ("enablesock", "name"): "sock", ("changetechnotarget", "techno"): "gizmo",
    ("changetechnotarget", "target"): "gizmo", ("activateeffect", "switch_id"): "number",
    ("activateparteffect", "part_effect_id"): "number", ("enablesock", "ix"): "number",
    ("playuvtexanimation", "animid"): "number", ("setpickupvisibility", "id"): "number",
    "name": "gizmo",
}
# A kind the tables cannot settle: a name not found is then `not checked`.
OPEN = {"scene object": "the scene's objects are not all in the tables",
        "cutscene": "cutscenes are not in the level tables", "music": "no table of the music banks",
        "joint": "a joint of the scene", "led sound": "a sound of the level editor files, or a sample",
        "led object": "an object of the level editor files", "led animation": "an animation of the level editor files"}


def boxes_text(text):
    """The boxes of a .git: [box], and the notes on what the game's reader does not know.

    A box is {"id", "kind": gizmo, timer, condition, action or collapse, "name", "x", "y", "flow": "",
    "parents": [(box, output)], "children": [(box, None)], "gizmos": [(type, name)], "flags": [words],
    "timer": (time, least time, random) or None, "condition": (type, number or None, monitor) or None,
    "actions": [(name, [words])], "assist": the AiAssistID or 0}."""
    boxes, notes, stack, box = [], [], [], None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.endswith("{"):
            stack.append(line[:-1].strip())
            if len(stack) == 1 and stack[0] in ("FlowBox", "Collapse"):
                box = {"id": None, "kind": "collapse" if stack[0] == "Collapse" else "", "name": "", "x": 0.0, "y": 0.0,
                       "flow": "", "parents": [], "children": [], "gizmos": [], "flags": [], "timer": None,
                       "condition": None, "actions": [], "assist": 0, "line": n}
            elif len(stack) == 2 and box is not None and stack[1] in ("Gizmo", "Condition", "Action"):
                kind = stack[1].lower()
                if box["kind"] not in ("", kind):
                    notes.append((n, f"a box with a {stack[1]} block after a {box['kind']} one"))
                box["kind"] = box["kind"] or kind
                if kind == "gizmo":
                    box["gizmos"].append(["", ""])
                elif kind == "condition":
                    box["condition"] = ["?", None, False]
            elif stack != ["GitOptions"]:
                notes.append((n, f"a block the game does not read: {'/'.join(stack)}"))
            continue
        if line == "}":
            if len(stack) == 1 and box is not None:
                if box["kind"] == "gizmo" and box["gizmos"] and all(t == "GizTimer" for t, _ in box["gizmos"]):
                    box["kind"] = "timer"
                boxes.append(box)
                box = None
            if stack:
                stack.pop()
            continue
        words = [w.replace('"', "") for w in TOKEN.findall(line)]
        word, rest = words[0], words[1:]
        if box is None or not stack:
            if stack != ["GitOptions"]:
                notes.append((n, f"a line outside a box: {line[:60]}"))
        elif len(stack) == 1:
            if word == "BoxID":
                box["id"] = int(rest[0])
            elif word == "Parent":
                box["parents"].append((int(rest[0]), int(rest[1]) if len(rest) > 1 else 0))
            elif word == "Child":
                box["children"].append((int(rest[0]), None))
            elif word == "Name":
                box["name"] = " ".join(rest)
            elif word in ("x", "y"):
                box[word] = float(rest[0])
            elif word.lower() == "aiassistid":
                box["assist"] = int(rest[0])
            elif word != "Num_Gizmos":
                notes.append((n, f"a word the game does not read in a box: {word}"))
        elif stack[-1] == "Gizmo":
            if word in ("Type", "Name"):
                box["gizmos"][-1][word == "Name"] = " ".join(rest)
            elif word == "Timer":
                random = box["timer"][2] if box["timer"] else False
                box["timer"] = (float(rest[0]), float(rest[1]) if len(rest) > 1 else 0.0, random)
            elif word == "RandomTime":
                box["timer"] = (*(box["timer"] or (0.0, 0.0))[:2], True)
            elif word in ("NotStoryMode", "NotFreeplay") or word in [f for f, _ in FLAGS]:
                if word not in box["flags"]:
                    box["flags"].append(word)
            else:
                notes.append((n, f"a word the game does not read in a Gizmo block: {word}"))
        elif stack[-1] == "Condition":
            if word == "Type":
                box["condition"][0] = rest[0].capitalize() if rest else "?"
                box["condition"][1] = int(rest[1]) if len(rest) > 1 else None
            elif word == "MonitorInputs":
                box["condition"][2] = True
            else:
                notes.append((n, f"a word the game does not read in a Condition block: {word}"))
        elif stack[-1] == "Action":
            box["actions"].append((word, rest))
    if stack:
        notes.append((0, f"the file ends inside {'/'.join(stack)}"))
    for box in boxes:
        box["gizmos"] = [tuple(g) for g in box["gizmos"]]
        box["condition"] = tuple(box["condition"]) if box["condition"] else None
    return boxes, notes


def boxes_led(data):
    """The same boxes from a _flow.led: every `GizFlow` object of the file, "flow" being its number in the file
    (box numbers start again in each). A `FlowObjectPassThrough` is the Collapse of a .git."""
    import led
    boxes, notes = [], []

    def base(flow, kind, x):
        f = x["FlowObject"]
        flags = [word for word, field in FLAGS if f.get(field)]
        flags += [word for word, field in (("NotStoryMode", "Story Mode"), ("NotFreeplay", "Freeplay")) if not f.get(field, 1)]
        return {"id": f["ID"], "kind": kind, "name": f["Name"], "x": f["XCoord"], "y": f["YCoord"], "flow": flow,
                "parents": [(k["FixupIx"], k["OutputIx"]) for k in f.get("ParentFlowLink", [])],
                # the OutputIx of a child link is not kept up by the editor (0 for 111 wires that leave by
                # another output): the parent link of the other box says which output
                "children": [(k["FixupIx"], None) for k in f.get("ChildFlowLink", [])],
                "gizmos": [], "flags": flags, "timer": None, "condition": None, "actions": [],
                "assist": f.get("AI Trigger Group", 0), "monitor": bool(f.get("Monitor Inputs")), "line": 0}

    flows = [objects for cls, objects in led.Led(data).lists if cls == "GizFlow"]
    for number, flow in enumerate(x for objects in flows for x in objects):
        name = str(number) if sum(map(len, flows)) > 1 else ""
        for x in flow.get("FlowObjectGizmo", []):
            box = base(name, "gizmo", x)
            box["gizmos"] = [(t["GizmoType"], t["GizmoName"]) for t in x.get("GizmoTarget", [])]
            for t in x.get("GizTimer", []):
                box["kind"], box["timer"] = "timer", (t["Time"], t["MinTime"], bool(t["Random"]))
            boxes.append(box)
        inner = flow.get("Flow", {})
        for x in inner.get("FlowObjectCondition", []):
            box = base(name, "condition", x)
            kind = x["Type"]
            if not 0 <= kind < len(CONDITIONS):
                notes.append((0, f"condition type {kind} in box {box['id']}"))
            box["condition"] = (CONDITIONS[kind] if 0 <= kind < len(CONDITIONS) else str(kind),
                                x["Param"] if CONDITIONS[kind:kind + 1] in (("Sum",), ("Exactly",)) else None,
                                box["monitor"])
            boxes.append(box)
        for x in inner.get("FlowObjectAction", []):
            box = base(name, "action", x)
            box["actions"] = [(t["ActionDef"], list(t["ActionParams"])) for t in x.get("ActionTarget", [])]
            boxes.append(box)
        for x in inner.get("FlowObjectPassThrough", []):
            boxes.append(base(name, "collapse", x))
        for key in inner:
            if key.startswith("FlowObject") and key[10:] not in ("Condition", "Action", "PassThrough"):
                notes.append((0, f"a box class that is not read: {key}"))
    return boxes, notes


def paths():
    import dat
    return sorted(k for k in dat.A if k.endswith((".git", "_flow.led")))


def read(path):
    """(boxes, notes) of a logic file of the archives."""
    import dat
    data = dat.load(path)
    return boxes_text(data.decode("latin-1")) if path.endswith(".git") else boxes_led(data)


def parameter(words, key):
    """The value of `key=value` among the words of an action, "" without it."""
    return next((w.split("=", 1)[1] for w in words if w.lower().startswith(key + "=")), "")


def targets(action, words):
    """[(kind, name, key)]: what the words of an action name."""
    out = []
    for w in words:
        key, sign, value = w.partition("=")
        kind = sign and (ACTION_KINDS.get((action.lower(), key.lower())) or ACTION_KINDS.get(key.lower()))
        if kind and kind != "number" and value:
            out.append((kind, value, key))
    return out


def output_name(box, output, values=None):
    """What the output of a box is called: the game's name for the gizmo type, the number a message must hold."""
    if box is None:
        return ""
    if box["kind"] != "gizmo":
        names = BOX_OUTPUTS[box["kind"]]
    elif box["gizmos"] and box["gizmos"][0][0] == "Message":
        return f"= {values[output]}" if values and output in values else ""
    else:
        names = OUTPUTS.get(box["gizmos"][0][0] if box["gizmos"] else "", ())
    return names[output] if output < len(names) else ""


def label(box):
    """A box in a few words: its gizmos, its condition, or its name."""
    if box is None:
        return ""
    if box["kind"] == "gizmo":
        return ", ".join(f"{t} {n}" for t, n in box["gizmos"]) or box["name"]
    if box["kind"] == "timer":
        time, least, random = box["timer"] or (0.0, 0.0, False)
        return f"timer {least:g} to {time:g} s" if random else f"timer {time:g} s"
    if box["kind"] == "condition":
        kind, number, _ = box["condition"]
        return f"{kind} {number}" if number is not None else kind
    return box["name"]


def describe(box):
    """The cell that says what a box holds."""
    if box["kind"] == "action":
        return "; ".join(" ".join([name, *words]) for name, words in box["actions"])
    if box["kind"] == "condition":
        return label(box) + (" MonitorInputs" if box["condition"][2] else "")
    return label(box) if box["kind"] in ("gizmo", "timer") else ""


def message_values(text):
    """{message: {output: number}} of a level text file: `AIMessage "X" output0 0 output1 1`."""
    out = {}
    for m in re.finditer(r'(?im)^[ \t]*AIMessage[ \t]+"?([^"\s]+)"?(.*)$', text):
        out[m.group(1).lower()] = {int(k): v for k, v in re.findall(r"(?i)output(\d)\s+(-?[\d.]+)", m.group(2))}
    return out


def text_names(text):
    """[(kind, name)]: what the blocks of a level text file declare by name, for the logic and the scripts: a
    `flowbox_start` (a gizmo of type CustomFlowBox, made from the outputs of other gizmos), a `sock_start` (a
    camera zone, by its number and by its name), a `Trail_Start` (a compass trail) and its `waypoint` lines."""
    kinds = {"flowbox": "gizmo", "sock": "sock", "trail": "compass trail"}
    out, block = [], ""
    for raw in text.splitlines():
        words = [w.replace('"', "") for w in TOKEN.findall(raw.split("//")[0])]
        low = words[0].lower() if words else ""
        if low.endswith("_start") and low[:-6] in kinds:
            block = low[:-6]
            if block == "sock" and len(words) > 1:  # a sock is also called by its number: `sock_start 08`
                out.append(("sock", words[1]))
        elif low.endswith("_end"):
            block = ""
        elif block and len(words) > 1 and (low == "name" or (low == "waypoint" and block == "trail")):
            out.append((kinds[block], words[1]))
    return out


def table(out):
    import dat
    import scripts
    out = Path(out)
    levels = {scripts.level_of(p) for p in dat.A if p.endswith(".scp")} - {""}
    files = {}
    for path in paths():
        try:
            files[path] = read(path)
        except (ValueError, struct.error, KeyError, IndexError) as e:
            files[path] = ([], [(0, f"not read: {type(e).__name__} {str(e)[:60]}")])
    # A logic file of no level (the shared sets of levels/builder) is its own folder's.
    for path in files:
        if not scripts.levels_of(path, levels):
            folder = path.rsplit("/", 1)[0]
            levels.add(folder[:-5] if folder.endswith("/tech") else folder)
    names = scripts.Names(out, levels)
    folders = {p.rsplit("/", 1)[0] for p in dat.A if p.startswith("levels/")}
    values = collections.defaultdict(dict)  # [area][message] = {output: number}
    for path in sorted(dat.A):
        if path.endswith(".txt") and path.startswith("levels/"):
            folder = path.rsplit("/", 1)[0]
            area = folder if folder in {scripts.area_of(x) for x in levels} else \
                next((scripts.area_of(x) for x in scripts.levels_of(path, levels)), "")
            if area:
                for name, numbers in message_values(dat.load(path).decode("latin-1")).items():
                    values[area].setdefault(name, numbers)

    # The script ends, from the table of tools/scripts.py.
    by_gizmo = collections.defaultdict(lambda: collections.defaultdict(list))  # [level][gizmo] = [script line]
    readers = collections.defaultdict(lambda: collections.defaultdict(list))   # [area][message] = [who]
    setters = collections.defaultdict(lambda: collections.defaultdict(list))
    refs, missing = out / "script_refs.tsv", []
    if refs.exists():
        for line in refs.read_text(encoding="utf-8").splitlines()[1:]:
            file, state, _, command, how, kind, name = line.split("\t")[:7]
            level = scripts.level_of(file)
            who = f"{file[len(scripts.area_of(level)) + 1:]} {state}".strip() if level else ""
            if kind == "gizmo" and level:
                by_gizmo[level][name.lower()].append(f"{who}: {command}")
            elif kind == "message" and level:
                (setters if how == "sets" else readers)[scripts.area_of(level)][scripts.message_key(name)].append(who)
    else:
        missing.append("script_refs (run tools/scripts.py table first)")

    def place(path):
        found = scripts.levels_of(path, levels)
        return found, scripts.area_of(found[0]) if found else ""

    # The messages the logic itself sets and reads, and the boxes by name, before any row is written.
    by_name = collections.defaultdict(lambda: collections.defaultdict(list))
    for path, (boxes, _) in files.items():
        found, area = place(path)
        short = path[len(area) + 1:] if area else path
        for box in boxes:
            by_name[path][box["name"].lower()].append(box)
            for kind, name in box["gizmos"]:
                if kind == "Message" and box["children"]:
                    readers[area][scripts.message_key(name)].append(f"{short} box {box['id']}")
            for action, words in box["actions"]:
                if action.lower() == "setaimessage":
                    setters[area][scripts.message_key(parameter(words, "name"))].append(f"{short} box {box['id']}")

    def find(path, kind, name):
        """(status, found) of a name a logic file gives."""
        found, area = place(path)
        low = name.lower()
        if kind == "box":
            hit = by_name[path].get(low)
            return ("found", f"box {hit[0]['id']}" + (f" and {len(hit) - 1} more" if len(hit) > 1 else "")) if hit \
                else ("nothing", "")
        if kind == "timer":
            hit = [b for b in files[path][0] if b["kind"] == "timer" and any(n.lower() == low for _, n in b["gizmos"])]
            return ("found", f"box {hit[0]['id']}") if hit else ("nothing", "")
        if kind == "message":
            key = scripts.message_key(name)
            ends = sorted(set(readers[area][key]))
            return ("found", "read by " + ", ".join(ends[:4]) + (f" and {len(ends) - 4} more" if len(ends) > 4 else "")) \
                if ends else ("never read", "")
        if kind == "level":
            hit = sorted(x for x in folders if x.rsplit("/", 1)[-1] == low)
            return ("found", hit[0]) if hit else ("nothing", "")
        for level in found:
            held = names.names[level]
            if kind == "gizmo":
                where = held["gizmo"].get(low, "")
                if where and not where.startswith("logic "):
                    return "found", where
                if low in held["object"]:
                    return "found", held["object"][low]
                if re.search(rb"(?<![a-z0-9_])" + re.escape(low.encode("latin-1")) + rb"(?![a-z0-9_])", names.raw[level]):
                    return "found", "giz, in no table"
            elif kind in ("character", "spawner", "node group", "sock", "compass trail"):
                for domain in scripts.DOMAINS.get(kind, (kind,)):
                    if low in held[domain]:
                        return "found", held[domain][low]
                if kind == "character" and low in names.types:
                    return "found", "character type"
                if kind == "node group" and low.isdigit():
                    return "not checked", "a number: most likely a zone of the walk graph"
            elif low in held["object"] or low in held["gizmo"]:
                where = held["object"].get(low) or held["gizmo"][low]
                return "found", where
            elif kind == "led sound" and low in names.sounds:
                return "found", "sound sample"
        if kind in OPEN:
            return "not checked", OPEN[kind]
        return "nothing", ""

    def gizmo(path, kind, name):
        """(status, found) of a gizmo a box holds, by its type."""
        found, area = place(path)
        if kind == "GizTimer":
            return "found", "a timer of the logic"
        if kind == "Message":
            key = scripts.message_key(name)
            if key not in values[area]:
                return "nothing", "no AIMessage line declares it"
            numbers = values[area][key]
            return "found", "AIMessage " + " ".join(f"output{k}={v}" for k, v in sorted(numbers.items()))
        status, where = find(path, "gizmo", name)
        if status == "nothing" and kind in ("NuSpecial", "CustomFlowBox"):
            return "not checked", {"NuSpecial": "a special object of the scene",
                                   "CustomFlowBox": "a box made by the game's code"}[kind]
        return status, where

    t = {"logic_boxes": ["file\tflow\tbox\tkind\tname\tx\ty\tholds\tflags\ttimer\tassist\tinputs\toutputs"],
         "logic_wires": ["file\tflow\tfrom_box\tfrom_kind\tfrom\toutput\toutput_name\tto_box\tto_kind\tto"],
         "logic_gizmos": ["file\tflow\tbox\ttype\tname\trole\tstatus\tfound\tscripts"],
         "logic_actions": ["file\tflow\tbox\torder\taction\twords\tkind\tname\tstatus\tfound"],
         "logic_chains": ["file\tflow\tbox\teffect\twaits_for\tvia\tscripts\tsets_of_the_messages"],
         "logic_unresolved": ["file\tflow\tbox\twhat\tname\tstatus"]}
    counts = collections.Counter()
    listed = {}
    for path, (boxes, notes) in files.items():
        found, area = place(path)
        own = {(b["flow"], b["id"]): b for b in boxes}
        kinds = collections.Counter(b["kind"] for b in boxes)
        listed[path] = (", ".join(f"{n} {k}" for k, n in sorted(kinds.items())) or "no box") + \
            (f"; {len(notes)} notes" if notes else "")
        def numbers(box):
            name = box["gizmos"][0][1] if box["gizmos"] and box["gizmos"][0][0] == "Message" else ""
            return values[area].get(scripts.message_key(name)) if name else None

        def bad(box, what, name, status):
            t["logic_unresolved"].append(f"{path}\t{box['flow']}\t{box['id']}\t{what}\t{name}\t{status}")
            counts[status] += 1

        def scripts_of(name):
            return sorted({x for level in found for x in by_gizmo[level].get(name.lower(), ())})

        def sources(box):
            """(the gizmo outputs a box waits for, the boxes crossed) walking up its wires."""
            seen, ends, via, todo = set(), [], [], [(p, o) for p, o in box["parents"]]
            if not todo:
                ends.append("the level's start")
            while todo:
                number, output = todo.pop(0)
                if (number, output) in seen:
                    continue
                seen.add((number, output))
                parent = own.get((box["flow"], number))
                if parent is None:
                    ends.append(f"box {number} (not there)")
                elif parent["kind"] == "gizmo":
                    name = output_name(parent, output, numbers(parent)) or f"output {output}"
                    ends.append(f"{label(parent)}: {name}")
                else:
                    text = f"{parent['kind']} {parent['id']} {label(parent)}".strip()
                    if output:
                        text += f" (output {output})"
                    if text not in via:
                        via.append(text)
                    if parent["parents"]:
                        todo += parent["parents"]
                    elif "the level's start" not in ends:
                        ends.append("the level's start")
            return ends, via

        for box in boxes:
            key = (box["flow"], box["id"])
            outputs = [(c, o) for c, o in box["children"]]
            timer = ""
            if box["timer"]:
                time, least, random = box["timer"]
                timer = f"{least:g}-{time:g}" if random else f"{time:g}"
            t["logic_boxes"].append("\t".join(map(str, [
                path, box["flow"], box["id"], box["kind"], box["name"], f"{box['x']:g}", f"{box['y']:g}", describe(box),
                " ".join(box["flags"]), timer, box["assist"] or "", len(box["parents"]), len(outputs)])))
            for parent, output in box["parents"]:
                source = own.get((box["flow"], parent))
                t["logic_wires"].append("\t".join(map(str, [
                    path, box["flow"], parent, source["kind"] if source else "", label(source), output,
                    output_name(source, output, numbers(source) if source else None), box["id"], box["kind"], label(box)])))
                if source is None:
                    bad(box, "wire from a box", f"box {parent}", "no such box")
                elif not any(c == box["id"] and o in (None, output) for c, o in source["children"]):
                    bad(box, "wire from a box", f"box {parent}", "the other box does not list it")
                elif source["kind"] == "gizmo" and source["gizmos"]:
                    kind = source["gizmos"][0][0]
                    if kind in OUTPUTS and output >= len(OUTPUTS[kind]):
                        bad(box, f"output {output} of a {kind}", label(source), "no such output")
                    elif kind == "Message" and numbers(source) is not None and output not in numbers(source):
                        bad(box, f"output {output} of a message", label(source), "no such output")
            for child, output in outputs:
                other = own.get((box["flow"], child))
                if other is None:
                    bad(box, "wire to a box", f"box {child}", "no such box")
                elif not any(p == box["id"] and output in (None, o) for p, o in other["parents"]):
                    bad(box, "wire to a box", f"box {child}", "the other box does not list it")
            driven = box["kind"] == "gizmo" and "OutputOnly" not in box["flags"]
            ends = via = None
            for kind, name in box["gizmos"] if box["kind"] in ("gizmo", "timer") else []:
                status, where = gizmo(path, kind, name)
                role = "timer" if box["kind"] == "timer" else "driven" if driven else "watched"
                near = scripts_of(name) if kind not in ("Message", "GizTimer") else []
                t["logic_gizmos"].append("\t".join([path, box["flow"], str(box["id"]), kind, name, role, status, where,
                                                    ", ".join(near)]))
                if status == "nothing":
                    bad(box, f"gizmo {kind}", name, "nothing")
                if kind == "Message" and status == "found" and outputs:
                    if not setters[area][scripts.message_key(name)]:
                        bad(box, "message read", name, "never set")
                if driven and kind != "Message":
                    if ends is None:
                        ends, via = sources(box)
                    t["logic_chains"].append("\t".join([path, box["flow"], str(box["id"]), f"{kind} {name}",
                                                        "; ".join(ends), "; ".join(via), ", ".join(near), ""]))
            for order, (action, words) in enumerate(box["actions"]):
                named = targets(action, words)
                if ends is None:
                    ends, via = sources(box)
                far, sets = [], []
                for kind, name, _ in named or [("", "", "")]:
                    status, where = find(path, kind, name) if kind else ("", "")
                    t["logic_actions"].append("\t".join([path, box["flow"], str(box["id"]), str(order), action,
                                                         " ".join(words), kind, name, status, where]))
                    if status in ("nothing", "never read"):
                        bad(box, f"{action} {kind}", name, status)
                    if kind == "message":
                        key = scripts.message_key(name)
                        far += sorted(set(readers[area][key]))
                    elif kind == "gizmo":
                        far += scripts_of(name)
                t["logic_chains"].append("\t".join([path, box["flow"], str(box["id"]), " ".join([action, *words]),
                                                    "; ".join(ends), "; ".join(via), ", ".join(far), ""]))
            if box["kind"] in ("condition", "timer", "collapse") and not outputs:
                bad(box, f"{box['kind']} box", box["name"], "its result goes nowhere")
        # The messages a chain waits for: who sets them, in the last column of its rows.
        for n, row in enumerate(t["logic_chains"]):
            cells = row.split("\t")
            if cells[0] == path and "Message " in cells[4]:
                told = []
                for name in dict.fromkeys(re.findall(r"Message (\S+?):", cells[4])):
                    who = sorted(set(setters[area][scripts.message_key(name)]))
                    told.append(f"{scripts.message_key(name)}: " + (", ".join(who) if who else "nobody"))
                cells[7] = "; ".join(told)
                t["logic_chains"][n] = "\t".join(cells)
        for line, note in notes:
            t["logic_unresolved"].append(f"{path}\t\t\tnote{f', line {line}' if line else ''}\t{note}\tnot in the grammar")
    for name, lines in t.items():
        (out / f"{name}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    index = out / "files.tsv"  # the list of tools/level_tables.py: the result of its .git rows is ours
    if index.exists():
        rows = []
        for line in index.read_text(encoding="utf-8").splitlines():
            cells = line.split("\t")
            if cells[1:2] == ["git"] and cells[0] in listed:
                cells[3] = "read: " + listed[cells[0]]
            rows.append("\t".join(cells))
        index.write_text("\n".join(rows) + "\n", encoding="utf-8")
    result = {name: len(lines) - 1 for name, lines in t.items()}
    result["unresolved, by status"] = dict(counts)
    if missing or names.missing:
        result["tables not found"] = missing + names.missing
    return result


if __name__ == "__main__":
    guard.limit()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "table":
        print(table(sys.argv[2]))
    elif cmd == "show":
        boxes, notes = read(sys.argv[2])
        for box in boxes:
            wires = " ".join(f"{p}.{o}" for p, o in box["parents"])
            print(f"{box['flow']:>2} {box['id']:5} {box['kind']:9} {box['name']!r} {describe(box)} "
                  f"[{' '.join(box['flags'])}] <- {wires or 'nothing'} -> {' '.join(str(c) for c, _ in box['children']) or 'nothing'}")
        for line, note in notes:
            print(f"note, line {line}: {note}")
    elif cmd == "list":
        for path in paths():
            boxes, notes = read(path)
            kinds = collections.Counter(b["kind"] for b in boxes)
            print(f"{path}\t" + (", ".join(f"{n} {k}" for k, n in sorted(kinds.items())) or "no box")
                  + (f"\t{len(notes)} notes" if notes else ""))
    else:
        sys.exit(__doc__)
