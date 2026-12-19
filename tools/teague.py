"""Teague model builder and earlier Port Royal comparison studies.

In a new linked worktree without build/ui, from the repository root:
    python tools/guard.py cmd.exe /c build.bat
    python tools/guard.py npm.cmd install --prefix build/teague --no-save @napi-rs/canvas@1.2.1
    python tools/guard.py node tools/teague.cjs
    python tools/print_game.py --lab captures/teague --teague C D E
    python tools/teague.py

The last command checks the captured revisions and writes captures/teague/comparison.png.
Only pass changed letters to print_game.py on subsequent runs.
"""
if __name__ == '__main__':
    import guard
    guard.limit()

import hashlib
import io
import json
import re
import struct
import subprocess
import numpy as np
from PIL import Image

import animals
import characters as c
import dat
import hats
import patchdat
import teague_hat

FACE = 'chars/minifigs/super_characters/faces/face_mrgibbs'
HAT = hats.HATS + 'barbossa_nxg.gsc'
OUT = hats.ART.parents[1] / 'captures/teague'


def face(name, art):
    data = bytearray(dat.load(FACE + '_nxg.ghg'))
    if hashlib.sha256(data).hexdigest() != 'e229abe5a8ca4563aeb5a523d2d10918e625fa8c4103c31f24d32d7a538d0b07':
        raise ValueError('Unrecognized PC face streams')
    # Extend the top edge of the sideburn decal over the eye sockets.
    for start in (75998, 112579):
        pos = np.ndarray((54, 3), '>f4', data, start + 23)
        uv = np.ndarray((54, 2), '>f2', data, start + 23 + 648 + 35 + 8, (20, 2))
        top = (pos[:, 1] > .040) & (pos[:, 1] < .046)
        pos[top, 1] = .0736
        uv[top, 1] = 56.8 / 256
        pos[:, 2] -= .0009
    offset = data.rindex(b'DDS ') + 128
    plate = Image.open(art / (name + '.png')).convert('RGBA')
    for level in range(9):
        size = 256 >> level
        buf = io.BytesIO()
        small = plate.resize((size, size), Image.Resampling.LANCZOS)
        small.putalpha(small.getchannel('A').point(lambda a: 255 if a >= 128 else 0))
        small.save(buf, 'DDS', pixel_format='DXT1')
        mip = buf.getvalue()[128:]
        assert len(mip) == max(8, size * size // 2)
        data[offset:offset + len(mip)] = mip
        offset += len(mip)
    assert offset <= len(data)
    return bytes(data)


def wrap(name, low):
    """Replace the two plumes with a folded scarf and two tapered temple locks."""
    vertices, faces = [], []

    def strip(rows):
        cols = len(rows[0])
        base = len(vertices)
        for row in rows:
            vertices.extend(row)
        for r in range(len(rows) - 1):
            for i in range(cols - 1):
                a = base + r * cols + i
                faces.extend([(a, a + cols, a + 1), (a + 1, a + cols, a + cols + 1)])

    wine = name == 'D'
    base = np.array([224, 52, 36] if wine else [85, 145, 162])
    rows = []
    for y, radius, value in [(4, 49, .6), (-4, 54, 1), (-6, 52, .6), (-9, 54, 1.1), (-11, 48, .8)]:
        row = []
        for angle in np.linspace(-1.35, 1.35, 8 if low else 11):
            sn, cs = np.sin(angle), np.cos(angle)
            row.append(((radius * sn, y + 2 * sn, -radius * cs), (sn, 0, -cs), base * value))
        rows.append(row)
    strip(rows)
    for sign in (-1, 1):
        rows = []
        for x, y, z, width in [(42, 0, -39, 3), (37, -29, -45, 4), (41, -64, -49, 4),
                               (38, -94, -49, 4), (42, -128, -45, 3), (40, -144, -33, .3)]:
            row = []
            for t in np.linspace(-1, 1, 3 if low else 5):
                a = t * 2.45
                v = [100, 210, 254, 215, 120][round((t + 1) * 2)]
                row.append(((x*sign + width*np.sin(a), y, z - width*np.cos(a)),
                            (np.sin(a), 0, -np.cos(a)), (v, v-2, v-4)))
            rows.append(row)
        strip(rows)
    if not wine:
        rows = []
        for x, y, z, width, color in [(0, -59, -43, 7, (115, 98, 88)), (0, -68, -49, 7, (180, 162, 146)),
                                     (-1, -75, -50, 5, (143, 125, 114)), (1, -81, -51, 4, (182, 170, 148)),
                                     (1, -82, -51, 5, (250, 190, 68)), (1, -87, -51, 5, (232, 154, 48)),
                                     (0, -88, -51, 4, (117, 106, 98)), (-2, -98, -49, 1, (165, 155, 141))]:
            row = []
            for a in np.linspace(-np.pi, np.pi, 5 if low else 7):
                row.append(((x + width*np.sin(a), y, z - width*np.cos(a)),
                            (np.sin(a), 0, -np.cos(a)), color))
            rows.append(row)
        strip(rows)
    return vertices, [f[::-1] for f in faces]


def hat(name):
    data = bytearray(dat.load(HAT))
    if hashlib.sha256(data).hexdigest() != '537a75681447753b5b33199f943c2f04f5eeb51c9010ee27873ec18a767d727f':
        raise ValueError('Unrecognized PC hat streams')
    if name in ('E3', 'swap'):
        return teague_hat.encode(data, teague_hat.plumes)
    if name == 'E2':
        return teague_hat.encode(data, wrap)
    animals.paths['teague'] = HAT
    # Lift the front edge of the brim just enough to expose the fold.
    points = np.ndarray((2552, 3), '>f4', data, 417, (20, 4))
    points[:, 1] += np.clip((-points[:, 2] - .03) * .14, 0, .009)
    # Three LODs in one stream. Keep each draw range.
    for j, (attrs, triangles) in enumerate(animals.mesh('teague')[::2]):
        plume = attrs[2][triangles[:, 0], 0] == 0
        ids = np.unique(triangles[plume])
        vertices, faces = wrap(name, j == 0)
        assert len(ids) >= len(vertices) and plume.sum() >= len(faces)
        indices = triangles - triangles.min()
        start = data.index(indices.astype('>u2').tobytes())
        indices[plume] = ids[0] - triangles.min()
        indices[np.flatnonzero(plume)[:len(faces)]] = ids[faces] - triangles.min()
        data[start:start + indices.size * 2] = indices.astype('>u2').tobytes()
        for idx, (p, n, color) in zip(ids, vertices):
            pos = np.array(p) / 1000
            normal = np.rint(127 * (np.array(n) + 1)).astype(int)
            struct.pack_into('>3f8B', data, 417 + 20 * int(idx), *pos, *normal, 255, *map(int, color), 127)
    return bytes(data)


def dress(cd, files, art):
    # In the draft the back points at solid dark red, shared with the sleeves.
    root = 'MiniFigs\\Super_Characters\\'
    red = (root + 'LEGO_Colours\\LEGO_DARKRED').encode()
    back = root + 'Body\\BODY_TEAGUE_BACK'
    unique = red[:-1] + b'X'
    cd = c.cd_replace(cd.replace(red, unique, 1), unique.decode(), back)
    pack = "chars/customiser_tex.pak"
    textures, header = c.fpk_read(dat.load(pack))
    for slot in ('Body/BODY_TEAGUE_FRONT', 'Body/BODY_TEAGUE_BACK', 'Hips/HIPS_TEAGUE', 'Leg/LEG_TEAGUE'):
        path = 'chars/minifigs/super_characters/' + slot.lower() + '_nxg.tex'
        data = bytearray(dat.load(path.replace('_back_', '_front_')))
        plate = Image.open(art / (slot.split('/')[1].lower() + '.png')).convert('RGB')
        width, height = Image.open(io.BytesIO(data)).size
        offset = 128
        while width or height:
            buf = io.BytesIO()
            plate.resize((max(1, width), max(1, height)), Image.Resampling.LANCZOS).save(
                buf, 'DDS', pixel_format='DXT1')
            mip = buf.getvalue()[128:]
            data[offset:offset+len(mip)] = mip
            offset += len(mip)
            width, height = width//2, height//2
        if offset != len(data):
            raise ValueError(path)
        key = root + slot.replace('/', '\\') + '_NXG.TEX'
        value = bytes(data), textures[key.replace('_BACK_', '_FRONT_')][1]
        if key in textures:
            textures[key] = value
        else:
            textures = c.insert_sorted(textures, key, value, key=str.upper)
    files[pack] = c.fpk_write(textures, header, 4, 2)

    # Keep beard, locks and scarf on the head joint, outside removable hat layer 3.
    start = cd.rindex(b'MOBJ\0', 0, cd.index(b'HAT_BARBOSSA')) - 8
    block = bytearray(cd[start:start+struct.unpack_from('<I', cd, start)[0]])
    assert block[22:26] == b'Hat\0' and block[30] == 3
    block[30] = 6
    block = c.cd_replace(block.replace(b'HAT_BARBOSSA', b'HAT_TEAGUETR'), 'Hat', 'Hair')
    out = bytearray(cd)
    for m in re.finditer(rb'\x05\x00\x00\x00(?:OLST|MOBJ)\x00', cd[:start]):
        pos = m.start()-4
        size = struct.unpack_from('<I', cd, pos)[0]
        if pos + size > start:
            struct.pack_into('<I', out, pos, size + len(block))
    count = cd.rindex(b'OLST\0', 0, start) + 7
    assert out[count] == 2
    out[count] += 1
    end = start + struct.unpack_from("<I", cd, start)[0]
    out[end:end] = block

    def hair(name, low):
        # The hair layer starts 80 mm below the brim in this minifig rig.
        verts, faces = wrap(name, low)
        return [((x, y + 80, z), n, color) for (x, y, z), n, color in verts], faces

    files[HAT.replace('barbossa', 'teaguetr')] = teague_hat.encode(bytearray(dat.load(HAT)), hair, trim=True)
    return bytes(out)


def study(name):
    return apply_model(c.build_files(study=True), name, OUT)


def apply_model(files, name, art):
    if name == 'C':
        return files
    # Give the actor a separate face record, preserving Gibbs's expression clips.
    projects = 'chars/animprojects.pac'
    defs, header = c.fpk_read(files[projects])
    path = r'MiniFigs\Teague\Teague_Brethren.cd'
    cd, extra = defs[path]
    cd = c.cd_replace(cd, c.FACES + 'FACE_MRGIBBS', c.FACES + 'FACE_TEAGUE1')
    hp = 'Chars\\MiniFigs\\Super_Characters\\Hat\\HAT_'
    if name in ('E3', 'swap'):
        cd = dress(cd, files, art)
    if name == 'swap':
        cd = cd.replace(b'Hat_Barbossa', b'Hat_BlueCoat', 1)
    target = 'BLUECOAT' if name == 'swap' else 'TEAGUE01'
    defs[path] = c.cd_replace(cd, hp + 'BARBOSSA', hp + target), extra
    folder = c.FACES[6:]
    for ext in ('.cd', '_default.as'):
        d, extra = defs[folder + 'FACE_MRGIBBS' + ext]
        defs = c.insert_sorted(defs, folder + 'FACE_TEAGUE1' + ext,
                               (d.replace(b'FACE_MRGIBBS', b'FACE_TEAGUE1'), extra), key=str.upper)
    files[projects] = c.fpk_write(defs, header, 4, 2)
    apj = 'chars/pirates_faces.apj'
    files[apj] = c.apj_add(dat.load(apj), folder, 'FACE_TEAGUE1')
    hgo = 'chars/hgopathnames.txt'
    files[hgo] = dat.load(hgo) + b'\r\nFACE_TEAGUE1 ' + folder.encode() + b'FACE_TEAGUE1.hgo\r\n'
    files[FACE.replace('mrgibbs', 'teague1') + '_nxg.ghg'] = face('E' if name in ('E2', 'E3', 'swap') else name, art)
    files[HAT.replace('barbossa', 'teague01')] = hat(name)
    return files


def plate(name):
    return OUT / ('plumes.png' if name == 'E3' else 'leather.png')


def verify(names='CDE'):
    """Check the patch, shots, isolated profile and colour passes before assembling the review."""
    import showroom

    dest = OUT / 'game'
    seen = set()
    baseline = names[0]
    for name in names:
        proof = json.loads((dest / f'{name}.json').read_text())
        archive = patchdat.build(study(name) | showroom.scene(['Teague_Brethren'], 0, .6, 14.4))
        if hashlib.sha256(archive).hexdigest() != proof['revision']:
            raise ValueError(f'Stale {name} revision')
        if 'separate saves:' not in (dest / f'{name}.log').read_text(errors='replace')[:256]:
            raise ValueError(f'Check {name} profile')
        if name in ('E2', 'E3'):
            if hashlib.sha256(plate(name).read_bytes()).hexdigest() != proof['leather']:
                raise ValueError('Stale leather print')
            if 'hat print teague: loaded' not in (dest / f'{name}.log').read_text(errors='replace'):
                raise ValueError('Missing leather print')
        for view in [*proof['cameras'], *(['matte'] if name in ('E2', 'E3') else [])]:
            path = dest / f'{name}-{view}.png'
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != proof['shots'][view] or digest in seen:
                raise ValueError(f'Check {path}')
            seen.add(digest)
            if view not in ('front', 'side'):
                continue
            trace = path.with_suffix('.txt').read_text()
            if not (re.search(r'DIP 74 .* cw=f ps=00dadaa8ef3adf16 .* s5=\w+:256x256/827611204', trace)
                    and re.search(r'DIP 1251 .* cw=f ps=1d9fe36d4aba8162 ', trace)):
                raise ValueError(f'Missing face or hat colour pass for {path}')
            if name == 'E3' and len(re.findall(r'DIP 1251 .* cw=f ps=1d9fe36d4aba8162 ', trace)) < 2:
                raise ValueError(f'Missing independent hair attachment in {path}')
            if name != baseline:
                def crop(label):
                    with Image.open(dest / f'{label}-{view}.png') as im:
                        return np.asarray(im.crop((560, 320, 1040, 670)), dtype=int)[:, :, :3]
                changed = np.count_nonzero(np.max(abs(crop(name) - crop(baseline)), axis=2) > 25)
                if changed < 500:
                    raise ValueError(f'No visible difference in {path}')
                print(name, view, changed, 'changed pixels')


if __name__ == '__main__':
    verify()
    subprocess.run(['node', 'tools/teague.cjs', '--board'], check=True)
