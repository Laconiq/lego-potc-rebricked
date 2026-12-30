"""Builds the seamless harbor's PATCH.DAT: seamless_patch.py <out PATCH.DAT>. Reads the game's archives (tools/dat.py).

Hub_A's level becomes the whole harbor (docs/seamless-harbor.md):
- levels/levels.txt: the six harbor rows get `no_background_levels`, so the game stops loading the zone behind a door
  in its second world: B and C are already in A's level, and loading C twice crashes the game;
- hub_d, hub_sunrise and hub_sunset .giz: their doors to Hub_B lead to Hub_A (retarget_doors);
- hub_a_nite.*: the night level (Hub_A_Freeplay) gets its own copy of the tech files, whose .led loads B's and C's
  night scenes (night_files; levels.txt gives it that common_file);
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
- hub_a_tech.git: B's and C's level logic (what starts hidden, what a build or a switch shows) joins A's;
- hub_a/tech/legosets.txt: the prefab sets and critters B and C load, so their gizmos can be built.
- hub_a_tech.txt also gets B's `Cannon` lines and C's `Spyglass` line, and spellitcontrollers.txt the gold brick
  prices of B's and C's builds.
- hub_a.txt: C's resident characters (shark, fisherman, bottle ships) and B's and C's animset and surface lines;
- hub_a_ai_graph.led: the three walking graphs in one;
- hub_a_ai.led and hub_a/ai/*: B's and C's locators, sets, areas, creatures, links and wanders join A's, their
  colliding names suffixed _B / _C; level.scp gets their rooms and setup actions, party.scp and playercontrol.scp their
  states, and their own scripts are copied (merge_ai).
"""
import sys, re, struct
import guard, dat, patchdat, led

ZONES = ('B', 'C')


NIGHT = 'hub_a_nite'   # the night harbor's own set of tech files: levels.txt, common_file of Hub_A_Freeplay


def scenes(night=False):
    """B's and C's scenes for A's tech .led: main scene (the day's, or the night's from the Freeplay folder), tech
    scene and ground."""
    out = []
    for z in ZONES:
        h = f'Hub_{z}'
        main = (f'{h}_Freeplay_scene', f'levels\\Hub\\{h}\\Freeplay\\{h}_Freeplay_nxg.gsc') if night else \
               (f'HUB_{z}_scene', f'levels\\Hub\\{h}\\{h}_nxg.gsc')
        out += [main, (f'{h}_TECH_scene', f'levels\\Hub\\{h}\\TECH\\{h}_TECH_nxg.gsc'),
                (f'HUB_{z}_TECH_TERR_NXG_scene', f'Levels\\Hub\\{h}\\Tech\\HUB_{z}_TECH_TERR_nxg.gsc')]
    return out


def levels_txt(t):
    """Adds no_background_levels to the rows of Hub_A, Hub_B, Hub_C and their Freeplay (night) twins. Hub_A: its
    neighbors are inside it. Hub_B and Hub_C are no longer reached through a door, only by a save made there before the
    patch: with Hub_A, which now holds their own scenes, as background level, leaving them for Hub_A crashed the game."""
    t2, n = re.subn(rb'level_start\s+name HUB\s+dir "Hub\\Hub_[ABC](?:\\Freeplay)?"[^\0]*?level_end', row, t)
    if n != 6: raise ValueError(f'{n} harbor rows found in levels.txt, expected 6')
    # The day and the night level share their tech files (common_file), and only a tech .led loads scenes: the night
    # level gets its own set, whose .led names the night scenes of B and C (night_files).
    t3, n = re.subn(rb'(dir "Hub\\Hub_A\\Freeplay"\s+file "Hub_A_Freeplay"\s+common_dir "Hub\\Hub_A\\TECH"\s+common_file ")Hub_A_TECH(")',
                    lambda m: m.group(1) + NIGHT.encode() + m.group(2), t2)
    if n != 1: raise ValueError('Hub_A_Freeplay row not found in levels.txt')
    return t3


def night_files(files):
    """The night level's tech files, under the name levels.txt gives it (as long as `hub_a_tech`, so that it can be
    swapped inside a file). The game finds by that name the settings (.dno, .git, .giz, .sfx, .txt, _lighting.led) and
    also the tech scene and the camera scene (<name>_nxg.gsc, <name>_cam_nxg.gsc and their _lr twins), whatever the
    .led says: all are copies, from the patch when it changes them, from the game otherwise. The .led names the copies
    (the same scene loaded under two names would be there twice) and B's and C's night scenes."""
    folder = 'levels/hub/hub_a/tech/'
    out = {}
    for name in ('.dno', '.git', '.giz', '.sfx', '.txt', '_lighting.led', '_nxg.gsc', '_lr.gsc', '_cam_nxg.gsc', '_cam_lr.gsc'):
        path = folder + 'hub_a_tech' + name
        out[folder + NIGHT + name] = files[path] if path in files else dat.load(path)
    night = led.add_scenes(dat.load(folder + 'hub_a_tech.led'), scenes(night=True))
    for old in (b'Hub_A_TECH_nxg.gsc', b'HUB_A_TECH_CAM_nxg.gsc'):
        if night.count(old) != 1: raise ValueError(f'{old} not found once in the tech .led')
        night = night.replace(old, re.sub(b'(?i)_tech', NIGHT[5:].upper().encode(), old))
    out[folder + NIGHT + '.led'] = night
    return out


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


