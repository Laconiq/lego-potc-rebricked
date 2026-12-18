"""Builds the seamless harbor's PATCH.DAT: seamless_patch.py <out PATCH.DAT>. Reads the game's archives (tools/dat.py).

Hub_A's level becomes the whole harbor (docs/seamless-harbor.md):
- levels/levels.txt: Hub_A and Hub_A_Freeplay get `no_background_levels`, so the game stops loading the zone behind a door
  in its second world: B and C are already in A's level, and loading C twice crashes the game;
- hub_a_tech.led: B's and C's scenes, their tech scenes and their ground (the *_tech_terr scene, whose .dno is the ground
  collision) are declared next to A's own, so the game loads them with A;
- hub_c_tech_terr.dno: the foot of the 45 degree ramp where C's ground starts, at the gate from A, is moved back so the
  ramp is gentle: the player could not climb it from A's side;
- hub_a_tech.giz: the doors to B and C (and their Freeplay twins) are moved 1000 units away, so walking through the
  gate or the path no longer loads another level.
"""
import sys, re, struct
import guard, dat, patchdat, led

ZONES = ('B', 'C')


def scenes():
    out = []
    for z in ZONES:
        h = f'Hub_{z}'
        out += [(f'HUB_{z}_scene', f'levels\\Hub\\{h}\\{h}_nxg.gsc'),
                (f'{h}_TECH_scene', f'levels\\Hub\\{h}\\TECH\\{h}_TECH_nxg.gsc'),
                (f'HUB_{z}_TECH_TERR_NXG_scene', f'Levels\\Hub\\{h}\\Tech\\HUB_{z}_TECH_TERR_nxg.gsc')]
    return out


def levels_txt(t):
    """Adds no_background_levels to the rows of Hub_A and Hub_A_Freeplay."""
    t2, n = re.subn(rb'level_start\s+name HUB\s+dir "Hub\\Hub_A(?:\\Freeplay)?"[^\0]*?level_end', row, t)
    if n != 2: raise ValueError(f'{n} Hub_A rows found in levels.txt, expected 2')
    return t2


def row(m):
    r = m.group(0)
    nl = b'\r\n' if b'\r\n' in r else b'\n'
    return r if b'no_background_levels' in r else r.replace(b'level_end', b'no_background_levels' + nl + b'level_end')


def ground(dno):
    """(offset of the vertices, vertex count) of a *_tech_terr.dno: the first place where five big-endian u32 counts
    (vertices, boxes, faces, ...) are followed by vertices sorted by x and faces whose indices fit.

    Ground collision: big-endian floats; after the counts, the vertices (x y z, sorted by x), then the faces (four u16
    vertex indices and a u16 of flags), then boxes of faces (min x y z + u32, max x y z + u32)."""
    for o in range(0x30, len(dno) - 20):
        nv, nb, nf = struct.unpack_from('>3I', dno, o)
        if not (10 < nv < 100000 and 10 < nf < 100000 and nb < 100000 and o + 20 + nv * 12 + nf * 10 <= len(dno)): continue
        xs = [struct.unpack_from('>f', dno, o + 20 + i * 12)[0] for i in range(0, nv, max(1, nv // 50))]
        if any(not -1e4 < x < 1e4 for x in xs) or xs != sorted(xs): continue
        f = o + 20 + nv * 12
        if max(max(struct.unpack_from('>4H', dno, f + i * 10)) for i in range(nf)) >= nv: continue
        return o + 20, nv
    raise ValueError('no ground found')


def move_vertices(dno, moves, near=0.01):
    """moves = [((x, y, z) as found, (x, y, z) wanted)]: every vertex within near of a found point is moved."""
    b = bytearray(dno)
    at, n = ground(dno)
    for old, new in moves:
        hits = [at + i * 12 for i in range(n)
                if max(abs(a - c) for a, c in zip(struct.unpack_from('>3f', b, at + i * 12), old)) < near]
        if len(hits) != 1: raise ValueError(f'{len(hits)} vertices at {old}')
        struct.pack_into('>3f', b, hits[0], *new)
    return bytes(b)


# C's ground meets A's floor (y 0.43) at the gate with a 45 degree ramp (0.52 to 0.60 over 5 cm); its foot moves to x 3.0.
C_RAMP = [((3.239, 0.520, -4.064), (3.0, 0.49, -4.064)), ((3.266, 0.519, -3.606), (3.0, 0.49, -3.606))]

DOORS = (b'Hub_B', b'Hub_C', b'Hub_B_Freeplay', b'Hub_C_Freeplay')


def close_doors(giz, targets=DOORS):
    """Moves 1000 units away every door whose target is one of targets; returns the new file and what was moved.

    A record of the `Door` section of a .giz, as far as it is understood: 3 floats, 5 bytes of flags, the door's path
    (a u8 count, 5 zero bytes, then each point: x y z as little-endian floats, a u16, and a u16 index of the next point
    except after the last one), the target level's name (zero-terminated), three (level, character) pairs, `None`, 29
    bytes, a first position, -2.0, a u8, the door's name (u8 length with its zero), then the position whose crossing
    starts the level change, and 12 zero bytes. Both positions and the path are moved, along x only."""
    b = bytearray(giz)
    start = b.index(b'\x04\x00\x00\x00Door')
    end = start + 8 + struct.unpack_from('<I', b, start + 8)[0]
    done = []

    def away(o):
        struct.pack_into('<f', b, o, struct.unpack_from('<f', b, o)[0] + 1000)

    for target in targets:
        i = b.index(target + b'\0', start, end)
        points = [i - 14]
        while b[points[0] - 6] != len(points) or any(b[points[0] - 5:points[0]]):
            points.insert(0, points[0] - 16)
            if len(points) > 8: raise ValueError(f'no path found before {target}')
        for p in points: away(p)
        first = b.index(b'None\0', i, end) + 5 + 29
        if struct.unpack_from('<f', b, first + 12)[0] != -2.0: raise ValueError(f'unexpected record after {target}')
        n = b[first + 17]
        name = bytes(b[first + 18:first + 17 + n])
        away(first)
        away(first + 18 + n)
        done.append((target.decode(), name.decode(), len(points)))
    return bytes(b), done


def build():
    files = {
        'levels/levels.txt': levels_txt(dat.load('levels/levels.txt')),
        'levels/hub/hub_a/tech/hub_a_tech.led': led.add_scenes(dat.load('levels/hub/hub_a/tech/hub_a_tech.led'), scenes()),
        'levels/hub/hub_c/tech/hub_c_tech_terr.dno': move_vertices(dat.load('levels/hub/hub_c/tech/hub_c_tech_terr.dno'), C_RAMP),
        'levels/hub/hub_a/tech/hub_a_tech.giz': close_doors(dat.load('levels/hub/hub_a/tech/hub_a_tech.giz'))[0],
    }
    return patchdat.build(files)


if __name__ == '__main__':
    guard.limit()
    data = build()
    open(sys.argv[1], 'wb').write(data)
    print(sys.argv[1], len(data), 'bytes')
