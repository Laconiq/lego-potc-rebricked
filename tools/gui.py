"""Reader of the game's interface pages: the projects (.gix), the library (.gil), the pages (.gip) they include, and
the Lua scripts next to them. All are text; the three formats share one grammar. Format notes: docs/gui.md.

    python tools/gui.py list              every file: blocks, pages, what is not read; then every block and property
    python tools/gui.py table <folder>    the tables below, for the extracted folder

- projects.tsv      every .gix and .gil: version, languages, platforms, text table, library, the pages it includes
- assets.tsv        the bitmaps and fonts a project declares, and the archive files behind them
- pages.tsv         every page: the projects that include it, its layer, event function, focus, texts, textures
- widgets.tsv       every object of every page: name, kind, parent, place, size, texture, text, event function
- keyframes.tsv     the animation keys of the objects: channel, frame, value, transition
- timeevents.tsv    the events on the timelines: labels, pauses, jumps, page changes
- functions.tsv     the function names the pages call, where, and whether the exe or a script holds the name
- scripts.tsv       the functions the .lua scripts define, what they call, and which pages name them
- properties.tsv    every property of every block of every file, as written: nothing is left out
- survey.tsv        every block kind and property with its count

A name "in the exe" means the exe holds that exact text: a hint that the game looks it up, not a proof.
"""
import csv
import io
import re
import sys
from collections import Counter
from pathlib import Path

import guard

# ProjectProperties lists them in this order; a Language or Platforms value is a mask of them, -1 for all.
# Checked on the fonts: FONT_RUS has Language 131072 (bit 17), FONT_CZE 32768, FONT_POL 65536, FONT_HUN 1048576.
LANGUAGES = ["Japanese", "Korean", "English", "American", "German", "French", "Spanish", "Italian", "Dutch",
             "Portugese", "Danish", "Norwegian", "Swedish", "Finnish", "Greek", "Czech", "Polish", "Russian",
             "Brazilian", "Chinese", "Hungarian"]
PLATFORMS = ["X360", "Ps3", "Ps2", "Wii", "Psp", "Pc"]
# KeyframeList Type, from the values each takes next to the object's own Position, Scale and Colour. 6 to 12 never appear.
CHANNELS = {0: "x", 1: "y", 2: "z", 3: "scale_x", 4: "scale_y", 5: "scale_z", 13: "red", 14: "green", 15: "blue",
            16: "alpha"}
CONTAINERS = ("SingleKeyframes", "objects", "instances", "timeevents")
FUNCTION_KEYS = ("OnGUIEventFunc", "GetDynamicEntryCountFunc", "GetDynamicEntryFunc", "RenderCallback")


class Block:
    """A `begin <kind>` ... `end` block: its properties in order (a key can repeat), its blocks, its includes."""

    def __init__(self, kind, line=0):
        self.kind, self.line = kind, line
        self.props, self.blocks, self.includes, self.order = [], [], [], []

    def get(self, key, default="", n=0):
        found = [v for k, v in self.props if k == key]
        return " ".join(found[n]) if n < len(found) else default

    def values(self, key, n=0):
        found = [v for k, v in self.props if k == key]
        return found[n] if n < len(found) else ()

    def child(self, kind):
        return next((b for b in self.blocks if b.kind == kind), None)

    def inside(self, kind):
        """The blocks of a container (`objects`, `instances`, `timeevents`), [] when it is absent."""
        c = self.child(kind)
        return c.blocks if c else []

    def walk(self, path=()):
        yield path, self
        for b in self.blocks:
            yield from b.walk(path + (b,))