# B's two rooms, far west of its plaza and outside its area: the extras bar and the film room, which its doors
# `DootToExtras` and `DoorToClips` lead into (x0, x1, z0, z1). Their ground and their walkers stay; src/seamless.h
# draws B whole there while a player is inside (rooms).
B_ROOMS = (-80, -41.5, -8, 7)


def in_rooms(x, z):
    x0, x1, z0, z1 = B_ROOMS
    return x0 <= x <= x1 and z0 <= z <= z1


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
    u32 7, the three arrays of `TXGH` (docs/nu20.md: empty in 120 of the 146 camera scenes, one texture in the others),
    the spline count, and per spline: u32 offset of its name in the table, u32 point count, the points (x y z).
    `start` is 20 bytes before the spline count, which is the place of `HGXT` when the three arrays are empty: a
    writer keeps what is before `start + 20` and after `end`. The file's first u32 is its size minus the 132 bytes of
    its META trailer."""
    import nu20
    l = gsc.index(b'LBTN')
    size = struct.unpack_from('>I', gsc, l + 8)[0]
    table = gsc[l + 12:l + 12 + size]
    r = nu20.Reader(gsc, nu20.find_chunk(gsc, 'TXGH', nu20.TXGH_VERSIONS))
    textures = r.chunk('TXGH')
    r.raw(4 * r.u32())
    r.array(lambda: nu20.texture_entry(r, textures))
    r.array(r.u32)
    count_at = r.p
    o = count_at + 4
    out = []
    for _ in range(struct.unpack_from('>I', gsc, count_at)[0]):
        name, n = struct.unpack_from('>II', gsc, o)
        out.append((table[name:table.index(b'\0', name)].decode('latin1'), gsc[o + 8:o + 8 + n * 12]))
        o += 8 + n * 12
    return out, l, count_at - 20, o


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
    """Lifts 1000 units up the trigger of every door whose target is one of targets, so that nobody crosses it; returns
    the new file and what was moved. The door's path and first position stay: a player who still comes from that level
    (a save made in Hub_B or Hub_C before the patch) arrives there.
    Several doors may lead to the same level (each is closed).

    A record of the `Door` section of a .giz, as far as it is understood: 3 floats, 5 bytes of flags, the door's path
    (a u8 count, 5 zero bytes, then each point: x y z as little-endian floats, a u16, and a u16 index of the next point
    except after the last one), the target level's name (zero-terminated), three (level, character) pairs, `None`, 29
    bytes, a first position, -2.0, a u8, the door's name (u8 length with its zero), then the position whose crossing
    starts the level change, and 12 zero bytes."""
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
        first = b.index(b'None\0', i, end) + 5 + 29
        if struct.unpack_from('<f', b, first + 12)[0] != -2.0: raise ValueError(f'unexpected record after {target}')
        n = b[first + 17]
        name = bytes(b[first + 18:first + 17 + n])
        away(first + 18 + n + 4)
        done.append((target.decode(), name.decode(), len(points)))
    return bytes(b), done


def door_list(giz):
    """[(target, door name, first position, trigger position)] of a .giz Door section (see close_doors)."""
    start = giz.index(b'\x04\x00\x00\x00Door')
    end = start + 8 + struct.unpack_from('<I', giz, start + 8)[0]
    out = []
    for m in re.finditer(rb'([A-Za-z0-9_\-]*)\0(?:[^\0]*\0){6}None\0', giz[start:end]):
        first = start + m.end() + 29
        if first + 18 > end or struct.unpack_from('<f', giz, first + 12)[0] != -2.0: continue
        n = giz[first + 17]
        out.append((m.group(1).decode(), giz[first + 18:first + 17 + n].decode('latin1'),
                    struct.unpack_from('<3f', giz, first), struct.unpack_from('<3f', giz, first + 18 + n)))
    return out


def retarget_doors(giz, targets):
    """A .giz whose doors to a level of targets = {old: new} lead to new instead (names of the same length, replaced in
    the Door section only). Hub_D's rooms and the day and night rooms open onto Hub_B: with B inside Hub_A's level, they
    must bring the player back to Hub_A, where B's own door to them is the arrival point."""
    start = giz.index(b'\x04\x00\x00\x00Door')
    end = start + 8 + struct.unpack_from('<I', giz, start + 8)[0]
    section = giz[start:end]
    for old, new in targets.items():
        if len(old) != len(new): raise ValueError('door targets must keep their length')
        if old + b'\0' not in section: raise ValueError(f'no door to {old}')
        section = section.replace(old + b'\0', new + b'\0')
    return giz[:start] + section + giz[end:]


BACK = {b'Hub_B': b'Hub_A', b'Hub_B_Freeplay': b'Hub_A_Freeplay'}


def gizmos():
    """A's gizmos with B's and C's: the doors between the three zones closed, B's lowered with its ground."""
    back = (b'Hub_A', b'Hub_A_Freeplay')
    zone = lambda z: dat.load(f'levels/hub/hub_{z}/tech/hub_{z}_tech.giz')
    return merge_giz(close_doors(zone('a'))[0], [(close_doors(zone('b'), back)[0], '_B', B_LIFT),
                                                 (close_doors(zone('c'), back)[0], '_C', 0)], skip=())


