"""Characters the mod adds to the roster. Reads the game's archives (tools/dat.py).

    python tools/characters.py <out PATCH.DAT>      these files alone, for a test (tools/package.py merges them)
    python tools/characters.py list [<regex>]       every definition of the running game: number, name, shown name, folder
    python tools/characters.py check                 what tools/check.py runs ("roster"): see problems()

The game holds about a hundred minifig definitions it never sells: cursed crew, disguises, the prologue's children,
Scarlett, Giselle... (docs/characters.md). This makes the ones in ROSTER buyable like any character, through the
files of remaster/PATCH.DAT, which tools/package.py merges with the seamless harbor's:
- chars/collection.txt: a roster line each (level that puts it on sale, price), before the customised characters;
- stuff/text/text.csv: the names their sheets ask for and the game lacks, in its 16 language columns;
- chars/charstxt.fpk: sheets for the two definitions that have none, and their own name for the sheets that share one.
The selection grid puts each one behind its character's slot (src/outfits.h, kGroups): an outfit is still bought on its own.
"""
import pathlib
import re
import struct
import sys

import guard
import dat
import patchdat

# Name, area that puts it on sale, price (the game's own for that level), and the hub set (levels/hub/hubsets.scp) it walks in: the shop is the hub, a
# character for sale is bought by catching it there, so one in no set could never be bought.
ROSTER = [
    ('Elizabeth_Child', '1-1PortRoyal', 5000, 'EnglishGentlemenGood'),       # the prologue, on the Dauntless
    ('WillTurner_Child', '1-1PortRoyal', 5000, 'EnglishGentlemenGood'),
    ('James_Young', '1-1PortRoyal', 7500, 'EnglishGentlemenGood'),
    ('Weatherby_Young', '1-1PortRoyal', 7500, 'EnglishGentlemenGood'),
    ('Elizabeth_GoldGown', '1-1PortRoyal', 10000, 'EnglishGentlemenGood'),   # Norrington's promotion
    ('Scarlett', '1-2Tortuga', 5000, 'GeneralGoodPirates'),
    ('Giselle', '1-2Tortuga', 5000, 'GeneralGoodPirates'),
    ('MrGibbs_Sailor', '1-2Tortuga', 7500, 'GeneralGoodPirates'),
    ('Pintell_Dress', '1-5IslaDeMuerta', 10000, 'CursedPirates'),     # the decoy on the longboat
    ('Ragetti_Dress', '1-5IslaDeMuerta', 10000, 'CursedPirates'),
    ('Pintell_Cursed', '1-5IslaDeMuerta', 15000, 'CursedPirates'),
    ('Ragetti_Cursed', '1-5IslaDeMuerta', 15000, 'CursedPirates'),
    ('BoSun_Cursed', '1-5IslaDeMuerta', 15000, 'CursedPirates'),
    ('Clubba_Cursed', '1-5IslaDeMuerta', 15000, 'CursedPirates'),
    ('Jacoby_Cursed', '1-5IslaDeMuerta', 15000, 'CursedPirates'),
    ('Koehler_Cursed', '1-5IslaDeMuerta', 15000, 'CursedPirates'),
    ('Twigg_Cursed', '1-5IslaDeMuerta', 15000, 'CursedPirates'),
    ('Grapple_Cursed', '1-5IslaDeMuerta', 15000, 'CursedPirates'),
    ('Mallot_Cursed', '1-5IslaDeMuerta', 15000, 'CursedPirates'),
    ('Hector_Barbossa_Cursed', '1-5IslaDeMuerta', 100000, 'CursedPirates'),
    ('JackSparrow_Skeleton', '1-5IslaDeMuerta', 100000, 'CursedPirates'),
    ('KingFerdinard', '4-4PoncedeLeon', 25000, 'EnglishGentlemenGood'),
    ('Teague_Brethren', '3-4ShipwreckCove', 25000, 'Brethren'),  # a new definition, below: with the other pirate lords
]

