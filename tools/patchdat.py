"""Builds PATCH.DAT, an archive the game reads before its GAME*.DAT: patchdat.py <out.dat> <archive path>=<file> ...

The game looks for upd:\\PATCH.DAT, then PATCH0.DAT, PATCH1.DAT... (0x45e030); the mod maps upd:\\ to remaster\\.
Format of the GAME*.DAT index (version -4), as tools/dat.py reads it:
  header: u32 offset of the index, u32 size of the index
  index:  i32 -4, u32 n, n entries (u32 offset >> 8, packed size, size, flags: offset & 0xff in the top byte, 2 = LZ2K)
          u32 m, m nodes (i16 last child or -entry, i16 previous sibling, i32 name offset), u32 size of the names, names
          n hashes, sorted, two u32 0
Entry i is the file of hash i. The hash (0x472400): FNV-1a with 0x199933 as multiplier, of the path in upper case with
backslashes, characters signed. Files are stored, not compressed.
"""
import struct, sys


def path_hash(path):
    h = 0x811c9dc5
    for c in path.upper().replace('/', '\\').encode('latin1'):
        if c > 127: c -= 256
        h = ((h ^ (c & 0xffffffff)) * 0x199933) & 0xffffffff
    return h


def read(data):
    """{archive path: bytes} of a PATCH.DAT (stored files only, as build writes them), for a patch made on top of an
    existing one."""
    o, z = struct.unpack_from('<II', data, 0)
    t = data[o:o + z]
    n = struct.unpack_from('<I', t, 4)[0]; q = 8
    entries = [struct.unpack_from('<4I', t, q + i * 16) for i in range(n)]; q += 16 * n
    m = struct.unpack_from('<I', t, q)[0]; q += 4; r = q + m * 8 + 4
    parent, full, out = {}, '', {}
    for i in range(m):
        nx, pv, no = struct.unpack_from('<hhi', t, q + i * 8)
        nm = t[r + no:t.index(b'\0', r + no)].decode('latin1') if no >= 0 else ''
        if pv: full = parent[pv]
        parent[i] = full
        if nx > 0: full += nm + '/' if nm else ''
        else:
            a, size, u, flags = entries[-nx]
            if size != u: raise ValueError('compressed file in a PATCH.DAT')
            at = (a << 8) + (flags >> 24)
            out[full + nm] = data[at:at + size]
    return out


def build(files):
    """files: {archive path: bytes}. Returns the archive."""
    order = sorted(files, key=path_hash)
    hashes = [path_hash(p) for p in order]
    if len(set(hashes)) != len(hashes): raise ValueError('two paths share a hash')
    data = bytearray(8); entries = []
    for p in order:
        while len(data) % 16: data.append(0)
        at = len(data); data += files[p]
        entries.append((at >> 8, len(files[p]), len(files[p]), (at & 0xff) << 24))
    # Name tree: a directory's first child follows it, the others point to their previous sibling.
    names = bytearray(b'\0'); nodes = [[0, 0, 0]]; last = {0: 0}; index = {(): 0}
    def name(s):
        at = len(names); names.extend(s.encode('latin1') + b'\0'); return at
    def add(parent, nx, s):
        nodes.append([nx, last.get(parent, 0), name(s)]); i = len(nodes) - 1
        last[parent] = i
        return i
    for e, p in enumerate(order):
        parts = p.lower().replace('\\', '/').split('/'); parent = 0
        for k in range(1, len(parts)):
            key = tuple(parts[:k])
            if key not in index: index[key] = add(parent, 0, parts[k - 1])
            parent = index[key]
        add(parent, -e, parts[-1])
    for parent, child in last.items(): nodes[parent][0] = child  # files keep -entry, directories point to their last child
    t = struct.pack('<iI', -4, len(entries)) + b''.join(struct.pack('<4I', *e) for e in entries)
    t += struct.pack('<I', len(nodes)) + b''.join(struct.pack('<hhi', *n) for n in nodes)
    t += struct.pack('<I', len(names)) + names
    t += struct.pack('<%dI' % len(hashes), *hashes) + struct.pack('<2I', 0, 0)
    while len(data) % 16: data.append(0)
    struct.pack_into('<II', data, 0, len(data), len(t))
    return bytes(data + t)


if __name__ == '__main__':
    import guard; guard.limit()
    out, pairs = sys.argv[1], sys.argv[2:]
    files = {}
    for a in pairs:
        p, f = a.split('=', 1); files[p] = open(f, 'rb').read()
    open(out, 'wb').write(build(files))
    print(out, len(files), 'files')