def merge_git(base, others):
    """A's level logic (hub_a_tech.git) with that of others = [(file, {gizmo: new name})].

    The file is text: `GitOptions { }`, then boxes, `FlowBox { }` (BoxID from 0) and `Collapse { }` (the editor's
    groups, BoxID from -1 down), each with `Parent <box> <slot>` and `Child <box>` lines, a `Name`, and for a FlowBox
    its gizmos (`Gizmo { Type "..." Name "..." [StartInvisible] }`), actions and conditions (`SetGizmoVisibility
    "name=..." "TRUE"`, `TurnOnFlowBox "name=<box name>" ...`). A zone's boxes are appended with their numbers moved past
    the ones already there, its gizmos take the names the gizmo merge gave them, and a box name already in use gets the
    zone's suffix, with the `TurnOnFlowBox` lines of that zone that name it."""
    blocks = lambda t: re.findall(r'(?ms)^(\w+) \{\n(.*?)^\}\n', t)
    eol = lambda t: t.replace('\r\n', '\n')
    out = eol(base.decode('latin1'))
    ids = lambda t: [int(i) for i in re.findall(r'(?m)^\tBoxID (-?\d+)', t)]
    boxnames = {n.lower() for n in re.findall(r'(?m)^\tName "([^"]*)"', out)}
    for data, gizmos in others:
        theirs = eol(data.decode('latin1'))
        up, down = max(ids(out)) + 1, min(ids(out))
        move = lambda i: i + up if i >= 0 else i + down
        mine = {n for n in re.findall(r'(?m)^\tName "([^"]*)"', theirs) if n.lower() in boxnames}
        suffix = next(iter(gizmos.values()))[-2:] if gizmos else '_Z'
        for kind, body in blocks(theirs):
            if kind == 'GitOptions': continue
            body = re.sub(r'(?m)^(\tBoxID |\tParent |\tChild )(-?\d+)', lambda m: m.group(1) + str(move(int(m.group(2)))), body)
            body = re.sub(r'(?m)^(\t\tName ")([^"]*)(")', lambda m: m.group(1) + gizmos.get(m.group(2), m.group(2)) + m.group(3), body)
            def named(m):
                if m.group(1) == 'TurnOnFlowBox': return m.group(0) if m.group(2) not in mine else f'{m.group(1)} "name={m.group(2)}{suffix}"'
                return f'{m.group(1)} "name={gizmos.get(m.group(2), m.group(2))}"'
            body = re.sub(r'(\w+) "name=([^"]*)"', named, body)
            body = re.sub(r'(?m)^(\tName ")([^"]*)(")', lambda m: m.group(1) + m.group(2) + (suffix if m.group(2) in mine else '') + m.group(3), body)
            out += '\n' + kind + ' {\n' + body + '}\n'
        boxnames |= {n.lower() for n in re.findall(r'(?m)^\tName "([^"]*)"', out)}
    return out.replace('\n', '\r\n' if b'\r\n' in base else '\n').encode('latin1')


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


AI_NAMED = ('Locator', 'Locator Set', 'Area', 'CreatureAI', 'Wander')


def gate_no_tag(suffix, area):
    """A zone's NoTagArea outside that zone: the game lets no one take over another character inside an area whose name
    has `NoTagArea`, and each zone puts some at its gates, reaching past them into its neighbor (unreachable there in
    the original). Merged, they would land on the pier by the film boards, on B's plaza and on C's hill."""
    if 'notagarea' not in area['Name'].lower(): return False
    x, _, z = area['Position']
    if suffix == '_B': return not in_area(B_AREA, x, z) and not in_rooms(x, z)
    if suffix == '_C': return not in_area(C_AREA, x, z)
    return in_area(B_AREA, x, z) or in_area(C_AREA, x, z)


