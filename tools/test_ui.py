"""Tests the 32-bit DLL in an isolated folder, without launching the game."""
import guard
guard.limit()
import hashlib
import io
from functools import lru_cache
import json
import shutil
import struct
import subprocess

from PIL import Image

import dat
from pack_check import APPROVED_FOLIAGE, APPROVED_SCENERY
from ui_pack import ROOT, SOURCE

TEST = ROOT / 'build/ui-test'


@lru_cache(maxsize=4)
def source_data(key):
    return dat.load(key)


def foliage_cases(out, index):
    import foliage
    expected = []
    checked = set()
    for entry, raw in foliage.textures():
        w, h, fmt, sha, file = (entry[key] for key in ('w', 'h', 'format', 'sha256', 'file'))
        expected.append(f'{w} {h} {fmt} {sha} {file}')
        blocks = raw[128:]
        assert hashlib.sha256(blocks).hexdigest() == sha
        if file in APPROVED_FOLIAGE:
            assert hashlib.sha256((index.parent / file).read_bytes()).hexdigest() == APPROVED_FOLIAGE[file]
            checked.add(file)
        out.write(struct.pack('<II4sIIII', w, h, fmt.encode(), len(blocks), 0, entry['scale'], 0))
        out.write(blocks)
    assert checked == APPROVED_FOLIAGE.keys()
    assert sorted(expected) == index.read_text(encoding='ascii').splitlines()
    return len(expected)


def seabed_cases(out, folder, lines):
    import scenery
    import seabed

    expected = []
    for scene, names in seabed.SOURCES.items():
        colors = {name for name in names if not name.endswith('_norm')}
        if not colors:
            continue
        for name, raw in scenery.textures(scene, colors).items():
            h, w = struct.unpack_from('<II', raw, 12)
            fmt = raw[84:88].decode('ascii')
            size = w*h // (2 if fmt == 'DXT1' else 1)
            blocks = raw[128:128+size]
            sha = hashlib.sha256(blocks).hexdigest()
            file = f'scenery-{name}-{sha[:8]}.png'
            expected.append(f'{w} {h} {fmt} {sha} {file}')
            with Image.open(io.BytesIO(raw)) as src, Image.open(folder / file) as hd:
                assert hd.size == (2*w, 2*h)
                alpha = src.getchannel('A').resize(hd.size, Image.Resampling.BILINEAR)
                assert hd.convert('RGBA').getchannel('A').tobytes() == alpha.tobytes()
            out.write(struct.pack('<II4sIIII', w, h, fmt.encode(), size, 0, 2, 0))
            out.write(blocks)
    assert sorted(expected) == sorted(lines)
    return len(expected)


def dds_cases(out, supplement, lines):
    total = 0
    # Most DDS files reuse the original PC texture at level 1.
    for line in lines:
        w, h, fmt, sha, file = line.split()
        w, h = int(w), int(h)
        data = (supplement.parent / file).read_bytes()
        assert fmt in ('DXT1', 'DXT5') and data[84:88] == fmt.encode()
        assert struct.unpack_from('<II', data, 12) == (2*h, 2*w)
        size = w*h // (2 if fmt == 'DXT1' else 1)
        start = 128 + 4*size
        mip = blocks = data[start:start+size]
        if file in APPROVED_SCENERY:
            import scenery
            assert hashlib.sha256(data).hexdigest() == APPROVED_SCENERY[file]
            name = file.removeprefix('scenery-').rsplit('-', 1)[0]
            # A name can refer to different source textures, even within one level.
            for scene, pairs in scenery.SURFACES.items():
                if not any(color == name for color, _ in pairs):
                    continue
                raw = scenery.textures(scene, {name})[name]
                if struct.unpack_from('<II', raw, 12) != (h, w) or raw[84:88] != fmt.encode():
                    continue
                blocks = raw[128:128+size]
                if hashlib.sha256(blocks).hexdigest() == sha:
                    break
            else:
                raise AssertionError(f'No matching PC texture for {file}')
        assert hashlib.sha256(blocks).hexdigest() == sha
        if supplement.name == 'sails.txt':
            # Decode both levels independently, including one-bit BC1 tears.
            header = bytearray(data[:128])
            struct.pack_into('<5I', header, 12, h, w, size, 0, max(w, h).bit_length())
            mask = Image.open(io.BytesIO(header + data[start:])).getchannel('A')
            hd = Image.open(io.BytesIO(data)).getchannel('A')
            threshold = [0]*128 + [255]*128
            original = mask.resize(hd.size, Image.Resampling.NEAREST)
            assert hd.point(threshold).tobytes() == original.point(threshold).tobytes(), file
        out.write(struct.pack('<II4sIIII', w, h, fmt.encode(), size, 0, 2, 2 if file in APPROVED_SCENERY else 1))
        out.write(blocks)
        if file in APPROVED_SCENERY:
            out.write(mip)
        total += 1
    return total


def fixtures():
    catalog = json.loads((SOURCE / 'manifest.json').read_text(encoding='utf-8'))
    import teague_art
    import characters
    catalog.append(teague_art.entry())
    icons = characters.fpk_read(characters.build_files()['icons_tex.pak'])[0]
    native = icons[r'stuff\icons\Teague_Brethren_NXG.tex'][0]
    assert native != icons[r'stuff\icons\Hector_Brethren_NXG.tex'][0]
    by_name = {item['file']: item for item in catalog}
    lines = (ROOT / 'build/ui/index.txt').read_text().splitlines()
    assert len(lines) == len({e['sha256'] for e in catalog if not e['empty']}) > 0
    with (TEST / 'cases.bin').open('wb') as out:
        for line in lines:
            w, h, fmt, sha, file = line.split()
            entry = by_name[file]
            data = native if file == teague_art.ICON else source_data(entry['source'])
            start = entry['offset'] + 128
            size = int(w)*int(h) // (2 if fmt == 'DXT1' else 1)
            blocks = data[start:start+size]
            assert hashlib.sha256(blocks).hexdigest() == sha
            switches = file in ('controls-buttons_360.png', 'controls-buttons_pc.png',
                                'controls-buttons_onlive.png', 'controls-controller_360_english.png')
            has_profiles = (ROOT / 'build/ui/dual-controls-buttons_onlive.png').exists()
            out.write(struct.pack('<II4sIIII', int(w), int(h), fmt.encode(), size,
                                  int(switches and has_profiles), entry.get('scale', 4), 0))
            out.write(blocks)
        total = len(lines)
        foliage_index = ROOT / 'build/ui/foliage.txt'
        if foliage_index.exists():
            total += foliage_cases(out, foliage_index)
        for index in ('scenery.txt', 'sails.txt'):
            supplement = ROOT / 'build/ui' / index
            if not supplement.exists():
                continue
            lines = supplement.read_text().splitlines()
            if index == 'scenery.txt':
                pngs = [line for line in lines if line.endswith('.png')]
                if pngs:
                    total += seabed_cases(out, supplement.parent, pngs)
                    lines = [line for line in lines if not line.endswith('.png')]
            total += dds_cases(out, supplement, lines)
    return total


if __name__ == '__main__':
    TEST.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / 'build/d3d9.dll', TEST / 'd3d9.dll')
    shutil.copytree(ROOT / 'build/ui', TEST / 'remaster/ui', dirs_exist_ok=True)
    subprocess.run([str(TEST / 'test_ui.exe'), str(fixtures())], cwd=TEST, check=True)