def parse(text):
    """The top blocks of a file, and its top properties (FileVersion). Raises on a line the grammar does not hold."""
    top = Block("<file>")
    stack = [top]
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        here = stack[-1]
        if s.startswith("begin "):
            if not re.fullmatch(r"begin \w+", s):
                raise ValueError(f"line {n}: {s!r}")
            b = Block(s[6:], n)
            here.blocks.append(b)
            here.order.append(b)
            stack.append(b)
        elif s == "end":
            if len(stack) == 1:
                raise ValueError(f"line {n}: end without begin")
            stack.pop()
        elif s.startswith("#include "):
            m = re.fullmatch(r'#include "([^"]*)"', s)
            if not m:
                raise ValueError(f"line {n}: {s!r}")
            here.includes.append(m.group(1))
            here.order.append(("#include", m.group(1)))
        else:
            m = re.fullmatch(r'(\w+)((?: (?:"[^"]*"|[^\s"]+))*)', s)
            if not m:
                raise ValueError(f"line {n}: {s!r}")
            found = re.findall(r'(")([^"]*)"|([^\s"]+)', m.group(2))
            values, quoted = tuple(a if q else b for q, a, b in found), tuple(bool(q) for q, a, b in found)
            here.props.append((m.group(1), values))
            here.order.append((m.group(1), values, quoted))
    if len(stack) != 1:
        raise ValueError(f"end of file inside {stack[-1].kind} (line {stack[-1].line})")
    return top


def dump(block):
    """The lines of a parsed file again, without indentation: equal to the file's own, stripped."""
    out = []
    for item in block.order:
        if isinstance(item, Block):
            out += [f"begin {item.kind}", *dump(item), "end"]
        elif item[0] == "#include":
            out.append(f'#include "{item[1]}"')
        else:
            out.append(" ".join([item[0]] + [f'"{v}"' if q else v for v, q in zip(item[1], item[2])]))
    return out


def num(v):
    """A number as the tables show it: 0.500000 -> 0.5."""
    try:
        return f"{float(v):g}" if "." in v else v
    except ValueError:
        return v


def mask(value, names):
    """A Language or Platforms mask as names: 'all', or the names of its bits."""
    try:
        m = int(value)
    except ValueError:
        return value
    if m == -1 or m & ((1 << len(names)) - 1) == (1 << len(names)) - 1:
        return "all"
    on = [n for i, n in enumerate(names) if m >> i & 1]
    off = [n for i, n in enumerate(names) if not m >> i & 1]
    return ", ".join(on) if len(on) <= len(off) else "all but " + ", ".join(off)


def archive_path(folder, written):
    """The archive path of a file an include or an asset names: folder of the project, backslashes, any case."""
    parts = [p for p in (folder + "/" + written.replace("\\", "/")).lower().split("/") if p]
    out = []
    for p in parts:
        if p == "..":
            out and out.pop()
        elif p != ".":
            out.append(p)
    return "/".join(out)