def merge_ai_led(base, others):
    """A's AI objects (hub_a_ai.led) with those of others = [(file, suffix, dy)]: locators, locator sets, areas,
    creatures, links and wander paths, moved by dy. What points at a locator follows it: a locator's SaveID is its
    place in the list, a set's Indices and a link's FromSaveID and ToSaveID are such places, and so are a creature's
    Locator and Respawn Locator (its Locator Set is a place in the set list). A name that base or an earlier zone
    already has gets the suffix in every class of its zone, since scripts find these objects by name.
    Returns the file and {suffix: {old name: new name}}."""
    out = led.Led(base)
    if 'Area' in [n for n, _ in out.lists]:
        out.objects('Area')[:] = [x for x in out.objects('Area') if not gate_no_tag('', x)]
    used = {x['Name'].lower() for c in AI_NAMED if c in [n for n, _ in out.lists] for x in out.objects(c)}
    renamed = {}
    for data, suffix, dy in others:
        f = led.Led(data)
        for i, c in enumerate(f.classes):   # a class base lacks (CreatureAI) takes the place it has in the zone's file
            if c.name not in [k.name for k in out.classes]: out.classes.insert(i, c)
        mine = {x['Name'].lower() for c in AI_NAMED if c in [n for n, _ in f.lists] for x in f.objects(c)}
        new = renamed.setdefault(suffix, {})
        first = len(out.objects('Locator'))
        first_set = len(out.objects('Locator Set'))

        def named(x):
            if x['Name'].lower() in used & mine:
                new[x['Name']] = x['Name'] + suffix
                x['Name'] += suffix
            return x

        def place(i):
            return i + first if i >= 0 else i

        for name, objs in f.lists:
            for x in objs:
                if name == 'Locator':
                    x['Position'][1] += dy; x['Scale'][13] += dy; x['Rotation'][13] += dy
                    x['SaveID'] += first
                elif name == 'Locator Set':
                    x['Position'][1] += dy
                    x['Indices'] = [place(i) for i in x['Indices']]
                elif name == 'Area':
                    if gate_no_tag(suffix, x): continue
                    x['Position'][1] += dy
                elif name == 'CreatureAI':
                    x['Position'][1] += dy; x['MtxRotation'][13] += dy
                    x['Locator'], x['Respawn Locator'] = place(x['Locator']), place(x['Respawn Locator'])
                    if x['Locator Set'] >= 0: x['Locator Set'] += first_set
                elif name == 'Link':
                    x['FromSaveID'], x['ToSaveID'] = place(x['FromSaveID']), place(x['ToSaveID'])
                    x['Name'] = 'Link_%d_%d' % (x['FromSaveID'], x['ToSaveID'])
                elif name == 'Wander':
                    for q in x['Points']: q['Pos'][1] += dy
                else:
                    raise ValueError('AI class not merged: ' + name)
                out.objects(name).append(named(x) if name in AI_NAMED else x)
        used |= {x.lower() for x in new.values()} | mine
    return out.write(), renamed


def merge_placed(base, others, keep=lambda cname, x: True):
    """A placed-object file of A (hub_a_audio.led, hub_a_lighting.led) with the objects of others = [(file, dy)] that
    keep(class name, object) accepts, moved by dy: their Placeable matrix (sounds, lights), a light's Position and its
    shadow boxes. The classes must store the same fields as A's, or are added when A lacks them."""
    out = led.Led(base)
    for data, dy in others:
        f = led.Led(data)
        for c in f.classes:
            mine = next((k for k in out.classes if k.name == c.name), None)
            if mine is None: out.classes.append(c)
            elif mine.fields != c.fields: raise ValueError('class %s differs from A\'s' % c.name)   # C's Placeable
            # has another offset in its editor data for Attributes, the fields written are the same
        for name, objs in f.lists:
            for x in objs:
                if not keep(name, x): continue
                x['Placeable']['Mtx'][13] += dy
                if 'Position' in x: x['Position'][1] += dy
                for k in x:
                    if k.startswith('Bounding Box') and any(x[k]): x[k][13] += dy
                out.objects(name).append(x)
    return out.write()


def merge_crawlies(base, others):
    """A's level objects (hub_a.led, hub_a_freeplay.led) with the critters of others = [(file, suffix, dy)]: their
    splines and spawners (bats, birds, crabs, fish) and C's placement planes, moved by dy. A spline's knots hold their
    position and both handles in the world twice: as fields and in their PRM chunk (9 floats after its 12-byte header).
    A name that A or an earlier zone already has takes the suffix, and the spawners and splines that name it follow.
    The render object of a spawner is a critter type (0 crab, 27 fish, 30 bird, 33 bat) that all three zones number
    the same; the merged legosets.txt loads each zone's critter collections."""
    out = led.Led(base)
    used = {x['Placeable']['Name'].lower() for n, objs in out.lists for x in objs if 'Placeable' in x}
    for data, suffix, dy in others:
        f = led.Led(data)
        for c in f.classes:
            mine = next((k for k in out.classes if k.name == c.name), None)
            if mine is None: out.classes.append(c)
            elif mine.fields != c.fields: raise ValueError('class %s differs from A\'s' % c.name)
        new = {}
        for name, objs in f.lists:
            for x in objs:
                if 'Placeable' in x and x['Placeable']['Name'].lower() in used:
                    new[x['Placeable']['Name']] = x['Placeable']['Name'] + suffix
        for name, objs in f.lists:
            if name in ('SceneResource', 'SceneNode'): continue   # the zone's scene, A's level loads it already
            for x in objs:
                x['Placeable']['Name'] = new.get(x['Placeable']['Name'], x['Placeable']['Name'])
                x['Placeable']['Mtx'][13] += dy
                for k in ('Crawly Spline Name', 'Obstacle For Specific Spline'):
                    if k in x: x[k] = new.get(x[k], x[k])
                for knot in x.get('Knots', []):
                    for k in ('Pos', 'In', 'Out'): knot[k][1] += dy
                    prm = bytearray(knot['_prm'])
                    for i in (1, 4, 7): struct.pack_into('<f', prm, 12 + 4 * i, struct.unpack_from('<f', prm, 12 + 4 * i)[0] + dy)
                    knot['_prm'] = bytes(prm)
                out.objects(name).append(x)
                used.add(x['Placeable']['Name'].lower())
    return out.write()


