"""The AI and level scripts (.scp) laid out as tables: states, lines, what each line names, and who runs each script.

    python tools/scripts.py list              every .scp and .as: read or not, and why
    python tools/scripts.py table <folder>    the tables below, next to those of tools/level_tables.py (run it first)
    python tools/scripts.py show <path>       one script as it is read (archive path of a .scp)

- script_states.tsv       one row per state: its conditions and actions, the states it goes to and is reached from
- script_lines.tsv        one row per condition and per action: command, arguments, comparison, `and` or `goto`
- script_refs.tsv         one row per name a line gives: a gizmo, a message, a character, a locator, an area, a
                          sound, another script, a state..., and whether the level has it (status, found)
- script_unresolved.tsv   the rows of script_refs.tsv that name nothing: `nothing` (no such name in the level),
                          `never set` and `never read` (a message with one end only)
- script_messages.tsv     per area (a level and its zones), each message: the text file that declares it, who sets
                          it, the logic boxes that feed it, who reads it: scripts and gizmo logic together
- script_users.tsv        who runs each script: a creature of the level, a CreateCreatures line, a module, another
                          script that refers to it, the game by its name (level, party, playercontrol)
- script_commands.tsv     every keyword, condition and action met, with counts, its arguments and whether the game
                          has that name (docs/memory/script-actions.tsv, script-conditions.tsv)
- script_notes.tsv        what does not follow the grammar: a missing brace, a line outside a block, a comparison
                          without its sign
- files.tsv               receives one row per .scp and .as (the .as are animation sets, read by tools/animset.py)

Grammar and counts: docs/scripts.md. A name is looked up in the tables of the same level (gizmo_*.tsv, obstacles.tsv,
doors.tsv, objects.tsv), in the level's gizmo logic (.git, _flow.led) and in its text files (AIMessage lines).
"""
import collections
import json
import re
import struct
import sys
from pathlib import Path

import guard

ROOT = Path(__file__).resolve().parent.parent
TOKEN = re.compile(r'(?:[^\s"{}]|"[^"]*"?)+|[{}]')
OPS = ("==", "!=", ">=", "<=", ">", "<", "=")
GLUED = re.compile(r"(==|!=|>=|<=|>|<)([^=].*)")
TESTS = ("if", "elseif", "andif", "orif")
# The words the game's script reader knows (LEGOPirates.exe, tables at 0xe051f8 and 0xe04c28): outside a state, and
# inside one. PARAM, CONDITIONMACRO, ACTIONMACRO and DERIVEFROMSCRIPT are never used by the game's own scripts.
TOP_WORDS = ("state", "param", "const", "conditionmacro", "actionmacro", "referencescript", "derivefromscript", "include")
BLOCKS = ("conditions", "actions", "referencescript")
# Actions the game registers one by one (0x5d3500...) and not through a table: missing from script-actions.tsv.
REGISTERED = ("follow", "moveto", "addevaluator", "setaiflags", "setrandomstate", "flee", "retreat", "meander",
              "startspawner", "stopspawner", "interact", "wander", "face", "setzoneability", "setextraaicastlength")
# Scripts the game's own code names (the strings `Level`, `party`, `PlayerControl`, `GeneralParty`, `HubParty` of
# LEGOPirates.exe): no creature or line has to ask for them.
BY_NAME = {"level": "the level itself", "party": "the party's characters", "playercontrol": "the player's character",
           "generalparty": "named in the game's code", "hubparty": "named in the game's code"}

