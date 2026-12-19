"""Checks a prepared HD pack before it is shipped: every texture group, every listed file, nothing extra.

    python -B tools/pack_check.py [pack folder, default build/ui]

The 0.9.0 pack went out without its skies, loading artwork, logos, flames and particles: the local batch came from a
partial extraction and nothing compared it with what the generators produce. The counts below are that reference.
When a generator deliberately adds or removes textures, update its count here in the same commit.
"""
import hashlib
import json
import sys
from pathlib import Path

from portrait_check import check_portraits

ROOT = Path(__file__).resolve().parents[1]

# index.txt: distinct textures per file name prefix (tools/ui_hd.py, then tools/ui_pack.py).
INDEX = {
    'compass': 130, 'controls': 6, 'fonts': 2, 'hud': 25, 'logos': 9, 'loading': 18, 'menus': 13,
    'minifigs': 541, 'particles': 35, 'portraits': 212, 'progress': 17, 'props': 6, 'skies': 61, 'studs': 96,
}
# Side indexes written by their own generators, in lines.
SIDES = {'scenery.txt': 183, 'foliage.txt': 35, 'sails.txt': 22, 'costumes/index.txt': 83}

# Pin the entire file reviewed in game, including mipmaps for DDS files.
APPROVED_FOLIAGE = {
    'foliage-left-lw_palmleaf512x256_diff-faaf1b1c.png': '83d65441f83f6ebbeef26b02ddce5a045bbf064909547f7362e8a9b7496492b0',
    'foliage-left-lw_tallleafplant1_diff-75e90489.png': 'ebe8badd59615a84eaf6152c184469decad3eb060b752b72bdea4cb6094a9e2c',
    'foliage-right-nd_newleaf1_diff-4060e2af.png': 'c411c37bbf10fcda734f84505cb67fe13273d996ada1c4ead7bbf59e317cd947',
    'foliage-center-nd_tropicalleaf7_diff-9f048e48.png': '17cbb55c68bdb1032c943e73a37a08e68b933f2871c2fdca29b69754eb2c7789',
}

APPROVED_SCENERY = {
    'scenery-ai_interceptormastwood_diff-08fd9688.dds': '36c20c8acbca942fcf08d88f9f07cf512366371cc39f8788139642e6181af87e',
    'scenery-ai_plank_diff-3c1d5233.dds': 'c9f2c5cd13a925223e35f6eebabce77516c98d80601052fec113477bcb93682f',
    'scenery-ai_plankclean03_diff-24f73537.dds': 'c09127982f94d3d1012ebecad6f36d3d401be737c7b3c597adae40f445770fd0',
    'scenery-de_blacksmith_brick_2k_diff-4ce6473d.dds': '9af6e53c7ee9262ed3d296f2f9072a8fcc6c76d92b6e859e3a40249284e01ec1',
    'scenery-ga_rockflat_01_diff-c176d293.dds': '44ae11d950a6f782b7c03730626b178e7c4133a37bdd1a5dcbb7ddad749ae95f',
    'scenery-ga_wood_01_diff-5f1f8da7.dds': 'da1c0d95ededc4331bb8fb13f079076f9a5ef3fba2f8ca705859388f165e2d06',
    'scenery-lw_streetcobbles_diff-14dc287f.dds': '0ebbd64670eb611c3289d12b1bd5feafce94598447cf3b7db1ba823d34438735',
    'scenery-sn_path_diff-85088043.dds': '8a174fdb17ec057479722d05aa9fcd999358535ff4ee65c8c71766e622a29310',
    'scenery-sn_tortuga_plasterplain_diff-39bc43bd.dds': '44fb6650f98477c3047e48d67a5ae5a02a1f7ec456ab230bb63dfd99599b3851',
    'scenery-sn_tortuga_plasterplain_lowerdamage_diff-052723e7.dds': '8a6ce17115c2aacee8d4827fb78d3aab8d3b8a25b9165c1af34b0b95190fdadf',
    'scenery-sn_tortugabarfloor_diff-d2dc432f.dds': '90c675cc4cc470d6b9cec443823caa52d67e512b7ade919d5472c96a9301e631',
}


def entries(path, columns):
    lines = path.read_text(encoding='ascii').splitlines() if path.is_file() else []
    rows = [line.split(' ') for line in lines if line]
    bad = [line for line, row in zip(lines, rows) if len(row) not in columns]
    if bad:
        raise ValueError(f'{path.name}: malformed line {bad[0]!r}')
    return rows


