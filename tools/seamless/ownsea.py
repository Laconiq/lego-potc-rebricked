"""One sea for the merged harbor: a mesh of our own in place of the three scenes' sea sheets (#159, prototype).

Reads the sea sheets dumped by "seam seadump" (remaster/shots/sea_100_*.bin, sea_101_*.bin, sea_102_*.bin: the big
sheet of each scene, stride 32, no world translation) and writes remaster/ownsea.bin, in their vertex format: the
triangles of each sheet that touch its own zone (the cuts of src/seamless.h), plus those of another sheet that fill a
hole of the zone's own sheet. Every vertex takes A's wave coordinates, tint and opacity: B's and C's sheets have their
own wave scale and C a stronger tint. The sheets' edges, and A's fade on its southern beach, are kept as modelled: a
regular grid cannot follow them and showed a dark band over the wet sand. Overlapping triangles at the cuts are the
same water with the same values, so they draw the same pixels.
"seam ownsea 1" draws the file at A's sea draw, with A's shader and constants, and skips B's and C's sheets.

    python tools/seamless/ownsea.py [GAME]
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

if __name__ == '__main__':
    main()
