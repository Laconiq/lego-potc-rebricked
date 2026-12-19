"""sheet.py <out.jpg> <a.jpg> <b.jpg> ...: the images side by side, two thirds size, for comparing."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "re")]
import guard; guard.limit()
from PIL import Image
ims = [Image.open(p).convert('RGB') for p in sys.argv[2:]]
w, h = ims[0].size; w2, h2 = w * 2 // 3, h * 2 // 3
out = Image.new('RGB', (w2 * len(ims) + 4 * (len(ims) - 1), h2), 'white')
for i, im in enumerate(ims): out.paste(im.resize((w2, h2), Image.LANCZOS), (i * (w2 + 4), 0))
out.save(sys.argv[1], quality=88)
