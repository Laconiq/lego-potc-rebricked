"""Panoramas and cloud layers of the HD pack. One source per DDS digest."""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

# The same texture name can refer to different images or definitions.
# Pick the scene / internal name pair. The DLL finds the other occurrences
# by digest, including panoramas whose name changes between two levels.
SOURCES = {
    '1-1portroyal_a': {'de_clearbluesky', 'lw_bigbasesky_test2'},
    '1-1portroyal_b': {'lw_bigsky2greener_diff'},
    '1-1portroyal_c': {'lw_bigsky2_diff'},
    '1-1portroyal_introb': {'lw_bigsky2_diff'},
    '1-1portroyal_introc': {'lw_bigbasesky_test2'},
    '1-1portroyal_midtro2b': {'jb_portroyal_evening_skydome_diff'},
    '1-2tortuga_a': {'sn_tortuga_evening_skydome_diff', 'sn_tortuga_evening_skydome_noalpha_diff'},
    '1-2tortuga_outro': {'ga_nightsky_01_diff', 'lw_stormynightskydarkernoalpha_diff'},
    '1-2tortuga_outrob': {'lw_stormynightskydarkernoalpha_diff'},
    '1-3pearlvinter_introa': {'jb_portroyal_evening_skydome_diff'},
    '1-4jacksisland_a': {'lw_bigsky5_diff'},
    '1-4jacksisland_c': {'lw_jacksislandevening_skydome'},
    '1-4jacksisland_sunset': {'lw_faralphaclouds_diff'},
    '1-5islademuerta_intro': {'sn_tortuga_evening_skydome_diff'},
    '1-5islademuerta_midtro1b': {'jb_clouds_01', 'jb_clouds_02'},
    '2-1pelegosto_a': {'sh_clouds_01', 'sh_lw_bigsky2greener_diff'},
    '2-1pelegosto_c': {'sh_clouds_01'},
    'elizabethcell': {'sh_skydome_01'},
    '2-2upriver_c': {'sn_assortedclouds_diff'},
    '2-2upriver_introa': {'si_turqsky_dm'},
    '2-3dutchmankey_b': {'lw_stormynightskydarker_diff'},
    '2-3dutchmankey_c': {'lw_stormynightskydarker_diff'},
    '2-3dutchmankey_introa': {'de_stormynightsky'},
    '2-4islacruces_d': {'lw_bigsky2greener_diff'},
    '2-5kraken_a': {'lw_bigsky8_diff'},
    '2-mainintro_a': {'rjw_bookend_sky', 'rjw_bookend_sky_i'},
    '3-2locker_b': {'lw_bigsky4_diff', 'si_turqsky_dm'},
    '3-2locker_introa': {'lw_mistyclouds_diff'},
    'waterfall': {'sn_tortuga_evening_skydome_diff'},
    '3-2locker_midtrob': {'si_turqsky_dm_ak'},
    '3-2locker_outro': {
        'lw_cutscenesunsetlayers_pt1',
        'lw_cutscenesunsetlayers_pt2',
        'lw_cutscenesunsetlayers_pt3',
        'lw_cutscenesunsetlayers_pt4',
        'lw_morning1_diff',
    },
    'dalmascell': {'lw_bigsky4_diff'},
    '3-3dutchmanescape_introa': {'de_stormynightsky_noalpha'},
    '3-4shipwreckcove_a': {'ga_nightsky_02_diff'},
    '3-5maelstrom_midtro1': {'ak_sky_maelstrom', 'ak_sky_maelstrom02', 'ak_sky_maelstrom_alpha'},
    '3-mainoutro_a': {'lw_sunset1_diff'},
    '3-mainoutro_b': {'lw_bigsky5_diff'},
    '3-postcredits': {'jb_goldypalesky'},
    '4-2queenann_a': {'lw_earlynightsky'},
    '4-2queenann_b': {'si_qar_nightsky'},
    '4-3whitecap_a': {'ga_nightsky_03_diff'},
    '4-3whitecap_outrob': {'dh_film4sky3'},
    '4-4poncedeleon_a': {'cl_cloudscroll2'},
    '4-4poncedeleon_b': {'cl_nightsky'},
    '4-4poncedeleon_intro': {'rjw_ponce_intro_sky'},
    '4-mainintro': {'sh_skydome_01'},
    'hub_a': {'cl_rylothclouds2'},
    'titles': {'lw_overcastsky_diff'},
}


def scenes(paths):
    result = {}
    seen = set()
    for path in paths:
        if not path.startswith('levels/') or not path.endswith('_nxg.gsc'):
            continue
        scene = Path(path).name.removesuffix('_nxg.gsc')
        if scene not in SOURCES:
            continue
        if scene in seen:
            raise ValueError(f'Ambiguous scene for the skies: {scene}')
        seen.add(scene)
        result[path] = scene, SOURCES[scene]
    if missing := SOURCES.keys() - seen:
        raise ValueError(f'Sky scenes missing: {sorted(missing)}')
    return result


