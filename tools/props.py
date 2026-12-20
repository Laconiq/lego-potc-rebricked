"""Scenes and grounds exported from Blender (tools/blender_editor.py export) in a PATCH.DAT:
python tools/props.py <out PATCH.DAT> <folder> [<base PATCH.DAT>]

<folder> holds, under their archive paths, .gsc scenes (levels/hub/hub_a/hub_a_nxg.gsc), which replace the game's,
and .dno.json ground faces (levels/hub/hub_a/tech/hub_a_tech_terr.dno.json), added to that ground (tools/terr.py,
add_faces) as the PATCH.DAT has it, or as the game has it. The PATCH.DAT is the mod's own (the merged harbor and the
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


def files(scenes, grounds=None, base=None):
    """{archive path: bytes}: the mod's PATCH.DAT files (or base's, from patchdat.read) with scenes = {archive path:
    .gsc bytes} and grounds = {archive path of a _terr.dno: [(points, up)]} added."""
    out = dict(base) if base is not None else sp.build_files() | characters.build_files()
    out |= scenes
    for path, polys in (grounds or {}).items():
        out[path], _ = terr.add_faces(out[path] if path in out else dat.load(path), polys)
    return out


def main(out, folder, base=None):
    root = pathlib.Path(folder)
    scenes = {p.relative_to(root).as_posix().lower(): p.read_bytes() for p in root.rglob('*.gsc')}
    grounds = {p.relative_to(root).as_posix().lower()[:-5]: json.loads(p.read_text()) for p in root.rglob('*.dno.json')}
    if not scenes and not grounds:
        sys.exit(f'nothing exported under {folder}')
    old = patchdat.read(pathlib.Path(base).read_bytes()) if base else None
    pathlib.Path(out).write_bytes(patchdat.build(files(scenes, grounds, base=old)))
    print(out, ', '.join(list(scenes) + list(grounds)))


if __name__ == '__main__':
    main(*sys.argv[1:4])