# Characters the game has files for but no definition: a record at the end of the character list (numbers are places in
# it, so they only grow), the sheet in chars/charstxt.fpk, an icon. Name, folder under chars\MiniFigs, sheet, icon.
# Teague's .cd, animations, sword combo and coat are all in the game, as a draft: Barbossa's face and hat.
NEW_DEFS = [
    ('Teague_Brethren', 'Teague', 'chars/minifigs/teague/teague_brethren.txt', 'Hector_Brethren'),
]

# Strings swapped in a definition's .cd (chars/animprojects.pac), with cd_replace.
FACES = 'Chars\\MiniFigs\\Super_Characters\\Faces\\'
CD_EDITS = {
    # Use Gibbs's expression clips as the base for Teague's separate face mesh.
    'MiniFigs\\Teague\\Teague_Brethren.cd': [(FACES + 'FACE_HECTORBARBOSSA', FACES + 'FACE_MRGIBBS')],
}

# stuff/text/text.csv columns after LABEL, PLATFORM, TYPE: English, American, French, German, Spanish, Italian, Danish,
# Russian, Czech, Polish, French Canadian, Latin American Spanish, Swedish, Norwegian, Brazilian, Dutch.
CURSED = ['Cursed', 'Cursed', 'Maudit', 'Fluch', 'Maldito', 'Maledetto', 'forbandet', 'проклятый', 'prokletý', 'przeklęty',
          'Maudit', 'Maldito', 'Fördömd', 'forbannet', 'Amaldiçoado', 'vervloekt']  # the game's own, JACKSPARROWUNDEAD
SKELETON = ['Skeleton', 'Skeleton', 'Squelette', 'Skelett', 'Esqueleto', 'Scheletro', 'skelet', 'скелет', 'kostra', 'szkielet',
            'Squelette', 'Esqueleto', 'Skelett', 'skjelett', 'Esqueleto', 'skelet']
GOLD_GOWN = ['Gold Gown', 'Gold Gown', 'Robe dorée', 'Goldenes Kleid', 'Vestido dorado', 'Abito dorato', 'guldkjole',
             'золотое платье', 'zlaté šaty', 'złota suknia', 'Robe dorée', 'Vestido dorado', 'Guldklänning', 'gullkjole',
             'Vestido dourado', 'gouden jurk']
LIEUTENANT = ['Lieutenant Norrington', 'Lieutenant Norrington', 'Lieutenant Norrington', 'Leutnant Norrington',
              'Teniente Norrington', 'Tenente Norrington', 'Løjtnant Norrington', 'Лейтенант Норрингтон', 'Poručík Norrington',
              'Porucznik Norrington', 'Lieutenant Norrington', 'Teniente Norrington', 'Löjtnant Norrington',
              'Løytnant Norrington', 'Tenente Norrington', 'Luitenant Norrington']
YOUNG_WEATHERBY = ['Young Weatherby', 'Young Weatherby', 'Weatherby jeune', 'Weatherby (jung)', 'Weatherby joven',
                   'Il giovane Weatherby', 'Unge Weatherby', 'Молодой Уэзерби', 'Mladý Weatherby', 'Młody Weatherby',
                   'Weatherby jeune', 'Weatherby joven', 'Ung Weatherby', 'Unge Weatherby', 'Jovem Weatherby',
                   'Jonge Weatherby']  # the pattern of the game's WILLTURNERCHILD

# Sheets (chars\MiniFigs\...) that share another character's name label: their own label.
RENAME = {'HectorBarbossa\\Hector_Barbossa_Cursed.txt': 'HECTOR_CURSED', 'Grapple\\Grapple_Cursed.txt': 'GRAPPLE_CURSED',
          'Mallot\\Mallot_Cursed.txt': 'MALLOT_CURSED', 'ElizabethSwann\\Elizabeth_GoldGown.txt': 'ELIZABETHGOLDGOWN'}
# Definitions without a sheet: a copy of a close one, under their own name label.
NEW_SHEETS = {'JackSparrow\\JackSparrow_Skeleton.txt': ('JackSparrow\\JackSparrow_Undead.txt', 'JACKSPARROWSKELETON'),
              'Jacoby\\Jacoby_Cursed.txt': ('Jacoby\\Jacoby.txt', 'JACOBY_CURSED')}