def lit_by_b(cname, x):
    """B's lights but its sun: the lamps of its two taverns and the light of each tavern room (a sun kept to the room
    by its shadow box). A's sun lights the harbor, C has only its sun."""
    return cname == 'DeferredLight' and x['Placeable']['Name'] != 'Directional'


def scp_match(t, o):
    """Offset of the brace that closes the one at o."""
    depth = 0
    for i in range(o, len(t)):
        depth += (t[i] == '{') - (t[i] == '}')
        if not depth: return i
    raise ValueError('brace never closed')


def scp_state(t, state):
    """(start, end) of a state of a script, from its `state` line to its closing brace."""
    m = re.search(r'(?im)^[ \t]*state[ \t]+%s[ \t]*(;[^\n]*)?\r?\n' % re.escape(state), t)
    if not m: raise ValueError('no state ' + state)
    return m.start(), scp_match(t, t.index('{', m.end())) + 1


def scp_block(t, state, kind):
    """(start, end) of what is between the braces of a state's `conditions` or `actions`."""
    a, b = scp_state(t, state)
    k = re.compile(r'(?i)\b%s\b\s*\{' % kind).search(t, a, b)
    if not k: raise ValueError('no %s in state %s' % (kind, state))
    return k.end(), scp_match(t, k.end() - 1)


def scp_lines(t, state, kind):
    a, b = scp_block(t, state, kind)
    return [l.strip() for l in t[a:b].splitlines() if l.strip()]


def scp_add(t, state, kind, lines, before=None):
    """The script with lines added to a state's conditions or actions: before the first line that starts with
    `before`, at the top without it."""
    a, b = scp_block(t, state, kind)
    at = a
    if before:
        m = re.compile(r'(?im)^[ \t]*' + re.escape(before)).search(t, a, b)
        if not m: raise ValueError('no line %s in state %s' % (before, state))
        at = m.start()
    else:
        at = t.index('\n', a) + 1 if '\n' in t[a:b] else a
    return t[:at] + ''.join(l + '\r\n' for l in lines) + t[at:]


def scp_rename(t, names):
    for old, new in names.items():
        t = re.sub(r'(?i)(?<![\w#])%s(?!\w)' % re.escape(old), new, t)
    return t


# The gates in the walking graphs. A's graph ends with a side at x -12.95 (B's gate) and 3.24 (C's). B's reaches past
# the gate, to a side at x -12.4 on A's side (shared by its own stand-in of A's pier and by the node that leads into B);
# C's has a side between the pillars, x 3.32 to 3.42 (shared by the node of the passage and the one that leads into C).
# One bridge node between the two sides lets a character go from one graph to the other: the companion follows the
# player through a gate. A first bridge to C's node along the south pillar left the companion against that pillar.
# (A's side, the zone's side as (x, z) pairs before any lift, the direction of the zone along x)
GATE_SIDES = {'b': (((-12.95, -4.48), (-12.95, -3.11)), ((-12.38, -3.33), (-12.45, -4.38)), -1),
              'c': (((3.24, -4.46), (3.24, -3.1)), ((3.32, -4.26), (3.42, -3.25)), 1)}


def graph_sides(g, a, b, first=0, tol=0.06):
    """The sides of a graph's nodes (from node `first` on) that join the points a and b, (x, z), in either order:
    [(node, vertex, vertex)] with the vertices in the node's own order."""
    V, out = g['Vertices'], []
    for n in g['Nodes'][first:]:
        vs = n['V2Verts']
        for i in range(len(vs)):
            p, q = V[vs[i]], V[vs[(i + 1) % len(vs)]]
            if any(abs(u[0] - c[0]) < tol and abs(u[2] - c[1]) < tol and abs(w[0] - d[0]) < tol and abs(w[2] - d[1]) < tol
                   for (u, w) in ((p, q), (q, p)) for (c, d) in ((a, b),)):
                out.append((n, vs[i], vs[(i + 1) % len(vs)]))
    return out


def bridge_gate(g, zone, first):
    """Adds to the merged graph g a node across the gate of zone ('b' or 'c'), whose nodes start at index `first`."""
    (a1, a2), (z1, z2), sense = GATE_SIDES[zone]
    mine = [s for s in graph_sides(g, a1, a2) if g['Nodes'].index(s[0]) < first]
    theirs = graph_sides(g, z1, z2, first)
    assert len(mine) == 1 and theirs, ('gate', zone, len(mine), len(theirs))
    V = g['Vertices']
    middle = lambda n: sum(V[i][0] for i in n['V2Verts']) / len(n['V2Verts'])
    deep = max(theirs, key=lambda s: sense * middle(s[0]))   # the node that leads into the zone, not its stand-in of A
    (na, a, b), (nz, c, d) = mine[0], deep
    corners = [b, a, d, c]  # a convex quad: A's side, then the zone's side, each walked the other way than in its node
    area = sum(V[p][0] * V[q][2] - V[q][0] * V[p][2] for p, q in zip(corners, corners[1:] + corners[:1]))
    mine_area = sum(V[p][0] * V[q][2] - V[q][0] * V[p][2] for p, q in zip(na['V2Verts'], na['V2Verts'][1:] + na['V2Verts'][:1]))
    if (area > 0) != (mine_area > 0): corners = corners[::-1]   # same winding as the game's nodes
    index = len(g['Nodes'])
    edge = lambda p, q, to: {**na['Edges'][0], 'MinIndex': p, 'MaxIndex': q, 'Cost': 0.0, 'Destination Save Index': to,
                             'Flags': 0, 'Min Wall': 1, 'Max Wall': 1, 'Attributes': 0, 'Data': 0}
    side = lambda p, q: next((u, w) for u, w in zip(corners, corners[1:] + corners[:1]) if {u, w} == {p, q})
    node = {**na, 'Vertices Count': 4, 'V2Verts': corners, 'Zones': 1, 'Save Index': index, 'Attributes': 0,
            'NodeGroupName': '', 'Links': [],
            'Edges': [edge(*side(a, b), na['Save Index']), edge(*side(c, d), nz['Save Index'])]}
    na['Edges'].append(edge(a, b, index)); nz['Edges'].append(edge(c, d, index))
    g['Nodes'].append(node)


