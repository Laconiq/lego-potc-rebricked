"""Inventorie les DDS des scènes d'interface, y compris les matériaux non traités."""
import csv
import re
import struct

import dat
from lz2k import decompress
from ui_hd import OUT, THINGS, texture_names


def sources():
    for path in sorted(dat.A):
        if path in (THINGS, 'stuff/loading_nxg.gsc', 'commonobjects/cut_hudbits_nxg.gsc'):
            yield path
        elif path.endswith('_nxg.gsc') and path.startswith((
                'stuff/icons/', 'stuff/status_screen/', 'levels/statusscreen/',
                'levels/titles/', 'levels/loading/', 'levels/loadingnight/')):
            yield path


def inventory():
    for path in sources():
        data, compressed = dat.rd(path)
        if compressed:
            data = decompress(data, dat.A[path][1][2])
        offsets = [m.start() for m in re.finditer(rb'DDS \x7c\x00\x00\x00', data)]
        if not offsets:
            continue
        for offset, name in zip(offsets, texture_names(data, offsets)):
            height, width = struct.unpack_from('<II', data, offset + 12)
            fmt = data[offset+84:offset+88].decode('ascii')
            yield path, offset, name.rsplit('/', 1)[-1], width, height, fmt, name


if __name__ == '__main__':
    import json
    entries = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
    files = {(e['source'], e['offset']): e['file'] for e in entries if not e['empty']}
    target = OUT / 'inventaire-gsc.csv'
    with target.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, delimiter=';')
        writer.writerow(['Archive', 'Position DDS', 'Texture', 'Largeur', 'Hauteur',
                         'Format', 'Chemin interne', 'PNG HD généré'])
        for row in inventory():
            writer.writerow([*row, files.get(row[:2], '')])
    print(target)