def fpk_read(d):
    """{name: (data, (four words))} of a .fpk / .pak, in file order."""
    n = struct.unpack_from('<I', d, 4)[0]; out = {}
    for i in range(n):
        no, do, sz, *extra = struct.unpack_from('<7I', d, 24 + i * 28)
        out[d[no:d.index(b'\0', no)].decode('latin1')] = (d[do:do + sz], tuple(extra))
    return out, d[:24]


def fpk_write(files, head, align, gap):
    names = list(files); n = len(names)
    nb = b''.join(k.encode('latin1') + b'\0' for k in names)
    data_at = 24 + n * 28 + len(nb)
    while data_at % align: nb += b'\0'; data_at += 1
    body = bytearray(); ents = bytearray(); name_at = 24 + n * 28; end = 0
    for k in names:
        data, extra = files[k]
        ents += struct.pack('<7I', name_at, data_at + len(body), len(data), *extra)
        name_at += len(k) + 1; body += data + b'\0' * gap; end = len(body)
        while (data_at + len(body)) % align: body += b'\0'
    out = bytearray(head) + ents + nb + body[:end]
    struct.pack_into('<II', out, 4, n, len(out))
    return bytes(out)


def insert_sorted(files, name, value, key=str):
    """Packs are sorted by name within each extension's run: the game searches them by halves. charstxt.fpk compares
    names as they are, animprojects.pac and icons_tex.pak in upper case."""
    ext = name.rsplit('.', 1)[-1].lower(); items = list(files.items()); at = len(items)
    for i, (k, _) in enumerate(items):
        if k.rsplit('.', 1)[-1].lower() == ext:
            at = i + 1
            if key(k) > key(name): at = i; break
    items.insert(at, (name, value)); return dict(items)


def apj_add(apj, folder, name):
    """A record at the end of the "Char Def Files" list of an .apj (blocks: <u32 size><u32 tag length><tag>). Its
    containers grow, not the list's last entry, which also ends at the end of the file: growing it swallows the record."""
    body = b'\x05\x00\x00\x00MOBJ\x00' + b'\x00' * 5
    for t in (folder, name):
        t = t.encode('latin1') + b'\0'; body += struct.pack('<I', len(t)) + t
    rec = struct.pack('<I', len(body) + 4) + body
    a = bytearray(apj); n = len(a)
    blocks = [m.start() - 4 for m in re.finditer(rb'\x05\x00\x00\x00(OLST|MOBJ)\x00', a)]
    ends = [p for p in blocks if p + struct.unpack_from('<I', a, p)[0] == n]
    last = max(p for p in ends if a[p + 8:p + 12] == b'OLST')
    for p in ends:
        if p <= last: struct.pack_into('<I', a, p, struct.unpack_from('<I', a, p)[0] + len(rec))
    kind, count = struct.unpack_from('<HH', a, last + 13)
    if kind != 4: raise ValueError('unexpected list in the .apj')
    struct.pack_into('<H', a, last + 15, count + 1)
    return bytes(a + rec)


def cd_replace(cd, old, new):
    """Swap a string of a .cd (a face, hat or texture path: <u32 length with the zero><text><0>) and grow the OLST and MOBJ
    blocks around it, as in the .apj."""
    a = bytearray(cd); o = old.encode('latin1') + b'\0'; n = new.encode('latin1') + b'\0'
    at = a.find(struct.pack('<I', len(o)) + o)
    if at < 0 or a.find(struct.pack('<I', len(o)) + o, at + 1) >= 0: raise ValueError(f'{old}: not once in the .cd')
    grow = len(n) - len(o)
    for m in re.finditer(rb'\x05\x00\x00\x00(OLST|MOBJ)\x00', a):
        p = m.start() - 4
        if p < at < p + struct.unpack_from('<I', a, p)[0]: struct.pack_into('<I', a, p, struct.unpack_from('<I', a, p)[0] + grow)
    a[at:at + 4 + len(o)] = struct.pack('<I', len(n)) + n
    return bytes(a)