# What the first argument of a condition names.
CONDITION_KINDS = {
    "message": "message",
    **{f"gizmooutput{n}": "gizmo" for n in range(9)},
    "gizmoactive": "gizmo", "blowupblownup": "gizmo", "eitherplayerusingtechno": "gizmo", "obstacleatend": "gizmo",
    "ongrapple": "gizmo", "leveractive": "gizmo", "pullinglever": "gizmo", "gizmorange": "gizmo",
    "gizmovisibility": "gizmo",
    "intriggerarea": "area", "eitherplayerintriggerarea": "area", "playerintriggerarea": "area",
    "player2intriggerarea": "area", "allpartyintriggerarea": "area", "anypartyintriggerarea": "area",
    "supercarryintriggerarea": "area", "opponentintriggerarea": "area",
    "locatorrange": "locator", "locatorrangey": "locator", "locatorrangexz": "locator", "locatoronscreen": "locator",
    "currentlocatoris": "locator",
    "iam": "character type", "iama": "character type", "eitherplayeris": "character type",
    "beenhitbynamedobj": "character type", "hubgalleonloaded": "character type",
    "isalive": "character", "takenover": "character", "characterrange": "character", "characterrangey": "character",
    "hastakeoverobject": "character", "eitherplayerwithinrange": "character", "playerwithinrange": "character",
    "numaliveingroup": "group",
    "incontext": "context", "eitherplayerincontext": "context", "opponentcontext": "context",
    "playeritembeenpickedup": "item", "isplayerholdingplayeritem": "item", "isplayer2holdingplayeritem": "item",
    "isholdingplayeritem": "item", "iscarryingplayeritem": "item", "eitherplayeriscarryingitem": "item",
    "module": "module", "addon": "module", "moduleexists": "module",
    "iscontextanimationfinished": "animation",
}
# What an argument of an action names, by its key; (command, key) first, then the key alone. "#1" is the first word
# without a key, "*" every such word.
ACTION_KINDS = {
    ("setmessage", "name"): "message", ("setmessage", "#1"): "message",
    ("snaptolocator", "name"): "locator", ("setlocator", "name"): "locator", ("circlelocator", "name"): "locator",
    ("facelocator", "name"): "locator",
    ("getlocatorfromset", "name"): "locator set", ("setlocatorfromset", "set"): "locator set",
    ("setgizmoavoid", "name"): "gizmo", ("setgizmoavoid", "ref"): "gizmo", ("setobstacleavoid", "name"): "gizmo",
    ("setspecialavoid", "name"): "object", ("gizmoactivate", "name"): "gizmo", ("gizmosetvisibility", "name"): "gizmo",
    ("facegizmo", "name"): "gizmo", ("playgizobstacle", "name"): "gizmo", ("gothroughdoor", "name"): "gizmo",
    ("triggerblowup", "name"): "gizmo", ("useledge", "name"): "gizmo", ("sethint", "name"): "gizmo",
    ("sethintcomplete", "name"): "gizmo", ("resetminicut", "name"): "gizmo",
    ("setsupercarryglowlos", "name"): "gizmo", ("cantakeover", "name"): "character",
    ("connectteleports", "from"): "gizmo", ("connectteleports", "to"): "gizmo",
    ("connectteleports", "complexgizmofrom"): "gizmo", ("connectteleports", "complexgizmoto"): "gizmo",
    ("nodegroup", "name"): "node group", ("blockedgegroup", "name"): "node group",
    ("playsfx", "name"): "sound", ("playcutscene", "name"): "cutscene",
    ("setledobjectvisible", "name"): "object", ("wakeupphysicsobjects", "*"): "object",
    ("ropes_addlocomotecable", "anchor"): "object", ("ropes_addlocomotecable", "piece"): "object",
    ("createaddon", "name"): "module", ("createaddon", "type"): "module", ("destroyaddon", "name"): "module",
    ("sendtoaddon", "name"): "module", ("createmodule", "name"): "module", ("createmodule", "type"): "module",
    ("createmodule", "#1"): "module", ("sendtomodule", "#1"): "module", ("waitforaddonhelpercomplete", "name"): "module",
    ("registeropponentmanagerattacker", "modname"): "module",
    ("setgroupleader", "name"): "character", ("contextsetanimation", "name"): "animation",
    ("createcreatures", "type"): "character type", ("takeovernearest", "charactertype"): "character type",
    ("tagcharacter", "tag_to"): "character type", ("createcreatures", "state"): "state of the script",
    ("createcreatures", "groupname"): "group", ("createcreatures", "creaturename"): "new character",
    ("setstate", "#1"): "state", ("setrandomstate", "*"): "state", ("label", "#1"): "label", ("gotolabel", "#1"): "label",
    ("hubfollowspline", "spline"): "spline", ("followspline", "setsplinefromarea"): "spline",
    ("wander", "wander"): "spline", ("throwitem", "blowup"): "gizmo", ("include", "#1"): "script file",
    "locator": "locator", "toloc": "locator", "startloc": "locator", "endloc": "locator",
    "setlocator_afterspawn": "locator", "locator_set": "locator set", "addtoset": "locator set",
    "character": "character", "ai": "character", "tgt_character": "character", "creature": "character",
    "body": "character", "attached": "character", "target": "character", "creaturetarg": "character",
    "opponent": "character", "fromcreature": "character",
    "gizmo": "gizmo", "lever": "gizmo", "spellit": "gizmo",
    "item": "item", "attacker_item": "item", "script": "script", "spawner": "spawner", "nodegroup": "node group",
    "area": "area", "group": "group", "icon": "icon", "charicon": "icon",
    "action": "animation", "anim": "animation", "to_action": "animation", "from_action": "animation",
    "attacker_action": "animation", "victim_action": "animation", "message": "message", "aimessage": "message",
    # the `#key=value` words of AddToModule and SendToAddOn
    "#addarea": "area", "#setarea": "area", "#removearea": "area", "#addincludearea": "area", "#setwander": "spline",
    "#setspawnlocatorset": "locator set", "#setinterestlocatorset": "locator set",
    "#addoffscreenexitpos": "locator set", "#addoffscreenspawnpos": "locator set",
    "#addonscreenexitpos": "locator set", "#addonscreenspawnpos": "locator set",
    "#setfirelocators": "locator set", "#settargetlocators": "locator set",
    "#addcreaturetype": "character type", "#addcharacterset": "character type",
    "#setcreaturescript": "script", "#setscriptname": "script",
    "#seteventmessage": "message", "#activateonareamessage": "message", "#activateongizmooutput": "gizmo",
    "#addobstacle": "gizmo",
}
# A message is set by these, read by every other line that names one.
SETS = {("setmessage", "name"), ("setmessage", "#1"), ("addtomodule", "#seteventmessage"),
        ("creaturespecialattach", "aimessage"), ("setspellitalldeadinmoonlightmsg", "message")}
# Words that stand for whoever fits at that moment, not for a name of the level.
WORDS = {
    "character": {"player", "player1", "player2", "nearest_player", "nearestplayer", "nearest", "nearest_opponent",
                  "nearest_enemy", "me", "this", "current", "opponent", "all"}
                 | {f"partymember{n}" for n in range(8)},
    "locator": {"locator", "myloc", "mylocator"}, "animation": {"all"}, "item": {"all"}, "gizmo": {"all"},
    "script": {"default"},
}
# Where each kind of name is looked up among the names of a level; any other kind is tried after, and says so.
DOMAINS = {
    "gizmo": ("gizmo",), "area": ("area",), "locator": ("locator",), "locator set": ("locator set",),
    "character": ("character", "new character", "character type"), "group": ("group", "module"),
    "spawner": ("spawner",), "spline": ("spline",), "node group": ("node group",), "item": ("gizmo",),
    "object": ("object", "gizmo"), "character type": ("character type", "character", "new character"),
}
# A kind the tables cannot settle: a name not found is then `not checked`, not `nothing`.
OPEN = {"item": "an item type has no table", "object": "the scene's objects are not in the tables",
        "animation": "an action of the character's animation sets", "context": "a word of the game",
        "icon": "an icon of the game", "module": "made by the scripts or by the game",
        "cutscene": "cutscenes are not in the level tables", "label": "a place in the same block",
        "sound": "no sound table (tools/extract_audio.py)", "new character": "the name this line gives"}
