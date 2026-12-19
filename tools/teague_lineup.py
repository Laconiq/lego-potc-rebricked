"""In-game portrait comparisons for #162. Use the private studio from teague_port.py.

After the E3 port and cutout captures, run from the worktree root:

    python tools/teague_lineup.py paint
    python tools/guard.py node tools/portraits.cjs review build/teague/catalog --teague
    python tools/teague_lineup.py refs
    python tools/teague_lineup.py Teague_Brethren review

Reuse unchanged reference captures. Check the character name on every grid.
"""
import guard
guard.limit()

import hashlib
import json
import shutil
import subprocess
import sys
import time

import teague_art
from PIL import Image
import teague_port as port
from teague_port import game, dat, teague, s, patchdat, ui_hd, portrait_check

ROOT = teague.OUT
OUT = ROOT / 'lineup'
CAST = ['JackSparrow_Captain', 'MrGibbs', 'KingFerdinard', 'Teague_Brethren',
        'Hector_Brethren', 'Scarlett', 'Blackbeard']
HERO = 'Teague_Brethren'


def paint():
    teague_art.paint()
    for name in ('portrait.png', 'master.png', 'portrait.dds'):
        shutil.copyfile(teague_art.OUT / name, OUT / name)


def references():
    ui_hd.OUT = port.CATALOG
    catalog = json.loads((ui_hd.OUT / 'manifest.json').read_bytes())
    wanted = {name.lower() for name in CAST if name != HERO}
    refs = [row for row in catalog if row['name'] in wanted and not row['empty']]
    if len(refs) != len(wanted):
        raise ValueError('Missing reference portrait')
    ui_hd.upscale(refs, ui_hd.MODEL, 0, missing=True)


def capture(actor):
    """Start with the named player actually selected. Keep each original DDS and its HD lookup."""
    if actor not in CAST or not (s.ROOT / '.git').is_file() or (s.ROOT / 'build/ui').exists():
        raise ValueError('Use the private Teague worktree')
    s.setup(private=())
    patch = game.REMASTER / 'PATCH.DAT'
    ui = game.REMASTER / 'ui'
    index = ui / 'index.txt'
    if patch.exists() or any(p.resolve() != p for p in (patch, ui, index)):
        raise ValueError('Expected an unpatched studio with private UI files')
    files = teague.study('E3') if actor == HERO else teague.c.build_files()
    area = 'levels/hub/hub.txt'
    files[area] = dat.load(area).replace(b'<lastPlayer> 0 player stream', f'"{actor}" player'.encode()).replace(
        b'<lastPlayer> 1 player stream', b'"WillTurner" player')
    file = 'portraits-' + actor.lower() + '.png'
    dest = ui / file
    if dest.resolve() != dest:
        raise ValueError(dest)
    old = {p: p.read_bytes() if p.exists() else None for p in [index, dest]}
    try:
        if actor == HERO:
            port.install(files, 'E3', studio_icon=True)
        else:
            entries, _ = teague.c.fpk_read(files['icons_tex.pak'])
            key = f'stuff\\icons\\{actor}_NXG.tex'.lower()
            dds = next(data for k, (data, _) in entries.items() if k.lower() == key)
            fmt = dds[84:88].decode()
            digest = ui_hd.dds_digest(dds, 0, 128, 128, fmt)
            shutil.copyfile(port.CATALOG / ui_hd.MODEL / file, dest)
            with index.open('a') as f:
                f.write(f'128 128 {fmt} {digest} {file}\n')
        with patch.open('xb') as f:
            f.write(patchdat.build(files))
        print(actor, game.start(['level=Hub_A', 'window=1280', 'stillcamera=1', 'files=0']), flush=True)
        log = game.REMASTER / 'remaster.log'
        if 'separate saves:' not in log.read_text(errors='replace')[:256]:
            raise RuntimeError('Missing private profile')
        print(game.ask('give character ' + actor))
        time.sleep(2)
        for view in ['hud', 'grid']:
            if view == 'grid':
                game.hold('y')
                time.sleep(2.4)
            shot = game.ask('shot portrait')
            shutil.copyfile(game.REMASTER / 'shots' / shot, OUT / f'{actor}-{view}.png')
        game.hold('')
        shutil.copyfile(log, OUT / f'{actor}.log')
        if f'UI HD {file} 128x128 -> 512x512' not in log.read_text(errors='replace'):
            raise RuntimeError(f'Missing HD draw for {actor}')
        (OUT / f'{actor}.sha256').write_text(hashlib.sha256(dest.read_bytes()).hexdigest())
    finally:
        if game.running():
            game.dev('stop')
        patch.unlink(missing_ok=True)
        for path, data in old.items():
            if data is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(data)


def review():
    manifest = port.REVIEW / 'proofs.json'
    portrait_check.check_portraits(port.REVIEW, manifest=manifest)
    revision = json.loads(manifest.read_bytes())[port.ICON]['revision']
    selection = hashlib.sha256(json.dumps([revision]).encode()).hexdigest() + '-selection'
    for actor in [*CAST, 'E3']:
        base = port.OUT if actor == 'E3' else OUT
        file = port.ICON if actor == 'E3' else 'portraits-' + actor.lower() + '.png'
        if actor != 'E3':
            source = port.REVIEW if actor == HERO else port.CATALOG / ui_hd.MODEL
            stored = (base / f'{actor}.sha256').read_text()
            if hashlib.sha256((source / file).read_bytes()).hexdigest() != stored:
                raise ValueError(f'Stale capture for {actor}')
        log = (base / f'{actor}.log').read_text(errors='replace')
        if 'separate saves:' not in log[:256] or f'UI HD {file} 128x128 -> 512x512' not in log:
            raise ValueError(f'Check {actor} profile and portrait')
        for view, prefix in [('hud', revision), ('grid', selection)]:
            shot = base / f'{actor}-{view}.png'
            with Image.open(shot) as frame:
                if frame.size != (1600, 900):
                    raise ValueError(shot)
            if actor in (HERO, 'E3'):
                side = 'after' if actor == HERO else 'before'
                shutil.copyfile(shot, port.REVIEW / f'{prefix}-{side}.png')
    subprocess.run(['node', 'tools/portraits.cjs', 'review', str(port.CATALOG.parents[1]), '--teague'], check=True)
    subprocess.run(['node', 'tools/teague_lineup.cjs', *CAST], check=True)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for action in sys.argv[1:]:
        if action == 'paint':
            paint()
        elif action == 'review':
            review()
        elif action == 'refs':
            references()
            for name in CAST:
                if name != HERO:
                    capture(name)
        else:
            capture(action)