def drop_nodes(g, gone):
    """The graph g without the nodes whose index is in gone: the others are numbered again, and the edges that led to
    a removed node are dropped. Vertices stay (unused ones cost nothing)."""
    keep = [n for n in g['Nodes'] if n['Save Index'] not in gone]
    new = {n['Save Index']: i for i, n in enumerate(keep)}
    for n in keep:
        n['Edges'] = [e for e in n['Edges'] if e['Destination Save Index'] in new]
        for e in n['Edges']: e['Destination Save Index'] = new[e['Destination Save Index']]
        n['Save Index'] = new[n['Save Index']]
    g['Nodes'] = keep


def merge_ai_graph(base, others, gates=()):
    """A's walking graph (hub_a_ai_graph.led) with those of others = [(file, dy)]. The file holds one ConvexGraph: its
    vertices, and convex nodes that name their corners by vertex index (V2Verts) and their neighbors by node index
    (an edge's Destination Save Index; a node's Save Index is its place in the list, an edge's MinIndex and MaxIndex are
    vertex indices: the side the two nodes share, in the node's own order). A zone's vertices and nodes are appended,
    every index moved by what the graph already holds.

    With gates (the zones of others, 'b' and 'c', in their order), each zone's graph also loses its stand-in of its
    neighbors (a node whose middle lies in another zone's area: A's floor behind each gate, B's and C's copies of A's
    pier), and a bridge node joins the graphs at each gate (bridge_gate). A character that stood on a stand-in was on an
    island of the graph: the companion stopped there for good and no longer followed the player. Walkers of the rooms
    stay in their own area, as in the original."""
    out = led.Led(base)
    g = out.objects('ConvexGraph')[0]
    areas = {'b': B_AREA, 'c': C_AREA}
    ranges = [('a', 0, len(g['Nodes']))]
    for k, (data, dy) in enumerate(others):
        h = led.Led(data).objects('ConvexGraph')[0]
        nv, nn = len(g['Vertices']), len(g['Nodes'])
        g['Vertices'] += [[x, y + dy, z] for x, y, z in h['Vertices']]
        for n in h['Nodes']:
            assert not n['Links'], 'a graph link: indices to move'
            n['V2Verts'] = [i + nv for i in n['V2Verts']]
            n['Save Index'] += nn
            for e in n['Edges']:
                e['MinIndex'] += nv; e['MaxIndex'] += nv; e['Destination Save Index'] += nn
            g['Nodes'].append(n)
        if k < len(gates): ranges.append((gates[k], nn, len(g['Nodes'])))
    if gates:
        V = g['Vertices']
        def stand_in(zone, n):
            x = sum(V[i][0] for i in n['V2Verts']) / len(n['V2Verts']); z = sum(V[i][2] for i in n['V2Verts']) / len(n['V2Verts'])
            if zone == 'a': return any(in_area(areas[o], x, z) for o in gates)
            return not in_area(areas[zone], x, z) and not (zone == 'b' and in_rooms(x, z))
        ends = set()   # the nodes the bridges join stay, even when their middle is a little on the other side
        for zone, first, last in ranges[1:]:
            (a1, a2), (z1, z2), sense = GATE_SIDES[zone]
            ends |= {n['Save Index'] for n, _, _ in graph_sides(g, a1, a2) if n['Save Index'] < ranges[0][2]}
            theirs = [t for t in graph_sides(g, z1, z2, first) if t[0]['Save Index'] < last]
            mid = lambda n: sum(V[i][0] for i in n['V2Verts']) / len(n['V2Verts'])
            ends.add(max(theirs, key=lambda t: sense * mid(t[0]))[0]['Save Index'])
        gone = {n['Save Index'] for zone, first, last in ranges for n in g['Nodes'][first:last]
                if n['Save Index'] not in ends and stand_in(zone, n)}
        firsts = [first - sum(1 for i in gone if i < first) for _, first, _ in ranges[1:]]
        drop_nodes(g, gone)
        for zone, first in zip(gates, firsts): bridge_gate(g, zone, first)
    g['Vertices Count'] = len(g['Vertices'])
    return out.write()