# The class of a level editor object -> the kind of name it gives (objects.tsv).
CLASS_KINDS = {"Locator": "locator", "Area": "area", "CreatureAI": "character", "Locator Set": "locator set",
               "Spawner": "spawner", "CrawlySpawner": "spawner", "Wander": "spline", "Spline": "spline",
               "CrawlySpline": "spline"}


def clean(line):
    """A line without its comment: a `;` outside quotes starts one."""
    quoted = False
    for i, c in enumerate(line):
        if c == '"':
            quoted = not quoted
        elif c == ";" and not quoted:
            return line[:i]
    return line


def argument(token):
    """(key, value, quoted) of a word: `key=value`, `"key=value"`, `key="value"`, or a word alone (key "")."""
    quoted, plain = '"' in token, token.replace('"', "")
    m = re.match(r"(#?[A-Za-z_][\w.]*)=(?!=)(.*)$", plain, re.S)
    if m and token not in OPS:
        return m.group(1), m.group(2), quoted
    return "", plain, quoted


def statement(words, block, line, raw):
    """One line of a block as a dict. A test (`if`, `elseif`, `andif`, `orif`) has the condition's name as its
    "command", then "args", "op" and "value" (the comparison), "link" (`and`, `or`) and "goto"; an action has its
    "command" and "args" [(key, value, quoted)]. "kind": condition (in Conditions), test (in Actions), action."""
    first = words[0].replace('"', "").lower()
    out = {"line": line, "block": block, "raw": raw, "word": first, "op": "", "value": "", "link": "", "goto": "",
           "notes": []}
    if first not in TESTS:
        out.update(kind="action", command=first, args=[argument(w) for w in words[1:]])
        if block == "conditions":
            out["notes"].append("a line of Conditions that does not start with if")
        return out
    rest = []
    for w in words[1:]:  # `>5` is a sign and its number
        m = GLUED.fullmatch(w) if '"' not in w else None
        rest += [m.group(1), m.group(2)] if m else [w]
    out.update(kind="condition" if block == "conditions" else "test", command=rest[0].lower() if rest else "", args=[])
    k = 1
    while k < len(rest) and rest[k] not in OPS and rest[k].lower() not in ("and", "or", "goto"):
        out["args"].append(argument(rest[k]))
        k += 1
    if k < len(rest) and rest[k] in OPS:
        out["op"], out["value"] = rest[k], rest[k + 1] if k + 1 < len(rest) else ""
        k += 2
    else:
        out["notes"].append("no comparison")
    if k < len(rest) and rest[k].lower() in ("and", "or"):
        out["link"] = rest[k].lower()
        k += 1
    if k < len(rest) and rest[k].lower() == "goto":
        out["goto"] = rest[k + 1] if k + 1 < len(rest) else ""
        if not out["goto"]:
            out["notes"].append("goto without a state")
        k += 2
    if k < len(rest):
        out["notes"].append("words left after the condition: " + " ".join(rest[k:]))
    if raw.count('"') % 2:
        out["notes"].append("a quote is not closed")
    return out


def parse(text):
    """A script as {"states": [...], "top": [statement], "notes": [(line, text)]}. A state is {"name", "line",
    "blocks": the block words met, "statements": [...], "references": [{"line", "args", "statements"}]}: the
    statements of its Conditions and Actions blocks in order, and its ReferenceScript blocks (their conditions
    carry "reference": True).
    Read as written: a brace on the keyword's line or the next, a `;` comment, blank lines anywhere. What the grammar
    does not allow is kept and reported in "notes" (a block without braces, a line outside a block...)."""
    states, top, notes = [], [], []
    stack, pending, state, ref = [], None, None, None
    lines = text.splitlines()
    for n, raw in enumerate(lines, 1):
        tokens = TOKEN.findall(clean(raw))
        while tokens:
            t, low = tokens[0], tokens[0].replace('"', "").lower()
            if t == "{":
                stack.append(pending or "?")
                if pending is None:
                    notes.append((n, "{ without a block name"))
                pending = None
                tokens = tokens[1:]
                continue
            if pending:  # its { never came: the block is open all the same
                notes.append((n, f"{pending} without its {{"))
                stack.append(pending)
                pending = None
            if t == "}":
                if not stack:
                    notes.append((n, "} with nothing open"))
                else:
                    closed = stack.pop()
                    ref = None if closed == "referencescript" else ref
                    state = None if closed == "state" else state
                tokens = tokens[1:]
                continue
            if low == "state" or (not stack and len(tokens) == 1 and low not in TOP_WORDS and low not in BLOCKS
                                  and n < len(lines) and clean(lines[n]).strip() == "{"):
                if stack:
                    notes.append((n, f"a state starts inside {'/'.join(stack)}"))
                    stack = []
                named = low == "state"
                if not named:
                    notes.append((n, f"a state without the word state: {t}"))
                name = t if not named else (tokens[1] if len(tokens) > 1 and tokens[1] not in "{}" else "")
                state = {"name": name.replace('"', ""), "line": n, "statements": [], "references": [], "blocks": []}
                states.append(state)
                ref, pending = None, "state"
                tokens = tokens[2 if named and name else 1:]
                extra = [x for x in tokens if x not in "{}"]
                if extra:
                    notes.append((n, "words after the state's name: " + " ".join(extra)))
                    tokens = [x for x in tokens if x in "{}"]
                continue
            if low in BLOCKS and all(x in "{}" for x in tokens[1:]) and (state is not None or low != "referencescript"):
                pending = low
                if state is None:  # a block outside any state: kept under a state without a name
                    notes.append((n, f"{low} outside a state"))
                    state = {"name": "", "line": n, "statements": [], "references": [], "blocks": []}
                    states.append(state)
                state["blocks"].append(low)
                if low == "referencescript":
                    ref = {"line": n, "args": [], "statements": []}
                    state["references"].append(ref)
                tokens = tokens[1:]
                continue
            words = [x for x in tokens if x not in "{}"]
            if len(words) != len(tokens):
                notes.append((n, "a brace inside a line"))
            block = next((b for b in reversed(stack) if b in BLOCKS), "")
            if block == "referencescript" and ref is not None:
                ref["args"] += [argument(w) for w in words]
            elif block and state is not None:
                s = statement(words, block, n, raw.strip())
                if ref is not None and "referencescript" in stack:
                    s["reference"] = True
                    ref["statements"].append(s)
                state["statements"].append(s)
                notes += [(n, x) for x in s["notes"]]
            else:
                s = statement(words, "", n, raw.strip())
                top.append(s)
                if state is not None or s["command"] not in TOP_WORDS:
                    notes.append((n, "a line outside a block: " + raw.strip()[:60]))
            tokens = []
    if stack or pending:
        notes.append((len(lines), f"the file ends inside {'/'.join(stack + ([pending] if pending else []))}"))
    return {"states": states, "top": top, "notes": notes}


