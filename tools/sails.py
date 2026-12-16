"""Build the optional HD sail supplement from the PC archives."""
import io
from pathlib import Path
import re
import struct

import cv2
import numpy as np
from PIL import Image

import dat
from lz2k import decompress
from ui_hd import ROOT, dds_digest, texture_names


# One source per distinct diffuse map. The Pearl and Dutchman animated sails
# share the same two cutouts. Some scenery names occur at several resolutions.
# Values set the panel count. Skip seams on atlases, netting and the crowned emblem.
SAILS = {
    'frontsail_nxg.ghg': {'sailcloth_diff': 0},
    'blackpearl_frontsail_nxg.ghg': {'blackpearl_frontsail': 7},
    'blackpearl_mainsail_nxg.ghg': {'blackpearl_mainsail': 8},
    'queenanne_frontsail_nxg.ghg': {'queenannefrontsail': 7},
    'queenann_mainsail_nxg.ghg': {'queenannemainsail': 0},
    '1-3pearlvinter_a_nxg.gsc': {'sailgenericup01_diff': 8},
    '1-2tortuga_introa_nxg.gsc': {'ai_sailup01white_diff': 8},
    '1-5islademuerta_intro_nxg.gsc': {'cloth_sail_diff': 0},
    '2-2upriver_c_nxg.gsc': {'rr_sail2': 5, 'rr_tatterdsail': 5},
    '3-3dutchmanescape_c_nxg.gsc': {'ai_sail01_diff': 8, 'ai_sidesail01_diff': 6, 'foresail1csdm_diff': 0},
    '3-4shipwreckcove_a_nxg.gsc': {'ga_sail_01_diff': 0, 'sailgenericup01_diff': 8},
    '3-5maelstrom_a_nxg.gsc': {'ai_sailup01_diff': 8, 'ai_sail01_diff': 8, 'ai_sidesail01_diff': 6},
    '3-5maelstrom_midtro2_nxg.gsc': {'foresail1csdm_up_diff': 0, 'ai_sailup01_diff': 8},
    '3-5maelstrom_d_nxg.gsc': {'sailgenericdown01_diff': 16},
    '4-2queenann_a_nxg.gsc': {'sail01folds_diff': 8},
}


def textures(source):
    path, = (p for p in dat.A if p.endswith('/' + source))
    data, compressed = dat.rd(path)
    if compressed:
        data = decompress(data, dat.A[path][1][2])
    offsets = [m.start() for m in re.finditer(rb'DDS \x7c\0\0\0', data)]
    wanted = SAILS[source].copy()
    for offset, name in zip(offsets, texture_names(data, offsets)):
        stem = Path(name).stem.lower()
        if stem not in wanted:
            continue
        panels = wanted.pop(stem)
        h, w, _, _, levels = struct.unpack_from('<5I', data, offset + 12)
        fmt = data[offset+84:offset+88].decode('ascii')
        if (fmt not in ('DXT1', 'DXT5') or max(w, h) > 2048 or min(w, h) < 64
                or levels != max(w, h).bit_length() or w & (w-1) or h & (h-1)):
            raise ValueError(f'Unexpected sail in {source}: {name}')
        stride = 8 if fmt == 'DXT1' else 16
        size = 128 + stride * sum(max(1, w >> (i+2)) * max(1, h >> (i+2)) for i in range(levels))
        raw = data[offset:offset+size]
        if len(raw) != size:
            raise ValueError(f'Truncated sail: {name}')
        yield stem, panels, raw
    if wanted:
        raise ValueError(f'Missing sails in {source}: {sorted(wanted)}')


