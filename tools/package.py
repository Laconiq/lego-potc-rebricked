"""Release packages: the mod zip, the HD texture pack zip and the installer, with the same content.

    python -B tools/package.py [--ui <pack folder>] [--verify]

Output: build/package/<version>/. The DLL is built as the released version (build.bat release, no classic mode).
remaster/PATCH.DAT is built from the installed game: the seamless harbor (tools/seamless_patch.py) and the added
characters (tools/characters.py), in one archive.
The HD pack is taken as tools/ui_pack.py prepared it (build/ui): it is never regenerated here, and
tools/pack_check.py must find every texture group in it first.
--verify runs the installer in throwaway folders (fake game) and checks: same files as the zips, an update keeps
remaster.ini, a foreign d3d9.dll is never overwritten, uninstalling removes everything.
Needs: Visual Studio 2022 (build.bat), Inno Setup 6 (winget install JRSoftware.InnoSetup).
"""
import guard; guard.limit(gb=8, space=12, minutes=30)  # two copies of the HD pack (zip, installer) and a test install
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import pack_check

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'


def fail(msg):
    sys.exit(f'package : {msg}')


def version():
    m = re.search(r'#define VERSION "([^"]+)"', (ROOT / 'src/version.h').read_text(encoding='utf-8'))
    return m.group(1) if m else fail('VERSION not found in src/version.h')


def iscc():
    for base in (os.environ.get('LOCALAPPDATA', ''), os.environ.get('ProgramFiles(x86)', ''), os.environ.get('ProgramFiles', '')):
        for p in (Path(base) / 'Programs/Inno Setup 6/ISCC.exe', Path(base) / 'Inno Setup 6/ISCC.exe'):
            if base and p.is_file():
                return p
    return shutil.which('ISCC') or fail('Inno Setup 6 not found: winget install JRSoftware.InnoSetup')


def mod_files():
    """Path in the game -> source file. The whole base mod, without remaster.ini (the player's own is kept)."""
    files = {'d3d9.dll': BUILD / 'd3d9.dll', 'Rebricked-README.txt': ROOT / 'release/README.txt',
             'Rebricked-CREDITS.txt': ROOT / 'release/CREDITS.txt',
             'remaster/SDL3.dll': BUILD / 'SDL3.dll', 'remaster/SDL3-LICENSE.txt': BUILD / 'SDL3-LICENSE.txt',
             'remaster/PATCH.DAT': BUILD / 'PATCH.DAT'}
    for s in sorted((ROOT / 'shaders').glob('*.hlsl')):
        files[f'remaster/shaders/{s.name}'] = s
    return files


def hd_files(ui):
    return {f'remaster/ui/{p.relative_to(ui).as_posix()}': p for p in sorted(ui.rglob('*')) if p.is_file()}


def write_zip(path, files):
    with zipfile.ZipFile(path, 'w') as z:
        for name, src in files.items():
            z.write(src, name, zipfile.ZIP_STORED if src.suffix.lower() == '.png' else zipfile.ZIP_DEFLATED)  # PNG is already compressed


