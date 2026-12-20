"""Scenes and grounds exported from Blender (tools/blender_editor.py export) in a PATCH.DAT:
python tools/props.py <out PATCH.DAT> <folder> [<base PATCH.DAT>]

<folder> holds, under their archive paths, .gsc scenes (levels/hub/hub_a/hub_a_nxg.gsc), which replace the game's,
and .dno.json ground faces (levels/hub/hub_a/tech/hub_a_tech_terr.dno.json), added to that ground (tools/terr.py,
add_faces) as the PATCH.DAT has it, or as the game has it. A level of its own (blender_editor.py level) adds its other
files as they are, a .row appended to the file it names (levels/levels.txt.row), an .area naming the area the level joins
(levels/areas.txt.area: "HUB Hub_R"), and .giz.doors.json doors added to a .giz (tools/level.py, add_door): each a copy of the .giz's
door named "template" with another name, target, trigger, arrival and path. The PATCH.DAT is the mod's own (the merged harbor and the
roster, as tools/package.py builds it), or the files of <base PATCH.DAT>, with these in it.
"""
import json
import pathlib
import sys

import characters
import dat
import patchdat
import seamless_patch as sp
import terr


def with_doors(giz, doors):
    """giz with doors = [{template, name, target, trigger, arrive, path}] added (tools/level.py)."""
    import level
    _, _, records = level.door_records(giz)
    for d in doors:
        template = next(r for r in records if r["name"] == d["template"].encode())
        giz = level.add_door(giz, level.door(template, d["name"], d["target"], d["trigger"], template["size"],
                                             d["arrive"], d["path"]))
    return giz


def files(scenes, grounds=None, base=None, doors=None, rows=None, areas=None):
    """{archive path: bytes}: the mod's PATCH.DAT files (or base's, from patchdat.read) with scenes = {archive path:
    .gsc bytes} and grounds = {archive path of a _terr.dno: [(points, up)]} added."""
    out = dict(base) if base is not None else sp.build_files() | characters.build_files()
    out |= scenes
    for path, polys in (grounds or {}).items():
        out[path], _ = terr.add_faces(out[path] if path in out else dat.load(path), polys)
    for path, r in (rows or {}).items():
        import level
        out[path] = level.with_row(out[path] if path in out else dat.load(path), r)
    for path, spec in (areas or {}).items():
        import level
        area, name = spec.split()
        out[path] = level.in_area(out[path] if path in out else dat.load(path), area, name)
    for path, ds in (doors or {}).items():
        out[path] = with_doors(out[path] if path in out else dat.load(path), ds)
    return out


def main(out, folder, base=None):
    root = pathlib.Path(folder)
    every = {p.relative_to(root).as_posix().lower(): p for p in root.rglob('*') if p.is_file()}
    grounds = {k[:-5]: json.loads(p.read_text()) for k, p in every.items() if k.endswith('.dno.json')}
    doors = {k[:-11]: json.loads(p.read_text()) for k, p in every.items() if k.endswith('.doors.json')}
    rows = {k[:-4]: p.read_bytes() for k, p in every.items() if k.endswith('.row')}
    areas = {k[:-5]: p.read_text() for k, p in every.items() if k.endswith('.area')}
    scenes = {k: p.read_bytes() for k, p in every.items() if not k.endswith(('.json', '.row', '.area'))}
    if not every:
        sys.exit(f'nothing exported under {folder}')
    old = patchdat.read(pathlib.Path(base).read_bytes()) if base else None
    pathlib.Path(out).write_bytes(patchdat.build(files(scenes, grounds, base=old, doors=doors, rows=rows, areas=areas)))
    print(out, ', '.join(list(scenes) + list(grounds) + list(doors)))


if __name__ == '__main__':
    main(*sys.argv[1:4])
