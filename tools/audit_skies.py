"""Lists the skies of the PC levels and checks their coverage by the HD pack."""
import csv
import json
from pathlib import Path
import re
import struct

import ui_hd as ui


# The internal names also cover elements placed in front of the sky.
EXCEPTIONS = {
    'Panorama already 4096 × 1024': {'jb_cadizsky_01_diff'},
    'Point stars, keep their intensity': {
        'sn_startile_blue_diff', 'sn_startile_blue_hdr_diff', 'sn_startile_diff',
        'sn_startile_diff512', 'cl_startile', 'sn_rwstartile_blue_diff', 'lw_starsonhorizon_diff',
    },
    'Celestial body or halo, keep the light profile': {
        'lw_moon', 'jb_moon', 'si_qar_moon', 'cl_skydome_03_moon', 'dh_sunset',
        'rjw_ponce_sun', 'ew_rjw_ponce_sky',
    },
    'Mask, gradient or blend tint, keep the values': {
        'lw_baseskygradient_diff', 'rjw_pele_skyblend', 'rjw_bookends_skymask', 'ak_skymask',
        'si_qar_fogfade', 'si_lockc_fogfade', 'lw_darkgreen', 'lw_black64_spec',
        'rwstarfade_diff', 'rjw_ponce_skyband',
    },
    'Land or underwater scenery': {
        'lw_farcliffrock2_norm', 'lw_farcliffrock2_diff', 'lw_bigunderwaterfake',
        'si_slake_underclouds', 'jb_cadizmountainbackdrap', 'buildings_01', 'buildings_02', 'cadizboats',
    },
    'Particle, beam or vignette': {'cloud_basic1', 'si_beam_horiz', 'vignetteclouds'},
    'Flashback illustration on paper': {'clouds'},
}


def scan(path):
    data, compressed = ui.dat.rd(path)
    if compressed:
        data = ui.decompress(data, ui.dat.A[path][1][2])
    offsets = [m.start() for m in re.finditer(rb'DDS \x7c\x00\x00\x00', data)]
    if not offsets:
        return
    for start, texture in zip(offsets, ui.texture_names(data, offsets)):
        name = texture.lower()
        if 'cubemap' in name or not re.search('sky|cloud|horiz|sunrise|sunset', name):
            continue
        h, w = struct.unpack_from('<II', data, start + 12)
        fmt = data[start+84:start+88].decode('ascii')
        if fmt not in ('DXT1', 'DXT5'):
            raise ValueError(f'{path} / {texture} has format {fmt}')
        yield texture, w, h, fmt, ui.dds_digest(data, start, w, h, fmt)


def audit(entries, output):
    pack = {(e['w'], e['h'], e['format'], e['sha256']): e for e in entries if not e['empty']}
    expected = {e['file'] for e in pack.values() if e['group'] == 'Skies'}
    found, scenes, missing = set(), set(), set()
    count = 0
    with output.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, delimiter=';')
        writer.writerow(['Scene', 'Texture', 'Width', 'Height', 'Format', 'SHA-256', 'PNG or pattern'])
        for path in sorted(ui.dat.A):
            if not path.startswith('levels/') or not path.endswith(('_nxg.gsc', '_lr.gsc')):
                continue
            for texture, w, h, fmt, sha in scan(path):
                entry = pack.get((w, h, fmt, sha))
                if entry:
                    status = entry['file']
                    if path.endswith('_nxg.gsc') and entry['group'] == 'Skies':
                        found.add(status)
                        scenes.add(path)
                        count += 1
                elif path.endswith('_lr.gsc'):
                    status = 'Distinct LR variant, outside the NXG batch tested on PC'
                else:
                    stem = Path(texture).stem.lower()
                    status = next((why for why, names in EXCEPTIONS.items() if stem in names), '')
                    if not status:
                        missing.add(texture)
                writer.writerow([path, texture, w, h, fmt, sha, status])
    if not expected or expected != found or missing:
        raise ValueError(f'Skies missing: {sorted(expected-found)}. To classify: {sorted(missing)}')
    print(f'{len(found)} HD textures, {count} occurrences in {len(scenes)} NXG scenes')


if __name__ == '__main__':
    audit(json.loads((ui.OUT / 'manifest.json').read_text(encoding='utf-8')), ui.OUT / 'skies.csv')
