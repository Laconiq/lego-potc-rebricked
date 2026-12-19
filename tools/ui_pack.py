"""Prepares the remaster/ui folder from the local batch of ui_hd.py."""
import argparse
import json
from pathlib import Path
import re
import shutil

from PIL import Image

import minifigs
import teague_art
from portrait_check import check_portraits

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'extracted/ui'
GUIDES = json.loads(Path(__file__).with_name('guides.json').read_text(encoding='utf-8'))


def copy_texture(path, target, w, h, scale=4):
    with Image.open(path) as image:
        if scale not in (2, 4) or image.mode != 'RGBA' or image.size != (scale*w, scale*h):
            raise ValueError(f'Wrong size or format for {path.name}')
        image.verify()
    shutil.copyfile(path, target)


def costumes(dest, textures):
    """The two prints of an outfit always go together."""
    source = SOURCE / 'costumes'
    if not (source / 'index.txt').is_file():
        return
    names = set()
    combinations = set()
    files = []
    for line in (source / 'index.txt').read_text(encoding='ascii').splitlines():
        match = re.fullmatch(r'([a-z0-9_]{1,63}) ([a-z0-9_]{1,63}) [0-9a-f]{64}(?: ([a-z0-9_]{1,79}))?', line)
        if not match:
            raise ValueError(f'Invalid outfit: {line}')
        body, leg, stem = match.groups()
        stem = stem or f'{body}_front'
        if (body in names or (stem, leg) in combinations or f'minifigs-body_{stem}.png' not in textures
                or f'minifigs-leg_{leg}.png' not in textures):
            raise ValueError(f'Duplicate outfit or missing part: {body}')
        names.add(body)
        combinations.add((stem, leg))
        for piece, ratio in [('leg', 1), ('hips', 2)]:
            path = source / f'{body}-{piece}.png'
            with Image.open(path) as image:
                if (image.format != 'PNG' or image.mode != 'RGBA' or image.width not in (512, 1024)
                        or image.height * ratio != image.width):
                    raise ValueError(f'Wrong print: {path.name}')
                image.verify()
            files.append(path)
    target = dest / 'costumes'
    target.mkdir(parents=True, exist_ok=True)
    for path in files + [source / 'index.txt']:
        shutil.copyfile(path, target / path.name)
    print(f'{len(names)} outfits in {target}')


PRINTS = {
    'compass-icon_ridebarrel.png', 'compass-icon_glassbottle.png', 'compass-icon_sword.png',
    'compass-icon_pistolbrown.png', 'props-compass_base.png', 'props-compass_needle.png',
    'props-chestdecal2b.png',
}


def build(model, dest, language='auto'):
    entries = json.loads((SOURCE / 'manifest.json').read_text(encoding='utf-8'))
    entries.append(teague_art.entry())
    portraits = check_portraits(SOURCE / model / 'prints', SOURCE / model)
    if not PRINTS.issubset(entry['file'] for entry in entries):
        raise ValueError('Refresh the batch with python -B tools/ui_hd.py --missing')
    if any(not (SOURCE / model / 'prints' / file).is_file() for file in PRINTS):
        raise ValueError(f'Prepare the prints with node tools/prop_art.cjs {model}')
    dest.mkdir(parents=True, exist_ok=True)
    controls = SOURCE / 'controls'
    base = 'en' if language == 'auto' else language
    replacements = {
        'controls-buttons_360.png': 'xbox-360.png',
        'controls-buttons_pc.png': 'xbox-360.png',
        'controls-buttons_ps3.png': 'dual-ps3.png',
        'controls-buttons_onlive.png': 'xbox-onlive.png',
        'controls-controller_360_english.png': f'xbox-{base}.png',
        'controls-controller_ps3_english.png': f'dual-{base}.png',
    } if (controls / 'xbox-360.png').exists() else {}
    index = {}
    for entry in entries:
        # A batch generated before the capes were excluded may still hold them.
        if entry['empty'] or minifigs.keep_original(entry['source']):
            continue
        w, h, fmt, sha, file = (entry[key] for key in ('w', 'h', 'format', 'sha256', 'file'))
        if not (re.fullmatch('[a-z0-9_-]+[.]png', file) and re.fullmatch('[a-f0-9]{64}', sha)
                and fmt in ('DXT1', 'DXT5')):
            raise ValueError(file)
        key = (w, h, fmt, sha)
        if key in index:
            continue
        path = controls / replacements[file] if file in replacements else SOURCE / model / file
        if file in PRINTS or file in portraits:
            path = SOURCE / model / 'prints' / file
        copy_texture(path, dest / file, w, h, entry.get('scale', 4))
        if file in replacements and replacements[file] in ('xbox-360.png', 'xbox-onlive.png'):
            alt = replacements[file].replace('xbox-', 'dual-')
            copy_texture(controls / alt, dest / ('dual-' + file), w, h)
        index[key] = file
    if not portraits.issubset(index.values()):
        raise ValueError('Approved portrait missing from the HD index')
    # The two index entries are the fallback guides. A fixed selection
    # disables the table, even if old variants are present.
    mapping = {}
    if replacements and language == 'auto':
        for code, text in GUIDES.items():
            if code == base:
                continue
            for pad in ('xbox', 'dual'):
                file = f'{pad}-{code}.png'
                copy_texture(controls / file, dest / ('guide-' + file), 1024, 1024)
            for lcid in text['ids']:
                if lcid in mapping:
                    raise ValueError(f'Duplicate language id {lcid}')
                mapping[lcid] = code
    table = ''.join(f'{lcid} {code}\n' for lcid, code in sorted(mapping.items()))
    (dest / 'guides.txt').write_text(table, encoding='ascii')
    lines = [f'{w} {h} {fmt} {sha} {file}\n' for (w, h, fmt, sha), file in index.items()]
    (dest / 'index.txt').write_text(''.join(sorted(lines)), encoding='ascii')
    costumes(dest, set(index.values()))
    print(f'{len(index)} distinct textures in {dest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', default='realesrgan-x4plus-anime')
    parser.add_argument('--language', choices=['auto', *GUIDES], default='auto')
    args = parser.parse_args()
    build(args.model, ROOT / 'build/ui', args.language)