def references(script):
    """[(state, line, command, how, kind, name)]: every name the lines of a parsed script give. `how` is the argument
    that carries it (`name`, `#1`: the first word without a key...), or `reads` and `sets` for a message."""
    out = []

    def of(state, s):
        if s["kind"] != "action":
            kind = CONDITION_KINDS.get(s["command"])
            first = next((a for a in s["args"]), None)
            if kind and first:
                value = first[1] if not first[0] else f"{first[0]}={first[1]}"
                if s["command"] == "hastakeoverobject" and first[0]:
                    value = first[1]
                out.append((state, s["line"], s["command"], "reads" if kind == "message" else "#1", kind,
                            value.split()[0] if kind == "module" else value))
            if s["goto"]:
                out.append((state, s["line"], s["command"], "goto", "state", s["goto"]))
            return
        position = 0
        for key, value, _ in s["args"]:
            if not key:
                position += 1
            if not value or re.fullmatch(r"[-+]?[\d.]+f?", value) or value.lower() in ("true", "false"):
                continue
            how = key.lower() or f"#{position}"
            kind = (ACTION_KINDS.get((s["command"], how)) or (not key and ACTION_KINDS.get((s["command"], "*")))
                    or (key and ACTION_KINDS.get(how)))
            if kind == "message":
                how = "sets" if (s["command"], how) in SETS else "reads"
            if kind:
                out.append((state, s["line"], s["command"], how, kind, value))

    for s in script["top"]:
        of("", s)
    for state in script["states"]:
        for s in state["statements"]:
            of(state["name"], s)
        for ref in state["references"]:
            source = next((v for k, v, _ in ref["args"] if k.lower() == "source"), "")
            for key, value, _ in ref["args"]:
                kind = {"script": "script", "returnstate": "state"}.get(key.lower())
                if kind:  # the Source rides with the script's name: `global:averageattack`
                    out.append((state["name"], ref["line"], "referencescript", key.lower(), kind,
                                f"{source.lower()}:{value}" if kind == "script" and source else value))
    return out


def logic_text(text):
    """The boxes of a gizmo logic file (.git): [{"name", "gizmos": [(type, name)], "actions": [(command,
    [arguments])], "inputs": the boxes that feed it, "output_only": the gizmo is only watched}]."""
    boxes, stack = [], []
    for raw in text.splitlines():
        line = raw.strip()
        if line.endswith("{"):
            stack.append(line[:-1].strip())
            if stack == ["FlowBox"]:
                boxes.append({"gizmos": [], "actions": [], "name": "", "inputs": 0, "output_only": False})
            elif stack == ["FlowBox", "Gizmo"]:
                boxes[-1]["gizmos"].append(["", ""])
        elif line == "}":
            if stack:
                stack.pop()
        elif stack and stack[0] == "FlowBox" and line:
            words = [w.replace('"', "") for w in TOKEN.findall(line)]
            if len(stack) == 1 and words[0] == "Name":
                boxes[-1]["name"] = " ".join(words[1:])
            elif len(stack) == 1 and words[0] == "Parent" and not words[1].startswith("-"):
                boxes[-1]["inputs"] += 1  # a negative number is a frame of the editor's sheet (Collapse), not a box
            elif stack[-1] == "Gizmo" and words[0] == "OutputOnly":
                boxes[-1]["output_only"] = True
            elif stack[-1] == "Gizmo" and words[0] in ("Type", "Name"):
                boxes[-1]["gizmos"][-1][words[0] == "Name"] = " ".join(words[1:])
            elif stack[-1] == "Action":
                boxes[-1]["actions"].append((words[0], words[1:]))
    return boxes


def logic_led(data):
    """The same boxes from a `_flow.led`, the form the logic has in the levels without a .git."""
    import led
    boxes = []
    for cls, objects in led.Led(data).lists:
        for flow in objects if cls == "GizFlow" else []:
            for box in flow.get("FlowObjectGizmo", []):
                boxes.append({"name": box["FlowObject"]["Name"], "actions": [],
                              "inputs": len(box["FlowObject"].get("ParentFlowLink", [])),
                              "output_only": bool(box["FlowObject"].get("Output Only")),
                              "gizmos": [(t["GizmoType"], t["GizmoName"]) for t in box.get("GizmoTarget", [])]})
            for box in flow.get("Flow", {}).get("FlowObjectAction", []):
                boxes.append({"name": box["FlowObject"]["Name"], "gizmos": [], "inputs": 0, "output_only": False,
                              "actions": [(t["ActionDef"], list(t["ActionParams"])) for t in box.get("ActionTarget", [])]})
    return boxes


def level_of(path):
    """The level folder a script belongs to: the parent of its `ai` folder. "" for a script shared by all."""
    parts = path.split("/")
    return "/".join(parts[:-2]) if len(parts) > 2 and parts[-2] == "ai" else ""


def message_key(name):
    """A message's name as it is compared: without `level.` in front (a script's way to say the level's own
    message), without the `msg_` of the gizmo that stands for it in the logic, in lower case."""
    return re.sub(r"(?i)^(msg_)?(level\.)?", "", name).lower()