def names(csv):
    rows = {l.split(',')[0].strip('"'): l for l in csv.splitlines()}
    def cols(label): return re.findall(r'"([^"]*)"', rows[label])[3:]
    def suffixed(label, suffix): return [f'{re.sub(r" [(].*", "", b)} ({s})' for b, s in zip(cols(label), suffix)]
    out = {f'{b}_CURSED': suffixed(b, CURSED) for b in ('PINTEL', 'RAGETTI', 'BOSUN', 'CLUBBA', 'KOEHLER', 'TWIGG', 'JACOBY', 'GRAPPLE', 'MALLOT')}
    out |= {'HECTOR_CURSED': suffixed('HECTORBRETHREN', CURSED), 'JACKSPARROWSKELETON': suffixed('JACKSPARROWGROOVY', SKELETON),
            'ELIZABETHGOLDGOWN': suffixed('ELIZABETHPIRATE', GOLD_GOWN), 'JAMESYOUNG': LIEUTENANT, 'WEATHERBY_YOUNG': YOUNG_WEATHERBY,
            'KINGFERDINARD': cols('KINGFERDINAND'),  # the sheet's typo
            # Teague: the films' spelling in every Latin alphabet, Тиг in the Russian dub (docs/characters.md, names)
            'TEAGUE': [x.replace('Barbossa', 'Teague').replace('Барбосса', 'Тиг').replace('Barbarossa', 'Teague') for x in cols('HECTORBRETHREN')]}
    for k, v in out.items():
        if len(v) != 16: raise ValueError(f'{k}: {len(v)} columns')
    return {k: v for k, v in out.items() if k not in rows}


def build_files(*, study=False):
    """{archive path: content} of every file this replaces."""
    files = {}
    roster = dat.load('chars/collection.txt')
    at = roster.index(b'collect "custom_1"')
    add = b''.join(b'collect "%s" area_complete "%s" buy_in_shop %d cheat_code "------"\r\n' % (n.encode(), a.encode(), p) for n, a, p, _ in ROSTER)
    files['chars/collection.txt'] = roster[:at] + add + roster[at:]

    hub = dat.load('levels/hub/hubsets.scp')
    for set_name in dict.fromkeys(x for *_, x in ROSTER):
        if b'#CreateSet=#%s ' % set_name.encode() not in hub: continue  # problems() reports it
        start = hub.index(b'#CreateSet=#%s ' % set_name.encode()); end = hub.index(b'AddToModule #EndCreateSet', start)
        add = b''.join(b'AddToModule #AddCharacterSet="%s"\r\n' % n.encode() for n, *_, x in ROSTER if x == set_name)
        hub = hub[:end] + add + hub[end:]
    files['levels/hub/hubsets.scp'] = hub

    csv = dat.load('stuff/text/text.csv').decode('utf-8')
    rows = ''.join('"%s","All","Char",%s\r\n' % (k, ','.join(f'"{x}"' for x in v)) for k, v in names(csv).items())
    at = csv.index('"CANCEL_BACKPROMPT"')
    files['stuff/text/text.csv'] = (csv[:at] + rows + csv[at:]).encode('utf-8')

    sheets, head = fpk_read(dat.load('chars/charstxt.fpk'))
    root = 'chars\\MiniFigs\\'
    def label(text, new): return re.sub(rb'(?im)^(\s*name\s+"?)[A-Za-z0-9_]+', lambda m: m.group(1) + new.encode(), text, count=1)
    for path, new in RENAME.items():
        text, extra = sheets[root + path]; sheets[root + path] = (label(text, new), extra)
    for path, (like, new) in NEW_SHEETS.items():
        if root + path in sheets: raise ValueError(f'{path} exists already')
        text, extra = sheets[root + like]; sheets = insert_sorted(sheets, root + path, (label(text, new), extra))
    # Keep the original stand-in available to the print lab for comparisons.
    if not study:
        import teague_art
        art = teague_art.render()
    apj = dat.load('chars/pirates_minifig.apj')
    icons, icons_head = fpk_read(dat.load('icons_tex.pak'))
    for name, folder, sheet, icon in NEW_DEFS:
        apj = apj_add(apj, f'MiniFigs\\{folder}\\', name)
        sheets = insert_sorted(sheets, f'{root}{folder}\\{name}.txt', (dat.load(sheet), sheets[root + 'Scarlett\\Scarlett.txt'][1]))
        image, extra = icons[f'stuff\\icons\\{icon}_NXG.tex']
        if name == 'Teague_Brethren' and not study:
            image = (art / 'lineup/portrait.dds').read_bytes()
        icons = insert_sorted(icons, f'stuff\\icons\\{name}_NXG.tex', (image, extra), key=str.upper)
    files['chars/pirates_minifig.apj'] = apj
    projects, projects_head = fpk_read(dat.load('chars/animprojects.pac'))
    for path, edits in CD_EDITS.items():
        cd, extra = projects[path] if isinstance(projects[path], tuple) else (projects[path], None)
        for old, new in edits: cd = cd_replace(cd, old, new)
        projects[path] = cd if extra is None else (cd, extra)
    files['chars/animprojects.pac'] = fpk_write(projects, projects_head, 4, 2)
    files['icons_tex.pak'] = fpk_write(icons, icons_head, 4, 2)
    files['chars/charstxt.fpk'] = fpk_write(sheets, head, 1, 2)
    if not study:
        import teague
        teague.apply_model(files, 'E3', art)
    return files


