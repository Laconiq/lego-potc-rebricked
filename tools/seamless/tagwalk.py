"""tagwalk.py x z [x z...]: walks there (tools/walkto.py), lets the companion come, presses Y and says whether player 1
took over another character ("tag"), or not (inside a NoTagArea, docs/seamless-harbor.md). Walk, do not teleport:
after game.py tp the player can be stuck under the pier and the companion far away."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "re")]
import guard; guard.limit()
import struct, subprocess, time
import live
def slots(): return [live.u32(0xf772f0 + 4 * i) for i in range(2)]
def pos(p): return struct.unpack('<3f', live.read(p + 0x24, 12))
subprocess.run([sys.executable, os.path.join(ROOT, 'tools/walkto.py'), '-q'] + sys.argv[1:])
time.sleep(4)
a = slots()
subprocess.run([sys.executable, os.path.join(ROOT, 'tools/game.py'), 'press', 'y', '4'], capture_output=True)
time.sleep(3)
b = slots()
me, other = pos(a[0]), pos(a[1])
d = ((me[0] - other[0]) ** 2 + (me[2] - other[2]) ** 2) ** .5
print(f'{"tag" if a[0] != b[0] else "NO-TAG"} at {me[0]:.2f} {me[1]:.2f} {me[2]:.2f}, companion {d:.1f} away')
