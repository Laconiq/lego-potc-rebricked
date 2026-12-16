"""Prépare le dossier remaster/ui à partir du lot local de ui_hd.py."""
import argparse
import json
from pathlib import Path
import re
import shutil

from PIL import Image

import figurines

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'extracted/ui'
GUIDES = json.loads(Path(__file__).with_name('guides.json').read_text(encoding='utf-8'))


def copy_texture(path, target, w, h, scale=4):
    with Image.open(path) as image:
        if scale not in (2, 4) or image.mode != 'RGBA' or image.size != (scale*w, scale*h):
            raise ValueError(f'Taille ou format incorrect pour {path.name}')
        image.verify()
    shutil.copyfile(path, target)


def costumes(dest, textures):
    """Les deux impressions d'une tenue vont toujours ensemble."""
    source = SOURCE / 'costumes'
    if not (source / 'index.txt').is_file():
        return
    names = set()
    combinations = set()
    files = []
    for line in (source / 'index.txt').read_text(encoding='ascii').splitlines():
        match = re.fullmatch(r'([a-z0-9_]{1,63}) ([a-z0-9_]{1,63}) [0-9a-f]{64}(?: ([a-z0-9_]{1,79}))?', line)
        if not match:
            raise ValueError(f'Tenue invalide : {line}')
        body, leg, stem = match.groups()
        stem = stem or f'{body}_front'
        if (body in names or (stem, leg) in combinations or f'figurines-body_{stem}.png' not in textures
                or f'figurines-leg_{leg}.png' not in textures):
            raise ValueError(f'Tenue en double ou pièce absente : {body}')
        names.add(body)
        combinations.add((stem, leg))
        for piece, ratio in [('leg', 1), ('hips', 2)]:
            path = source / f'{body}-{piece}.png'
            with Image.open(path) as image:
                if (image.format != 'PNG' or image.mode != 'RGBA' or image.width not in (512, 1024)
                        or image.height * ratio != image.width):
                    raise ValueError(f'Impression incorrecte : {path.name}')
                image.verify()
            files.append(path)
    target = dest / 'costumes'
    target.mkdir(parents=True, exist_ok=True)
    for path in files + [source / 'index.txt']:
        shutil.copyfile(path, target / path.name)
    print(f'{len(names)} tenues dans {target}')


def build(model, dest, language='auto'):
    entries = json.loads((SOURCE / 'manifest.json').read_text(encoding='utf-8'))
    dest.mkdir(parents=True, exist_ok=True)
    controls = SOURCE / 'controls'
    base = 'en' if language == 'auto' else language
    replacements = {
        'commandes-buttons_360.png': 'xbox-360.png',
        'commandes-buttons_pc.png': 'xbox-360.png',
        'commandes-buttons_ps3.png': 'dual-ps3.png',
        'commandes-buttons_onlive.png': 'xbox-onlive.png',
        'commandes-controller_360_english.png': f'xbox-{base}.png',
        'commandes-controller_ps3_english.png': f'dual-{base}.png',
    } if (controls / 'xbox-360.png').exists() else {}
    index = {}
    for entry in entries:
        # Un lot généré avant l'exclusion des capes peut encore les contenir.
        if entry['empty'] or figurines.keep_original(entry['source']):
            continue
        w, h, fmt, sha, file = (entry[key] for key in ('w', 'h', 'format', 'sha256', 'file'))
        if not (re.fullmatch('[a-z0-9_-]+[.]png', file) and re.fullmatch('[a-f0-9]{64}', sha)
                and fmt in ('DXT1', 'DXT5')):
            raise ValueError(file)
        key = (w, h, fmt, sha)
        if key in index:
            continue
        path = controls / replacements[file] if file in replacements else SOURCE / model / file
        copy_texture(path, dest / file, w, h, entry.get('scale', 4))
        if file in replacements and replacements[file] in ('xbox-360.png', 'xbox-onlive.png'):
            alt = replacements[file].replace('xbox-', 'dual-')
            copy_texture(controls / alt, dest / ('dual-' + file), w, h)
        index[key] = file
    # Les deux entrées de l'index sont les guides de secours. Une sélection
    # fixe désactive la table, même si d'anciennes variantes sont présentes.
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
                    raise ValueError(f'Identifiant de langue en double {lcid}')
                mapping[lcid] = code
    table = ''.join(f'{lcid} {code}\n' for lcid, code in sorted(mapping.items()))
    (dest / 'guides.txt').write_text(table, encoding='ascii')
    lines = [f'{w} {h} {fmt} {sha} {file}\n' for (w, h, fmt, sha), file in index.items()]
    (dest / 'index.txt').write_text(''.join(sorted(lines)), encoding='ascii')
    costumes(dest, set(index.values()))
    print(f'{len(index)} textures distinctes dans {dest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', default='realesrgan-x4plus-anime')
    parser.add_argument('--language', choices=['auto', *GUIDES], default='auto')
    args = parser.parse_args()
    build(args.model, ROOT / 'build/ui', args.language)
