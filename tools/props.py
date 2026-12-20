"""Scenes exported from Blender (tools/blender_editor.py export) in a PATCH.DAT for the harbor:
python tools/props.py <out PATCH.DAT> <folder> [<base PATCH.DAT>]

<folder> holds .gsc files under their archive paths (levels/hub/hub_a/hub_a_nxg.gsc). The PATCH.DAT is the mod's own
(the merged harbor and the roster, as tools/package.py builds it), or the files of <base PATCH.DAT>, with these scenes
in it: a scene of the game is replaced, a new one becomes a scene resource of Hub_A's tech .led and of the night
harbor's (tools/led.py, add_scenes). Mind docs/blender-editor.md before adding one: the merged harbor already loads
nine scenes, and a tenth broke A's ground.
"""
import pathlib
import sys

import characters
import led
import patchdat
import seamless_patch as sp


def files(scenes, night=True, base=None, before='HUB_A_TECH_TERR_NXG_scene'):
    """{archive path: bytes}: the mod's PATCH.DAT files with scenes = {archive path: .gsc bytes} loaded by Hub_A.
    base: the files of an existing PATCH.DAT to start from (patchdat.read), instead of building the mod's."""
    out = dict(base) if base is not None else sp.build_files() | characters.build_files()
    import dat
    names = [(pathlib.PurePosixPath(p).stem + '_scene', p.replace('/', '\\')) for p in scenes if p not in dat.A]
    tech = 'levels/hub/hub_a/tech/'
    for k in [tech + 'hub_a_tech.led'] + ([tech + sp.NIGHT + '.led'] if night and names else []):
        if names:
            out[k] = led.add_scenes(out[k], names, before=before)
    return out | scenes


def main(out, folder, base=None):
    root = pathlib.Path(folder)
    scenes = {p.relative_to(root).as_posix().lower(): p.read_bytes() for p in root.rglob('*.gsc')}
    if not scenes:
        sys.exit(f'no .gsc under {folder}')
    old = patchdat.read(pathlib.Path(base).read_bytes()) if base else None
    pathlib.Path(out).write_bytes(patchdat.build(files(scenes, base=old)))
    print(out, ', '.join(scenes))


if __name__ == '__main__':
    main(*sys.argv[1:4])
