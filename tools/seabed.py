"""Static seabed colors and cutouts for the scenery pack."""
import io

import cv2
import numpy as np
from PIL import Image

from ui_hd import extend_color


# Different sizes of the same atlas have different fingerprints. Seaweed is
# scenery, never a wind-animated plant. Leave the shared beach normal alone.
WET = 'lw_plainlightbeachsandwet_diff'
GRASSY = 'lw_seabedgrassy_1k_diff'
STONY = 'lw_seabedstony_1k_diff'
SOURCES = {
    '2-4islacruces_a': (WET, GRASSY, STONY, 'lw_seaweedscreendoor_diff', 'ga_seaweed_diff',
                        'ga_seaweed_02_norm', 'lw_sandyfloorpebbles_diff', 'lw_floorpebbles_norm'),
    '1-1portroyal_c': ('lw_seaweedscreendoor_diff', 'ga_seaweed_diff', 'ga_seaweed_02_diff',
                       'ga_seaweed_02_norm', 'lw_rockseaweed_diff', 'lw_rockseaweed_norm'),
    '4-3whitecap_a': ('ga_seaweed_diff', 'ga_seaweed_02_diff'),
    '4-3whitecap_b': ('ga_seaweed_02_diff',),
    '1-4jacksisland_c': ('ga_seaweed_02_norm',),
    'hub_a': (STONY,),
    '2-1pelegosto_c': (GRASSY,),
}


def prepare(name, raw):
    rgba = np.array(Image.open(io.BytesIO(raw)).convert('RGBA'))
    rgb, alpha = rgba[:, :, :3], rgba[:, :, 3]
    if name in (WET, GRASSY, STONY):
        if alpha.min() != 255:
            raise ValueError(f'Expected opaque ground for {name}')
        rgb = cv2.copyMakeBorder(rgb, 16, 16, 16, 16, cv2.BORDER_WRAP)
    else:
        if alpha.min() != 0 or alpha.max() == 0:
            raise ValueError(f'Expected a cutout for {name}')
        extend_color(rgb, alpha == 0)
    return Image.fromarray(rgb)


def sand_relief(rgb):
    # Shade a periodic height field in texture space. Vary crest direction
    # and strength, fading the ridges over dark stones and vegetation.
    h, w = rgb.shape[:2]
    y, x = np.ogrid[:h, :w]
    u, v = x * (2*np.pi / w), y * (2*np.pi / h)
    bend = 1.6*np.sin(2*u + v) + .8*np.sin(3*u - 2*v) + .36*np.sin(6*u + v)
    phase = 13*v + 2*u + bend
    height = np.sin(phase) + .2*np.sin(2*phase)
    slope = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * (h / (4*np.pi*13))
    strength = .68 + .22*np.cos(u - 2*v) + .1*np.cos(4*u + v)
    sand = np.clip((rgb.mean(axis=2) - 48) / 55, 0, 1)
    grain = np.random.default_rng(85).normal(0, 3, (h, w))
    return sand * (strength * (14*slope + 3*height) + grain)


def finish(name, raw, result):
    with Image.open(io.BytesIO(raw)) as src, Image.open(result) as image:
        w, h = src.size
        ground = name in (WET, GRASSY, STONY)
        pad = 64 if ground else 0
        if image.size != (4*w + 2*pad, 4*h + 2*pad):
            raise ValueError(f'Wrong dimensions for {name}')
        hd = image.convert('RGB').crop((pad, pad, pad + 4*w, pad + 4*h))
        hd = hd.resize((2*w, 2*h), Image.Resampling.LANCZOS)
        if ground:
            # Retain the game's color and broad shading under moving caustics.
            base = np.array(src.convert('RGB').resize(hd.size), dtype=np.float32)
            delta = np.asarray(hd) - base
            base += .74 * np.clip(delta - cv2.GaussianBlur(delta, (0, 0), 3), -32, 32)
            if name in (WET, GRASSY):
                base += sand_relief(base)[:, :, None]
            return Image.fromarray(np.clip(np.rint(base), 0, 255).astype('uint8'))
        # Preserve partial opacity even for the low-contrast screen-door sheet.
        hd.putalpha(src.getchannel('A').resize(hd.size, Image.Resampling.BILINEAR))
        return hd