def configure(entry, stem):
    # Limit to 4096 wide and 2048 high for the 32-bit process.
    if entry['w'] > 1024 or entry['h'] > 512:
        entry['scale'] = 2
    # Square images are layers, and the four sunset phases are framed
    # backgrounds. Their ends are not contiguous.
    if entry['w'] > entry['h'] and not stem.startswith('lw_cutscenesunsetlayers_'):
        entry['wrap_x'] = 32


# Match the artwork since one sky can have different lighting in gameplay
# and cutscenes. Leave moonlit skies, mist and masks alone.
DAY = {
    'lw_bigbasesky_test2', 'lw_bigsky2_diff', 'lw_bigsky2greener_diff',
    'sh_lw_bigsky2greener_diff', 'lw_bigsky4_diff', 'lw_bigsky5_diff',
    'lw_bigsky8_diff', 'si_turqsky_dm', 'si_turqsky_dm_ak', 'rjw_ponce_intro_sky',
}
STORM = {
    'lw_overcastsky_diff', 'ak_sky_maelstrom', 'ak_sky_maelstrom02', 'ak_sky_maelstrom_alpha',
    'lw_stormynightskydarker_diff', 'lw_stormynightskydarkernoalpha_diff',
    'de_stormynightsky', 'de_stormynightsky_noalpha',
}
SUNSET = {
    'lw_sunset1_diff', 'lw_faralphaclouds_diff', 'dh_film4sky3', 'lw_morning1_diff',
    *(f'lw_cutscenesunsetlayers_pt{i}' for i in range(1, 5)),
}


def cloud_light(luma, wrap):
    """Shade broad cloud banks and their smaller folds at the same angular scale across resolutions."""
    h, w = luma.shape
    small = cv2.resize(luma, (1024, 1024*h//w), interpolation=cv2.INTER_AREA)
    border = cv2.BORDER_WRAP if wrap else cv2.BORDER_REPLICATE
    margin = 96  # Beyond the support of the widest Gaussian.
    padded = cv2.copyMakeBorder(small, 0, 0, margin, margin, border)
    folds = cv2.GaussianBlur(padded, (0, 0), 2)
    banks = cv2.GaussianBlur(padded, (0, 0), 9)
    sky = cv2.GaussianBlur(padded, (0, 0), 22)
    # Upper faces look into the light, lower faces into the cloud's shadow.
    slope = cv2.Sobel(banks, cv2.CV_32F, 0, 1, scale=1/8)
    light = 0.36 * (folds - banks) + 0.48 * (banks - sky) + 3 * slope
    # Keep both neighbours while interpolating the boundary pixels.
    edge = margin * w // small.shape[1]
    return cv2.resize(light, (w + 2*edge, h))[:, edge:edge+w]


def relight(entry, hd):
    stem = Path(entry['texture']).stem.lower()
    if stem not in DAY | STORM | SUNSET:
        return hd
    rgba = np.array(hd)
    rgb = rgba[:, :, :3].astype(np.float32)
    luma = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    light = cloud_light(luma, bool(entry.get('wrap_x')))
    if stem in DAY:
        # Cool the shaded whites without outlining them against clear blue.
        cloud = np.clip(1 - (rgb[:, :, 2] - rgb[:, :, 0]) / 75, 0, 1)
        shade = np.clip((235 - luma) / 65, 0, 1)
        tint = np.array([18, 11, 3], dtype=np.float32)
        delta = cloud[:, :, None] * (light[:, :, None] - shade[:, :, None] * tint)
    elif stem in STORM:
        # Keep a floor under dark fronts so the rigging stays legible.
        base = np.clip((165 - luma) / 80, 0, 1)
        delta = np.maximum(1.45 * light - 18 * base, -0.22 * luma)[:, :, None]
    else:
        # One exposure-independent curve and one horizon for all four phases.
        # The sun itself stays white. Only tint the light already in the image.
        y = np.linspace(0, 1, hd.height, dtype=np.float32)[:, None]
        glow = np.exp(-((y - 0.94) / 0.33)**2) * (luma / 255) * (1 - luma / 255) * 4
        tint = np.array([23, 3, -18], dtype=np.float32)
        delta = light[:, :, None] + glow[:, :, None] * tint
    # A fixed sub-level dither avoids contouring and stays still between phases.
    noise = np.random.default_rng(84).random(luma.shape, dtype=np.float32)
    if entry.get('wrap_x'):
        # Preserve the seam already joined in premultiplied color by ui_hd.
        delta[:, 0] = delta[:, -1] = (delta[:, 0] + delta[:, -1]) * 0.5
        noise[:, -1] = noise[:, 0]
    rgb += delta * (rgba[:, :, 3:4].astype(np.float32) / 255)
    rgba[:, :, :3] = np.clip(rgb + noise[:, :, None], 0, 255)
    return Image.fromarray(rgba)