def digest(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def tree(d):
    return {p.relative_to(d).as_posix(): p for p in d.rglob('*') if p.is_file()}


def run_setup(exe, game, *extra):
    # No Restart Manager: it can hang in the hidden session of an Actions runner. The log says where it stopped.
    log = game.parent / f'{game.name}-setup.log'
    try:
        return subprocess.run([str(exe), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/NOCLOSEAPPLICATIONS', '/CURRENTUSER',
                               f'/LOG={log}', f'/DIR={game}', *extra], timeout=300).returncode
    except subprocess.TimeoutExpired:
        print(f'installer timed out, end of its log ({log}):')
        print(''.join(log.read_text(encoding='utf-8', errors='replace').splitlines(True)[-15:]) if log.is_file() else '(no log)')
        return -1


def uninstall(game):
    u = game / 'remaster/uninstall/unins000.exe'
    if not u.is_file():
        return False
    subprocess.run([str(u), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], timeout=300)
    for _ in range(600):  # the uninstaller relaunches itself from %TEMP% and returns at once
        if not (game / 'remaster').exists() and not (game / 'd3d9.dll').exists():
            return True
        time.sleep(0.1)
    return False


def verify(exe, expected):
    """expected: path in the game -> source file, mod and HD pack."""
    errors = []
    with tempfile.TemporaryDirectory(prefix='rebricked-') as tmp:
        game = Path(tmp) / 'game'; game.mkdir()
        (game / 'LEGOPirates.exe').write_bytes(b'fake game')
        # An older version: a shader removed since, and the player's settings.
        (game / 'remaster/shaders').mkdir(parents=True)
        (game / 'remaster/shaders/old.hlsl').write_text('old')
        (game / 'remaster/remaster.ini').write_text('[remaster]\nscale=175\n')
        if run_setup(exe, game):
            errors.append('install: non-zero exit code')
        got = tree(game)
        extra = sorted(set(got) - set(expected) - {'LEGOPirates.exe', 'remaster/remaster.ini'}
                       - {n for n in got if n.startswith('remaster/uninstall/')})
        missing = sorted(set(expected) - set(got))
        differ = sorted(n for n in set(expected) & set(got) if digest(got[n]) != digest(expected[n]))
        for label, names in (('extra', extra), ('missing', missing), ('different', differ)):
            if names:
                errors.append(f'installer: {len(names)} {label} files, e.g. {names[:3]}')
        if (game / 'remaster/remaster.ini').read_text() != '[remaster]\nscale=175\n':
            errors.append("update: the player's remaster.ini was changed")
        if not uninstall(game):
            errors.append('uninstall: left behind ' + ', '.join(sorted(set(tree(game)) - {'LEGOPirates.exe'})[:5]))
        elif sorted(tree(game)) != ['LEGOPirates.exe']:
            errors.append('uninstall: the game folder changed')
        other = Path(tmp) / 'reshade'; other.mkdir()
        (other / 'LEGOPirates.exe').write_bytes(b'fake game')
        (other / 'd3d9.dll').write_bytes(b'ReShade')
        if not run_setup(exe, other, '/COMPONENTS=mod'):
            errors.append('foreign d3d9.dll: the install succeeded')
        if (other / 'd3d9.dll').read_bytes() != b'ReShade' or sorted(tree(other)) != ['LEGOPirates.exe', 'd3d9.dll']:
            errors.append('foreign d3d9.dll: the folder was modified')
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--ui', type=Path, default=BUILD / 'ui', help='HD pack prepared by ui_pack.py (default: build/ui)')
    ap.add_argument('--verify', action='store_true', help='tries the installer in a fake game folder')
    a = ap.parse_args()
    v = version()
    ui = a.ui.resolve()
    if not (ui / 'index.txt').is_file():
        fail(f'HD pack missing ({ui}): prepare it with python -B tools/ui_pack.py, or pass --ui')
    incomplete = pack_check.check(ui)
    if incomplete:
        fail('incomplete HD pack, nothing built:\n  ' + '\n  '.join(incomplete))

    if subprocess.run(['cmd', '/c', str(ROOT / 'build.bat'), 'release'], cwd=ROOT).returncode or b'Rebricked' not in (BUILD / 'd3d9.dll').read_bytes():
        fail('building the released version failed')
    if not (BUILD / 'SDL3.dll').is_file():
        # Without PSModulePath: one inherited from PowerShell 7 (Actions runner) hides Get-FileHash from Windows PowerShell.
        env = {k: v for k, v in os.environ.items() if k.upper() != 'PSMODULEPATH'}
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'tools/setup_pads.ps1')], check=True, env=env)

    # The mod's archive, from the installed game's own files: the seamless harbor (docs/seamless-harbor.md) and the
    # characters added to the roster (docs/characters.md). The game reads a single PATCH.DAT.
    import characters, patchdat, seamless_patch
    harbor, roster = seamless_patch.build_files(), characters.build_files()
    if harbor.keys() & roster.keys():
        fail(f'both PATCH.DAT parts replace {sorted(harbor.keys() & roster.keys())}')
    if errors := characters.problems(roster):  # an added character that does not count in the completion
        fail('\n'.join(errors))
    (BUILD / 'PATCH.DAT').write_bytes(patchdat.build(harbor | roster))

    out = BUILD / 'package' / v
    if out.exists():
        shutil.rmtree(out)
    stage = out / 'mod'
    mod, hd = mod_files(), hd_files(ui)
    for name, src in mod.items():
        (stage / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, stage / name)
    write_zip(out / f'Rebricked-{v}.zip', mod)
    write_zip(out / f'Rebricked-{v}-hd-textures.zip', hd)
    subprocess.run([str(iscc()), '/Q', f'/DVersion={v}', f'/DMod={stage}', f'/DHd={ui}', f'/DOut={out}', str(ROOT / 'tools/installer.iss')], check=True)
    exe = out / f'Rebricked-{v}-setup.exe'
    shutil.rmtree(stage)
    for p in sorted(out.iterdir()):
        print(f'{p.name}  {p.stat().st_size / 2**20:.0f} MB')

    if a.verify:
        errors = verify(exe, {**mod, **hd})
        for e in errors:
            print('FAILED', e)
        if errors:
            sys.exit(1)
        print('installer verified: same files as the zips, settings kept, ReShade spared, complete uninstall')


if __name__ == '__main__':
    main()