# Completion (docs/memory/README.md, "Completion counts them by itself"): at startup the game adds one point to
# points.total per roster line sold in the shop (buy_in_shop), and the recount one per such character owned. 497 points
# in the original game, 43 of them characters. Adding a sold line moves the total: EXPECTED_TOTAL says where it must be.
ORIGINAL_TOTAL, ORIGINAL_SOLD = 497, 43
EXPECTED_TOTAL = 520


def sold(collection):
    """Names of the roster lines that count in the completion: sold in the shop, not reserved to a cheat code."""
    found = []
    for line in collection.decode('latin1').splitlines():
        m = re.match(r'\s*collect\s+"([^"]+)"(.*)', line)
        if m and re.search(r'\bbuy_in_shop\s+\d+', m.group(2)) and 'cheat_code_only' not in m.group(2): found.append(m.group(1))
    return found


def problems(files=None):
    """Everything a character added to the roster needs to count in the completion and be buyable: an empty list when
    all is right. Run by tools/check.py (roster) and tools/package.py (so a release cannot ship without it)."""
    errors = []
    files = files or build_files()
    original = dat.load('chars/collection.txt')
    roster, wanted = files['chars/collection.txt'], 'see docs/characters.md, "Completion"'
    if len(sold(original)) != ORIGINAL_SOLD:
        errors.append(f'the original game sells {len(sold(original))} characters, not {ORIGINAL_SOLD}: another game version? '
                      'Measure points.total again in game (tools/re/live.py points.total) and update ORIGINAL_TOTAL / ORIGINAL_SOLD')
    lines = {m.group(1).lower(): m.group(2) for m in re.finditer(r'(?m)^\s*collect\s+"([^"]+)"(.*)$', roster.decode('latin1'))}
    added = [n for n in lines if n not in {m.lower() for m in re.findall(r'collect\s+"([^"]+)"', original.decode('latin1'))}]
    in_roster = {n.lower() for n, *_ in ROSTER}
    for n in added:
        if n not in in_roster: errors.append(f'{n}: a roster line the mod adds outside ROSTER; add it to ROSTER in tools/characters.py')
    areas = {a.lower() for a in re.findall(r'(?m)^\s*file\s+"([^"]+)"', dat.load('levels/areas.txt').decode('latin1'))}
    for n, area, price, _ in ROSTER:
        line = lines.get(n.lower(), '')
        if area.lower() not in areas: errors.append(f'{n}: unknown area "{area}", never completed so never on sale; use a file name of levels/areas.txt')
        if not re.search(r'\bbuy_in_shop\s+[1-9]\d*', line) or 'cheat_code_only' in line:
            errors.append(f'{n}: its roster line is not sold in the shop (buy_in_shop <price>): it would not count in the completion')
    # Sold means caught in the port: a set of levels/hub/hubsets.scp that a room of a hub level spawns.
    hub = files.get('levels/hub/hubsets.scp', dat.load('levels/hub/hubsets.scp')).decode('latin1')
    members = {}
    for m in re.finditer(r'#CreateSet=#(\w+)(.*?)#EndCreateSet', hub, re.S):
        for c in re.findall(r'AddCharacterSet="([^"]+)"', m.group(2)): members.setdefault(c.lower(), set()).add(m.group(1))
    rooms = set()
    for k in dat.A:
        if re.fullmatch(r'levels/hub/hub_\w+/(freeplay/)?ai/level\.scp', k):
            rooms |= set(re.findall(r'#AddCharacter="?(\w+)', dat.load(k).decode('latin1')))
    for n in sold(roster):
        sets = members.get(n.lower(), set())
        if not sets:
            errors.append(f'{n}: sold but in no set of levels/hub/hubsets.scp, so never in the port to be bought and the '
                          'completion can never reach 100%; give it a set (4th field of ROSTER)')
        elif not sets & rooms:
            errors.append(f'{n}: its sets {sorted(sets)} are spawned by no room of a hub level.scp; choose a set a room uses')
    # A save that completed an area before the line existed only gets it on sale through src/outfits.h.
    outfits = (pathlib.Path(__file__).resolve().parents[1] / 'src/outfits.h').read_text(encoding='utf-8')
    if not re.search(r'0x7cfdf0\)\(-1\)', outfits) or 'Pads::onRead = OnSale' not in outfits:
        errors.append('src/outfits.h no longer calls area.put_on_sale(-1) (0x7cfdf0) from Pads::onRead: characters added '
                      'to the roster would never go on sale in saves that already finished their level')
    total = ORIGINAL_TOTAL - ORIGINAL_SOLD + len(sold(roster))
    if total != EXPECTED_TOTAL:
        errors.append(f'points.total becomes {total}, not EXPECTED_TOTAL = {EXPECTED_TOTAL}: if the change is meant, set '
                      f'EXPECTED_TOTAL = {total} in tools/characters.py and update the completion figures of CHANGELOG.md '
                      f'(a 100% save shows {100 * (ORIGINAL_TOTAL) / total:.1f}%) and docs/memory/README.md; {wanted}')
    return errors