def area_of(level):
    """The folder whose zones share their messages: `levels/<film>/<level>` for its zones A, B, C..., `levels/hub`
    for the harbor. Its own text file declares them (`AIMessage "name" output0 0 output1 1`)."""
    level = level[:-9] if level.endswith("/freeplay") else level
    return level.rsplit("/", 1)[0] if "/" in level else level


def levels_of(file, levels):
    """The levels a level file belongs to: the deepest level folder above it, and for a `tech` folder the Freeplay
    variant next to it too (`<level>/freeplay` has no tech of its own and uses the day's)."""
    parts, found = file.split("/"), []
    for k in range(len(parts) - 1, 0, -1):
        if "/".join(parts[:k]) in levels:
            found.append("/".join(parts[:k]))
            if parts[k] == "tech" and found[0] + "/freeplay" in levels:
                found.append(found[0] + "/freeplay")
            break
    return found


class Names:
    """The names of every level, by level and kind: names[level][kind][name in lower case] = where it comes from.
    Also sets[area][message] and reads[area][message]: [(level, who)] that set and read a message (area_of)."""

    def __init__(self, tables, levels):
        import dat
        self.names = collections.defaultdict(lambda: collections.defaultdict(dict))
        self.sets = collections.defaultdict(lambda: collections.defaultdict(list))
        self.reads = collections.defaultdict(lambda: collections.defaultdict(list))
        self.fed = collections.defaultdict(lambda: collections.defaultdict(list))  # a Message box that has inputs
        self.levels, self.missing = levels, []
        self.creatures = []  # (level, file, creature, type, script, group)
        # The shared sets a level loads (`level "Builder_Barrels"` in its tech/legosets.txt): their gizmos are its own.
        users, self.via = collections.defaultdict(list), ""
        for path in sorted(p for p in dat.A if p.endswith("/legosets.txt")):
            for name in re.findall(r'(?im)^\s*level\s+"?([^"\s]+)', dat.load(path).decode("latin-1")):
                users[f"levels/builder/{name.lower()}"] += levels_of(path, levels)

        def rows(name):
            file = Path(tables) / f"{name}.tsv"
            if not file.exists():
                self.missing.append(name)
                return
            lines = file.read_text(encoding="utf-8").splitlines()
            head = lines[0].split("\t")
            for line in lines[1:]:
                row = dict(zip(head, line.split("\t")))
                self.via = ""
                for level in levels_of(row["file"], levels):
                    yield level, row
                folder = row["file"].rsplit("/", 1)[0]
                self.via = f", in the set {folder.rsplit('/', 1)[-1]}"
                for level in users.get(folder, ()):
                    yield level, row
            self.via = ""

        for level, r in rows("gizmo_instances"):
            self.add(level, "gizmo", r["name"], f"giz {r['type']} instance")
        for level, r in rows("gizmo_placed"):
            self.add(level, "gizmo", r["name"], f"giz {r['type']}")
        for level, r in rows("gizmo_records"):
            self.add(level, "gizmo", r["name"], f"giz {r['type']}")
        for level, r in rows("obstacles"):
            self.add(level, "gizmo", r["name"], "giz GizObstacle")
        for level, r in rows("doors"):
            self.add(level, "gizmo", r["name"], "giz Door")
        for level, r in rows("obstacles"):
            for part in filter(None, r["objects"].split(",")):
                self.add(level, "object", part, "giz GizObstacle part")
        for level, r in rows("gizmo_templates"):
            self.add(level, "gizmo", r["template"], "giz ComplexGizmo template")
            for part in filter(None, r["parts"].split(",")):
                self.add(level, "object", part.rsplit(":", 1)[0], "giz ComplexGizmo part")
        for level, r in rows("collision_names"):
            self.add(level, "object", r["name"], "dno")
        for level, r in rows("objects"):
            cls, fields = r["class"], r.get("fields", "")
            if cls == "ConvexGraph/Nodes":
                group = re.search(r'"NodeGroupName":"([^"]+)"', fields)
                if group:
                    self.add(level, "node group", group.group(1), "led node group")
                continue
            if cls == "Link":
                group = re.search(r'"Edge Group":"([^"]+)"', fields)
                if group:
                    self.add(level, "node group", group.group(1), "led edge group")
            if cls == "CreatureAI":
                f = json.loads(fields)
                if not self.via:
                    self.creatures.append((level, r["file"], r["name"], f.get("AI Type Name", ""),
                                           f.get("Script Name", ""), f.get("Group Name", "")))
                if f.get("Group Name"):
                    self.add(level, "group", f["Group Name"], "led CreatureAI group")
            if cls == "Spawnable: Lego":
                f = json.loads(fields).get("ApiSpawnable", {})
                if f.get("Script") and not self.via:
                    self.creatures.append((level, r["file"], f.get("Spawnable", {}).get("Name", ""),
                                           f.get("Character", ""), f["Script"], f.get("Group", "")))
            if r["name"]:
                self.add(level, CLASS_KINDS.get(cls, "object"), r["name"], f"led {cls}")
        # The gizmo logic and the level's text files, read here: no table holds them.
        self.raw = collections.defaultdict(bytes)  # the level's .giz as they are, for a name no table holds
        areas = {area_of(level) for level in levels}
        self.declared = collections.defaultdict(dict)  # [area][message] = the text file that declares it
        for path in sorted(dat.A):
            if not path.endswith((".git", "_flow.led", ".txt", ".giz")) or not path.startswith("levels/"):
                continue
            folder = path.rsplit("/", 1)[0]
            if path.endswith(".txt"):  # the area's own text file, or a zone's
                area = folder if folder in areas else next((area_of(x) for x in levels_of(path, levels)), "")
                for m in re.finditer(r'(?im)^\s*AIMessage\s+"?([^"\s]+)"?', dat.load(path).decode("latin-1") if area else ""):
                    self.declared[area].setdefault(m.group(1).lower(), path)
                continue
            for level in levels_of(path, levels):
                data = dat.load(path)
                if path.endswith(".giz"):
                    self.raw[level] += data.lower() + b"\0"
                    continue
                try:
                    boxes = logic_text(data.decode("latin-1")) if path.endswith(".git") else logic_led(data)
                except (ValueError, struct.error, KeyError, IndexError):
                    continue
                for box in boxes:
                    for kind, name in box["gizmos"]:
                        self.add(level, "gizmo", name, f"logic {kind}")
                        if kind == "Message":  # the gizmo of the message X is named msg_X
                            key = message_key(name)
                            self.reads[area_of(level)][key].append((level, f"logic box {box['name']}"))
                            if box["inputs"] and not box["output_only"]:
                                self.fed[area_of(level)][key].append((level, f"logic box {box['name']}"))
                    for command, arguments in box["actions"]:
                        if command.lower() == "setaimessage":
                            name = next((a.split("=", 1)[1] for a in arguments if a.lower().startswith("name=")), "")
                            self.sets[area_of(level)][name.lower()].append((level, f"logic box {box['name']}"))
        self.types = set()
        for path in ("chars/hgopathnames.txt", "chars/collection.txt", "chars/chardata.txt"):
            if path in dat.A:
                for line in dat.load(path).decode("latin-1").splitlines():
                    words = [w.replace('"', "") for w in TOKEN.findall(clean(line))]
                    self.types |= {w.lower() for w in words[:2] if re.fullmatch(r"[A-Za-z]\w+", w)}
        self.sounds = set()
        for name in ("samples", "groups"):
            file = Path(tables).parent / "audio" / f"{name}.tsv"
            if file.exists():
                self.sounds |= {line.split("\t")[0].lower() for line in file.read_text(encoding="utf-8").splitlines()[1:]}

    def add(self, level, kind, name, where):
        self.names[level][kind].setdefault(name.lower(), where + self.via)

    def find(self, level, kind, name):
        """(status, found) of a name: `found` in the level under its kind, `other kind` under another, `word` (a
        word of the game), `not checked`, or `nothing`."""
        low = name.lower()
        if low in WORDS.get(kind, ()):
            return "word", "a word of the game"
        names = self.names[level]
        for domain in DOMAINS.get(kind, ()):
            if domain == "character type" and low in self.types:
                return ("found" if kind == domain else "other kind"), "character type"
            if low in names[domain]:
                return "found", names[domain][low]
        if kind == "sound" and self.sounds:
            return ("found", "sound sample") if low in self.sounds else ("nothing", "")
        if kind in DOMAINS and level:
            for other, held in names.items():
                if low in held:
                    return "other kind", held[low]
            if kind in ("gizmo", "object", "item") and re.search(rb"(?<![a-z0-9_])" + re.escape(low.encode("latin-1"))
                                                                 + rb"(?![a-z0-9_])", self.raw[level]):
                return "found", "giz, in no table"
        if kind in OPEN or kind not in DOMAINS:
            return "not checked", OPEN.get(kind, "")
        return ("nothing", "") if level else ("not checked", "a shared script: no level of its own")