def merge_ai(night=False, zones=(('b', '_B', B_LIFT), ('c', '_C', 0))):
    """A's characters and animals with those of B and C: {archive path: content}.

    - hub_a_ai.led: their locators, sets, areas, creatures, links and wander paths (merge_ai_led);
    - ai/level.scp: what their own level script does at start (Base, SetupCharacters) and the rooms it gives the
      `ModHubCharacters` module (CreateRooms), which spawns the walkers of each place;
    - ai/<name>.scp and ai/script.txt: the scripts only they have. A script of the game's common folder (scripts/)
      that names a renamed object is copied under its name with the zone's suffix, and the zone's rooms use the copy;
    - hub_a_ai_graph.led: their walking graphs (merge_ai_graph);
    - ai/party.scp and ai/playercontrol.scp: A's, with C's bonus board (Level.StartBoard 5) and B's extra party states.
    The game reads these scripts as text: ai.pak, which holds them compiled, is not needed for them."""
    home = 'levels/hub/hub_%s/' + ('freeplay/' if night else '')   # the night level is the zone's Freeplay folder
    stem = home + 'hub_%s' + ('_freeplay' if night else '')
    folder = home + 'ai/'
    read = lambda path: dat.load(path).decode('latin1')
    led_file, renamed = merge_ai_led(dat.load(stem % ('a', 'a') + '_ai.led'),
                                     [(dat.load(stem % (z, z) + '_ai.led'), suffix, dy) for z, suffix, dy in zones])
    level = read(folder % 'a' + 'level.scp')
    listed = read(folder % 'a' + 'script.txt').split()
    have = {n.lower() for n in listed}
    files = {}
    party, control = read(folder % 'a' + 'party.scp'), read(folder % 'a' + 'playercontrol.scp')
    for z, suffix, dy in zones:
        names = renamed[suffix]
        theirs = scp_rename(read(folder % z + 'level.scp'), names)
        for state, before in (('Base', 'setstate'), ('SetupCharacters', 'CreateModule type=#ModHubCharacters')):
            known = {l.split(';;')[0].strip().lower() for l in scp_lines(level, state, 'actions')}
            add = [l for l in scp_lines(theirs, state, 'actions') if l.split(';;')[0].strip().lower() not in known]
            level = scp_add(level, state, 'actions', add, before)
        rooms = scp_lines(theirs, 'CreateRooms', 'actions')
        rooms = rooms[:max(i for i, l in enumerate(rooms) if '#endcreate' in l.lower()) + 1]
        for i, l in enumerate(rooms):   # a common script that names a renamed object: a copy for this zone
            m = re.search(r'(?i)#SetScriptName=(\w+)', l)
            if not m or m.group(1).lower() in have or folder % z + m.group(1).lower() + ".scp" in dat.A: continue
            common = read('scripts/%s.scp' % m.group(1).lower())
            if scp_rename(common, names) != common:
                copy = m.group(1) + suffix.strip('_')
                files[folder % 'a' + copy.lower() + '.scp'] = scp_rename(common, names)
                listed.append(copy); have.add(copy.lower())
                rooms[i] = l.replace(m.group(1), copy)
        level = scp_add(level, 'CreateRooms', 'actions', rooms, 'AddToModule #Global')
        for name in read(folder % z + 'script.txt').split():
            if name.lower() in have: continue
            if folder % z + name.lower() + '.scp' in dat.A:   # B lists `pig`, which it does not have
                files[folder % 'a' + name.lower() + '.scp'] = scp_rename(read(folder % z + name.lower() + '.scp'), names)
            listed.append(name); have.add(name.lower())
        # a script the zone has without listing it (B's night `hubsleeping`, named by a creature of its .led)
        for path in sorted(dat.A):
            name = path[len(folder % z):-4]
            if path.startswith(folder % z) and path.endswith('.scp') and '/' not in name and name not in have:
                files[folder % 'a' + name + '.scp'] = scp_rename(read(path), names)
                listed.append(name); have.add(name)
        # the boards: A's scripts move the players away from the four film boards, C's from the bonus board
        for mine, their_name in ((0, 'party.scp'), (1, 'playercontrol.scp')):
            theirs = scp_rename(read(folder % z + their_name), names) if folder % z + their_name in dat.A else ''
            ours = (party, control)[mine]
            home = 'Update' if mine == 0 else 'Base'
            for state in re.findall(r'(?im)^[ \t]*state[ \t]+(\w+)', theirs):
                if re.search(r'(?im)^[ \t]*state[ \t]+%s\b' % state, ours): continue
                a, b = scp_state(theirs, state)
                ours = ours.rstrip() + '\r\n' + theirs[a:b] + '\r\n'
                going = [l for l in scp_lines(theirs, 'Base', 'conditions') if l.lower().endswith('goto ' + state.lower())
                         and 'level.startboard' in l.lower()]
                ours = scp_add(ours, home, 'conditions', going)
            consts = [l.strip() for l in theirs.splitlines() if l.strip().upper().startswith('CONST ') and l.strip() not in ours]
            ours = ''.join(l + '\r\n' for l in consts) + ours
            if mine == 0: party = ours
            else: control = ours
    graph = stem + '_ai_graph.led'
    files[graph % ('a', 'a')] = merge_ai_graph(dat.load(graph % ('a', 'a')), [(dat.load(graph % (z, z)), dy) for z, _, dy in zones],
                                                [z for z, _, _ in zones])
    files[stem % ('a', 'a') + '.txt'] = level_settings(dat.load(stem % ('a', 'a') + '.txt'), [dat.load(stem % (z, z) + '.txt') for z, _, _ in zones])
    files.update({stem % ('a', 'a') + '_ai.led': led_file, folder % 'a' + 'level.scp': level,
                  folder % 'a' + 'script.txt': '\r\n'.join(listed) + '\r\n',
                  folder % 'a' + 'party.scp': party, folder % 'a' + 'playercontrol.scp': control})
    return {k: v if isinstance(v, bytes) else v.encode('latin1') for k, v in files.items()}