def check(ui):
    """Returns the list of problems, empty when the pack is complete."""
    errors = []
    listed = {'index.txt', 'guides.txt', 'animals/index.txt', *SIDES}
    try:
        index = entries(ui / 'index.txt', {5})
        counts = {}
        for row in index:
            group = row[4].split('-')[0]
            counts[group] = counts.get(group, 0) + 1
            listed.add(row[4])
        for group in sorted(INDEX.keys() | counts.keys()):
            want, got = INDEX.get(group, 0), counts.get(group, 0)
            if want != got:
                errors.append(f'index.txt: {got} {group} textures, {want} expected')
        if not check_portraits(ui).issubset(listed):
            errors.append('index.txt: approved portrait missing')
        # The pad pictures have a DualSense twin (ui_pack.replacements).
        for row in index:
            twin = ui / ('dual-' + row[4])
            if twin.is_file():
                listed.add(twin.name)
        parts = entries(ui / 'animals/index.txt', {30})
        prints = {row[4] for row in parts}
        props = {'ridebarrel', 'turncannon', 'cutlass', 'flintlock', 'rum'}
        if sorted(row[4] for row in parts if row[4] in props) != sorted(props):
            errors.append('animals/index.txt: expected one part per prop')
        if len(prints - props) != 32 or len({tuple(row[:4]) for row in parts}) != 750 or len(parts) != 750:
            errors.append(f'animals/index.txt: expected 750 unique parts for 37 prints, got {len(parts)} for {len(prints)}')
        listed.update(f'animals/{name}{suffix}.png' for name in prints for suffix in ('', '-depth'))
        listed.add('hats/index.txt')
        hats = entries(ui / 'hats/index.txt', {30})
        expected = {'teague', 'sparrow', 'barbossa', 'blackbeard', 'davyjones', 'braids', 'redcoat', 'blade', 'hilt'}
        approved = json.loads((ROOT / 'assets/print-lab/approved.json').read_bytes())
        if len(approved) != 48 or 'seagull' not in approved or set(approved) & (expected | prints):
            errors.append('expected 47 distinct approved rigid object prints and the seagull')
        expected.update(approved)
        if {tuple(row[:4]) for row in hats} & {tuple(row[:4]) for row in parts}:
            errors.append('hats/index.txt: object key conflicts with animals/index.txt')
        gulls = [row for row in hats if row[4] == 'seagull']
        if sorted(row[1:3] for row in gulls) != [['264', '254'], ['504', '558'], ['768', '868']]:
            errors.append('hats/index.txt: expected all three PC seagull meshes')
        for vertices in (264, 504, 768):
            uv = f'hats/seagull-{vertices}.uv'
            listed.add(uv)
            if (ui / uv).is_file() and (ui / uv).stat().st_size != vertices * 8:
                errors.append(f'{uv}: expected one float2 per vertex')
        if sorted(row[4] for row in hats) != sorted([*expected, 'seagull', 'seagull']):
            errors.append('hats/index.txt: expected one entry per hat and accessory')
        else:
            # Only the two pirate captains share a mesh and its projection.
            shared = [row[:4] + row[5:] for row in hats if row[4] in ('blackbeard', 'davyjones')]
            if shared[0] != shared[1] or len({tuple(row[:4]) for row in hats}) != len(hats) - 1:
                errors.append('hats/index.txt: inconsistent shared tricorn')
        listed.update(f'hats/{name}{suffix}.png' for name in expected for suffix in ('', '-depth'))
        for side, want in SIDES.items():
            rows = entries(ui / side, {3, 4} if side.startswith('costumes/') else {5})
            if len(rows) != want:
                errors.append(f'{side}: {len(rows)} lines, {want} expected')
            if side.startswith('costumes/'):
                listed.update(f'costumes/{row[0]}-{piece}.png' for row in rows for piece in ('leg', 'hips'))
            else:
                listed.update(row[4] for row in rows)
        for group, revisions in [('foliage', APPROVED_FOLIAGE), ('scenery', APPROVED_SCENERY)]:
            for name, revision in revisions.items():
                path = ui / name
                if name not in listed or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != revision:
                    errors.append(f'{name}: missing or outdated approved {group}')
        codes = {row[1] for row in entries(ui / 'guides.txt', {2})}
        if not codes:
            errors.append('guides.txt: no language guide')
        listed.update(f'guide-{pad}-{code}.png' for code in codes for pad in ('xbox', 'dual'))
    except ValueError as e:
        errors.append(str(e))
    present = {p.relative_to(ui).as_posix() for p in ui.rglob('*') if p.is_file()}
    missing = sorted(listed - present)
    extra = sorted(present - listed)
    if missing:
        errors.append(f'{len(missing)} listed files missing, e.g. {missing[:3]}')
    if extra:
        errors.append(f'{len(extra)} files listed nowhere, e.g. {extra[:3]}')
    return errors


if __name__ == '__main__':
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'build/ui'
    problems = check(folder.resolve())
    for p in problems:
        print('FAILED', p)
    sys.exit(1 if problems else print(f'HD pack complete: {folder}'))