def paths(kinds=(".scp", ".as")):
    import dat
    return sorted(k for k in dat.A if k.endswith(kinds))


def read(path):
    import dat
    return parse(dat.load(path).decode("latin-1"))


def script_file(name, level, known, source=""):
    """The archive path of the script a name stands for: in the level's `ai` folder, then in `scripts/`; the other
    way round for a ReferenceScript that says `Source=Global`."""
    order = [f"{level}/ai/{name.lower()}.scp" if level else "", f"scripts/{name.lower()}.scp"]
    for path in reversed(order) if source.lower() == "global" else order:
        if path in known:
            return path
    return ""


def tellers(entries, own, area):
    """[(level, who)] as texts: the level in front (its path under the area), unless it is the one asking."""
    return sorted({text if place == own else f"{place[len(area) + 1:]}: {text}" for place, text in entries})


def cell(arguments):
    return " ".join((f"{k}=" if k else "") + (f'"{v}"' if " " in v or not v else v) for k, v, _ in arguments)


def animation_sets():
    """{path: result} for the .as files: animation sets, read by tools/animset.py."""
    import animset
    import dat
    out = {}
    for path in paths((".as",)):
        try:
            actions, _ = animset.rows(path, animset.AnimSet(dat.load(path)))
            out[path] = f"animation set, not a script: {len(actions)} actions (tools/animset.py, animations/actions.tsv)"
        except (struct.error, IndexError, UnicodeDecodeError, ValueError, KeyError) as e:
            out[path] = f"not read: {type(e).__name__} {str(e)[:60]}"
    return out


def known_commands():
    """(actions, conditions): the names the game has, in lower case."""
    out = []
    for name in ("script-actions", "script-conditions"):
        file = ROOT / "docs" / "memory" / f"{name}.tsv"
        lines = file.read_text(encoding="utf-8").splitlines() if file.exists() else []
        out.append({line.split("\t")[0].lower() for line in lines if line and not line.startswith("#")})
    out[0] |= set(REGISTERED)
    return out


