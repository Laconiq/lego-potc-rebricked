"""Builds the seamless harbor's PATCH.DAT: seamless_patch.py <out PATCH.DAT>. Reads the game's archives (tools/dat.py).

Hub_A's level becomes the whole harbor (docs/seamless-harbor.md):
- levels/levels.txt: Hub_A and Hub_A_Freeplay get `no_background_levels`, so the game stops loading the zone behind a door
  in its second world: B and C are already in A's level, and loading C twice crashes the game;
- hub_a_tech.led: B's and C's scenes, their tech scenes and their ground (the *_tech_terr scene, whose .dno is the ground
  collision) are declared next to A's own, so the game loads them with A;
- hub_c_tech_terr.dno and hub_c_nxg.gsc: C's ground at the gate from A, a slab 17 cm above A's floor that the player
  could not climb, becomes a slope between the pillars, in the collision and in the drawing;
- the three *_tech_terr.dno: each zone's ground loses its rough copy of the neighbors, and B's its invisible walls
  outside B;
- hub_a_tech_cam_nxg.gsc and hub_a_tech.txt: the camera rails ("socks") of B and C join A's, numbered from 21 and 41,
  with their settings, since the game keeps one camera scene per level;
- B is lowered by 0.14 (B_LIFT): it was built 0.12-0.16 higher than A and C. Here its ground collision and camera
  rails; its drawing in the mod (src/seamless.h, lift);
- hub_a_tech.giz: B's and C's gizmos (obstacles, breakables, ledges, ladders, pickups, spell-its, doors...) join A's;
  the doors between the three zones (and their Freeplay twins) are moved 1000 units away, so walking through the gate
  or the path no longer loads another level. B's and C's doors to the rest of the game (Hub_D...) stay;
- hub_a/tech/legosets.txt: the prefab sets and critters B and C load, so their gizmos can be built.
- hub_a_tech.txt also gets B's `Cannon` lines and C's `Spyglass` line, and spellitcontrollers.txt the gold brick
  prices of B's and C's builds.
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


def meshes(dno):
    """Every collision mesh of a *_tech_terr.dno: [(offset of the vertices, vertices, tree nodes, faces, leaves)].

    Ground collision, big-endian. A mesh is five u32 counts (vertices, tree nodes, faces, leaves, surface types), then:
    - the vertices (x y z floats, sorted by x);
    - the faces: four u16 vertex indices and a u16 of flags (a triangle repeats an index);
    - the leaves, 32 bytes each: min x y z, u32 number of faces, max x y z, u32 first face. They cover every face once;
    - per face, two u16 (top bit set; not understood), then per face a u8, its surface type;
    - the tree, 11 bytes a node, 2 * leaves - 1 of them: two floats along the node's axis, a u16 and a u8 axis
      (0 x, 1 y, 2 z; 3 for a leaf, whose u16 is its number and whose floats are 0).
    A file holds one mesh per entity it names: Hub_B's has TERRAIN and TERRAIN_WALL (125 invisible walls)."""
    out, o = [], 0x30
    while o < len(dno) - 20:
        nv, nn, nf, nl, _ = struct.unpack_from('>5I', dno, o)
        at = o + 20
        end = at + nv * 12 + nf * 10 + nl * 32 + nf * 5 + nn * 11
        if not (2 < nv < 100000 and 0 < nf < 100000 and 0 < nl <= nf and nn == 2 * nl - 1 and end <= len(dno)):
            o += 1; continue
        faces, leaves = at + nv * 12, at + nv * 12 + nf * 10
        first = 0
        for i in range(nl):  # the leaves list the faces in order
            n, start = struct.unpack_from('>I', dno, leaves + i * 32 + 12)[0], struct.unpack_from('>I', dno, leaves + i * 32 + 28)[0]
            if start != first: break
            first += n
        if first != nf or max(max(struct.unpack_from('>4H', dno, faces + i * 10)) for i in range(nf)) >= nv:
            o += 1; continue
        out.append((at, nv, nn, nf, nl))
        o = end
    if not out: raise ValueError('no ground found')
    return out


def ground(dno):
    """(offset of the vertices, vertex count) of the first mesh of a *_tech_terr.dno (see meshes)."""
    return meshes(dno)[0][:2]


