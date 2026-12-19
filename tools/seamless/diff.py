"""diff.py <out.jpg> <a.jpg> <b.jpg>: a with the pixels that differ from b in red, and their count."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "re")]
import guard; guard.limit()
from PIL import Image, ImageChops
a, b = Image.open(sys.argv[2]).convert('RGB'), Image.open(sys.argv[3]).convert('RGB')
d = ImageChops.difference(a, b).convert('L').point(lambda v: 255 if v > 50 else 0)
m = a.copy(); m.paste((255, 0, 0), mask=d); m.save(sys.argv[1], quality=90)
print(sys.argv[1], 'pixels changed:', d.histogram()[255])
