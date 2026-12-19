"""grid.py <out.jpg> <before prefix> <after prefix> <zone>: the three points of pts.sh for one zone, before | after."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "re")]
import guard; guard.limit()
from PIL import Image
out, b, a, z = sys.argv[1:5]
cap = os.path.join(ROOT, 'captures')
rows = [(Image.open(f'{cap}/{b}_{z}{n}.jpg'), Image.open(f'{cap}/{a}_{z}{n}.jpg')) for n in (1, 2, 3)]
w, h = 640, 347
g = Image.new('RGB', (2 * w + 4, 3 * h + 8), 'white')
for i, (x, y) in enumerate(rows):
    g.paste(x.convert('RGB').resize((w, h)), (0, i * (h + 4))); g.paste(y.convert('RGB').resize((w, h)), (w + 4, i * (h + 4)))
g.save(out, quality=85)
