"""Capture Teague as player one in the private port with separate saves.

After the build and canvas setup in teague.py, install Real-ESRGAN as in the README.
Run from the dedicated worktree without a local UI pack.

    python tools/guard.py npm.cmd install --prefix build/portraits --no-save pngjs@7.0.0
    python tools/guard.py node tools/teague.cjs
    python tools/guard.py node tools/teague_costume.cjs
    python tools/print_game.py --lab captures/teague --teague E2 E3 swap
    python tools/teague_port.py catalog
    python tools/teague_port.py scenes
    python tools/guard.py node tools/teague.cjs --portrait
    python tools/guard.py node tools/portraits.cjs review build/teague/catalog --teague
    python tools/teague_port.py E2
    python tools/teague_port.py E3
    python tools/teague_port.py review

Refresh just the changed study on subsequent runs. Check the idle pose, matte and
attack frames by eye before sharing. Only the local review reads these portraits.
"""
import guard
guard.limit()

import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from PIL import Image
import showroom as s
import teague
from showroom import game, dat
import patchdat
import ui_hd
import portrait_check

OUT = teague.OUT / 'guitar'
REVIEW = s.ROOT / 'captures/portraits'
CATALOG = s.ROOT / 'build/teague/catalog/extracted/ui'
ICON = 'portraits-teague_brethren.png'


def scenes():
    """Find actor references separately from reusable prop names in shipped PC scenes."""
    report = dict(scanned=0, props={}, other={})
    for path in sorted(dat.A):
        if not path.endswith('.cu2'):
            continue
        data = dat.load(path).lower()
        report['scanned'] += 1
        props = re.findall(rb'cut_(?:pictureteague|teagueguitar)', data)
        if props:
            report['props'][path] = sorted({p.decode() for p in props})
        for prop in props:
            data = data.replace(prop, b'')
        if b'teague' in data or b't\x00e\x00a\x00g\x00u\x00e\x00' in data:
            report['other'][path] = True
    (teague.OUT / 'scenes.json').write_text(json.dumps(report, indent=2))
    print(report)


def catalog():
    """Scan all portrait aliases, upscale only the stand-in for the private comparison."""
    ui_hd.OUT = CATALOG
    originals = CATALOG / 'original'
    originals.mkdir(parents=True, exist_ok=True)
    entries = []
    for path in sorted(dat.A):
        if ui_hd.category(path) != 'Portraits':
            continue
        data = dat.load(path)
        offsets = [m.start() for m in re.finditer(rb'DDS \x7c\x00\x00\x00', data)]
        for i, at in enumerate(offsets):
            name = Path(path).stem.removesuffix('_nxg') + (f'_{i+1}' if len(offsets) > 1 else '')
            file = f'portraits-{name}.png'
            image = Image.open(io.BytesIO(data[at:])).convert('RGBA')
            fmt = data[at+84:at+88].decode()
            digest = ui_hd.dds_digest(data, at, *image.size, fmt)
            image.save(originals / file)
            entries.append(dict(file=file, name=name, group='Portraits', source=path, offset=at,
                                format=fmt, w=image.width, h=image.height, sha256=digest,
                                empty=image.getchannel('A').getbbox() is None))
    (CATALOG / 'manifest.json').write_text(json.dumps(entries, indent=2))
    donor = next(e for e in entries if e['name'] == 'hector_barbossa')
    print('Shared original:', [e['name'] for e in entries if e['sha256'] == donor['sha256']])
    if not (CATALOG / ui_hd.MODEL / donor['file']).exists():
        ui_hd.upscale([donor], ui_hd.MODEL, 0)


def install(files, name):
    pack = 'icons_tex.pak'
    key = r'stuff\icons\Teague_Brethren_NXG.tex'
    entries, header = teague.c.fpk_read(files[pack])
    _, extra = entries[key]
    portrait_check.check_portraits(REVIEW, manifest=REVIEW / 'proofs.json')
    hd = REVIEW / ('before-' + ICON if name == 'E2' else ICON)
    with Image.open(hd) as image:
        out = io.BytesIO()
        image.resize((128, 128), Image.Resampling.LANCZOS).save(out, 'DDS', pixel_format='DXT5')
        dds = out.getvalue()
    if any(data == dds for data, _ in entries.values()):
        raise ValueError('Teague needs a distinct icon')
    entries[key] = dds, extra
    files[pack] = teague.c.fpk_write(entries, header, 4, 2)
    teague.teague_hat.print_files(files[teague.HAT.replace('barbossa', 'teague01')],
                                  teague.plate(name), game.REMASTER / 'ui/hats')
    fmt = dds[84:88].decode()
    digest = ui_hd.dds_digest(dds, 0, 128, 128, fmt)
    ui = game.REMASTER / 'ui'
    ui.mkdir(exist_ok=True)
    index = ui / 'index.txt'
    if index.resolve() != index or (ui / ICON).resolve() != ui / ICON:
        raise ValueError('Expected private UI files')
    if index.exists() and not re.fullmatch(r'128 128 DXT[15] [a-f0-9]{64} ' + re.escape(ICON), index.read_text().strip()):
        raise ValueError('Private portrait index already in use')
    index.write_text(f'128 128 {fmt} {digest} {ICON}\n')
    shutil.copyfile(hd, ui / ICON)