def canvas(raw, panels):
    rgba = np.array(Image.open(io.BytesIO(raw)))
    h, w = rgba.shape[:2]
    alpha = rgba[:, :, 3]
    rgb = rgba[:, :, :3].copy()
    # Extend opaque color through the cutout before interpolating. Otherwise
    # the transparent black of BC1 darkens every thread bordering a tear.
    if alpha.min() == 0:
        _, labels = cv2.distanceTransformWithLabels((alpha < 128).astype(np.uint8),
                                                    cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        rgb[alpha < 128] = rgb[alpha >= 128][labels[alpha < 128] - 1]
    color = cv2.resize(rgb, (2*w, 2*h), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    mask = cv2.resize(alpha, (2*w, 2*h), interpolation=cv2.INTER_NEAREST)

    # Alternating warp and weft, slightly uneven thread tension. Keep the
    # repeat continuous across the borders of tiled and furled canvas.
    x = np.arange(2*w, dtype=np.float32)[None, :] + .5
    y = np.arange(2*h, dtype=np.float32)[:, None] + .5
    tau = 2*np.pi
    warp = x * (tau/4) + .38*np.sin(y * (tau/64)) + .23*np.sin(x * (tau/32))
    weft = y * (tau/4) + .35*np.sin(x * (tau/128)) + .28*np.sin(y * (tau/32))
    detail = 4*(np.cos(warp) + np.cos(weft)) + 7*np.sin(.5*warp)*np.sin(.5*weft)
    rng = np.random.default_rng(82)
    detail += 2*rng.standard_normal(detail.shape, dtype=np.float32)

    if panels:
        # A folded join with two staggered rows of short stitches.
        pitch = 2*w / panels
        seam = (x + .5*pitch) % pitch - .5*pitch
        stitch = np.sin(y * (tau/8) + np.sign(seam)*1.5)
        detail -= 23*np.exp(-.32*seam**2)
        detail += (7 + 20*stitch)*np.exp(-.8*(np.abs(seam)-3)**2)
    if alpha.min() == 0:
        # Pick out loose fibers on the cloth side of the tear only. No
        # dilation of the silhouette, even at the rigging attachment points.
        distance = cv2.distanceTransform((mask >= 128).astype(np.uint8), cv2.DIST_L2, 3)
        fringe = np.clip(1 - distance/9, 0, 1)
        detail += fringe*(9 + 12*np.sin(warp) + 12*np.cos(weft))

    # Modulate all channels together, with less contrast on dark fabric.
    color += detail[:, :, None] * np.clip(color.mean(axis=2, keepdims=True)/100, .45, 1)
    result = np.clip(np.rint(color), 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack((result, mask))), alpha


def preserve_alpha(alpha, blocks):
    """Soften BC3 edges without moving any sample across half opacity."""
    h, w = alpha.shape
    smooth = cv2.resize(alpha, (2*w, 2*h), interpolation=cv2.INTER_LINEAR)
    inside = cv2.resize(alpha, (2*w, 2*h), interpolation=cv2.INTER_NEAREST) >= 128
    # Fixed BC3 endpoints 255, 0 give eight steps, with 128 exactly
    # between steps 3 and 4. Generic encoders can fill single-pixel holes.
    steps = np.rint(smooth * np.float32(7/255)).astype(np.uint8)
    steps = np.where(inside, np.maximum(steps, 4), np.minimum(steps, 3))
    indices = np.array([1, 7, 6, 5, 4, 3, 2, 0], np.uint8)[steps]
    # The first 64 bits of each 4x4 block hold the endpoints followed
    # by sixteen three-bit indices. Leave the color half untouched.
    dst = np.frombuffer(blocks, '<u8').reshape(h//2, w//2, 2)[:, :, 0]
    dst[:] = 0xff
    for y in range(4):
        for x in range(4):
            dst |= indices[y::4, x::4].astype(np.uint64) << (16 + 3*(4*y + x))


def encode(raw, panels):
    """Add the woven level above the game's entire original mip chain."""
    h, w, _, _, levels = struct.unpack_from('<5I', raw, 12)
    fmt = raw[84:88].decode('ascii')
    stream = io.BytesIO()
    image, alpha = canvas(raw, panels)
    image.save(stream, format='DDS', pixel_format=fmt)
    blocks = bytearray(stream.getvalue()[128:])
    if len(blocks) != w*h*(2 if fmt == 'DXT1' else 4):
        raise ValueError('Unexpected compressed sail size')
    if fmt == 'DXT5':
        preserve_alpha(alpha, blocks)
    header = bytearray(raw[:128])
    struct.pack_into('<5I', header, 12, 2*h, 2*w, len(blocks), 0, levels+1)
    return header + blocks + raw[128:]


def build(dest):
    dest.mkdir(parents=True, exist_ok=True)
    index = {}
    for source in SAILS:
        print(source, flush=True)
        for stem, panels, raw in textures(source):
            h, w = struct.unpack_from('<II', raw, 12)
            fmt = raw[84:88].decode('ascii')
            sha = dds_digest(raw, 0, w, h, fmt)
            if sha in index:
                raise ValueError(f'Duplicate sail: {stem}')
            file = f'sail-{stem}-{sha[:8]}.dds'
            (dest / file).write_bytes(encode(raw, panels))
            index[sha] = f'{w} {h} {fmt} {sha} {file}\n'
    tmp = dest / 'sails.tmp'
    tmp.write_text(''.join(sorted(index.values())), encoding='ascii')
    tmp.replace(dest / 'sails.txt')
    print(f'{len(index)} sail textures in {dest}')


if __name__ == '__main__':
    build(ROOT / 'build/ui')
