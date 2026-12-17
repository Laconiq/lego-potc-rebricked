"""Read-only access to the GAME*.DAT archives: dat.py ls <regex> | cat <path> | grep <regex> [path regex]"""
import sys, struct, re, pathlib, hashlib, os, tempfile, zlib
from lz2k import decompress
CACHE = pathlib.Path(__file__).resolve().parents[1] / 'extracted/cache'
CACHE_CAP = 8 * 2**30  # bytes on disk, the files unused for longest go first
G = next(pathlib.Path('S:/SteamLibrary/steamapps/common').glob('LEGO*Pirates*'))
A = {}
for p in sorted(G.glob('GAME*.DAT')):
    with open(p, 'rb') as f:
        o, z = struct.unpack('<II', f.read(8))
        if o >> 31: o = ((o ^ 0xffffffff) << 8) + 256
        f.seek(o); t = f.read(z)
    n = struct.unpack('<I', t[4:8])[0]; q = 8
    E = [struct.unpack('<4I', t[q+i*16:q+i*16+16]) for i in range(n)]; q += 16*n
    m = struct.unpack('<I', t[q:q+4])[0]; q += 4; r = q+m*8+4; P = {}; full = ''
    for i in range(m):
        nx, pv, no = struct.unpack('<hhi', t[q+i*8:q+i*8+8]); nm = t[r+no:t.index(b'\0', r+no)].decode('latin1') if no >= 0 else ''
        if pv: full = P[pv]
        P[i] = full
        if nx > 0: full += nm+'/' if nm else ''
        else: A[full+nm] = (p, E[-nx])
def rd(k):
    p, (a, z, u, t) = A[k]
    with open(p, 'rb') as f: f.seek((a << 8)+(t >> 24)); return f.read(z), z != u

def load(k):
    """Decompressed content of an archive file, kept in extracted/cache/ for the next runs."""
    p, (a, z, u, t) = A[k]
    if z == u:
        return rd(k)[0]
    s = p.stat()
    key = f'{p}|{s.st_size}|{s.st_mtime_ns}|{(a << 8)+(t >> 24)}|{z}|{u}'
    file = CACHE / (hashlib.sha256(key.encode()).hexdigest() + '.z')
    try:
        data = zlib.decompress(file.read_bytes())
        if len(data) == u:
            os.utime(file)  # last use, for the cap
            return data
    except (OSError, zlib.error):
        pass  # missing, damaged or just removed by another run
    data = decompress(rd(k)[0], u)
    store(file, zlib.compress(data, 1))
    return data

def store(file, packed):
    """Writes one cache file whole or not at all: several sessions can share the folder."""
    CACHE.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=CACHE)
    try:
        with os.fdopen(fd, 'wb') as f: f.write(packed)
        os.replace(temp, file)
    except OSError as e:  # full disk, or file being read by another run: the cache is only a shortcut
        pathlib.Path(temp).unlink(missing_ok=True)
        print(f'Cache not written: {e}', file=sys.stderr)
    trim()

def trim():
    files = []
    for e in os.scandir(CACHE):
        try: s = e.stat()
        except OSError: continue
        files.append((s.st_mtime_ns, s.st_size, e.path))
    total = sum(size for _, size, _ in files)
    for _, size, path in sorted(files):
        if total <= CACHE_CAP: break
        try: os.unlink(path)
        except OSError: continue
        total -= size

if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')
    c, x = sys.argv[1:3]
    if c == 'ls': print('\n'.join(f'{A[k][1][2]:>9} {k} {A[k][0].name}' for k in sorted(A) if re.search(x, k)))
    if c == 'cat': print(rd(x)[0].decode('latin1'))
    if c == 'grep':
        for k in sorted(A):
            if re.search(sys.argv[3] if len(sys.argv) > 3 else r'\.(txt|cfg|scp|lua|csv)$', k):
                b, comp = rd(k)
                if not comp:
                    for i, l in enumerate(b.decode('latin1').splitlines()):
                        if re.search(x, l, re.I): print(f'{k}:{i+1}: {l.strip()[:160]}')
