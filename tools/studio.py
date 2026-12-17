"""Development island for testing the same party by day, by night and in the cave.

python tools/studio.py --list
python tools/studio.py --props --light night
python tools/studio.py JackSparrow_Captain DavyJones Blackbeard Angelica
python tools/studio.py DavyJones Angelica --light night --icons sword glassbottle
"""
import guard
guard.limit()

import argparse
import os
import re
import time

import dat
import game

ISLAND = 'levels/1-theblackpearl/1-4jacksisland/'
LEVELS = dict(day='1-4JacksIsland_A', cave='1-4JacksIsland_B', night='1-4JacksIsland_C')
DEFAULT = ['JackSparrow_Captain', 'DavyJones', 'Blackbeard', 'Angelica']
PROPS = ['turncannon', 'ridebarrel']
ICONS = ['ridebarrel', 'glassbottle', 'sword', 'pistolbrown', 'heartdavyjones', 'daveykey', 'chestlarge', 'spyglass']


def roster():
    raw = dat.rd('chars/collection.txt')[0].decode('latin1')
    names = re.findall(r'(?im)^\s*collect\s+"(\w+)"', raw)
    return [n for n in names if not n.lower().startswith(('custom_', 'minikit_'))]


def icons():
    return sorted(p.split('/')[-1][5:-8] for p in dat.A
                  if p.startswith('levels/compassicons/icon_') and p.endswith('_nxg.gsc'))


def table(name, size):
    data, packed = dat.rd(ISLAND + name + '.txt')
    if packed or len(data) != size:
        raise ValueError(f'Unsupported game files ({name})')
    return data.decode('ascii')


def fit(text, size):
    raw = text.encode('ascii')
    if len(raw) > size:
        raise ValueError(f'Selection exceeds the {size}-byte table. Try a smaller batch.')
    return raw.ljust(size)


def tables(crew, items):
    if not 2 <= len(crew) <= 4 or len(set(crew)) != len(crew):
        raise ValueError('Choose two to four different characters')
    if not 1 <= len(items) <= 8 or len(set(items)) != len(items):
        raise ValueError('Choose one to eight different compass icons')
    with_props = crew[2:] == PROPS
    if set(crew[:2] if with_props else crew) - set(roster()) or set(items) - set(icons()):
        raise ValueError('Unknown character or icon, see --list')
    area = table('1-4jacksisland', 1306)
    area = re.sub(r'//[^\r\n]*', '', area)
    area = re.sub(r'(?m)^character "[^"]+" player\r\n', '', area)
    if with_props:
        for prop in PROPS:
            area = area.replace(f'character "{prop}" resident\r\n', '')
    players = ''.join(f'character "{who}" player\r\n' for who in crew)
    trails = table('compass', 1065).split('Trail_Start\r\n')[1:]
    # Prefer built-in icons for spare slots so long names fit in the LEGO set list.
    shared = ['crank', 'sword', 'torch', 'hammer', 'spade']
    fillers = [item for item in shared + ['axe', 'mugpi', 'applepi'] if item not in items]
    items = items + fillers[:len(trails) - len(items)]
    # Keep names and waypoints so the level scripts still find each trail.
    for i, item in enumerate(items):
        trails[i] = re.sub(r'icon "[^"]+"', f'icon "Icon_{item}"', trails[i])
    compass = ''.join('Trail_Start\r\n' + t for t in trails)
    if len(compass) > 1065:
        compass = compass.replace('\r\n', '\n')
    # Trail icons are loaded through the area's separate LEGO set list.
    sets = ''.join(f'level "ICON_{name.upper()}"\n' for name in items if name not in shared)
    return fit(players + area, 1306), fit(compass, 1065), fit(sets + 'level "SHIPSINBOTTLES_1_4"\n', 216)


def prepare(folder, crew, items):
    area, compass, sets = tables(crew, items)
    folder = folder.resolve()
    if folder == dat.G.resolve() or dat.G.resolve() in folder.parents:
        raise ValueError('Use a separate game directory')
    exes = list(folder.glob('LEGOPirates*.exe'))
    if len(exes) != 1 or exes[0].name.lower() == 'legopirates.exe':
        raise ValueError('Expected an isolated copy with one renamed executable')
    if b'studio-crew.txt' not in (folder / 'd3d9.dll').read_bytes():
        raise ValueError('Install a development build with studio support in the isolated copy')
    root = folder / 'remaster'
    if root.resolve().parent != folder or not root.is_dir():
        raise ValueError('Expected a local remaster directory')
    for name, data in [('crew', area), ('compass', compass), ('sets', sets)]:
        path = root / f'studio-{name}.txt'
        path.write_bytes(data)
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('crew', nargs='*')
    parser.add_argument('--props', action='store_true', help='Add the cannon and barrel to a pair of characters')
    parser.add_argument('--icons', nargs='+', default=ICONS)
    parser.add_argument('--light', choices=LEVELS, default='day')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.list:
        print('Characters\n' + ' '.join(roster()) + '\nCompass icons\n' + ' '.join(icons()))
        return
    names = {n.lower(): n for n in roster()}
    crew = [names.get(n.lower(), n) for n in args.crew or (DEFAULT[:2] if args.props else DEFAULT)]
    if args.props:
        if len(crew) != 2:
            parser.error('--props takes exactly two characters or uses Jack and Davy Jones by default')
        crew += PROPS
    items = [n.lower() for n in args.icons]
    if args.check:
        tables(crew, items)
        print('Tables OK')
        return
    if not os.environ.get('GAME'):
        parser.error('Set GAME to an isolated copy with a renamed executable')
    if not game.GAME.is_dir() or not list(game.GAME.glob('LEGOPirates*.exe')):
        parser.error('No game in GAME')
    if game.running():
        parser.error('Close the isolated copy before changing the cast')
    root = prepare(game.GAME, crew, items)
    print('Cast:', ', '.join(crew), flush=True)
    print('Compass:', ', '.join(items), flush=True)
    # Keep the studio switch local to this launch, out of the persistent dev.ini.
    os.environ['REBRICKED_STUDIO'] = '1'
    print(game.start(['level=' + LEVELS['cave'], 'stillcamera=1', 'window=1120']), flush=True)
    log = (root / 'remaster.log').read_text(errors='replace')
    if 'separate saves:' not in log[:256] or not all(
            f'studio: {name} loaded' in log for name in ('crew', 'compass', 'sets')):
        raise ValueError('Studio was not loaded, see remaster.log')
    if args.light != 'cave':
        print(game.goto(LEVELS[args.light]), flush=True)
    if args.light == 'day':
        print('The first beach visit starts with an intro.', flush=True)
    print('Scene loaded. Close this copy when finished.', flush=True)
    while game.running():
        time.sleep(2)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, game.Refused) as error:
        raise SystemExit(str(error))
