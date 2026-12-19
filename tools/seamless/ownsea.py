"""One sea for the merged harbor: a mesh of our own in place of the three scenes' sea sheets (#159, prototype).

Reads the sea sheets dumped by "seam seadump" (remaster/shots/sea_100_*.bin, sea_101_*.bin, sea_102_*.bin: the big
sheet of each scene, stride 32, no world translation) and writes remaster/ownsea.bin, in their vertex format: the
triangles of each sheet that touch its own zone (the cuts of src/seamless.h), plus those of another sheet that fill a
hole of the zone's own sheet. Every vertex takes A's wave coordinates, tint and opacity: B's and C's sheets have their
own wave scale and C a stronger tint. The sheets' edges, and A's fade on its southern beach, are kept as modelled: a
regular grid cannot follow them and showed a dark band over the wet sand. Overlapping triangles at the cuts are the
same water with the same values, so they draw the same pixels.
"seam ownsea 1" draws the file at A's sea draw, with A's shader and constants, and skips B's and C's sheets.

It also writes remaster/ownfloor.bin, one sea floor for the whole harbor (see floor() below; needs
"seam seadump 779016e45dcd82d3" first), drawn by "seam ownbed 1".

    python tools/seamless/ownsea.py [GAME] [floor depth, default -0.80]
"""
import glob, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import guard; guard.limit()
import numpy as np

def load(p):
    b = open(p, 'rb').read(); n, st = struct.unpack_from('<II', b, 0); v = np.frombuffer(b[8:8 + n * st], np.uint8).reshape(n, st)
    o = 8 + n * st; ni, isz = struct.unpack_from('<II', b, o)
    idx = np.frombuffer(b[o + 8:o + 8 + ni * isz], '<u2' if isz == 2 else '<u4').astype(np.int64)
    return st, v, idx

def sheet(shots, level):  # the scene's big sheet: stride 32, the most triangles
    best = None
    for p in glob.glob(os.path.join(shots, 'sea_%d_*.bin' % level)):
        st, v, idx = load(p)
        if st == 32 and (best is None or len(idx) > len(best[2])): best = (st, v, idx)
    if best is None: sys.exit('no sheet of level %d in %s: run "seam seadump" first' % (level, shots))
    v = best[1]; pos = v[:, :12].copy().view('<f4').reshape(-1, 3)
    return pos, v, best[2].reshape(-1, 3)

def locate(sh, px, pz):
    """For each point, (triangle, barycentrics) of the sheet triangle that holds it, or -1."""
    pos, _, tri = sh; n = len(px); hit = np.full(n, -1); bary = np.zeros((n, 3))
    a, b, c = pos[tri[:, 0]][:, [0, 2]], pos[tri[:, 1]][:, [0, 2]], pos[tri[:, 2]][:, [0, 2]]
    for t in range(len(tri)):
        lo = np.minimum(np.minimum(a[t], b[t]), c[t]) - 1e-4; hi = np.maximum(np.maximum(a[t], b[t]), c[t]) + 1e-4
        m = (hit < 0) & (px >= lo[0]) & (px <= hi[0]) & (pz >= lo[1]) & (pz <= hi[1])
        if not m.any(): continue
        (ax, az), (bx, bz), (cx, cz) = a[t], b[t], c[t]; d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
        if abs(d) < 1e-12: continue
        i = np.nonzero(m)[0]; l1 = ((bz - cz) * (px[i] - cx) + (cx - bx) * (pz[i] - cz)) / d
        l2 = ((cz - az) * (px[i] - cx) + (ax - cx) * (pz[i] - cz)) / d; l3 = 1 - l1 - l2
        ok = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6); i = i[ok]
        hit[i] = t; bary[i] = np.c_[l1[ok], l2[ok], l3[ok]]
    return hit, bary

def zone_of(x, z):  # 0 A, 1 B, 2 C: B west of x -13.5 and north of its shore, C east of its sea's line
    b = (-x - 13.5 >= 0) & (8.5 * x + 27.5 * z + 8.5 * 13 + 27.5 * 7.8 >= 0)
    return np.where(b, 1, np.where(13.8 * x + 3.9 * z - 32.1 >= 0, 2, 0))

def main():
    game = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('GAME', 'S:/Git/lego-potc-seamless-game')
    shots = os.path.join(game, 'remaster', 'shots')
    sheets = [sheet(shots, 100), sheet(shots, 101), sheet(shots, 102)]
    A = sheets[0]
    # A's wave coordinates, measured on its sheet: u = 0.06858 x + 1.11714, v = -0.06858 z + 7.19199
    uv = A[1][:, 24:32].copy().view('<f2').astype(np.float64).reshape(-1, 4); M = np.c_[A[0][:, 0], A[0][:, 2], np.ones(len(A[0]))]
    cu = np.linalg.lstsq(M, uv[:, 0], rcond=None)[0]; cv = np.linalg.lstsq(M, uv[:, 1], rcond=None)[0]
    out, tris, kept = [], [], []
    for k, (pos, raw, tri) in enumerate(sheets):
        p = pos[tri]; px, pz = p[:, :, 0], p[:, :, 2]  # triangles x corners
        mid = p.mean(1); pts = [(mid[:, 0], mid[:, 2])] + [(px[:, i], pz[:, i]) for i in range(3)]
        own = np.zeros(len(tri), bool); fill = np.zeros(len(tri), bool)
        for x, z in pts:
            zn = zone_of(x, z); own |= zn == k
            for j in range(3):  # in zone j, where j's own sheet has no water
                if j != k: fill |= (zn == j) & (locate(sheets[j], x, z)[0] < 0)
        keep = own | fill; kept.append((k, own.sum(), (fill & ~own).sum()))
        v = raw.copy(); n = len(v)
        u = cu[0] * pos[:, 0] + cu[1] * pos[:, 2] + cu[2]; w = cv[0] * pos[:, 0] + cv[1] * pos[:, 2] + cv[2]
        v[:, 24:32] = np.c_[u, w, u, w].astype('<f2').view(np.uint8).reshape(n, 8)
        if k:  # A's tint and opacity (B's are A's already; C's are 127 and 254)
            v[:, 19] = np.where(v[:, 19] == 127, 95, v[:, 19]); v[:, 15] = np.where(v[:, 15] == 254, 190, v[:, 15])
        base = sum(len(o) for o in out); out.append(v); tris.append(tri[keep] + base)
    vb = np.concatenate(out); ib = np.concatenate(tris)
    path = os.path.join(game, 'remaster', 'ownsea.bin')
    with open(path, 'wb') as f:
        f.write(struct.pack('<II', len(vb), 32)); f.write(vb.tobytes())
        f.write(struct.pack('<II', ib.size, 2)); f.write(ib.astype('<u2').tobytes())
    print('%s: %d vertices, %d triangles; per sheet (own, hole fill): %s' % (path, len(vb), len(ib), kept))