# B was built 0.12 (near A's pier) to 0.16 (at the cut) higher than A and C (tools/ground_offset.py): B goes down by 0.14.
B_LIFT = -0.14


def lift_ground(dno, dy):
    """The ground collision moved by dy: in every mesh, its vertices, its leaves' boxes and the tree nodes split along y."""
    b = bytearray(dno)

    def add(o):
        struct.pack_into('>f', b, o, struct.unpack_from('>f', b, o)[0] + dy)

    for at, nv, nn, nf, nl in meshes(dno):
        for i in range(nv): add(at + i * 12 + 4)
        leaves = at + nv * 12 + nf * 10
        for i in range(nl):
            add(leaves + i * 32 + 4); add(leaves + i * 32 + 20)  # y of the min corner, y of the max corner
        tree = leaves + nl * 32 + nf * 5
        for i in range(nn):
            if b[tree + i * 11 + 10] == 1:
                add(tree + i * 11); add(tree + i * 11 + 4)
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


# C's ground at the gate is a slab at y 0.607 whose rim comes down to 0.52 over 5 cm (a 45 degree kerb the player
# cannot climb), in front of C's own copy of A's bridge at 0.50. A's bridge deck is at 0.44 and A's floor behind the gate
# at 0.42: in the merged level the slab was a 17 cm step floating over A's floor. Between the pillars the slab becomes
# a slope: from A's floor at the pillars' west face up to the slab's own height, 0.58 further.
C_SLOPE = (3.24, 0.41, 3.82, 0.607, -4.10, -3.36)  # x and y at the foot, x and y at the top, z from, z to


def slope(x, y, z):
    """The height of a point of C's slab at the gate from A: no higher than the slope."""
    x0, y0, x1, y1, z0, z1 = C_SLOPE
    if not (z0 <= z <= z1 and x0 - 0.1 <= x <= x1 and 0.45 <= y <= y1 + 0.01): return y
    return min(y, y0 + (y1 - y0) * max(0.0, x - x0) / (x1 - x0))


def slope_ground(dno):
    """C's ground collision with the slope at the gate (see C_SLOPE)."""
    b = bytearray(dno)
    for at, nv, _, _, _ in meshes(dno):
        for i in range(nv):
            x, y, z = struct.unpack_from('>3f', b, at + i * 12)
            struct.pack_into('>f', b, at + i * 12 + 4, slope(x, y, z))
    return bytes(b)


