"""crowd.py [radius]: characters alive (objects with the player's vtable, found in the game's writable memory), how many
within radius of player 1 (default 12) and in total. Compare a spot merged and in the original zone (orig.sh)."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "re")]
import guard; guard.limit()
import ctypes, math, struct
import live
class MBI(ctypes.Structure):
    _fields_ = [('Base', ctypes.c_void_p), ('AllocBase', ctypes.c_void_p), ('AllocProt', ctypes.c_ulong), ('Size', ctypes.c_size_t),
                ('State', ctypes.c_ulong), ('Protect', ctypes.c_ulong), ('Type', ctypes.c_ulong)]
k32 = live.k32; h = live.opened()
k32.VirtualQueryEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
p0 = live.u32(0xf772f0); vt = live.u32(p0); me = struct.unpack('<3f', live.read(p0 + 0x24, 12))
radius = float(sys.argv[1]) if len(sys.argv) > 1 else 12
found, a, m = [], 0x10000, MBI()
while a < 0x7fff0000 and k32.VirtualQueryEx(h, a, ctypes.byref(m), ctypes.sizeof(m)):
    base, size = m.Base or 0, m.Size
    if m.State == 0x1000 and m.Protect in (0x04, 0x40) and size < 256 << 20:
        try: b = live.read(base, size)
        except Exception: b = b''
        key = struct.pack('<I', vt); i = b.find(key)
        while i >= 0:
            if i % 4 == 0 and i + 0x30 <= len(b):
                x, y, z = struct.unpack_from('<3f', b, i + 0x24)
                if all(abs(v) < 500 for v in (x, y, z)) and (x, y, z) != (0, 0, 0): found.append((base + i, x, y, z))
            i = b.find(key, i + 1)
    a = base + size
print('alive', len(found), 'within %g' % radius, sum(1 for f in found if math.dist(f[1:], me) < radius))
