"""Shared minifig artwork and prints embedded in the models."""
from pathlib import PurePosixPath


ROOT = 'chars/minifigs/super_characters/'


def keep_original(path):
    # The network turns the fine weave of the sixteen capes into stripes.
    return path.startswith(ROOT + 'cape/')


# A few stand-ins have a print different from the playable minifig.
# The others automatically reuse the images with the same digest.
EXTRAS = {
    'commonobjects/cut_hatjocard_nxg.gsc': {'hat_jocarddiff64_c4x4'},
    'commonobjects/cut_maccus_nxg.gsc': {'head_maccus_front'},
    'levels/2-deadmanschest/2-3dutchmankey/2-3dutchmankey_a/tech/2-3dutchmankey_a_tech_nxg.gsc': {
        'body_clanker_front', 'body_clanker_back', 'head_koleniko_front',
        'body_koleniko_front', 'body_koleniko_back',
    },
    'levels/4-onstrangertides/4-2queenann/4-2queenann_c/tech/4-2queenann_c_tech_nxg.gsc': {
        'body_angelica_front_128',
    },
}

# No normal maps, relief masks or reflections. Some normal maps do not carry
# the "norm" suffix, hence the selection by image name.
DETAILS = {
    'decal_skullcrossbones_256', 'hat_barbossanavy_512', 'hat_blackbeard_512',
    'hat_davyjones_512', 'hat_elizabethpirateking_512', 'hat_elizabethrobes_512',
    'hat_jocard', 'hat_maccus_512', 'hat_shellman_512', 'hair_jacksparrow_256',
    'body_daveyjones_back', 'body_daveyjones_front', 'body_zombie_256',
    'head_zombie_256', 'leg_zombie_256', 'body_jacksparrowtest_256',
    'back_jacksparrowtest_256', 'jacksparrow_cheekbones_512',
    'dogeye_64', 'eye_64', 'horse_tpage_256', 'hat_daveyjones_256',
}


def is_model(path):
    return path in EXTRAS or (
        path.startswith(('chars/minifigs/', 'chars/creatures/'))
        and path.endswith(('_nxg.gsc', '_nxg.ghg')))


def print_name(path, texture):
    stem = PurePosixPath(texture).stem.lower()
    if path in EXTRAS:
        return 'scene-' + stem if stem in EXTRAS[path] else None
    if '/faces/' in path:
        # Already 2048 × 2048, beyond the dimensions the pack accepts.
        if stem == 'jocardbeard_alpha_512':
            return None
    elif stem not in DETAILS:
        return None
    model = PurePosixPath(path).stem.removesuffix('_nxg')
    return model + '-' + stem


def validate(entries):
    """Survey of the PC version, with shared parts deduplicated."""
    prints = [e for e in entries if e['group'] == 'Minifigs' and not e['empty']]
    embedded = {}
    for e in prints:
        if 'texture' in e:
            stem = PurePosixPath(e['texture']).stem.lower()
            embedded.setdefault(e['source'], set()).add(stem)
    if any(embedded.get(path) != expected for path, expected in EXTRAS.items()):
        raise ValueError('Cutscene stand-in prints incomplete')
    if not DETAILS.issubset(set().union(*embedded.values())):
        raise ValueError('Minifig accessories incomplete')
    if any(keep_original(e['source']) for e in prints):
        raise ValueError('Cape fabric must stay the game original')
    if len({e['sha256'] for e in prints}) != 541:
        raise ValueError('Minifig inventory differs from the 541 expected images')