def slope_scene(gsc):
    """C's scene with the slope at the gate (see C_SLOPE). A NU20 scene keeps each vertex position as three big-endian
    floats, at any byte alignment, and twice: in a position-only list (12 bytes a vertex) and in the vertex buffer that
    is drawn (56 bytes a vertex for the ground). Both are found by value: every float triple that is a point of the slab."""
    import numpy as np
    x0, y0, x1, y1, z0, z1 = C_SLOPE
    b = bytearray(gsc)
    count = 0
    for off in range(4):
        a = np.frombuffer(gsc, dtype='>f4', offset=off, count=(len(gsc) - off) // 4)
        x, y, z = a[:-2], a[1:-1], a[2:]
        for i in np.nonzero((x >= x0 - 0.1) & (x <= x1) & (y >= 0.45) & (y <= y1 + 0.01) & (z >= z0) & (z <= z1))[0]:
            new = slope(float(x[i]), float(y[i]), float(z[i]))
            if new != float(y[i]):
                struct.pack_into('>f', b, off + int(i) * 4 + 4, new); count += 1
    if count < 40: raise ValueError(f'only {count} slab vertices found in the scene')
    return bytes(b)


# The gate between A and C: the pillars are at x 3.24 to 3.46, the passage between them from z -4.06 to -3.47.
C_GATE = (3.2, 3.45, -4.07, -3.46)


def west_of_gate(x, z):
    """C's own copy of A's bridge, west of the gate: its deck is at 0.50 with bumps up to 0.59 where A's is flat at 0.44.
    Left under the player, he climbs on it and stops against its edges. Everything up to the foot of the slope goes, and beside
    the passage everything up to the pillars' east faces."""
    x0, x1, z0, z1 = C_GATE
    return x <= x0 or (x <= x1 and not z0 <= z <= z1)


# Where each zone is drawn in the merged level (src/seamless.h, areas): a*x + b*z + c >= 0 for every plane of the zone.
B_AREA = [(-1, 0, -13.5), (8.5, 27.5, 8.5 * 13 + 27.5 * 7.8)]
C_AREA = [(1, 0, -3.4)]


def in_area(planes, x, z, margin=0.0):
    return all(a * x + b * z + c >= margin * (a * a + b * b) ** 0.5 for a, b, c in planes)


def cut_ground(dno, drop, walls=None, faces=None):
    """The ground collision without the faces whose vertices all satisfy drop(x, z), in every mesh of the file: each
    takes the vertex indices of the mesh's lowest face (deep under the sea, far from that face's leaf), so the counts,
    the vertex order, the leaves and the tree stay as they are. A face reduced to a point instead (four times the same index) is a wall: the
    player could not walk through where it was.

    Each zone holds a rough copy of its neighbors' ground, made to be seen from afar; in the original game a neighbor
    loaded as background level is drawn but adds no collision. In the merged level all three grounds are loaded, so
    the player would walk on A's copy of C's hill or on B's copy of A's plaza.

    walls: the test for the meshes after the first (Hub_B's TERRAIN_WALL). B's invisible walls also fence a corridor
    along A's pier, up to the gate of C: one of them, from (-1.34, -4.61) to (3.66, -3.60), cut the bridge to C in two.
    They have no reason to keep a margin: a wall that stands wholly outside its zone goes.

    faces: one more test for the first mesh, on a face's points [(x, y, z)] (see reaching)."""
    b = bytearray(dno)
    cut = 0
    for m, (at, n, _, nf, _) in enumerate(meshes(dno)):
        v = [struct.unpack_from('>3f', b, at + i * 12) for i in range(n)]
        quads = [struct.unpack_from('>4H', b, at + n * 12 + i * 10) for i in range(nf)]
        test = walls if m and walls else drop
        gone = [all(test(v[k][0], v[k][2]) for k in q) or bool(faces and not m and faces([v[k] for k in q])) for q in quads]
        kept = [q for q, g in zip(quads, gone) if not g] or quads
        deep = min(kept if any(max(v[k][1] for k in q) < -1 for q in kept) else quads, key=lambda q: max(v[k][1] for k in q))
        for i, q in enumerate(quads):
            if q != deep and gone[i]:
                struct.pack_into('>4H', b, at + n * 12 + i * 10, *deep); cut += 1
    return bytes(b), cut


def reaching(area, start, deep=0.3):
    """Test for A's ground: a face that starts at a gate (no point more than start before the area) and reaches deep
    into the neighbor's area. Behind each gate A has a flat floor at y 0.43 as wide as the neighbor's zone (seen through
    the gate in the original) and two invisible walls that funnel the player to the door: in the merged level the
    player in B or C would walk on that floor over the beach and stop against those walls. The gate's pillars and the
    small faces at their feet stay. A's faces beyond z 20 are another place and stay too. "Before the area" is measured
    on the area's first plane, the gate's: behind B's gate the stand-in runs on south of B's shore, rising like B's road
    0.13 above B's real ground."""
    return lambda points: (all(in_area(area[:1], x, z, -start) and z < 20 for x, _, z in points)
                           and any(in_area(area, x, z, deep) for x, _, z in points))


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
    """base's tech.txt with the sock_start blocks of others = [(txt, number offset)] added, renumbered, and their
    single-line settings that base lacks: B's `Cannon "<instance>"` (without it a CANNON1_ switch is not built), C's
    `Spyglass ...`, the `AIMessage` lines. The `area_split_settings` blocks stay A's: they are named, and all `default`."""
    nl = b'\r\n' if b'\r\n' in base_txt else b'\n'
    have = {line.strip() for line in base_txt.splitlines()}
    first, out = b'', base_txt.rstrip(b'\r\n')
    for txt, add in others:
        loose = re.sub(rb'(sock_start.*?sock_end|area_split_settings_start.*?area_split_settings_end)', b'', txt, flags=re.S)
        for line in loose.splitlines():
            if line.strip() and line.strip() not in have:
                have.add(line.strip()); first += line.strip() + nl
        for m in re.finditer(rb'sock_start\s+(\d+)(.*?)sock_end', txt, re.S):
            out += nl + b'sock_start %02d' % (int(m.group(1)) + add) + m.group(2).rstrip(b'\r\n') + nl + b'sock_end'
    return first + out + nl


def merge_lines(name):
    """A's text file tech/<name> with the lines of B's and C's that it lacks, in their order."""
    out, seen = [], set()
    for z in 'abc':
        for line in dat.load(f'levels/hub/hub_{z}/tech/{name}').decode('latin1').splitlines():
            key = line.split('//')[0].strip().lower()
            if key and key not in seen:
                seen.add(key); out.append(line.rstrip())
    return ('\r\n'.join(out) + '\r\n').encode('latin1')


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
    """[(name, header bytes, count, templates bytes)], instance records bytes (without the zero byte that ends the list)."""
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
    # A record ends with 10 bytes, then a u32 size and that many bytes (the first four: the type's version). After the
    # last record one zero byte ends the list: left inside a merged list, it hides every record after it.
    records = giz[o + 4:]
    last = giz_instances(records)[-1]
    size = struct.unpack_from('<I', records, last[5] + 12 + 10)[0]
    if last[5] + 12 + 10 + 4 + size + 1 != len(records) or records[-1]: raise ValueError('instance list: no end byte')
    return out, records[:-1]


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
    return out + struct.pack('<I', 0) + b''.join(r for t in order for r in groups[t]) + b'\0', renamed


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


def build_files():
    """{archive path: content} of every file the patch replaces."""
    return {
        'levels/levels.txt': levels_txt(dat.load('levels/levels.txt')),
        'levels/hub/hub_a/tech/hub_a_tech.led': led.add_scenes(dat.load('levels/hub/hub_a/tech/hub_a_tech.led'), scenes()),
        'levels/hub/hub_a/tech/hub_a_tech_cam_nxg.gsc': merge_cams(dat.load('levels/hub/hub_a/tech/hub_a_tech_cam_nxg.gsc'), [
            (lift_cam(dat.load('levels/hub/hub_b/tech/hub_b_tech_cam_nxg.gsc'), B_LIFT), 20), (dat.load('levels/hub/hub_c/tech/hub_c_tech_cam_nxg.gsc'), 40)]),
        'levels/hub/hub_a/tech/hub_a_tech.txt': merge_socks(dat.load('levels/hub/hub_a/tech/hub_a_tech.txt'), [
            (dat.load('levels/hub/hub_b/tech/hub_b_tech.txt'), 20), (dat.load('levels/hub/hub_c/tech/hub_c_tech.txt'), 40)]),
        'levels/hub/hub_a/tech/hub_a_tech_terr.dno': cut_ground(dat.load('levels/hub/hub_a/tech/hub_a_tech_terr.dno'),
            lambda x, z: in_area(B_AREA, x, z, GROUND_MARGIN) or in_area(C_AREA, x, z, GROUND_MARGIN),
            faces=lambda p: reaching(B_AREA, 0.7)(p) or reaching(C_AREA, 0.2)(p))[0],
        'levels/hub/hub_b/tech/hub_b_tech_terr.dno': lift_ground(cut_ground(dat.load('levels/hub/hub_b/tech/hub_b_tech_terr.dno'),
            lambda x, z: not in_area(B_AREA, x, z, -GROUND_MARGIN), walls=lambda x, z: not in_area(B_AREA, x, z))[0], B_LIFT),
        'levels/hub/hub_c/tech/hub_c_tech_terr.dno': cut_ground(slope_ground(dat.load('levels/hub/hub_c/tech/hub_c_tech_terr.dno')),
            lambda x, z: not in_area(C_AREA, x, z, -GROUND_MARGIN) or west_of_gate(x, z))[0],
        'levels/hub/hub_c/hub_c_nxg.gsc': slope_scene(dat.load('levels/hub/hub_c/hub_c_nxg.gsc')),
        'levels/hub/hub_a/tech/hub_a_tech.giz': gizmos(),
        'levels/hub/hub_a/tech/legosets.txt': legosets(),
        'levels/hub/hub_a/tech/spellitcontrollers.txt': merge_lines('spellitcontrollers.txt'),
    }


def build():
    return patchdat.build(build_files())


if __name__ == '__main__':
    guard.limit()
    data = build()
    open(sys.argv[1], 'wb').write(data)
    print(sys.argv[1], len(data), 'bytes')
