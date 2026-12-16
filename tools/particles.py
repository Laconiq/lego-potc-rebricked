"""Découpe les effets des planches communes avant de les agrandir séparément."""
import cv2
import numpy as np
from PIL import Image


# Dimensions de la planche, puis cases (x, y, côté) en pixels d'origine.
# Les autres cases contiennent entre autres des cœurs, des débris et des étoiles.
SHEETS = {
    'stuff/particle_nxg.tex': (256, [
        (0, 0, 64), (0, 64, 64), (128, 192, 64), (192, 192, 64),
    ]),
    'stuff/particle_02_nxg.tex': (512, [(64*i, 256, 64) for i in range(8)]),
    'stuff/particle_03_nxg.tex': (256, [
        (0, 0, 64), (64, 0, 64), (128, 0, 64), (192, 0, 64),
        (0, 64, 64), (64, 64, 64), (192, 64, 64),
        (0, 128, 128), (128, 128, 128),
    ]),
}


def tiles(entry):
    size, boxes = SHEETS[entry['source']]
    if (entry['w'], entry['h'], entry['format']) != (size, size, 'DXT5'):
        raise ValueError(f"Planche de particules inconnue : {entry['file']}")
    for x, y, side in boxes:
        yield f"{x}-{y}-{entry['file']}", x, y, side


def prepare(entry, rgba, inputs):
    # La plupart des gouttes sont dessinées uniquement dans l'alpha. Isoler
    # aussi la couleur pour éviter que le réseau ne prolonge une case voisine.
    for file, x, y, side in tiles(entry):
        tile = rgba[y:y+side, x:x+side]
        Image.fromarray(tile[:, :, :3]).save(inputs / file)
        Image.fromarray(tile[:, :, 3]).convert('RGB').save(inputs / ('mask-' + file))


def opacity(base, mask):
    """Affiner les contours sans amincir la brume ni effacer les fines gouttes."""
    base = base.astype(np.float32)
    delta = np.asarray(mask.convert('L')) - base
    limit = np.minimum(32, base * 0.4)
    delta = np.clip(delta, -limit, limit)
    # Compenser les pertes par les gains dans la même case. Sans cet équilibre
    # le réseau peut retirer près de la moitié de l'opacité d'un nuage de gouttes.
    gain = np.maximum(delta, 0)
    loss = np.maximum(-delta, 0)
    total_gain, total_loss = gain.sum(), loss.sum()
    common = min(total_gain, total_loss)
    if common:
        base += gain * (common / total_gain) - loss * (common / total_loss)
    return np.rint(base).astype('uint8')


def smoke_color(original, inferred):
    """Garder la lumière des volutes et atténuer les stries inventées par le réseau."""
    base = cv2.resize(original, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    soft = cv2.GaussianBlur(inferred, (0, 0), 1.6)
    delta = soft.astype(np.int16) - base
    return cv2.addWeighted(base, 1, np.clip(delta, -28, 28), 0.6, 0, dtype=cv2.CV_8U)


def finish(entry, src, results, dest):
    # Reproduire le filtrage bilinéaire des cases non traitées, canal par canal.
    source = np.asarray(src)
    sheet = cv2.resize(source, None, fx=4, fy=4, interpolation=cv2.INTER_LINEAR)
    for file, x, y, side in tiles(entry):
        original = source[y:y+side, x:x+side, :3]
        x, y, side = 4*x, 4*y, 4*side
        tile = sheet[y:y+side, x:x+side]
        with Image.open(results / file) as rgb, Image.open(results / ('mask-' + file)) as mask:
            if rgb.size != (side, side) or mask.size != rgb.size or not mask.getbbox():
                raise ValueError(f'Particule invalide : {file}')
            visible = tile[:, :, 3] > 0
            color = np.asarray(rgb.convert('RGB'))
            if entry['source'] == 'stuff/particle_02_nxg.tex':
                color = smoke_color(original, color)
            tile[visible, :3] = color[visible]
            tile[:, :, 3] = opacity(tile[:, :, 3], mask)
    Image.fromarray(sheet).save(dest / entry['file'])