def table(out):
    import dat
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    scripts = {}
    files = []
    for path in paths((".scp",)):
        data = dat.load(path)
        scripts[path] = parse(data.decode("latin-1"))
        scripts[path]["bytes"] = len(data)
    levels = {level_of(p) for p in scripts} - {""}
    names = Names(out, levels)
    actions, conditions = known_commands()
    t = {"script_states": ["file\tstate\tline\tconditions\tactions\tgoes_to\treached_from\trefers_to"],
         "script_lines": ["file\tstate\tline\tblock\tword\tcommand\targuments\tcompare\tthen"],
         "script_refs": ["file\tstate\tline\tcommand\thow\tkind\tname\tstatus\tfound"],
         "script_unresolved": ["file\tstate\tline\tcommand\thow\tkind\tname\tstatus"],
         "script_messages": ["area\tmessage\tdeclared_in\tset_by\tfed_by\tread_by"],
         "script_users": ["script\tlevel\trun_by\twho\twhere"],
         "script_commands": ["kind\tcommand\tuses\tfiles\tin_game\targuments"],
         "script_notes": ["file\tline\tnote"]}
    counts = collections.defaultdict(lambda: [0, set(), collections.Counter()])
    refs = {path: references(s) for path, s in scripts.items()}

    # Who sets and who reads each message, per level; and the names the scripts themselves give.
    sets, reads = names.sets, names.reads
    for path, found in refs.items():
        level, short = level_of(path), path.rsplit("/", 1)[1]
        for state, line, command, how, kind, name in found:
            if kind == "message" and level:
                key = message_key(name)
                (sets if how == "sets" else reads)[area_of(level)][key].append((level, f"{short} {state}".strip()))
            elif kind == "new character":
                names.add(level, "new character", name, f"CreateCreatures in {short}")
            elif kind == "group" and command in ("createcreatures", "joingroup", "setgroupleader"):
                names.add(level, "group", name, f"{command} in {short}")
            elif command in ("createmodule", "createaddon") or (command == "addtomodule" and how in ("#create", "#createset")):
                names.add(level, "module", name, f"{command} in {short}")
    users, sources = collections.defaultdict(list), collections.Counter()

    def user(name, level, run_by, who, where):
        users[script_file(name, level, scripts) or f"{name} (no such script)"].append((level, run_by, who, where))

    for level, file, creature, kind, script, group in names.creatures:
        if script and script.lower() not in WORDS["script"]:
            user(script, level, "creature", f"{creature} ({kind})" if kind else creature, file)
    for path in sorted(dat.A):
        if path.endswith("/script.txt") or path == "scripts/script.txt":
            level = level_of(path)
            for name in dat.load(path).decode("latin-1").split():
                user(name, level, "script.txt", "listed", path)

    for path, script in scripts.items():
        level, own = level_of(path), {s["name"].lower() for s in script["states"]}
        included = set()
        for s in script["top"]:
            if s["command"] == "include" and s["args"]:
                parts = path.split("/")[:-1]
                for step in s["args"][0][1].replace("\\", "/").split("/"):
                    parts = parts[:-1] if step == ".." else parts + [step.lower()]
                target = "/".join(parts)
                users[target if target in scripts else f"{target} (no such script)"].append(
                    (level, "include", "", f"{path}:{s['line']}"))
                included |= {x["name"].lower() for x in scripts.get(target, {"states": []})["states"]}
        name = path.rsplit("/", 1)[1][:-4]
        if name in BY_NAME and (level or path.startswith("scripts/")):
            users[path].append((level, "the game", BY_NAME[name], ""))
        reached = collections.defaultdict(set)
        goes = collections.defaultdict(set)
        for state, line, command, how, kind, value in refs[path]:
            if kind == "state" and how != "returnstate":
                goes[state].add(value)
                reached[value.lower()].add(state)
        for state in script["states"]:
            lines = state["statements"]
            t["script_states"].append("\t".join([
                path, state["name"], str(state["line"]), str(sum(s["kind"] == "condition" for s in lines)),
                str(sum(s["kind"] != "condition" for s in lines)), ",".join(sorted(goes[state["name"]], key=str.lower)),
                ",".join(sorted(reached[state["name"].lower()], key=str.lower)),
                ",".join(next((v for k, v, _ in r["args"] if k.lower() == "script"), "?") for r in state["references"])]))
            for r in state["references"]:
                source = next((v for k, v, _ in r["args"] if k.lower() == "source"), "")
                sources[(source.lower(), (script_file(next((v for k, v, _ in r["args"] if k.lower() == "script"), ""),
                                                      level, scripts, source) or "none").split("/")[0])] += 1
                counts[("keyword", "referencescript")][0] += 1
                counts[("keyword", "referencescript")][1].add(path)
                counts[("keyword", "referencescript")][2].update(k.lower() + "=" for k, _, _ in r["args"])
                t["script_lines"].append(f"{path}\t{state['name']}\t{r['line']}\treferencescript\t\treferencescript\t"
                                         f"{cell(r['args'])}\t\t")
        for state, s in [("", s) for s in script["top"]] + [(x["name"], s) for x in script["states"] for s in x["statements"]]:
            block = ("reference " if s.get("reference") else "") + (s["block"] or "outside")
            then = " ".join(x for x in (s["link"], f"goto {s['goto']}" if s["goto"] else "") if x)
            t["script_lines"].append(f"{path}\t{state}\t{s['line']}\t{block}\t{s['word'] if s['kind'] != 'action' else ''}"
                                     f"\t{s['command']}\t{cell(s['args'])}\t"
                                     f"{(s['op'] + ' ' + s['value']).strip()}\t{then}")
            if s["kind"] != "action":
                kind = "condition"
                counts[("keyword", s["word"])][0] += 1
                counts[("keyword", s["word"])][1].add(path)
            elif s["command"] in TOP_WORDS or s["command"] in ("else", "endif", "label", "gotolabel"):
                kind = "keyword"
            else:
                kind = "action"
            entry = counts[(kind, s["command"])]
            entry[0] += 1
            entry[1].add(path)
            position = 0
            for key, value, _ in s["args"]:
                position += not key
                named = CONDITION_KINDS.get(s["command"]) if kind == "condition" else (
                    ACTION_KINDS.get((s["command"], f"#{position}")) or ACTION_KINDS.get((s["command"], "*")))
                entry[2][f"{key.lower()}=" if key else "number" if re.fullmatch(r"[-+]?[\d.]+f?", value)
                         else "name" if named or kind == "keyword" else value.lower()] += 1
        counts[("keyword", "state")][0] += len(script["states"])
        counts[("keyword", "state")][1].add(path)
        for word in ("conditions", "actions"):
            counts[("keyword", word)][0] += sum(state["blocks"].count(word) for state in script["states"])
            counts[("keyword", word)][1].add(path)
        for state, line, command, how, kind, value in refs[path]:
            if kind == "state":
                ok = value.lower() in own or value.lower() in included
                status, found = ("found", "state") if ok else ("nothing", "")
            elif kind == "state of the script":
                other = next((v for s in script["states"] for x in s["statements"] if x["line"] == line
                              for k, v, _ in x["args"] if k.lower() == "script"), "")
                target = script_file(other, level, scripts)
                ok = target and value.lower() in {x["name"].lower() for x in scripts[target]["states"]}
                status, found = ("found", f"state of {target}") if ok else ("nothing", "")
            elif kind == "script":
                source, _, value = value.rpartition(":")
                target = script_file(value, level, scripts, source)
                status, found = ("found", target) if target else ("nothing", "")
                if value.lower() in WORDS["script"]:
                    status, found = "word", "a word of the game"
                label = {"referencescript": "ReferenceScript", "createcreatures": "CreateCreatures",
                         "changescript": "ChangeScript", "addtomodule": "AddToModule"}.get(command, command)
                if status != "word":
                    users[target or f"{value} (no such script)"].append((level, label, f"state {state}", f"{path}:{line}"))
            elif kind == "script file":
                continue
            elif kind == "message":
                key = message_key(value)
                if not level:
                    status, found = "not checked", "a shared script: no level of its own"
                else:
                    area = area_of(level)
                    others = tellers((reads if how == "sets" else sets)[area][key], level, area)
                    fed = tellers(names.fed[area][key], level, area)
                    if others:
                        status, found = "found", ("read by " if how == "sets" else "set by ") + ", ".join(others[:4])
                    elif how == "sets":
                        status, found = "never read", ""
                    elif fed:  # no line sets it, but a box of the logic that holds it has inputs
                        status, found = "found", "fed by " + ", ".join(fed[:4])
                    else:
                        status, found = "never set", ""
                    if key in names.declared[area]:
                        found = (found + "; " if found else "") + "declared in " + names.declared[area][key].rsplit("/", 1)[1]
            else:
                status, found = names.find(level, kind, value)
            t["script_refs"].append(f"{path}\t{state}\t{line}\t{command}\t{how}\t{kind}\t{value}\t{status}\t{found}")
            if status in ("nothing", "never set", "never read"):
                t["script_unresolved"].append(f"{path}\t{state}\t{line}\t{command}\t{how}\t{kind}\t{value}\t{status}")
        t["script_notes"] += [f"{path}\t{line}\t{note}" for line, note in script["notes"]]
        used = collections.Counter(s["name"].lower() for s in script["states"])
        t["script_notes"] += [f"{path}\t\tthe state {name} is written {n} times" for name, n in used.items() if n > 1 and name]
        files.append((path, "scp", script["bytes"], f"read: {len(script['states'])} states, "
                      f"{sum(len(s['statements']) for s in script['states'])} lines"
                      + (f", {len(script['notes'])} notes" if script["notes"] else "")))
    for area in sorted(set(sets) | set(reads) | set(names.declared)):
        for name in sorted(set(sets[area]) | set(reads[area]) | set(names.declared[area])):
            if area and name:
                t["script_messages"].append("\t".join([
                    area, name, names.declared[area].get(name, "")[len(area) + 1:],
                    ", ".join(tellers(sets[area][name], "", area)), ", ".join(tellers(names.fed[area][name], "", area)),
                    ", ".join(tellers(reads[area][name], "", area))]))
    for path in scripts:
        if path not in users:
            users[path].append((level_of(path), "nobody", "no creature, line or list names it", ""))
    for script in sorted(users):
        for level, run_by, who, where in sorted(set(users[script])):
            t["script_users"].append(f"{script}\t{level}\t{run_by}\t{who}\t{where}")
    for (kind, command), (uses, where, arguments) in sorted(counts.items(), key=lambda kv: (kv[0][0], -kv[1][0], kv[0][1])):
        known = {"keyword": "yes", "action": "yes" if command in actions else "no",
                 "condition": "yes" if command in conditions else "no"}[kind]
        t["script_commands"].append(f"{kind}\t{command}\t{uses}\t{len(where)}\t{known}\t"
                                    + ", ".join(f"{k} {n}" for k, n in arguments.most_common(12)))
    files += [(path, "as", len(dat.load(path)), result) for path, result in animation_sets().items()]
    for name, lines in t.items():
        (out / f"{name}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    listed = out / "files.tsv"  # the list of tools/level_tables.py: its rows are kept, ours replaced
    kept = [x for x in listed.read_text(encoding="utf-8").splitlines() if x.split("\t")[1:2] not in (["scp"], ["as"])] \
        if listed.exists() else ["file\tkind\tbytes\tresult"]
    listed.write_text("\n".join(kept + [f"{p}\t{k}\t{n}\t{r}" for p, k, n, r in sorted(files)]) + "\n", encoding="utf-8")
    result = {name: len(lines) - 1 for name, lines in t.items()}
    result["files"] = len(files)
    result["ReferenceScript, by Source and where the script is"] = dict(sources)
    if names.missing:
        result["tables not found (run tools/level_tables.py table first)"] = names.missing
    return result


if __name__ == "__main__":
    guard.limit()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "table":
        print(table(sys.argv[2]))
    elif cmd == "show":
        script = read(sys.argv[2])
        for s in script["top"]:
            print(f"{s['line']:5} {s['raw']}")
        for state in script["states"]:
            print(f"{state['line']:5} state {state['name']}")
            for s in state["statements"]:
                print(f"{s['line']:5}   {s['block'][:4]} {s['command']} [{cell(s['args'])}] {s['op']} {s['value']}"
                      f" {s['link']} {('-> ' + s['goto']) if s['goto'] else ''}".rstrip())
        for line, note in script["notes"]:
            print(f"note, line {line}: {note}")
    elif cmd == "list":
        for path in paths((".scp",)):
            script = read(path)
            print(f"{path}\tscp\tread: {len(script['states'])} states"
                  + (f", {len(script['notes'])} notes" if script["notes"] else ""))
        for path, result in animation_sets().items():
            print(f"{path}\tas\t{result}")
    else:
        sys.exit(__doc__)
