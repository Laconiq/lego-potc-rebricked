"""Teste la DLL 32 bits dans un dossier isolé, sans lancer le jeu."""
import hashlib
from functools import lru_cache
import json
import shutil
import struct
import subprocess

import garde
garde.limite()
import dat
from lz2k import decompress
from ui_pack import ROOT, SOURCE

TEST = ROOT / 'build/ui-test'


@lru_cache(maxsize=4)
def source_data(key):
    data, compressed = dat.rd(key)
    return decompress(data, dat.A[key][1][2]) if compressed else data


def fixtures():
    catalog = json.loads((SOURCE / 'manifest.json').read_text(encoding='utf-8'))
    by_name = {item['file']: item for item in catalog}
    lines = (ROOT / 'build/ui/index.txt').read_text().splitlines()
    assert len(lines) == len({e['sha256'] for e in catalog if not e['empty']}) > 0
    with (TEST / 'cases.bin').open('wb') as out:
        for line in lines:
            w, h, fmt, sha, file = line.split()
            entry = by_name[file]
            data = source_data(entry['source'])
            start = entry['offset'] + 128
            size = int(w)*int(h) // (2 if fmt == 'DXT1' else 1)
            blocks = data[start:start+size]
            assert hashlib.sha256(blocks).hexdigest() == sha
            switches = file in ('commandes-buttons_360.png', 'commandes-buttons_pc.png',
                                'commandes-buttons_onlive.png', 'commandes-controller_360_english.png')
            has_profiles = (ROOT / 'build/ui/dual-commandes-buttons_onlive.png').exists()
            out.write(struct.pack('<II4sIIII', int(w), int(h), fmt.encode(), size,
                                  int(switches and has_profiles), entry.get('scale', 4), 0))
            out.write(blocks)
        total = len(lines)
        terrain = ROOT / 'build/ui/decors.txt'
        if terrain.exists():
            # Le niveau 1 du DDS est la texture PC originale. Vérifier son
            # empreinte puis la soumettre au pilote comme le ferait le jeu.
            for line in terrain.read_text().splitlines():
                w, h, fmt, sha, file = line.split()
                w, h = int(w), int(h)
                data = (terrain.parent / file).read_bytes()
                assert fmt in ('DXT1', 'DXT5') and data[84:88] == fmt.encode()
                assert struct.unpack_from('<II', data, 12) == (2*h, 2*w)
                size = w*h // (2 if fmt == 'DXT1' else 1)
                start = 128 + 4*size
                blocks = data[start:start+size]
                assert hashlib.sha256(blocks).hexdigest() == sha
                out.write(struct.pack('<II4sIIII', w, h, fmt.encode(), size, 0, 2, 1))
                out.write(blocks)
                total += 1
    return total


if __name__ == '__main__':
    TEST.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / 'build/d3d9.dll', TEST / 'd3d9.dll')
    shutil.copytree(ROOT / 'build/ui', TEST / 'remaster/ui', dirs_exist_ok=True)
    subprocess.run([str(TEST / 'test_ui.exe'), str(fixtures())], cwd=TEST, check=True)
