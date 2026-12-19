"""Teague's tricorne. Coordinates are millimetres from the hat socket, front along -Z."""
import numpy as np
from PIL import Image
import animals

# Colour base and count, shadow base and count, first index, triangles, radial segments.
LODS = [(0, 578, 0, 309, 0, 599, 12), (581, 901, 312, 508, 3600, 995, 18),
        (1485, 1064, 823, 634, 9576, 1251, 24)]


def tricorne(lod, wrap):
    n = LODS[lod][-1]
    a = np.arange(n) * (2 * np.pi / n)
    sn, cs = np.sin(a), np.cos(a)
    fold = (.5 + .5 * np.cos(3 * a + .17)) ** .49
    corner = (1 - fold) ** 1.12
    edge = 95 + 30 * corner
    tilt = -7 * sn + 2 * np.sin(2 * a)
    lip = 23 + 29 * fold + tilt
    dark, walnut = (56, 35, 23), (105, 71, 45)
    leather, piping = (137, 92, 56), (194, 139, 80)
    # Continuous cross-section from the liner around the turned-up, bound edge to the crown.
    profile = [
        (46, 1, dark), (63, -2, dark), (83 + 20 * corner, 2 + tilt * .35, walnut),
        (edge - 2, lip * .48, leather), (edge, lip - 5, walnut),
        (edge + 1, lip - 3, piping), (edge, lip, piping), (edge - 3, lip + 1, leather),
        (edge - 5, lip - 3, dark), (edge - 6, lip * .52 + 2, walnut),
        (81, 11, dark), (80, 13, dark), (79, 25, (97, 52, 31)),
        (78, 27, dark), (72, 45, walnut), (64, 59, leather),
        (55, 66, leather), (38, 69, walnut), (0, 67, walnut)]
    if lod < 2:
        del profile[11]
    if lod == 0:
        # Keep the outer support ring. Without it the liner crosses the lip at 12 segments.
        del profile[15]
    rings = np.array([np.stack([r * sn, y + sn * 0, -r * cs], axis=1) for r, y, _ in profile])
    # At the seam the derivative wraps around. The tip is a fan with one shared centre.
    tangent = np.roll(rings, -1, axis=1) - np.roll(rings, 1, axis=1)
    normals = np.cross(np.gradient(rings, axis=0), tangent)
    normals[-1] = (0, 1, 0)
    normals /= np.linalg.norm(normals, axis=2, keepdims=True)
    verts, faces = [], []
    for j, (_, _, color) in enumerate(profile):
        for i in range(1 if j == len(profile) - 1 else n):
            verts.append((rings[j, i], normals[j, i], color))
            if j == len(profile) - 1:
                continue
            k, l = j * n + i, j * n + (i + 1) % n
            if j == len(profile) - 2:
                faces.append((k, (j + 1) * n, l))
            else:
                faces.extend([(k, k + n, l), (l, k + n, l + n)])
    hair, links = wrap('E', lod == 0 or (lod == 1 and wrap is plumes))
    faces.extend(tuple(len(verts) + v for v in tri) for tri in links)
    return verts + hair, faces


def plumes(_, low):
    """Two barred quills and a short downturned plume on the left of the wearer."""
    verts, faces = [], []
    steps = 4 if low else 10
    for plume, (dx, dy, bow, width) in enumerate([(97, 59, -4, 11), (88, 17, 7, 9), (69, -25, 9, 8)]):
        for j in range(steps + 1):
            t = j / steps
            arch = np.sin(np.pi * t)
            x, y = 16 + dx*t, 43 + dy*t + bow*arch
            z = -94 - 12*arch + 5*t - plume*2
            size = .6 + width * arch**.62
            dark = j % 2 == 1
            color = ((51, 35, 29) if dark else (255, 246, 204)) if plume == 0 else (
                (55, 38, 29) if dark else (224, 215, 187))
            k = len(verts)
            for sign in (-1, 0, 1):
                p = (x - sign*size*.4, y + sign*size, z + abs(sign)*3)
                verts.append((p, (0, .51 + sign*.23, -.82), color if sign else (255, 222, 161)))
            if j:
                for a in (k-3, k-2):
                    for tri in [(a, a+1, a+3), (a+1, a+4, a+3)]:
                        faces.extend([tri, tri[::-1]])
    return verts, faces


def encode(data, wrap, trim=False):
    # Reuse the game's GSC container and material. Replace all three meshes and shadow draws.
    for lod, (base, count, shadow, limit, offset, triangles, _) in enumerate(LODS):
        verts, faces = wrap("E", lod == 0) if trim else tricorne(lod, wrap)
        if len(verts) > limit or len(faces) > triangles:
            raise ValueError('Tricorne exceeds a PC draw range')
        pos = np.array([v[0] for v in verts]) * .001
        norm = np.array([v[1] for v in verts])
        colors = np.array([v[2] for v in verts])
        start = 417 + 20 * base
        stream = np.ndarray((count, 20), 'u1', data, start)
        stream[:] = 0
        stream[:len(verts), :12] = pos.astype('>f4').view('u1')
        stream[:len(verts), 12:15] = np.rint(127 * (norm + 1))
        stream[:, 15] = 255
        stream[:len(verts), 16:19] = colors
        stream[:, 19] = 127
        depth = np.ndarray((limit, 3), '>f4', data, 85750 + shadow * 12)
        depth[:] = 0
        depth[:len(verts)] = pos
        # The spare triangles are collapsed, preserving the existing PC draw spans.
        for j, span in enumerate((count, limit)):
            idx = np.ndarray((triangles, 3), '>u2', data, 51481 + 2 * (offset + j * 3 * triangles))
            idx[:] = span - 1
            idx[:len(faces)] = faces
    return bytes(data)


def print_record(data, plate, folder):
    """Match the new close LOD only. The mask keeps the print off the inner brim and locks."""
    base, count, _, _, offset, triangles, _ = LODS[-1]
    raw = np.ndarray((count, 20), 'u1', data, 417 + base * 20)
    xyz = raw[:, :12].copy().view('>f4').astype('<f4')
    digest = 14695981039346656037
    for byte in np.hstack((xyz.view('u1'), raw[:, [18, 17, 16, 19]])).tobytes():
        digest = ((digest ^ byte) * 1099511628211) & 0xffffffffffffffff
    projection = np.array([[1/256, 0, 0, .5], [0, -1/192, 0, 92/192], [0, 0, -.0038, .5]])
    uv = np.c_[xyz * 1000, np.ones(count)] @ projection.T
    idx = np.ndarray((triangles, 3), '>u2', data, 51481 + 2 * offset)
    folder.mkdir(exist_ok=True, parents=True)
    Image.fromarray(animals.depth_buffer(uv[idx])).save(folder / 'teague-depth.png')
    (folder / 'teague.png').write_bytes(plate.read_bytes())
    params = np.r_[(np.eye(4)[:3] * 1000).ravel(), projection.ravel(), 1]
    key = f'{base} {count} {triangles} {digest:016x} teague '
    return key + ' '.join(f'{v:.9g}' for v in params)


def print_files(data, plate, folder):
    (folder / 'index.txt').write_text(print_record(data, plate, folder) + '\n')
