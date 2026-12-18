"""Prepares the scenery supplement of the HD pack from the PC archives."""
import argparse
import hashlib
import io
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import tempfile

import cv2
import numpy as np
from PIL import Image

import dat
import seabed
from pack_check import APPROVED_SCENERY
from ui_hd import ENGINE, ROOT, dds_digest, texture_names


# One source per pair. The game shares the same blocks between scenes.
# Explicit selection so that fabrics, text and alpha cutouts are left out.
SURFACES = {
    '1-1portroyal_a': (
        ('de_door', 'de_door_norm'),
        ('de_wood_beams', 'de_wood_beams_norm'),
        ('de_blacksmith_brick_2k_diff', 'de_blacksmith_brick_2k_norm'),
        ('de_arch_brick', 'de_arch_brick_norm'),
        ('de_ledge', 'de_ledge_norm'),
        ('de_barrel', 'de_barrel_norm'),
        ('sn_woodplanks_diff', 'sn_woodplanks_norm'),
        ('sn_barrel_01_d', 'sn_barrel_01_n'),
    ),
    'hub_a': (
        ('ga_wood_01_diff', 'ga_wood_01_norm'),
        ('sn_path_diff', 'sn_path_norm'),
        ('lw_portstonesdarker_diff', 'lw_portstones_norm'),
        ('lw_newbigoldwoodbeamsdesat_diff', 'lw_newbigoldwoodbeams_norm'),
        ('cl_barrel_diff', 'cl_barrel_norm'),
        ('lw_cratessides_diff', 'lw_cratessides_norm'),
    ),
    '1-2tortuga_a': (
        ('sn_plasteredstonehandrail_diff', 'sn_plasteredstonehandrail_norm'),
        ('sn_plasteredstoneplaintile_diff', 'sn_plasteredstoneplaintile_norm'),
        ('sn_finedustyground_diff', 'sn_finedustyground_norm'),
        ('sn_finedustyground_hay_diff', 'sn_finedustyground_hay_norm'),
        ('sn_finedustyground_withslightrubblehay_diff', 'sn_finedustyground_withslightrubblehay_norm'),
        ('sn_tortuga_plasterplain_diff', 'sn_tortuga_plasterplain_norm'),
        ('sn_tortuga_plasterplain_lowerdamage_diff', 'sn_tortuga_plasterplain_lowerdamage_norm'),
        ('sn_damagedwood_beam_diff', 'sn_damagedwood_beam_norm'),
        ('sn_woodpillardetail_diff', 'sn_woodpillardetail_norm'),
        ('sn_chunkyuneven_stonewall_diff', 'sn_chunkyuneven_stonewall_norm'),
        ('sn_dockplanks_tortugaversion_diff', 'sn_dockplanks_tortugaversion_norm'),
        ('sn_barrel_01_d', 'sn_barrel_01_n'),
        ('sn_largestoneslab_diff', 'sn_largestoneslab_norm'),
        ('sn_stonslabborder_diff', 'sn_stonslabborder_norm'),
        ('sn_tortugabarfloor_diff', 'sn_tortugabarfloor_norm'),
        ('sn_crate_diff', 'sn_crate_norm'),
    ),
    # The tavern interior has its own 512 px floor color and shares the street's normal map.
    '1-2tortuga_b': (
        ('sn_tortugabarfloor_diff', 'sn_tortugabarfloor_norm'),
    ),
    '3-3dutchmanescape_c': (
        ('ai_woodbeam02_diff', 'ai_woodbeam02_norm'),
        ('ai_plankgreen01_diff', 'ai_plankgreen01_norm'),
        ('ai_deck01_diff', 'ai_deck01_norm'),
        ('fsideplankswply_c', 'fsideplankswply_norm'),
        ('mbalconyfloorwsdm_c', 'mbalconyfloorwsdm_norm'),
    ),
    '1-3pearlvinter_a': (
        ('ai_wooddoor_diff', 'ai_wooddoor_norm'),
        ('ai_mastwood_diff', 'ai_mastwood_norm'),
        ('ai_frontwall_diff', 'ai_frontwall_norm'),
        ('ai_interceptorblackwood01_diff', 'ai_interceptorblackwood01_norm'),
        ('ai_interceptormastwood_diff', 'ai_interceptormastwood_norm'),
        ('ai_plank_diff', 'ai_plank_norm'),
        ('ai_plankclean02_diff', 'ai_plankclean02_norm'),
        ('ai_plankclean03_diff', 'ai_plankclean03_norm'),
    ),
    '2-3dutchmankey_a': (
        ('rtfloorwsdm_c', 'rtfloorwsdm_norm'),
        ('mbalconyfloorwsdm_c', 'mbalconyfloorwsdm_norm'),
        ('rdoorallwsdm_c', 'rdoorallwsdm_norm'),
        ('lw_barrel_diff', 'lw_barrel_norm'),
        ('lw_cratessides_diff', 'lw_cratessides_norm'),
        ('cforedeck_c', 'cforedeck_norm'),
        ('ckrakendeck_c', 'ckrakendeck_norm'),
    ),
    '3-5maelstrom_a': (
        ('ai_wooddoor_diff', 'ai_wooddoor_norm'),
        ('ai_frontwall_diff', 'ai_frontwall_norm'),
        ('ai_plankgreen01_diff', 'ai_plankgreen01_norm'),
    ),
    '4-1london_a': (
        ('sn_londonposhwood_diff', 'sn_londonposhwood_norm'),
        ('sn_londonstone_tile_diff', 'sn_londonstone_tile_norm'),
        ('sn_londonposhwooddoor_diff', 'sn_londonposhwooddoor_norm'),
        ('lw_streetcobbles_diff', 'lw_streetcobbles_norm'),
        ('cl_pdl_floorplanks_diff', 'cl_pdl_floorplanks_norm'),
    ),
    '4-3whitecap_a': (
        ('ga_rockflat_01_diff', 'ga_rockflat_01_norm'),
        ('ga_rockedge_01_diff', 'ga_rockedge_01_norm'),
        ('ga_rockedge_02_diff', 'ga_rockedge_02_norm'),
        ('ga_rockpool_01_diff', 'ga_rockpool_01_norm'),
    ),
    '3-1singapore_c': (
        ('as_stone_wall_diff', 'as_stone_wall_norm'),
        ('as_wood_floor_chiped_diff', 'as_wood_floor_chiped_norm'),
        ('as_barrel_diff', 'as_barrel_norm'),
    ),
    '2-2upriver_a': (
        ('sn_smallpost_treebark_diff', 'sn_smallpost_treebark_norm'),
        ('sn_rottenswampydockwood_diff', 'sn_rottenswampydockwood_norm'),
        ('sn_rottenswampydockend_diff', 'sn_rottenswampydockend_norm'),
        ('sn_wornshackplanks_diff', 'sn_wornshackplanks_norm'),
        ('sn_riverslimefloor_diff', 'sn_riverslimefloor_norm'),
    ),
    '1-5islademuerta_c': (
        ('ga_stonewallcollum_01_diff', 'ga_stonewallcollum_01_norm'),
        ('ga_stoneplain_diff', 'ga_stoneplain_norm'),
        ('ga_stonewall_01_diff', 'ga_stonewall_01_norm'),
        ('ga_roughwood_02_diff', 'ga_roughwood_02_norm'),
        ('ga_roughwood_01_diff', 'ga_roughwood_01_norm'),
        ('ga_wood_02_diff', 'ga_wood_02_norm'),
    ),
    '2-1pelegosto_b': (
        ('lw_dustyfloorplain_1k_diff', 'lw_dustyfloorplain_1k_norm'),
    ),
    '1-4jacksisland_a': (
        ('sh_rock_01_diff', 'sh_rock_01_nm'),
        ('sh_rock_piece_01_diff', 'sh_rock_piece_02_nm'),
        ('lw_jettyplanks_diff', 'lw_jettyplanks_norm'),
    ),
    '1-1portroyal_c': (
        ('sh_rock_piece_01_diff', 'sh_rock_piece_02_nm'),
    ),
}


