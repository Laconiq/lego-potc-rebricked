"""Before / after image for the README and the release notes, from a pair taken by tools/ab.sh.

    python -B tools/showcase.py <capture> <output> [--split 0.5] [--crop x0 y0 x1 y1]

Reads captures/<capture>_0.jpg (original) and _1.jpg (Rebricked), and writes media/<output>.jpg: one image 1280 pixels
wide, in the capture's proportions, the original on the left of the cut and Rebricked on the right, a white line between
them, a tag in each bottom corner. The camera may have moved a little while ab.sh waited for the exposure: the Rebricked
image is shifted onto the original first, then both are cropped to what they share. --split places the cut (0 to 1, from
the left); --crop keeps only part of the image (fractions of its width and height), to zoom in on the interface.

Take the pair with the interface hidden: "nohud" in remaster/cmd.txt (tools/dev.sh cmd nohud), "hud on" to show it again.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W = 1280
DARK, GOLD = (20, 20, 24, 200), (226, 170, 40, 235)


def edges(im, w):
    """Outlines of a reduced copy: the two modes differ in color and light, not in shape."""
    g = im.convert('L').resize((w, round(im.height * w / im.width)), Image.BILINEAR)
    a = np.asarray(g.filter(ImageFilter.FIND_EDGES), np.float32)
    a -= a.mean()
    return a * np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))


def offset(a, b):
    """(dx, dy) in pixels of a such that b shifted by it lands on a: phase correlation."""
    w = 640
    ea, eb = edges(a, w), edges(b, w)
    f = np.fft.fft2(ea) * np.conj(np.fft.fft2(eb))
    r = np.fft.ifft2(f / (np.abs(f) + 1e-6)).real
    y, x = np.unravel_index(np.argmax(r), r.shape)
    if y > r.shape[0] // 2: y -= r.shape[0]
    if x > r.shape[1] // 2: x -= r.shape[1]
    k = a.width / w
    return round(x * k), round(y * k)


def shared(a, b, part, align=True):
    """Both images cropped to their common area, in the capture's proportions, then to the requested part."""
    dx, dy = offset(a, b) if align else (0, 0)
    w, h = a.width - abs(dx), a.height - abs(dy)
    ax, ay = max(dx, 0), max(dy, 0)  # common area in a; in b it starts at (ax - dx, ay - dy)
    k = a.width / a.height
    cw, ch = min(w, round(h * k)), min(h, round(w / k))
    ax, ay = ax + (w - cw) // 2, ay + (h - ch) // 2
    x0, y0, x1, y1 = part
    ax, ay, cw, ch = ax + round(x0 * cw), ay + round(y0 * ch), round((x1 - x0) * cw), round((y1 - y0) * ch)
    H = round(W * ch / cw)
    crop = lambda im, x, y: im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS)
    return crop(a, ax, ay), crop(b, ax - dx, ay - dy), (dx, dy)


def tag(img, text, xy, fill, ink, anchor):
    font = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', 30)
    font.set_variation_by_name('Bold')
    d = ImageDraw.Draw(img, 'RGBA')
    x0, y0, x1, y1 = d.textbbox(xy, text, font=font, anchor=anchor)
    d.rounded_rectangle((x0 - 16, y0 - 9, x1 + 16, y1 + 9), 8, fill=fill)
    d.text(xy, text, font=font, fill=ink, anchor=anchor)


def split(before, after, place):
    W, H = before.size
    cut = round(W * min(max(place, .1), .9))
    img = after.copy()
    img.paste(before.crop((0, 0, cut, H)), (0, 0))
    ImageDraw.Draw(img).rectangle((cut - 2, 0, cut + 1, H), fill=(245, 245, 245))
    tag(img, 'ORIGINAL', (40, H - 30), DARK, (235, 235, 235), 'lb')
    tag(img, 'REBRICKED', (W - 40, H - 30), GOLD, (20, 16, 8), 'rb')
    return img


def side(before, after):
    """The same view twice, for a detail that a cut would show on one side only."""
    W, H = before.size
    img = Image.new('RGB', (W * 2 + 4, H), (245, 245, 245))
    img.paste(before, (0, 0))
    img.paste(after, (W + 4, 0))
    tag(img, 'ORIGINAL', (40, H - 30), DARK, (235, 235, 235), 'lb')
    tag(img, 'REBRICKED', (W * 2 - 36, H - 30), GOLD, (20, 16, 8), 'rb')
    return img


def wide(narrow, broad):
    """Rebricked in 16:9 above the same view in 21:9, at the same height: what the wide screen adds on both sides."""
    W, H = 1280, round(1280 * broad.height / broad.width)
    w = round(H * narrow.width / narrow.height)
    img = Image.new('RGB', (W, H * 2 + 4), DARK[:3])
    img.paste(narrow.resize((w, H), Image.LANCZOS), ((W - w) // 2, 0))
    img.paste(broad.resize((W, H), Image.LANCZOS), (0, H + 4))
    tag(img, '16:9', ((W - w) // 2 + 40, H - 30), DARK, (235, 235, 235), 'lb')
    tag(img, '21:9', (40, H * 2 - 26), GOLD, (20, 16, 8), 'lb')
    return img


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('capture'); p.add_argument('output'); p.add_argument('--split', type=float, default=.5)
    p.add_argument('--crop', type=float, nargs=4, default=(0, 0, 1, 1), metavar=('X0', 'Y0', 'X1', 'Y1'))
    o = p.parse_args()
    src = [Image.open(ROOT / 'captures' / f'{o.capture}_{i}.jpg').convert('RGB') for i in (0, 1)]
    before, after, (dx, dy) = shared(*src, o.crop)
    img = split(before, after, o.split)
    out = ROOT / 'media' / f'{o.output}.jpg'
    out.parent.mkdir(exist_ok=True)
    img.save(out, quality=84, optimize=True, progressive=True)
    print(f'{out.relative_to(ROOT).as_posix()}: shift {dx:+d} {dy:+d} px, {out.stat().st_size // 1024} KB')


if __name__ == '__main__':
    main()