def shot(name):
    file = game.ask('shot teague_port')
    shutil.copyfile(game.REMASTER / 'shots' / file, OUT / (name + '.png'))


def sequence(name):
    game.ask('clock .16')
    tmp = game.REMASTER / 'motion.tmp'
    tmp.write_text('pad 0 14500 -6400 0 0 800')
    tmp.replace(game.REMASTER / 'cmd.txt')
    game.until(lambda: not (game.REMASTER / 'cmd.txt').exists(), 5, 'stick')
    for i in range(7):
        shot(f'{name}-walk-{i:02}')
    game.hold('')
    print(game.ask('state'))
    game.ask('clock .24')
    print(game.ask('tp -10.418 .061 -3.698'))
    game.ask('seam cam -10.13 .30 -4.76 0 2')
    game.ask('clock .10')
    for i in range(15):
        if i in (0, 7):
            game.hold('x', 20)
        shot(f'{name}-attack-{i:02}')


def capture(name):
    if name not in ('E2', 'E3') or not (s.ROOT / '.git').is_file() or (s.ROOT / 'build/ui').exists():
        raise ValueError('Run in the dedicated print worktree')
    OUT.mkdir(exist_ok=True)
    s.setup(private=())
    patch = game.REMASTER / 'PATCH.DAT'
    if patch.exists() or patch.resolve() != patch:
        raise ValueError('Expected a clean private showroom')
    files = teague.study(name)
    # Use the shipped gameplay sheet, including the default guitar.
    sheet = teague.c.fpk_read(files['chars/charstxt.fpk'])[0][r'chars\MiniFigs\Teague\Teague_Brethren.txt'][0]
    if b'default_item "Guitar" always_got' not in sheet:
        raise ValueError('Missing Teague guitar')
    area = 'levels/hub/hub.txt'
    files[area] = dat.load(area).replace(b'<lastPlayer> 0 player stream', b'"Teague_Brethren" player').replace(
        b'<lastPlayer> 1 player stream', b'"WillTurner" player')
    install(files, name)
    with patch.open('xb') as f:
        f.write(patchdat.build(files))
    try:
        print(game.start(['level=Hub_A', 'window=1280', 'stillcamera=1', 'files=0']))
        log = game.REMASTER / 'remaster.log'
        if 'separate saves:' not in log.read_text(errors='replace')[:256]:
            raise RuntimeError('Missing private profile')
        print(game.ask('give character Teague_Brethren'))
        time.sleep(2)
        shot(name + '-hud')
        game.hold('y')
        time.sleep(2.4)
        shot(name + '-grid')
        game.hold('')
        time.sleep(1)
        game.ask('nohud')
        game.ask('seam cam -9.92 .29 -4.46 -28 2')
        time.sleep(.5)
        sequence(name)
        print(game.ask('state'))
        shutil.copyfile(log, OUT / (name + '.log'))
    finally:
        if game.running():
            game.dev('stop')
        patch.unlink()


def review():
    teague.verify(['E2', 'E3', 'swap'])
    manifest = REVIEW / 'proofs.json'
    portrait_check.check_portraits(REVIEW, manifest=manifest)
    if (game.REMASTER / 'ui' / ICON).read_bytes() != (REVIEW / ICON).read_bytes():
        raise ValueError('Capture E3 last with the current HD portrait')
    revision = json.loads(manifest.read_bytes())[ICON]['revision']
    key = hashlib.sha256(json.dumps([revision]).encode()).hexdigest()
    for name, side in [('E2', 'before'), ('E3', 'after')]:
        log = (OUT / f'{name}.log').read_text(errors='replace')
        if 'separate saves:' not in log[:256] or f'UI HD {ICON} 128x128 -> 512x512' not in log:
            raise ValueError(f'Check {name} profile and portrait')
        for kind, prefix in [('hud', revision), ('grid', key + '-selection')]:
            src = OUT / f'{name}-{kind}.png'
            with Image.open(src) as frame:
                if frame.size != (1600, 900):
                    raise ValueError(src)
            shutil.copyfile(src, REVIEW / f'{prefix}-{side}.png')
    subprocess.run(['node', 'tools/portraits.cjs', 'review', str(CATALOG.parents[1]), '--teague'], check=True)
    subprocess.run(['node', 'tools/teague_board.cjs'], check=True)


if __name__ == '__main__':
    action = sys.argv[1]
    if action == 'scenes':
        scenes()
    elif action == 'catalog':
        catalog()
    elif action == 'review':
        review()
    else:
        capture(action)
