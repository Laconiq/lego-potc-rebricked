"""Build the optional HD foliage supplement from the PC archives."""
import argparse
import hashlib
import io
from pathlib import Path
import re
import struct
import tempfile

from PIL import Image

import dat
from pack_check import APPROVED_FOLIAGE
from ui_hd import OUT, ROOT, dds_digest, texture_names, upscale_batch
from ui_pack import copy_texture


# The prefix records the root edge in the original UV layout. Never animate
# whole-tree billboards, ground textures, specular maps or mixed atlases.
SOURCES = {
    '1-4jacksisland_a': {
        'left': ['lw_palmleaf3_256x512_diff', 'lw_bananaplant6_512x128_diff',
                 'lw_tallleafplant1_diff', 'lw_palmleaf512x256_diff'],
        'bottom': ['lw_beachplant1_diff', 'lw_beachgrassclumpsscreendoor_diff'],
    },
    'hub_a': {'bottom': ['lw_beachgrassclumpsscreendoor_diff', 'lw_shrub1cruces_diff']},
    'hub_b': {'bottom': ['sn_grassclump_screendoor'], 'right': ['sn_thintropicalfern_screendoor_diff']},
    '1-1portroyal_c': {
        'left': ['lw_palmleaf512x256_diff', 'lw_palmleaf3_256x512_diff',
                 'lw_tallleafplant1_diff', 'lw_jungleplant3_512x128_diff'],
        'bottom': ['lw_beachplant1_diff', 'lw_beachplant2_diff', 'lw_shrub1_diff'],
        'right': ['lw_jungleplant2_512x128_diff'],
    },
    '1-2tortuga_a': {
        'left': ['lw_palmleaf512x256_diff_sn_alpha'],
        'right': ['lw_jungleplant2_512x128_diff'],
    },
    '2-1pelegosto_a': {'bottom': ['sh_grass__01', 'sh_grass__03', 'sn_smallshrub_01_d'],
                       'right': ['nd_longleaf1_diff']},
    '2-1pelegosto_b': {'bottom': ['sh_grass__01', 'sh_grass__03']},
    '2-2upriver_a': {'bottom': ['sn_grassclump_screendoor']},
    '2-4islacruces_a': {'left': ['lw_palmleafcruces512x256_diff', 'lw_jungleplant3_512x128_diff']},
    '2-4islacruces_d': {'bottom': ['lw_churchgrassclumps_diff'], 'right': ['nd_newleaf1_diff'],
                        'center': ['nd_tropicalleaf7_diff']},
    '4-5fountain_b': {'right': ['nd_newleaf1_diff'], 'top': ['nd_tropicalleaf_diff'], 'center': ['nd_tropicalleaf7_diff']},
}


def textures():
    for scene, groups in SOURCES.items():
        path, = (p for p in dat.A if p.startswith('levels/') and p.endswith('/' + scene + '_nxg.gsc'))
        data = dat.load(path)
        offsets = [m.start() for m in re.finditer(rb'DDS \x7c\x00\x00\x00', data)]
        wanted = {name: edge for edge, names in groups.items() for name in names}
        for start, name in zip(offsets, texture_names(data, offsets)):
            stem = Path(name).stem.lower()
            if stem not in wanted:
                continue
            edge = wanted.pop(stem)
            h, w = struct.unpack_from('<II', data, start + 12)
            fmt = data[start+84:start+88].decode('ascii')
            if fmt not in ('DXT1', 'DXT5') or max(w, h) > 1024:
                raise ValueError(f'Unexpected format or size for {name}')
            sha = dds_digest(data, start, w, h, fmt)
            file = f'foliage-{edge}-{stem}-{sha[:8]}.png'
            size = w*h // (2 if fmt == 'DXT1' else 1)
            yield (dict(file=file, source=path, group='Foliage', format=fmt,
                        sha256=sha, w=w, h=h, scale=2 if max(w, h) > 512 else 4),
                   data[start:start+128+size])
        if wanted:
            raise ValueError(f'Missing foliage in {scene}: {sorted(wanted)}')


def extract():
    originals = OUT / 'original'
    originals.mkdir(parents=True, exist_ok=True)
    entries = []
    for entry, raw in textures():
        with Image.open(io.BytesIO(raw)) as image:
            rgba = image.convert('RGBA')
            if rgba.getchannel('A').getextrema()[0] != 0 or not rgba.getbbox():
                raise ValueError(f"Expected a cutout for {entry['file']}")
            rgba.save(originals / entry['file'])
        entries.append(entry)
    if len({entry['sha256'] for entry in entries}) != len(entries):
        raise ValueError('Duplicate foliage')
    return entries


def build(dest, gpu):
    dest.mkdir(parents=True, exist_ok=True)
    entries = extract()
    art = ROOT / 'assets/foliage'
    for file, revision in APPROVED_FOLIAGE.items():
        if hashlib.sha256((art / file).read_bytes()).hexdigest() != revision:
            raise ValueError(f'Unexpected revision of {file}')
    remaining = [entry for entry in entries if entry['file'] not in APPROVED_FOLIAGE]
    lines = []
    with tempfile.TemporaryDirectory(dir=ROOT / 'build') as temp, (ROOT / 'build/foliage.log').open('wb') as log:
        if remaining:
            upscale_batch(remaining, 'realesrgan-x4plus', gpu, Path(temp), log)
        for entry in entries:
            w, h, file = entry['w'], entry['h'], entry['file']
            source = art if file in APPROVED_FOLIAGE else Path(temp)
            copy_texture(source / file, dest / file, w, h, entry['scale'])
            lines.append(f"{w} {h} {entry['format']} {entry['sha256']} {file}\n")
    index = dest / 'foliage.tmp'
    index.write_text(''.join(sorted(lines)), encoding='ascii')
    index.replace(dest / 'foliage.txt')
    print(f'{len(lines)} foliage textures in {dest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpu', type=int, default=0)
    build(ROOT / 'build/ui', parser.parse_args().gpu)