def textures(scene, wanted):
    path, = (p for p in dat.A if p.startswith('levels/') and p.endswith('/' + scene + '_nxg.gsc'))
    data = dat.load(path)
    offsets = [m.start() for m in re.finditer(rb'DDS \x7c\x00\x00\x00', data)]
    names = texture_names(data, offsets)
    textures = {}
    for off, name in zip(offsets, names):
        key = PurePosixPath(name).stem.lower()
        if key not in wanted:
            continue
        h, w, _, _, levels = struct.unpack_from('<5I', data, off+12)
        # Two same-named ledges in the forge. Only the large one is kept.
        if scene == '1-1portroyal_a' and key in ('de_ledge', 'de_ledge_norm') and w == 256:
            continue
        fmt = b'DXT5' if key in ('ga_wood_01_norm', 'lw_seaweedscreendoor_diff', 'ga_seaweed_02_diff') else b'DXT1'
        if (data[off+84:off+88] != fmt or max(w, h) > 1024
                or min(w, h) < 128 or levels != max(w, h).bit_length()):
            raise ValueError(f'Unexpected texture in {scene} for {key}')
        stride = 16 if fmt == b'DXT5' else 8
        size = 128 + stride * sum(max(1, (w >> j)//4) * max(1, (h >> j)//4) for j in range(levels))
        raw = data[off:off+size]
        if len(raw) != size:
            raise ValueError(f'DDS truncated for {key}')
        # The Interceptor scene contains two identical copies of plankclean03.
        if key in textures and textures[key] != raw:
            raise ValueError(f'Ambiguous texture in {scene} for {key}')
        textures[key] = raw
    if wanted - textures.keys():
        raise ValueError(f'Missing textures in {scene}: {sorted(wanted - textures.keys())}')
    return textures


def decode(raw):
    image = Image.open(io.BytesIO(raw))
    packed = raw[84:88] == b'DXT5'
    if not packed and image.getextrema()[3] != (255, 255):
        raise ValueError('Surface is not opaque')
    return np.pad(np.array(image if packed else image.convert('RGB')),
                  ((16, 16), (16, 16), (0, 0)), mode='wrap')


def detail(raw, result=None):
    padded = decode(raw)
    # For DXT5 wood, interpolate the four channels independently.
    # The alpha holds part of the relief.
    up = cv2.resize(padded.astype(np.float32), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    if result is not None:
        # Limit the model contribution to fine details, without changing the hue.
        with Image.open(result) as image:
            high = np.array(image.convert('RGB'))
        if high.shape[:2] != (4*padded.shape[0], 4*padded.shape[1]):
            raise ValueError(f'Wrong dimensions for {result.name}')
        delta = cv2.resize(high, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) - up
        up += .74 * np.clip(delta - cv2.GaussianBlur(delta, (0, 0), 3), -32, 32)
    elif raw[84:88] == b'DXT1':
        # The photo model leaves normal maps alone. Keep the low-amplitude
        # areas and bring vectors close to unit length back to 1.
        vectors = up - 127.5
        length = np.linalg.norm(vectors, axis=2, keepdims=True)
        up = 127.5 + vectors * np.where(length > 95, 127.5 / np.maximum(length, 1), 1)
    return up[32:-32, 32:-32]


# Only exposed ship timbers. Doors, common beams and the Dutchman's interior
# planks share textures across locations. Values give the grain direction in UV.
TIMBERS = {
    'ai_interceptorblackwood01_diff': 'horizontal',
    'ai_interceptormastwood_diff': 'vertical',
    'ai_plank_diff': 'horizontal',
    'ai_plankclean02_diff': 'horizontal',
    'ai_plankclean03_diff': 'horizontal',
    'ai_deck01_diff': 'vertical',
    'ai_plankgreen01_diff': 'horizontal',
    'ai_woodbeam02_diff': 'horizontal',
    'cforedeck_c': 'horizontal',
    'ckrakendeck_c': 'horizontal',
}


def weather(name, color, normal):
    """Derive fibers, worn lips and salt from the same wood in both maps."""
    # Work along the grain. Wrap the refined tile again before filtering.
    vertical = TIMBERS[name] == 'vertical'
    light = cv2.cvtColor(color, cv2.COLOR_RGB2GRAY)
    tile = np.pad(light.T if vertical else light, 32, mode='wrap')

    def blur(along, across):
        return cv2.GaussianBlur(tile, (0, 0), along, sigmaY=across)[32:-32, 32:-32]

    # Thin, broken fibers follow the original streaks. Broad dark lines
    # identify plank joints. Lighten their shoulders but keep the gaps dark.
    fine = blur(3, .65)
    board = blur(7, 6)
    contrast = 2 + .055 * board
    fiber = np.clip((fine - blur(3, 2)) / contrast, -1, 1)
    groove = np.clip((board - blur(7, 1.5)) / contrast - .6, 0, 1)
    lip = cv2.GaussianBlur(np.pad(groove, 10, mode='wrap'), (19, 19), 3)[10:-10, 10:-10]
    wear = (fiber + 1.6 * lip) * (1 - groove)
    if vertical:
        wear = wear.T
        lip = lip.T
    # Leave the Dutchman's grey encrustations and unused atlas areas alone.
    if name in ('cforedeck_c', 'ckrakendeck_c'):
        wear *= np.clip((color[:, :, 0] - color[:, :, 2] - 4) / 12, 0, 1)
    salt = np.maximum(wear, 0) * lip
    color += (wear * (3 + .06 * light))[:, :, None]
    color += salt[:, :, None] * (10, 13, 16)
    if name == 'ai_plankclean02_diff':
        # On the pale Interceptor bulwarks, sharpening can turn small pits
        # into black flecks. Limit their contrast against the local board.
        color += np.maximum(.60 * board - light, 0)[:, :, None]

    # Some normal maps have half the resolution. Differentiate in their
    # texel grid, with the game's tangent convention and periodic boundaries.
    # The Pearl's hold reuses the hull normal with a different color map.
    # Only the existing grain belongs in that shared relief.
    relief = fiber if name == 'ai_plank_diff' else wear
    height = cv2.resize(relief, normal.shape[1::-1], interpolation=cv2.INTER_AREA)
    normal[:, :, 0] += 9 * (np.roll(height, 1, 1) - np.roll(height, -1, 1))
    normal[:, :, 1] += 9 * (np.roll(height, -1, 0) - np.roll(height, 1, 0))


def encode(raw, top):
    """Add a single level above the original blocks, kept bit for bit."""
    h, w, _, _, levels = struct.unpack_from('<5I', raw, 12)
    fmt = raw[84:88].decode('ascii')
    top = np.clip(np.rint(top), 0, 255).astype(np.uint8)
    stream = io.BytesIO()
    Image.fromarray(top).save(stream, format='DDS', pixel_format=fmt)
    blocks = stream.getvalue()[128:]
    if len(blocks) != (4 if fmt == 'DXT5' else 2)*w*h:
        raise ValueError('Wrong DXT level size')
    header = bytearray(raw[:128])
    struct.pack_into('<5I', header, 12, 2*h, 2*w, len(blocks), 0, levels+1)
    return header + blocks + raw[128:]


def upscale(inputs, outputs, gpu):
    with (ROOT / 'build/scenery.log').open('a') as log:
        subprocess.run([ENGINE, '-i', inputs, '-o', outputs, '-n', 'realesrgan-x4plus',
                        '-s', '4', '-g', str(gpu), '-t', '256', '-f', 'png'],
                       cwd=ENGINE.parent, stdout=log, stderr=subprocess.STDOUT, check=True)


def build(dest, gpu):
    dest.mkdir(parents=True, exist_ok=True)
    index = {}
    for scene in SURFACES | seabed.SOURCES:
        print(scene, flush=True)
        pairs = SURFACES.get(scene, ())
        colors = {color for color, _ in pairs}
        normals = {normal for _, normal in pairs}
        extra = set(seabed.SOURCES.get(scene, ()))
        pngs = {name for name in extra if not name.endswith('_norm')}
        sources = textures(scene, colors | normals | extra)
        with tempfile.TemporaryDirectory(dir=ROOT / 'build') as temp:
            inputs, outputs = Path(temp) / 'in', Path(temp) / 'out'
            inputs.mkdir()
            outputs.mkdir()
            for name, raw in sources.items():
                if name in colors:
                    Image.fromarray(decode(raw)).save(inputs / (name + '.png'))
                elif name in pngs:
                    seabed.prepare(name, raw).save(inputs / (name + '.png'))
            if colors or pngs:
                upscale(inputs, outputs, gpu)

            def save(name, top):
                raw = sources[name]
                h, w = struct.unpack_from('<II', raw, 12)
                fmt = raw[84:88].decode('ascii')
                sha = dds_digest(raw, 0, w, h, fmt)
                if name in pngs:
                    file = f'scenery-{name}-{sha[:8]}.png'
                    top.save(dest / file)
                else:
                    file = f'scenery-{name}-{sha[:8]}.dds'
                    if file in APPROVED_SCENERY:
                        # The paired relief still uses the original grain from weather().
                        data = (ROOT / 'assets/scenery' / file).read_bytes()
                        if hashlib.sha256(data).hexdigest() != APPROVED_SCENERY[file]:
                            raise ValueError(f'Unexpected revision of {file}')
                    else:
                        data = encode(raw, top)
                    (dest / file).write_bytes(data)
                index[sha] = f'{w} {h} {fmt} {sha} {file}\n'

            for color, normal in pairs:
                rgb = detail(sources[color], outputs / (color + '.png'))
                relief = detail(sources[normal])
                if color in TIMBERS:
                    weather(color, rgb, relief)
                save(color, rgb)
                save(normal, relief)
            for name in extra:
                raw = sources[name]
                if name in pngs:
                    save(name, seabed.finish(name, raw, outputs / (name + '.png')))
                else:
                    save(name, detail(raw))
    tmp = dest / 'scenery.tmp'
    tmp.write_text(''.join(sorted(index.values())), encoding='ascii')
    tmp.replace(dest / 'scenery.txt')
    print(f'{len(index)} scenery textures in {dest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpu', type=int, default=0)
    build(ROOT / 'build/ui', parser.parse_args().gpu)