class Corpus:
    """Every interface file, parsed. `source` gives the bytes of an archive path; `names` lists the archive paths."""

    def __init__(self, names, source, exe=None):
        self.names, self.source = set(names), source
        self.files = {k: parse(source(k).decode("latin-1")) for k in sorted(names) if k[-4:] in (".gip", ".gix", ".gil")}
        self.scripts = {k: source(k).decode("latin-1") for k in sorted(names)
                        if k.endswith(".lua") and "/gui/" in "/" + k}
        self.exe = exe  # the exe's texts as a set, or None when the exe is not found
        self.includes = {}  # page file -> the projects that include it
        self.missing = []   # (project, include) not in the archives
        for k, top in self.files.items():
            if k.endswith(".gip"):
                continue
            for _, b in top.walk():
                for inc in b.includes:
                    target = archive_path(k.rsplit("/", 1)[0], inc)
                    if target in self.files:
                        self.includes.setdefault(target, []).append(k)
                    else:
                        self.missing.append((k, inc))
        self.assets = {}  # project -> [(kind, block)]: several fonts share the name FONT, one per language group
        for k, top in self.files.items():
            for _, b in top.walk():
                if b.kind in ("bitmap", "font"):
                    self.assets.setdefault(k, []).append((b.kind, b))
        self.texts = {}
        if "stuff/text/text.csv" in self.names:
            rows = csv.reader(io.StringIO(source("stuff/text/text.csv").decode("utf-8", "replace")))
            rank = {"PC": 0, "All": 1}  # a label has one row per platform: the PC's, else the common one, else the first
            for row in rows:
                if len(row) > 3 and row[0] and row[0] != "LABEL":
                    old = self.texts.get(row[0])
                    if old is None or rank.get(row[1], 2) < rank.get(old[1], 2):
                        self.texts[row[0]] = (row[3], row[1])

    def in_exe(self, name):
        return "" if self.exe is None or not name else ("yes" if name in self.exe else "no")

    def exe_only(self):
        """The project and library files the exe names and the archives lack."""
        have = {k.rsplit("/", 1)[-1] for k in self.files}
        named = {s for s in self.exe or () if re.search(r"\.gi[xl]$", s, re.I)}
        return sorted(s for s in named if re.split(r"[\\/]", s.lower())[-1] not in have)

    def pages(self):
        for k, top in self.files.items():
            for b in top.blocks:
                if b.kind == "page":
                    yield k, b

    def asset_files(self, kind, block):
        """The archive files behind a declared bitmap or font: the game adds _nxg, and a language for some."""
        path = archive_path("", block.get("FullPath"))
        stem = path.rsplit(".", 1)[0]
        suffix = "_nxg.ft2" if kind == "font" else "_nxg.tex"
        if stem + suffix in self.names:
            return [stem + suffix]
        return sorted(n for n in self.names if n.startswith(stem + "_") and n.endswith(suffix)
                      and "/" not in n[len(stem):])

    def texture(self, page_file, bitmap):
        """(project that declares the bitmap, archive files) for a Bitmap name used in a page. The page's own
        projects first, then any other; a name no project declares is looked for among the interface textures."""
        own = self.includes.get(page_file, [])
        for project in own + [p for p in self.assets if p not in own]:
            for kind, b in self.assets.get(project, []):
                if kind == "bitmap" and b.get("Name").lower() == bitmap.lower():
                    return project, self.asset_files(kind, b)
        named = sorted(n for n in self.names if "/gui/" in "/" + n and n.rsplit("/", 1)[-1] == bitmap.lower() + "_nxg.tex")
        return "", [f"undeclared, by name: {n}" for n in named]

    def widgets(self, page_file, page):
        """(path of blocks from the page down, block) for every object, menu entry and instance of a page."""
        def under(block, path):
            for group in ("objects", "instances"):
                for b in block.inside(group):
                    yield path + (b,), b
                    yield from under(b, path + (b,))
        yield from under(page, (page,))


def label(block, siblings):
    """A name for a path: the block's Name, or its kind and rank among its unnamed siblings."""
    name = block.get("Name")
    if name and name != "<unnamed>":
        return name
    same = [b for b in siblings if b.kind == block.kind and b.get("Name") in ("", "<unnamed>")]
    return f"{block.kind}#{same.index(block) + 1}" if block in same else block.kind


def path_text(path):
    out = [path[0].get("Name")]
    for parent, b in zip(path, path[1:]):
        out.append(label(b, parent.inside("objects") + parent.inside("instances")))
    return "/".join(out)


def lua_functions(text):
    """(name, parameters, line, body) of every function a script defines."""
    found = list(re.finditer(r"^[ \t]*function\s+([\w.:]+)\s*\(([^)]*)\)", text, re.M))
    for i, m in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(text)
        body = re.sub(r"--[^\n]*", "", text[m.end():end])
        yield m.group(1), m.group(2).strip(), text.count("\n", 0, m.start()) + 1, body


LUA_WORDS = {"if", "elseif", "while", "for", "function", "return", "and", "or", "not", "tostring", "tonumber"}


