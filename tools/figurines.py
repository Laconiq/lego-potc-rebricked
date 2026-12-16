"""Dessins communs des figurines et impressions embarquées dans les modèles."""
from pathlib import PurePosixPath


ROOT = 'chars/minifigs/super_characters/'


def keep_original(path):
    # Le réseau transforme le tissage fin des seize capes en rayures.
    return path.startswith(ROOT + 'cape/')


# Quelques doublures ont un tirage différent de celui de la figurine jouable.
# Les autres réemploient automatiquement les dessins de même empreinte.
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

# Ni normales, ni masques du relief, ni reflets. Certaines cartes de normales
# ne portent pas le suffixe « norm », d'où la sélection par nom de dessin.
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
        # Déjà en 2048 × 2048, au-delà des dimensions admises par le pack.
        if stem == 'jocardbeard_alpha_512':
            return None
    elif stem not in DETAILS:
        return None
    model = PurePosixPath(path).stem.removesuffix('_nxg')
    return model + '-' + stem


def validate(entries):
    """Relevé de la version PC, avec déduplication des pièces communes."""
    prints = [e for e in entries if e['group'] == 'Figurines' and not e['empty']]
    embedded = {}
    for e in prints:
        if 'texture' in e:
            stem = PurePosixPath(e['texture']).stem.lower()
            embedded.setdefault(e['source'], set()).add(stem)
    if any(embedded.get(path) != expected for path, expected in EXTRAS.items()):
        raise ValueError('Impressions des doublures de cinématiques incomplètes')
    if not DETAILS.issubset(set().union(*embedded.values())):
        raise ValueError('Accessoires des figurines incomplets')
    if any(keep_original(e['source']) for e in prints):
        raise ValueError('Le tissu des capes doit rester celui du jeu')
    if len({e['sha256'] for e in prints}) != 541:
        raise ValueError('Inventaire des figurines différent des 541 dessins attendus')