def floor(game, shots, depth=-0.80, south=-1.25):
    """remaster/ownfloor.bin: a sea floor under the whole harbor in the vertex format and look of C's shelf (shader
    779016e45dcd82d3, stride 40: the sand with its light pattern around the fort, flat at y -0.76). Flat at y -0.80,
    just under that shelf, over x -45..45 and z -16..45, then sloping down to -3 over 25 units so it fades into the
    open sea. Normal, colours, tangent and the light-map texel are those of the shelf's open water; the sand
    coordinates follow the plane fitted on it."""
    best = None
    for p in glob.glob(os.path.join(shots, 'sea_102_*.bin')):
        st, v, idx = load(p)
        if st == 40 and len(v) == 377: best = v
    if best is None: sys.exit('no dump of C\'s shelf: run "seam seadump 779016e45dcd82d3" first')
    v = best; pos = v[:, :12].copy().view('<f4').reshape(-1, 3); uv = v[:, 24:32].copy().view('<f2').astype(np.float64).reshape(-1, 4)
    flat = np.abs(pos[:, 1] + 0.76) < 0.03
    M = np.c_[pos[flat, 0], pos[flat, 2], np.ones(flat.sum())]
    cu = np.linalg.lstsq(M, uv[flat, 0], rcond=None)[0]; cv = np.linalg.lstsq(M, uv[flat, 1], rcond=None)[0]
    pick = lambda a, b: np.median(v[flat][:, a:b], axis=0).round().astype(np.uint8)
    xs = np.arange(-70, 70.5, 1.0); zs = np.arange(-16, 70.5, 1.0)
    gx, gz = np.meshgrid(xs, zs, indexing='ij'); x, z = gx.ravel(), gz.ravel(); n = len(x)
    out_ = np.maximum(np.maximum(np.abs(x) - 45, z - 45), 0)
    # deeper toward the southern beaches (z -5 to -8): A's floor rises there to the shore, and the drop toward it is
    # what draws the foam; at -0.80 all the way the foam was thin
    y = depth + np.clip((z + 5) / 3, -1, 0) * (south - depth) * -1 - np.minimum(out_ / 25, 1) * 2.2
    o = np.zeros((n, 40), np.uint8)
    o[:, 0:12] = np.c_[x, y, z].astype('<f4').view(np.uint8).reshape(n, 12)
    o[:, 12:16] = [127, 254, 127, 254]; o[:, 16:20] = pick(16, 20); o[:, 20:24] = [253, 127, 127, 255]
    u = cu[0] * x + cu[1] * z + cu[2]; w = cv[0] * x + cv[1] * z + cv[2]
    lm = np.median(uv[flat][:, 2:4], axis=0)
    o[:, 24:32] = np.c_[u, w, np.full(n, lm[0]), np.full(n, lm[1])].astype('<f2').view(np.uint8).reshape(n, 8)
    o[:, 32:36] = pick(32, 36); o[:, 36:40] = pick(36, 40)
    W, H = len(xs), len(zs); i, j = np.meshgrid(np.arange(W - 1), np.arange(H - 1), indexing='ij'); i, j = i.ravel(), j.ravel()
    q = [i * H + j, (i + 1) * H + j, (i + 1) * H + j + 1, i * H + j + 1]
    tri = np.concatenate([np.c_[q[0], q[3], q[1]], np.c_[q[1], q[3], q[2]]])
    path = os.path.join(game, 'remaster', 'ownfloor.bin')
    with open(path, 'wb') as f:
        f.write(struct.pack('<II', n, 40)); f.write(o.tobytes())
        f.write(struct.pack('<II', tri.size, 2)); f.write(tri.astype('<u2').tobytes())
    print('%s: %d vertices, %d triangles; sand u %.4f x %+.4f z, v %.4f x %+.4f z; colour %s' % (path, n, len(tri), cu[0], cu[1], cv[0], cv[1], o[0, 16:20].tolist()))

if __name__ == '__main__':
    main()
    floor(sys.argv[1] if len(sys.argv) > 1 else os.environ.get('GAME', 'S:/Git/lego-potc-seamless-game'),
          os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.environ.get('GAME', 'S:/Git/lego-potc-seamless-game'), 'remaster', 'shots'),
          float(sys.argv[2]) if len(sys.argv) > 2 else -0.80)
