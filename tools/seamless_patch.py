"""Builds the seamless harbor's PATCH.DAT: seamless_patch.py <out PATCH.DAT>. Reads the game's archives (tools/dat.py).

Hub_A's level becomes the whole harbor (docs/seamless-harbor.md):
- levels/levels.txt: Hub_A and Hub_A_Freeplay get `no_background_levels`, so the game stops loading the zone behind a door
  in its second world: B and C are already in A's level, and loading C twice crashes the game;
- hub_a_tech.led: B's and C's scenes, their tech scenes and their ground (the *_tech_terr scene, whose .dno is the ground
  collision) are declared next to A's own, so the game loads them with A.
"""
import sys, re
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


def build():
    files = {
        'levels/levels.txt': levels_txt(dat.load('levels/levels.txt')),
        'levels/hub/hub_a/tech/hub_a_tech.led': led.add_scenes(dat.load('levels/hub/hub_a/tech/hub_a_tech.led'), scenes()),
    }
    return patchdat.build(files)


if __name__ == '__main__':
    guard.limit()
    data = build()
    open(sys.argv[1], 'wb').write(data)
    print(sys.argv[1], len(data), 'bytes')
