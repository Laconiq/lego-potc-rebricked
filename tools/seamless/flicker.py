"""flicker.py <out.jpg> <frames...>: pixels that switch and come back (A, B, A) over consecutive frames, in red on the
first one. Frames from "seam film <n>" (remaster/shots/film_*.png) with a still camera: water sparkle shows as noise,
a flickering seam as a line."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "re")]
import guard; guard.limit()
import numpy as np
from PIL import Image
f = [np.asarray(Image.open(p).convert('RGB')).astype(int) for p in sys.argv[2:]]
hits = np.zeros(f[0].shape[:2])
for a, b, c in zip(f, f[1:], f[2:]):
    hits += (np.abs(a - b).sum(2) > 60) & (np.abs(a - c).sum(2) < 20)
img = f[0].copy(); m = hits >= 2; img[m] = [255, 0, 0]
Image.fromarray(img.astype('uint8')).save(sys.argv[1], quality=90)
print('flickering pixels', int(m.sum()))