def level_settings(base, others):
    """A's level settings (hub_a.txt) with the lines only B's and C's have among those that load or switch something:
    `character "<type>" resident` (C's shark, fisherman and the twenty-one bottle ships of its minikit shelf: a creature
    whose type is not resident is not created), `animset` and the `surface` rules of the red-hat shop floors."""
    lines = base.decode('latin1').split('\r\n')
    have = {l.strip().lower() for l in lines}
    add = []
    for other in others:
        for l in other.decode('latin1').split('\r\n'):
            if l.strip().lower().startswith(('character ', 'animset ', 'surface ')) and l.strip().lower() not in have:
                add.append(l); have.add(l.strip().lower())
    at = next(i for i, l in enumerate(lines) if l.lower().startswith('farclip'))
    return '\r\n'.join(lines[:at] + add + lines[at:]).encode('latin1')


def build_files():
    """{archive path: content} of every file the patch replaces."""
    files = merge_ai() | merge_ai(night=True) | {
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
            lambda x, z: not in_area(B_AREA, x, z, -GROUND_MARGIN) and not in_rooms(x, z),
            walls=lambda x, z: not in_area(B_AREA, x, z) and not in_rooms(x, z))[0], B_LIFT),
        'levels/hub/hub_c/tech/hub_c_tech_terr.dno': cut_ground(slope_ground(dat.load('levels/hub/hub_c/tech/hub_c_tech_terr.dno')),
            lambda x, z: not in_area(C_AREA, x, z, -GROUND_MARGIN) or west_of_gate(x, z))[0],
        'levels/hub/hub_c/hub_c_nxg.gsc': slope_scene(dat.load('levels/hub/hub_c/hub_c_nxg.gsc')),
        'levels/hub/hub_a/tech/hub_a_tech.giz': gizmos()[0],
        **{f'levels/hub/hub_{z}/tech/hub_{z}_tech.giz': retarget_doors(dat.load(f'levels/hub/hub_{z}/tech/hub_{z}_tech.giz'),
                                                                        {k: v for k, v in BACK.items() if k in keys})
           for z, keys in (('d', BACK), ('sunrise', (b'Hub_B',)), ('sunset', (b'Hub_B_Freeplay',)))},
        'levels/hub/hub_a/tech/hub_a_tech.git': merge_git(dat.load('levels/hub/hub_a/tech/hub_a_tech.git'), [
            (dat.load(f'levels/hub/hub_{z}/tech/hub_{z}_tech.git'), gizmos()[1][suffix]) for z, suffix in (('b', '_B'), ('c', '_C'))]),
        'levels/hub/hub_a/hub_a_audio.led': merge_placed(dat.load('levels/hub/hub_a/hub_a_audio.led'), [
            (dat.load('levels/hub/hub_b/hub_b_audio.led'), B_LIFT), (dat.load('levels/hub/hub_c/hub_c_audio.led'), 0)]),
        'levels/hub/hub_a/hub_a_lighting.led': merge_placed(dat.load('levels/hub/hub_a/hub_a_lighting.led'), [
            (dat.load('levels/hub/hub_b/hub_b_lighting.led'), B_LIFT)], lit_by_b),
        'levels/hub/hub_a/freeplay/hub_a_freeplay_lighting.led': merge_placed(
            dat.load('levels/hub/hub_a/freeplay/hub_a_freeplay_lighting.led'), [
            (dat.load('levels/hub/hub_b/freeplay/hub_b_freeplay_lighting.led'), B_LIFT)], lit_by_b),
        'levels/hub/hub_a/hub_a.led': merge_crawlies(dat.load('levels/hub/hub_a/hub_a.led'), [
            (dat.load('levels/hub/hub_b/hub_b.led'), '_B', B_LIFT), (dat.load('levels/hub/hub_c/hub_c.led'), '_C', 0)]),
        'levels/hub/hub_a/freeplay/hub_a_freeplay.led': merge_crawlies(dat.load('levels/hub/hub_a/freeplay/hub_a_freeplay.led'), [
            (dat.load('levels/hub/hub_b/freeplay/hub_b_freeplay.led'), '_B', B_LIFT)]),
        'levels/hub/hub_a/tech/legosets.txt': legosets(),
        'levels/hub/hub_a/tech/spellitcontrollers.txt': merge_lines('spellitcontrollers.txt'),
    }
    return files | night_files(files)


def build():
    return patchdat.build(build_files())


if __name__ == '__main__':
    guard.limit()
    data = build()
    open(sys.argv[1], 'wb').write(data)
    print(sys.argv[1], len(data), 'bytes')
