"""Level editor files (.led): read their chunks and add scene resources. led.py dump <file.led>

A .led is a tree of chunks: u32 size (the whole chunk), u32 length of the name with its zero, the name, then the
payload. `StreamInfo`, then `Editors` around everything else: type list, class list, then object lists (`OLST`: u16 0,
u16 count, then the objects) of objects (`MOBJ`: 5 bytes, a `PRM` chunk of parameters, an `OLST` of children).

A scene resource (class SceneResource) loads a .gsc into the level: hub_a_tech.led lists `Hub_A_TECH_scene`,
`HUB_A_TECH_TERR_NXG_scene` and `HUB_A_TECH_CAM_NXG_scene` under the `Hub_A_TECH` resource. Its `PRM` holds 2, the
name, the path, then 4 bytes of scene flags; strings are u32 length with the zero, then the text and the zero.
"""
import struct, sys


def chunk(name, payload):
    n = name.encode('latin1') + b'\0'
    return struct.pack('<II', 8 + len(n) + len(payload), len(n)) + n + payload


def string(s):
    s = s.encode('latin1') + b'\0'
    return struct.pack('<I', len(s)) + s


def scene(name, path, flags=0):
    """A SceneResource object with no child: loads path (a .gsc) when the level loads."""
    prm = chunk('PRM', b'\x02' + string(name) + string(path) + struct.pack('<I', flags))
    return chunk('MOBJ', b'\0' * 5 + prm + chunk('OLST', b'\0\0\0\0'))


def chunks(b):
    """(offset, size, name) of every chunk header found: a u32 size, a short name length, a printable name."""
    out = []
    for o in range(0, len(b) - 12):
        size, n = struct.unpack_from('<II', b, o)
        if not 2 <= n <= 32 or size < 8 + n or o + size > len(b): continue
        name = b[o + 8:o + 8 + n]
        if name[-1] != 0 or not all(32 <= c < 127 for c in name[:-1]): continue
        out.append((o, size, name[:-1].decode()))
    return out


def find(b, name, after=0):
    return next(o for o, s, n in chunks(b) if n == 'MOBJ' and o >= after and name.encode() + b'\0' in b[o:o + s][:200])


def insert(b, at, data, count_of=None):
    """Inserts data at offset at, growing every chunk around it; count_of: offset of an OLST whose count goes up by one."""
    b = bytearray(b)
    for o, size, n in chunks(bytes(b)):
        if o < at < o + size: struct.pack_into('<I', b, o, size + len(data))
    if count_of is not None:
        q = count_of + 8 + 5 + 2
        struct.pack_into('<H', b, q, struct.unpack_from('<H', b, q)[0] + 1)
    return bytes(b[:at] + data + b[at:])


def add_scenes(b, scenes):
    """Adds SceneResource objects next to the tech scene of a level's tech .led: scenes = [(name, path), ...]."""
    first = find(b, 'HUB_A_TECH_TERR_NXG_scene') if b'HUB_A_TECH_TERR_NXG_scene' in b else None
    if first is None: raise ValueError('no ground scene to add after')
    olst = max(o for o, s, n in chunks(b) if n == 'OLST' and o < first < o + s)
    for name, path in scenes:
        b = insert(b, first, scene(name, path), count_of=olst)
    return b


if __name__ == '__main__':
    import guard; guard.limit()
    b = open(sys.argv[2], 'rb').read()
    if sys.argv[1] == 'dump':
        for o, s, n in chunks(b): print(hex(o), hex(s), n)