def tables(c):
    """Every table as {file name: [header, rows...]}."""
    t = {}
    row = lambda *cells: "\t".join(str(x) for x in cells)  # noqa: E731

    t["projects.tsv"] = [row("file", "kind", "version", "named_in_exe", "collections", "pages", "pages_not_found",
                             "languages", "platforms", "exporter", "text_table", "library", "bitmaps", "fonts")]
    for k, top in c.files.items():
        if k.endswith(".gip"):
            continue
        props = next((b for _, b in top.walk() if b.kind == "ProjectProperties"), Block(""))
        pages = [inc for _, b in top.walk() for inc in b.includes]
        named = "" if c.exe is None else ("yes" if any(k.rsplit("/", 1)[-1] in s.lower() for s in c.exe) else "no")
        on = lambda names: ", ".join(n for n in names if props.get(n) == "1") if props.kind else ""  # noqa: E731
        t["projects.tsv"].append(row(
            k, "library" if k.endswith(".gil") else "project", num(top.get("FileVersion")), named,
            ", ".join(b.get("Name") for _, b in top.walk() if b.kind == "collection"),
            ", ".join(archive_path(k.rsplit("/", 1)[0], p) for p in pages),
            ", ".join(inc for project, inc in c.missing if project == k),
            "all" if on(LANGUAGES).count(",") == len(LANGUAGES) - 1 else on(LANGUAGES),
            "all" if on(PLATFORMS).count(",") == len(PLATFORMS) - 1 else on(PLATFORMS),
            props.get("ExporterType"), props.get("TranslationCSVFile"), props.get("LibraryFile"),
            sum(b.kind == "bitmap" for _, b in top.walk()), sum(b.kind == "font" for _, b in top.walk())))
    for name in c.exe_only():
        t["projects.tsv"].append(row(name, "named by the exe, not in the archives", "", "yes", *[""] * 10))

    used = Counter()
    wrows = [row("file", "page", "path", "depth", "kind", "name", "parent", "x", "y", "z", "scale_x", "scale_y",
                 "scale_z", "rotation", "colour_argb", "visible", "h_align", "v_align", "languages", "platforms",
                 "render_order", "texture", "texture_files", "uv", "text", "text_english", "text_row", "font", "event_function",
                 "clip", "clip_in", "animated")]
    prows = [row("file", "page", "name_in_exe", "included_by", "layer", "default_layer_page", "event_function",
                 "function_in_exe", "input_focus", "next_screen", "fps", "finish_frame", "play_state", "play_mode",
                 "background_argb", "languages", "platforms", "objects", "texts", "textures", "functions",
                 "goes_to")]
    krows = [row("file", "page", "path", "kind", "channel", "frame", "value", "transition")]
    erows = [row("file", "page", "path", "event", "name", "frame", "direction", "trigger", "trigger_name", "target", "detail")]
    calls = {}  # function -> [(role, file, path)]
    clips = {}  # lower name of an object -> the pages that hold it: a menu entry or an instance names its clip
    for k, page in c.pages():
        for path, b in c.widgets(k, page):
            if b.kind in ("clip", "group") and b.get("Name"):
                held = clips.setdefault(b.get("Name").lower(), [])
                if page.get("Name") not in held:
                    held.append(page.get("Name"))
    for k, page in c.pages():
        kinds, texts, textures, functions, goes = Counter(), [], [], [], []
        everything = [((page,), page)] + list(c.widgets(k, page))
        for path, b in everything:
            where = path_text(path)
            for key in FUNCTION_KEYS:
                if b.kind != "RenderCallback" and key == "RenderCallback":
                    continue
                if b.get(key):
                    calls.setdefault(b.get(key), []).append((key, k, where))
                    functions.append(b.get(key))
            channels = []
            for lst in b.inside("SingleKeyframes"):
                channel = CHANNELS.get(int(lst.get("Type")), "type " + lst.get("Type"))
                channels.append(channel)
                for key in lst.child("Keyframes").blocks if lst.child("Keyframes") else []:
                    krows.append(row(k, page.get("Name"), where, b.kind, channel, num(key.get("Frame")),
                                     num(key.get("FrameValue")), key.get("TransitionType")))
            for e in b.inside("timeevents"):
                target = next((e.get(x) for x in ("PageName", "JumpLabel", "FocusObject", "LabelTarget") if e.get(x)), "")
                if e.kind == "timelinegotopage":
                    goes.append(e.get("PageName"))
                extra = {"timelinepause": "PauseDuration", "timelinegotopage": "ResetPage", "timelineresume": "PlayForward",
                         "timelinesetplaydir": "Forward", "timelineplayclip": "PlayForward"}.get(e.kind)
                erows.append(row(k, page.get("Name"), where, e.kind[8:], e.get("Name"), num(e.get("Frame")),
                                 e.get("TriggerDirection"), e.get("TriggerEvent"), e.get("TriggerEventName"),
                                 target, f"{extra} {num(e.get(extra))}" if extra else ""))
            if b is page:
                continue
            kinds[b.kind] += 1
            bitmaps = [" ".join(v) for key, v in b.props if key == "Bitmap" and v and v[0]]
            files = []
            for bitmap in bitmaps:
                project, found = c.texture(k, bitmap)
                used[(project, bitmap.lower())] += 1
                files += found or [f"{bitmap}: not found"]
                textures.append(bitmap)
            text = b.get("Text") or b.get("String")
            if text:
                texts.append(text)
            if b.get("NextScreen") and b.get("NextScreen") != "<NOSCREEN>":
                goes.append(b.get("NextScreen"))
            pos, scale = [num(v) for v in b.values("Position")], [num(v) for v in b.values("Scale")]
            if b.kind == "MenuEntry":  # an entry has no place of its own: an offset from its rank in the menu
                pos = [num(v) for v in b.values("EntryOffset")]
            uv = " ".join(num(v) for v in b.values("topLeftUV") + b.values("bottomRightUV"))
            wrows.append(row(
                k, page.get("Name"), where, len(path) - 1, b.kind, b.get("Name"), path_text(path[:-1]),
                *(pos + [""] * 3)[:3], *(scale + [""] * 3)[:3], " ".join(num(v) for v in b.values("Rotation")),
                b.get("Colour"), num(b.get("Visible")), b.get("HorizontalAlign"), b.get("VerticalAlign"),
                mask(b.get("Language"), LANGUAGES), mask(b.get("Platforms"), PLATFORMS), b.get("RenderOrder"),
                ", ".join(bitmaps), ", ".join(files), uv, text, *c.texts.get(text, ("", "")), b.get("Font"),
                b.get("OnGUIEventFunc") or (b.get("RenderCallback") if b.kind == "RenderCallback" else ""),
                b.get("Clip"), ", ".join(clips.get(b.get("Clip").lower(), [])) if b.get("Clip") else "",
                ", ".join(channels)))
        if page.get("NextScreen") and page.get("NextScreen") != "<NOSCREEN>":
            goes.append(page.get("NextScreen"))
        uniq = lambda xs: ", ".join(dict.fromkeys(xs))  # noqa: E731
        prows.append(row(
            k, page.get("Name"), c.in_exe(page.get("Name")), ", ".join(c.includes.get(k, [])) or "no project",
            page.get("Layer"), page.get("DefaultLayerPage"), page.get("OnGUIEventFunc"),
            c.in_exe(page.get("OnGUIEventFunc")), page.get("InputFocus"), page.get("NextScreen"), num(page.get("FPS")),
            num(page.get("FinishFrame")), page.get("InitialPlayState"), page.get("InitialPlayMode"),
            page.get("Colour") if page.get("UseBackgroundCol") == "1" else "", mask(page.get("Language"), LANGUAGES),
            mask(page.get("Platforms"), PLATFORMS), ", ".join(f"{n} {kind}" for kind, n in sorted(kinds.items())),
            uniq(texts), uniq(textures), uniq(functions), uniq(goes)))
    t["pages.tsv"], t["widgets.tsv"], t["keyframes.tsv"], t["timeevents.tsv"] = prows, wrows, krows, erows

    t["assets.tsv"] = [row("project", "kind", "name", "full_path", "languages", "platforms", "editor_only",
                           "for_export", "default_font", "draw_on_top", "archive_files", "used_by_objects")]
    for project, assets in c.assets.items():
        for kind, b in assets:
            name = b.get("Name").lower()
            t["assets.tsv"].append(row(
                project, kind, b.get("Name"), b.get("FullPath"), mask(b.get("Language"), LANGUAGES),
                mask(b.get("Platforms"), PLATFORMS), b.get("EditorOnly"), b.get("ForExport"), b.get("DefaultFont"),
                b.get("DrawOnTop"), ", ".join(c.asset_files(kind, b)) or "not in the archives",
                used[(project, name)] if kind == "bitmap" else ""))

    defined = {}
    t["scripts.tsv"] = [row("file", "function", "parameters", "line", "calls", "calls_in_exe", "named_by_pages",
                            "name_in_exe")]
    for k, text in c.scripts.items():
        for name, params, line, body in lua_functions(text):
            defined.setdefault(name.lower(), []).append(k)
            called = sorted(set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", body)) - LUA_WORDS)
            by = sorted({f"{f}:{w}" for fn, uses in calls.items() if fn.lower() == name.lower() for _, f, w in uses})
            t["scripts.tsv"].append(row(k, name, params, line, ", ".join(called),
                                        ", ".join(x for x in called if c.in_exe(x) == "yes"),
                                        ", ".join(by), c.in_exe(name)))
    t["functions.tsv"] = [row("function", "role", "name_in_exe", "script", "uses", "used_by")]
    for fn in sorted(calls, key=str.lower):
        roles = ", ".join(dict.fromkeys(r for r, _, _ in calls[fn]))
        t["functions.tsv"].append(row(fn, roles, c.in_exe(fn), ", ".join(defined.get(fn.lower(), [])), len(calls[fn]),
                                      ", ".join(f"{f.rsplit('/', 1)[-1]}:{w}" for _, f, w in calls[fn])))

    t["properties.tsv"] = [row("file", "line", "block_path", "kind", "name", "property", "value")]
    count, where = Counter(), {}
    for k, top in c.files.items():
        for key, v in top.props:
            t["properties.tsv"].append(row(k, "", "", "<file>", "", key, " ".join(v)))
            count[("<file>", key)] += 1
        for path, b in top.walk():
            if b is top:
                continue
            count[(b.kind, "")] += 1
            where.setdefault(b.kind, set()).add(k)
            chain = "/".join(x.kind for x in path)
            for key, v in b.props:
                count[(b.kind, key)] += 1
                t["properties.tsv"].append(row(k, b.line, chain, b.kind, b.get("Name"), key, " ".join(v)))
            for inc in b.includes:
                count[(b.kind, "#include")] += 1
                t["properties.tsv"].append(row(k, b.line, chain, b.kind, b.get("Name"), "#include", inc))
    t["survey.tsv"] = [row("block", "property", "count", "files_with_block", "name_in_exe")]
    for (kind, key), n in sorted(count.items(), key=lambda x: (x[0][0].lower(), x[0][1] != "", x[0][1].lower())):
        t["survey.tsv"].append(row(kind, key, n, len(where.get(kind, ())) or "",
                                   "" if key == "#include" else c.in_exe(key or kind)))
    return t


def corpus():
    import dat
    names = [k for k in dat.A if "/gui/" in "/" + k or k == "stuff/text/text.csv" or k.endswith(("_nxg.tex", "_nxg.ft2"))]
    exe = None
    for x in dat.G.glob("LEGOPirates*.exe"):
        exe = {m.group().decode() for m in re.finditer(rb"[\x20-\x7e]{3,}", x.read_bytes())}
        break
    return Corpus(names, dat.load, exe)


def table(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    made = tables(corpus())
    for file, rows in made.items():
        (out / file).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return {file: len(rows) - 1 for file, rows in made.items()}


def listing():
    c = corpus()
    for k, top in c.files.items():
        blocks = Counter(b.kind for _, b in top.walk() if b is not top)
        text = c.source(k).decode("latin-1")
        same = dump(top) == [s.strip() for s in text.splitlines() if s.strip()]
        pages = ", ".join(b.get("Name") for b in top.blocks if b.kind == "page")
        print(f"{sum(blocks.values()):5d} blocks {len(text.splitlines()):5d} lines  {k}"
              + (f"  page {pages}" if pages else f"  includes {sum(len(b.includes) for _, b in top.walk())}")
              + ("" if same else "  (NOT written back identical)"))
    for name in c.exe_only():
        print(f"named by the exe, not in the archives: {name}")
    for project, inc in c.missing:
        print(f"include not found: {inc}  ({project})")
    orphans = [k for k in c.files if k.endswith(".gip") and k not in c.includes]
    print(f"{len(c.files)} files, {sum(1 for _ in c.pages())} pages, {len(orphans)} included by no project:",
          ", ".join(k.rsplit("/", 1)[-1] for k in orphans))
    for k, text in c.scripts.items():
        print(f"script {k}: {', '.join(name for name, *_ in lua_functions(text)) or 'no function'}")
    print()
    for line in tables(c)["survey.tsv"][1:]:
        kind, key, n, files, exe = line.split("\t")
        print(f"{n:>5}  {kind} ({files} files)" if not key else f"{n:>9}  {key}" + ("  (not in the exe)" if exe == "no" else ""))


if __name__ == "__main__":
    guard.limit()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        listing()
    elif cmd == "table":
        for file, n in table(sys.argv[2]).items():
            print(f"{n:6d} rows  {file}")