def build():
    return patchdat.build(build_files())


def list_definitions(pattern=''):
    """The running game's character list (GAME=<folder> for a copy): unused definitions are the ones not in the roster."""
    sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent / 're'))
    import live
    sys.stdout.reconfigure(encoding='utf-8')
    roster = set(re.findall(rb'collect "([^"]+)"', dat.load('chars/collection.txt')))
    chars = live.u32(0xe39f54); n = live.u32(chars + 0x2c); arr = live.u32(chars + 0x6c)
    def text(p):
        if p < 0x10000: return ''
        b = live.read(p, 96); return b[:b.index(b'\0')].decode('utf-8', 'replace') if b'\0' in b else ''
    for i in range(n):
        d = live.u32(arr + 4 * i); name = text(live.u32(d + 0x1c))
        if re.search(pattern, name, re.I):
            print(f"{i:4} {'roster' if name.encode() in roster else '      '} {name:28} {text(live.u32(d + 0xc)):40} {text(live.u32(d + 0x18))}")


if __name__ == '__main__':
    guard.limit()
    if sys.argv[1:2] == ['check']:
        found = problems(); print('\n'.join(found) or f'ok: {len(ROSTER)} characters added, points.total {EXPECTED_TOTAL}'); sys.exit(1 if found else 0)
    if sys.argv[1:2] == ['list']:
        list_definitions(sys.argv[2] if len(sys.argv) > 2 else ''); sys.exit()
    data = build()
    open(sys.argv[1], 'wb').write(data)
    print(sys.argv[1], len(data), 'bytes')
