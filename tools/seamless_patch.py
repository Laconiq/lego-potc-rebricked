"""Builds the seamless harbor's PATCH.DAT: seamless_patch.py <out PATCH.DAT>. Reads the game's archives (tools/dat.py).

Hub_A's level becomes the whole harbor (docs/seamless-harbor.md):
- levels/levels.txt: Hub_A and Hub_A_Freeplay get `no_background_levels`, so the game stops loading the zone behind a door
  in its second world: B and C are already in A's level, and loading C twice crashes the game;
- hub_a_tech.led: B's and C's scenes, their tech scenes and their ground (the *_tech_terr scene, whose .dno is the ground
  collision) are declared next to A's own, so the game loads them with A;
- hub_c_tech_terr.dno: the foot of the 45 degree ramp where C's ground starts, at the gate from A, is moved back so the
  ramp is gentle: the player could not climb it from A's side;
- hub_a_tech_cam_nxg.gsc and hub_a_tech.txt: the camera rails ("socks") of B and C join A's, numbered from 21 and 41,
  with their settings, since the game keeps one camera scene per level;
- B is lowered by 0.14 (B_LIFT): it was built 0.12-0.16 higher than A and C. Here its ground collision and camera
  rails; its drawing in the mod (src/seamless.h, lift);
- hub_a_tech.giz: B's and C's gizmos (obstacles, breakables, ledges, ladders, pickups, spell-its, doors...) join A's;
  the doors between the three zones (and their Freeplay twins) are moved 1000 units away, so walking through the gate
  or the path no longer loads another level. B's and C's doors to the rest of the game (Hub_D...) stay;
- hub_a/tech/legosets.txt: the prefab sets and critters B and C load, so their gizmos can be built.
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


# B was built 0.12 (near A's pier) to 0.16 (at the cut) higher than A and C (tools/ground_offset.py): B goes down by 0.14.
B_LIFT = -0.14


def lift_ground(dno, dy):
    """The ground collision moved by dy: its vertices and the boxes of faces (min and max) after them."""
    b = bytearray(dno)
    at, n = ground(dno)
    nb, nf = struct.unpack_from('>II', b, at - 16)
    for i in range(n):
        struct.pack_into('>f', b, at + i * 12 + 4, struct.unpack_from('>f', b, at + i * 12 + 4)[0] + dy)
    boxes = at + n * 12 + nf * 10
    for i in range(nb):
        for k in (4, 20):  # y of the min corner, y of the max corner
            o = boxes + i * 32 + k
            struct.pack_into('>f', b, o, struct.unpack_from('>f', b, o)[0] + dy)
    return bytes(b)


def lift_cam(gsc, dy):
    """A camera scene with every spline point moved by dy."""
    b = bytearray(gsc)
    _, l, h, end = splines(gsc)
    o = h + 24
    for _ in range(struct.unpack_from('>I', b, h + 20)[0]):
        n = struct.unpack_from('>I', b, o + 4)[0]
        for j in range(n):
            q = o + 8 + j * 12 + 4
            struct.pack_into('>f', b, q, struct.unpack_from('>f', b, q)[0] + dy)
        o += 8 + n * 12
    return bytes(b)


# C's ground meets A's floor (y 0.43) at the gate with a 45 degree ramp (0.52 to 0.60 over 5 cm); its foot moves to x 3.0.
C_RAMP = [((3.239, 0.520, -4.064), (3.0, 0.49, -4.064)), ((3.266, 0.519, -3.606), (3.0, 0.49, -3.606)),
          ((3.309, 0.494, -3.197), (3.0, 0.49, -3.197))]  # the north side of the gate: a second ramp, 0.49 to 0.60 over 12 cm

# Where each zone is drawn in the merged level (src/seamless.h, areas): a*x + b*z + c >= 0 for every plane of the zone.
B_AREA = [(-1, 0, -13.5), (8.5, 27.5, 8.5 * 13 + 27.5 * 7.8)]
C_AREA = [(1, 0, -3.4)]


def in_area(planes, x, z, margin=0.0):
    return all(a * x + b * z + c >= margin for a, b, c in planes)


def cut_ground(dno, drop, dy=0.0):
    """The ground collision without the faces whose vertices all satisfy drop(x, z): each takes the vertex indices of
    the lowest face of the file (deep under the sea, far from that face's box), so the counts, the vertex order and
    the face boxes stay as they are. A face reduced to a point instead (four times the same index) is a wall: the
    player could not walk through where it was.

    Each zone holds a rough copy of its neighbors' ground, made to be seen from afar; in the original game a neighbor
    loaded as background level is drawn but adds no collision. In the merged level all three grounds are loaded, so
    the player would walk on A's copy of C's hill or on B's copy of A's plaza. dy: the zone's lift, as the vertices are
    stored."""
    b = bytearray(dno)
    at, n = ground(dno)
    nf = struct.unpack_from('>I', b, at - 12)[0]
    v = [struct.unpack_from('>3f', b, at + i * 12) for i in range(n)]
    quads = [struct.unpack_from('>4H', b, at + n * 12 + i * 10) for i in range(nf)]
    deep = min(quads, key=lambda q: max(v[k][1] for k in q))
    cut = 0
    for i, q in enumerate(quads):
        if q != deep and all(drop(v[k][0], v[k][2]) for k in q):
            struct.pack_into('>4H', b, at + n * 12 + i * 10, *deep); cut += 1
    return bytes(b), cut


GROUND_MARGIN = 0.5  # a face is cut only when all its vertices are this far into the other zone: the gates keep both


def splines(gsc):
    """(names, [(name, points bytes)], start, end) of a camera scene: its LBTN name table and its HGXT splines.

    Camera scene (big-endian NU20): after `LBTN`, u32 version, u32 size, the zero-terminated names; then u32 1, `HGXT`,
    u32 7, three u32 0, the spline count, and per spline: u32 offset of its name in the table, u32 point count, the
    points (x y z). The file's first u32 is its size minus the 132 bytes of its META trailer."""
    l = gsc.index(b'LBTN')
    size = struct.unpack_from('>I', gsc, l + 8)[0]
    table = gsc[l + 12:l + 12 + size]
    h = gsc.index(b'HGXT', l)
    o = h + 24
    out = []
    for _ in range(struct.unpack_from('>I', gsc, h + 20)[0]):
        name, n = struct.unpack_from('>II', gsc, o)
        out.append((table[name:table.index(b'\0', name)].decode('latin1'), gsc[o + 8:o + 8 + n * 12]))
        o += 8 + n * 12
    return out, l, h, o


def renumber(name, add):
    """Sock_Cam_01 -> Sock_Cam_21 for add 20: a sock's number ends its name."""
    head, _, number = name.rpartition('_')
    return f'{head}_{int(number) + add:02d}'


def merge_cams(base, others):
    """base's camera scene with the splines of others = [(gsc, number offset)] added, renumbered."""
    mine, l, h, end = splines(base)
    every = mine + [(renumber(n, add), pts) for gsc, add in others for n, pts in splines(gsc)[0]]
    names = sorted({n for n, _ in every}, key=lambda n: [n for n, _ in every].index(n))
    table = b'default_string\0'
    at = {}
    for n in names:
        at[n] = len(table)
        table += n.encode('latin1') + b'\0'
    body = b''.join(struct.pack('>II', at[n], len(p) // 12) + p for n, p in every)
    out = (base[:l + 8] + struct.pack('>I', len(table)) + table + base[base.index(b'\0\0\0\x01HGXT', l):h + 20]
           + struct.pack('>I', len(every)) + body + base[end:])
    return struct.pack('>I', struct.unpack_from('>I', base)[0] + len(out) - len(base)) + out[4:]


def merge_socks(base_txt, others):
    """base's tech.txt with the sock_start blocks of others = [(txt, number offset)] added, renumbered."""
    out = base_txt.rstrip(b'\r\n')
    nl = b'\r\n' if b'\r\n' in base_txt else b'\n'
    for txt, add in others:
        for m in re.finditer(rb'sock_start\s+(\d+)(.*?)sock_end', txt, re.S):
            out += nl + b'sock_start %02d' % (int(m.group(1)) + add) + m.group(2).rstrip(b'\r\n') + nl + b'sock_end'
    return out + nl


# Gizmo files (.giz), little-endian: u32 17, u32 0, then sections, then the instance list.
# A section: u32 length of its name, the name (a gizmo type: GizObstacle, Blowup, Ledge, Ladder, GizmoPickup, Door...),
# u32 size, then the payload: a version and a count (u32 and u32, or for GizObstacle, GizSpellIt and GizDig u8 and u16),
# then the templates of that type. The instance list: u32 0, then records up to the end of the file, each: u8 length and
# instance name, u8 length and type, u8 length and template name (both zero-terminated), position x y z, then
# type-specific bytes (whose u32 after a few bytes is the type's version again).
# Settings shared by the whole section, before its records: kept from the base file only.
PREAMBLE = {'GizmoPickup': 28}
# The names the gizmo editor gives (its type in lower case and a number): ledges, for one, name their neighbours with
# them, and the three zones reuse the same ones. A name with capitals points to something else (a scene object, an
# animation, a cutscene) and is kept.
GENERATED = re.compile(rb'([\x02-\x40])((?:ledge|ladder|grapple|teleport|techno|tightrope|tube|door|[a-z]_pup)\d*)\x00')
# Sections whose records give a world position right after a name (u8 length, the name, its zero, then x y z): moved
# with their zone. Not GizSpellIt, whose pieces are placed relative to the build.
PLACED = ('GizObstacle', 'Blowup', 'Ledge', 'Ladder', 'Teleport', 'Techno', 'MiniCut', 'GizmoPickup', 'Door', 'Grapple',
          'Tube', 'TightRope', 'GizDig')
NAMED = re.compile(rb'([\x02-\x40])([A-Za-z_][ -~]*?)\x00', re.S)


def move_placed(body, dy):
    """Moves by dy the y of every position that follows a name in a section's records."""
    b = bytearray(body)
    for m in NAMED.finditer(body):
        if m.group(1)[0] != len(m.group(2)) + 1 or m.end() + 12 > len(b): continue
        x, y, z = struct.unpack_from('<3f', b, m.end())
        world = all(v == 0 or 1e-3 < abs(v) < 200 for v in (x, y, z))  # not bytes that only read as tiny floats
        if world and -5 < y < 20 and (x, y, z) != (0, 0, 0):
            struct.pack_into('<f', b, m.end() + 4, y + dy)
    return bytes(b)


# The order of the instance groups in every harbor zone's .giz.
INSTANCE_TYPES = ('GizObstacle', 'Blowup', 'GizSpellIt', 'ComplexGizmo', 'GizItem', 'GizSwitch', 'GizDig')
INSTANCE = re.compile(rb'([\x02-\x40])([ -~]+?)\x00([\x03-\x14])([A-Za-z]+)\x00([\x02-\x40])([ -~]+?)\x00', re.S)


def giz_sections(giz):
    """[(name, header bytes, count, templates bytes)], instance records bytes."""
    o, out = 8, []
    while True:
        n = struct.unpack_from('<I', giz, o)[0]
        name = giz[o + 4:o + 4 + n]
        if not n or n > 40 or not name.isalpha(): break
        size = struct.unpack_from('<I', giz, o + 4 + n)[0]
        payload = giz[o + 8 + n:o + 8 + n + size]
        if struct.unpack_from('<I', payload)[0] < 256:
            head, count = payload[:8], struct.unpack_from('<I', payload, 4)[0]
        else:
            head, count = payload[:3], struct.unpack_from('<H', payload, 1)[0]
        out.append((name.decode(), head, count, payload[len(head):]))
        o += 8 + n + size
    if struct.unpack_from('<I', giz, o)[0] != 0: raise ValueError('no instance list')
    return out, giz[o + 4:]


def giz_instances(records):
    """Splits the instance list: [(start, end, name, type, template)]."""
    hits, o = [], 0
    for m in INSTANCE.finditer(records):
        if m.start() < o: continue
        if not all(m.group(k)[0] == len(m.group(k + 1)) + 1 for k in (1, 3, 5)): continue
        hits.append((m.start(), m.group(2).decode('latin1'), m.group(4).decode(), m.group(6).decode('latin1'), m.end()))
        o = m.end()
    if not hits or hits[0][0] != 0: raise ValueError('instance list not understood')
    return [(s, hits[i + 1][0] if i + 1 < len(hits) else len(records), n, ty, tp, e) for i, (s, n, ty, tp, e) in enumerate(hits)]


def merge_giz(base, others, skip=('Door',)):
    """base's gizmos with those of others = [(giz, suffix, dy)] added; sections named in skip are not taken from others.

    Templates are appended to the section of their type (a new section is added at the end when base lacks it), without
    the section's preamble (PREAMBLE), their generated names (GENERATED) suffixed so they stay unique.
    Instances are appended, moved by dy, and so are the positions in their PLACED sections; an instance whose name base (or an earlier zone) already has gets the suffix.
    Returns the file and {zone suffix: {old name: new name}} for the logic that names them."""
    sections, records = giz_sections(base)
    sections = [list(s) for s in sections]
    mine = giz_instances(records)
    names = {n for _, _, n, _, _, _ in mine}
    # the game reads instances grouped by type, in its own order of types: an appended group of a type already seen is
    # ignored (B's ComplexGizmo palms and cages were never built), so every type keeps one group
    groups = {}
    for s, e, n, ty, tp, after in mine: groups.setdefault(ty, []).append(records[s:e])
    renamed = {}
    for giz, suffix, dy in others:
        theirs, their_records = giz_sections(giz)
        for name, head, count, body in theirs:
            if name in skip: continue
            if name in PREAMBLE:
                if any(s[0] == name for s in sections) and body[:PREAMBLE[name]] != next(s for s in sections if s[0] == name)[3][:PREAMBLE[name]]:
                    raise ValueError(f'{name}: settings differ between zones')
            body = GENERATED.sub(lambda m: m.group(0) if m.group(1)[0] != len(m.group(2)) + 1 else
                                 bytes([len(m.group(2)) + len(suffix) + 1]) + m.group(2) + suffix.encode() + b'\0', body)
            if name in PREAMBLE and any(s[0] == name for s in sections): body = body[PREAMBLE[name]:]
            if dy and name in PLACED: body = move_placed(body, dy)
            mine = next((s for s in sections if s[0] == name), None)
            if mine is None:
                sections.append([name, head, count, body])
            else:
                if mine[1][:1] != head[:1]: raise ValueError(f'{name}: version {head[:1]} against {mine[1][:1]}')
                mine[2] += count
                mine[3] += body
        moved = renamed.setdefault(suffix, {})
        for s, e, n, ty, tp, after in giz_instances(their_records):
            rec = bytearray(their_records[s:e])
            pos = after - s
            struct.pack_into('<f', rec, pos + 4, struct.unpack_from('<f', rec, pos + 4)[0] + dy)
            if n in names:
                new = n + suffix
                while new in names: new += suffix
                moved[n] = new
                rec = bytearray([len(new) + 1]) + new.encode('latin1') + rec[1 + len(n):]
                n = new
            names.add(n)
            groups.setdefault(ty, []).append(bytes(rec))
    out = base[:8]
    for name, head, count, body in sections:
        head = head[:4] + struct.pack('<I', count) if len(head) == 8 else head[:1] + struct.pack('<H', count)
        payload = head + body
        out += struct.pack('<I', len(name)) + name.encode() + struct.pack('<I', len(payload)) + payload
    order = [t for t in INSTANCE_TYPES if t in groups] + [t for t in groups if t not in INSTANCE_TYPES]
    return out + struct.pack('<I', 0) + b''.join(r for t in order for r in groups[t]), renamed


DOORS = (b'Hub_B', b'Hub_C', b'Hub_B_Freeplay', b'Hub_C_Freeplay')


def close_doors(giz, targets=DOORS):
    """Moves 1000 units away every door whose target is one of targets; returns the new file and what was moved.
    Several doors may lead to the same level (each is closed).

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

    found = []
    for target in targets:
        i = b.find(target + b'\0', start, end)
        if i < 0: raise ValueError(f'no door to {target}')
        while i >= 0:
            # a door's target follows its path; the same name elsewhere (a door's own name) has no path behind it
            points = [i - 14]
            while points[0] - 6 > start and (b[points[0] - 6] != len(points) or any(b[points[0] - 5:points[0]])):
                points.insert(0, points[0] - 16)
                if len(points) > 8: break
            if len(points) <= 8 and points[0] - 6 > start: found.append((target, i, points))
            i = b.find(target + b'\0', i + 1, end)
    if {t for t, _, _ in found} != set(targets): raise ValueError(f'doors not found: {set(targets) - {t for t, _, _ in found}}')
    for target, i, points in found:
        for p in points: away(p)
        first = b.index(b'None\0', i, end) + 5 + 29
        if struct.unpack_from('<f', b, first + 12)[0] != -2.0: raise ValueError(f'unexpected record after {target}')
        n = b[first + 17]
        name = bytes(b[first + 18:first + 17 + n])
        away(first)
        away(first + 18 + n)
        done.append((target.decode(), name.decode(), len(points)))
    return bytes(b), done


def gizmos():
    """A's gizmos with B's and C's: the doors between the three zones closed, B's lowered with its ground."""
    back = (b'Hub_A', b'Hub_A_Freeplay')
    zone = lambda z: dat.load(f'levels/hub/hub_{z}/tech/hub_{z}_tech.giz')
    return merge_giz(close_doors(zone('a'))[0], [(close_doors(zone('b'), back)[0], '_B', B_LIFT),
                                                 (close_doors(zone('c'), back)[0], '_C', 0)], skip=())[0]


def legosets():
    """A's prefab sets (levels\\builder\\*: crates, cages, balance posts, cannons, fire...) and the critter collections,
    with those only B or C load added after A's, in their order: a gizmo whose template is in no loaded set is not built."""
    out, seen = [], set()
    for z in 'abc':
        for line in dat.load(f'levels/hub/hub_{z}/tech/legosets.txt').decode('latin1').splitlines():
            key = line.split('"')[1].lower() if '"' in line else line.strip().lower()
            if line.strip() and key not in seen:
                seen.add(key)
                out.append(line.rstrip())
    return ('\r\n'.join(out) + '\r\n').encode('latin1')


def build():
    files = {
        'levels/levels.txt': levels_txt(dat.load('levels/levels.txt')),
        'levels/hub/hub_a/tech/hub_a_tech.led': led.add_scenes(dat.load('levels/hub/hub_a/tech/hub_a_tech.led'), scenes()),
        'levels/hub/hub_a/tech/hub_a_tech_cam_nxg.gsc': merge_cams(dat.load('levels/hub/hub_a/tech/hub_a_tech_cam_nxg.gsc'), [
            (lift_cam(dat.load('levels/hub/hub_b/tech/hub_b_tech_cam_nxg.gsc'), B_LIFT), 20), (dat.load('levels/hub/hub_c/tech/hub_c_tech_cam_nxg.gsc'), 40)]),
        'levels/hub/hub_a/tech/hub_a_tech.txt': merge_socks(dat.load('levels/hub/hub_a/tech/hub_a_tech.txt'), [
            (dat.load('levels/hub/hub_b/tech/hub_b_tech.txt'), 20), (dat.load('levels/hub/hub_c/tech/hub_c_tech.txt'), 40)]),
        'levels/hub/hub_a/tech/hub_a_tech_terr.dno': cut_ground(dat.load('levels/hub/hub_a/tech/hub_a_tech_terr.dno'),
            lambda x, z: in_area(B_AREA, x, z, GROUND_MARGIN) or in_area(C_AREA, x, z, GROUND_MARGIN))[0],
        'levels/hub/hub_b/tech/hub_b_tech_terr.dno': lift_ground(cut_ground(dat.load('levels/hub/hub_b/tech/hub_b_tech_terr.dno'),
            lambda x, z: not in_area(B_AREA, x, z, -GROUND_MARGIN))[0], B_LIFT),
        'levels/hub/hub_c/tech/hub_c_tech_terr.dno': cut_ground(move_vertices(dat.load('levels/hub/hub_c/tech/hub_c_tech_terr.dno'), C_RAMP),
            lambda x, z: not in_area(C_AREA, x, z, -GROUND_MARGIN))[0],
        'levels/hub/hub_a/tech/hub_a_tech.giz': gizmos(),
        'levels/hub/hub_a/tech/legosets.txt': legosets(),
    }
    return patchdat.build(files)


if __name__ == '__main__':
    guard.limit()
    data = build()
    open(sys.argv[1], 'wb').write(data)
    print(sys.argv[1], len(data), 'bytes')
