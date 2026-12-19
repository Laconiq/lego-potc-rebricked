"""Build the E3 plates and E4 icon from the approved drawing code, without studio captures."""
import os
from functools import lru_cache
import subprocess

import numpy as np
from PIL import Image
import ui_hd

ROOT = ui_hd.ROOT
ART = ROOT / 'build/teague/art'
OUT = ART / 'lineup'
ICON = 'portraits-teague_brethren.png'


@lru_cache(maxsize=1)
def render():
    """The base patch needs only the drawing code and the 128 px DDS."""
    OUT.mkdir(parents=True, exist_ok=True)
    for script in ('teague', 'teague_costume', 'teague_portrait'):
        subprocess.run(['node', f'tools/{script}.cjs'], check=True, cwd=ROOT,
                       env=dict(os.environ, TEAGUE_ART=str(ART)))
    with Image.open(OUT / 'master.png') as art:
        pixels = np.array(art.convert('RGBA').resize((128, 128), Image.Resampling.BOX))
        # Fill the transparent RGB before block compression to avoid a dark rim.
        # At very low alpha, unpremultiplication can turn a brown glint pure red.
        ui_hd.extend_color(pixels[:, :, :3], pixels[:, :, 3] < 16)
        native = Image.fromarray(pixels)
        native.save(OUT / 'portrait.dds', 'DDS', pixel_format='DXT5')
    return ART


def entry():
    dds = (render() / 'lineup/portrait.dds').read_bytes()
    return dict(file=ICON, name='teague_brethren', group='Portraits', format='DXT5',
                source='stuff/icons/teague_brethren_nxg.tex', w=128, h=128, offset=0, empty=False,
                sha256=ui_hd.dds_digest(dds, 0, 128, 128, 'DXT5'))


def paint():
    previous = ui_hd.OUT
    try:
        ui_hd.OUT = ART / 'ui'
        (ui_hd.OUT / 'original').mkdir(parents=True, exist_ok=True)
        upscale(entry())
    finally:
        ui_hd.OUT = previous


def upscale(item):
    with Image.open(OUT / 'portrait.dds') as image:
        image.save(ui_hd.OUT / 'original' / ICON)
    ui_hd.upscale([item], ui_hd.MODEL, 0)
    # Keep the original hard silhouette around the brim and individual quills.
    with Image.open(ui_hd.OUT / ui_hd.MODEL / ICON) as hd, Image.open(OUT / 'master.png') as art:
        # Recover fine print colours softened by DXT on the grey moustache and eye highlights.
        detail = art.convert('RGBA').resize(hd.size, Image.Resampling.BOX)
        hd = Image.blend(hd, detail, .30)
        hd.putalpha(detail.getchannel('A'))
        hd.save(OUT / 'portrait.png')


if __name__ == '__main__':
    paint()
