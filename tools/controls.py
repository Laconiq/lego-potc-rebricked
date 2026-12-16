"""Rebuilds the icons at the FT2 coordinates and the two 16:9 help screens."""
import json
from pathlib import Path
import struct
import subprocess

import dat
from lz2k import decompress

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'extracted/ui/controls'


def slots(platform):
    key = f'framework-data/gui/font/buttons_{platform}_nxg.ft2'
    buf, packed = dat.rd(key)
    if packed:
        buf = decompress(buf, dat.A[key][1][2])
    dds = buf.index(b'DDS ')
    h, w = struct.unpack_from('<II', buf, dds + 12)
    height, = struct.unpack_from('>f', buf, 34)
    count, = struct.unpack_from('>I', buf, 54)
    # Entry zero is reserved. The first 14 buttons share the same logical
    # order on every platform, but their UVs differ.
    cells = []
    for i in range(1, count):
        x, y, width = struct.unpack_from('>fff', buf, 58+12*i)
        if width:
            if x < 0 or y < 0 or x+width > w or y+height > h:
                raise ValueError(f'FT2 cell out of bounds in {key}')
            cells.append([x, y, width, height])
    if len(cells) != (16 if platform == 'ps3' else 15):
        raise ValueError(f'Unknown mapping in {key}')
    return dict(width=w, height=h, cells=cells)


if __name__ == '__main__':
    layout = {key: slots(key) for key in ('360', 'pc', 'onlive', 'ps3')}
    if layout['pc'] != layout['360']:
        raise ValueError('The PC and Xbox sheets have different coordinates')
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'slots.json').write_text(json.dumps(layout, indent=2), encoding='utf-8')
    subprocess.run(['node', 'tools/controls.cjs'], cwd=ROOT, check=True)
    manifest = OUT.parent / 'manifest.json'
    if manifest.exists():
        from ui_hd import write_gallery
        write_gallery(json.loads(manifest.read_text(encoding='utf-8')))
