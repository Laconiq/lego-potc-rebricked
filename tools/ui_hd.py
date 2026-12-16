"""Extrait les textures du pack et lance Real-ESRGAN sans écrire dans le jeu."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

import cv2
import numpy as np
from PIL import Image

import dat
import figurines
import particles
import skies
from lz2k import decompress

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'build/realesrgan/realesrgan-ncnn-vulkan.exe'
MODEL = 'realesrgan-x4plus-anime'
OUT = ROOT / 'extracted/ui'
THINGS = 'stuff/things_nxg.gsc'

# Dessins des écrans de chargement, sans les normales ni les cartes de lumière.
LOADING = {
    'levels/loading/loading_nxg.gsc': ('jour', {
        'wavetex', 'lw_corrugatedcard', 'loadingback', 'cl_rope_diff', 'clouds',
        'black pearl new layout', 'captains', 'jack in sea', 'dutchman', 'empress',
        'sea serpent', 'qar', 'blackbeard',
    }),
    'levels/loadingnight/loadingnight_nxg.gsc': ('nuit', {
        'wavetex', 'lw_corrugatedcard', 'night sky', 'cl_rope_diff',
    }),
    'stuff/loading_nxg.gsc': ('film', {
        'film1_textures1', 'film1_textures2', 'film1_textures3', 'loadingback', 'lw_corrugatedcard',
    }),
}

# La scène commune et le premier film partagent la même mer. L'index du
# pack déduplique les DDS identiques, y compris les nuages des autres films.
SEA = {'lw_bigsolidcalmsea_diff', 'lw_bigsolidchoppysea1_diff'}
PROGRESS = {
    'levels/statusscreen/statusscreen_nxg.gsc': ('mer', SEA),
    'stuff/status_screen/e1_status_screen_nxg.gsc': ('film1', SEA),
    'stuff/status_screen/e2_status_screen_nxg.gsc': ('film2', {
        'y2status_screen_clouds', 'y2status_screen_clouds_alpha', 'y2status_screen_flare',
        'y2status_screen_clouds_overlay', 'y2status_screen_clouds_overlayb',
        'y2status_screen_clouds_overlayc', 'y2status_screen_flare2',
    }),
    'stuff/status_screen/e3_status_screen_nxg.gsc': ('film3', {
        'status_clouds_overlay', 'y3status_backdrop1', 'y3status_backdrop1_alpha', 'minikitglow',
    }),
    'stuff/status_screen/e4_status_screen_nxg.gsc': ('film4', {
        'status_clouds_overlay', 'y4status_screen_clouds', 'y4status_screen_clouds_alpha',
        'nd_waterfall1',
    }),
    'stuff/status_screen/status_screen_nxg.gsc': ('commun', {'status_clouds', 'status_clouds_overlay'}),
}
SKIES = skies.scenes(dat.A)
FIRE = 'levels/vfx/vfx_fire/vfx_fire_nxg.gsc'
FLAMES = {f'flamea_anim_{i}' for i in range(32)}
SCENES = LOADING | PROGRESS | SKIES | {FIRE: ('feu', FLAMES)}

# Ce conteneur inclut aussi des textures de scène, des masques et des normales.
HUD_NAMES = {
    'icon_greyscale', 'icon_gold', 'icon_shadow', 'heart_full', 'heart_silver',
    'heart_water', 'tick2', 'coin_side', 'coin_sideadd', 'hint1', 'compassx',
    'piratestarget1', 'piratestarget2', 'standtarget', 'standtarget2',
    'standtarget_default', 'standtarget_sword', 'standtarget_torch',
    'standtargetcentre', 'fancyarrow', 'fancyarrowgreen', 'fancyarrowblue',
}


def texture_names(data, offsets):
    """Lit la table META du GSC dans l'ordre des DDS, y compris les cubemaps."""
    meta = data.rfind(b'ATEM', 0, offsets[0])
    if meta < 0 or struct.unpack_from('>I', data, meta+8)[0] != len(offsets):
        raise ValueError('Table des noms de textures absente ou incomplète')
    pos = meta + 12
    names = []
    for _ in offsets:
        length, = struct.unpack_from('>I', data, pos)
        pos += 4
        raw = data[pos:pos+length]
        pos += length
        if pos > offsets[0] or not raw.endswith(b'\0'):
            raise ValueError('Nom de texture GSC invalide')
        names.append(raw[:-1].decode('latin1').replace('\\', '/'))
    return names


# Les personnages jouables et les doublures des cinématiques piochent dans
# la même bibliothèque. Les minuscules nuanciers de plastique restent en place.
FIGURES = {p for p in dat.A if p.startswith(figurines.ROOT)
           and p.endswith('_nxg.tex') and not figurines.keep_original(p)}


def category(path):
    if path in FIGURES or figurines.is_model(path):
        return 'Figurines'
    if path == FIRE or path in particles.SHEETS:
        return 'Particules'
    if path in SKIES:
        return 'Ciels'
    if path in PROGRESS:
        return 'Progression'
    if path in LOADING:
        return 'Chargements'
    # Les archives par langue ne contiennent que le logo.
    if re.fullmatch(r'levels/titles/titles_[a-z]+_nxg\.gsc', path):
        return 'Logos'
    if path.startswith('stuff/icons/') and path.endswith(('.tex', '_nxg.gsc')):
        return 'Portraits'
    if path.startswith('levels/compassicons/') and path.endswith('_nxg.gsc'):
        return 'Boussole'
    if path in (THINGS, 'commonobjects/cut_hudbits_nxg.gsc'):
        return 'HUD'
    if path.startswith('framework-data/gui/textures/') and path.endswith('.tex'):
        return 'Menus'
    if path.startswith(('framework-data/gui/font/buttons_', 'gui/textures/controller_')):
        if path.endswith(('.ft2', '.tex')):
            return 'Commandes'
    if path.startswith('gui/font/') and path.endswith('.ft2'):
        return 'Polices'


def dds_digest(data, start, w, h, fmt):
    """Empreinte du niveau principal compressé, sans en-tête ni mipmaps."""
    size = ((w+3)//4) * ((h+3)//4) * (8 if fmt == 'DXT1' else 16)
    blocks = memoryview(data)[start+128:start+128+size]
    if len(blocks) != size:
        raise ValueError(f'DDS tronqué à la position {start}')
    return hashlib.sha256(blocks).hexdigest()


def extract():
    originals = OUT / 'original'
    originals.mkdir(parents=True, exist_ok=True)
    entries = []
    for path in sorted(dat.A):
        default_group = category(path)
        if not default_group:
            continue
        data, compressed = dat.rd(path)
        if compressed:
            data = decompress(data, dat.A[path][1][2])
        offsets = [m.start() for m in re.finditer(rb'DDS \x7c\x00\x00\x00', data)]
        model = figurines.is_model(path)
        if not offsets and model and path not in figurines.EXTRAS:
            continue  # les expressions animées peuvent être entièrement en géométrie
        if not offsets:
            raise ValueError(f'DDS absent de {path}')
        names = texture_names(data, offsets) if model or path == THINGS or path in SCENES else None
        for index, start in enumerate(offsets):
            group = default_group
            name = Path(path).stem.removesuffix('_nxg')
            # Deux dessins différents portent le nom head_clanker dans body et heads.
            if path in FIGURES and '/body/' in path and not name.startswith('body_'):
                name = 'body_' + name
            if model:
                name = figurines.print_name(path, names[index])
                if not name:
                    continue
            elif path in SCENES:
                scene, selected = SCENES[path]
                # La première image des flammes est nommée flameA, les suivantes flamea.
                stem = Path(names[index]).stem.lower()
                if stem not in selected:
                    continue
                name = scene + '-' + stem.replace(' ', '_')
            elif names:
                name = Path(names[index]).stem
                stud = re.fullmatch(r'stud_pickup_(silver|blue|purple)_64\.(\d+)', name)
                if stud:
                    group = 'Pièces'
                    name = f'{stud[1]}_{int(stud[2]):02d}'
                elif name not in HUD_NAMES:
                    continue
            elif len(offsets) > 1:
                name += f'_{index+1}'
            end = offsets[index+1] if index+1 < len(offsets) else len(data)
            dds = data[start:end]
            fmt = dds[84:88].decode('ascii')
            if fmt not in ('DXT1', 'DXT5'):
                raise ValueError(f'{path} au format {fmt}')
            with Image.open(io.BytesIO(dds)) as image:
                w, h = image.size
                prefix = 'pieces' if group == 'Pièces' else group.lower()
                filename = f'{prefix}-{name}.png'
                rgba = image.convert('RGBA')
                if path in FIGURES and rgba.getcolors(1):
                    continue
                empty = rgba.getchannel('A').getbbox() is None
                rgba.save(originals / filename)
            digest = dds_digest(dds, 0, w, h, fmt)
            entries.append(dict(file=filename, name=name, group=group, source=path,
                                offset=start, format=fmt, w=w, h=h, sha256=digest,
                                empty=empty))
            if names:
                entries[-1]['texture'] = names[index]
            # Plusieurs grandes planches coexistent dans le processus 32 bits.
            if path in SKIES:
                skies.configure(entries[-1], stem)
            elif group == 'Figurines' and max(w, h) >= 512:
                entries[-1]['scale'] = 2
            elif path in SCENES and max(w, h) >= 1024:
                entries[-1]['scale'] = 2
            if path in PROGRESS and stem in SEA:
                entries[-1]['wrap'] = 32
    figurines.validate(entries)
    if {Path(e['texture']).stem.lower() for e in entries if e['source'] == FIRE} != FLAMES:
        raise ValueError('Séquence de flammes incomplète')
    if particles.SHEETS.keys() - {e['source'] for e in entries if not e['empty']}:
        raise ValueError('Planches de particules incomplètes')
    expected = sum(len(names) for _, names in SKIES.values())
    found = [e for e in entries if e['source'] in SKIES and not e['empty']]
    if len(found) != expected or len({e['sha256'] for e in found}) != expected:
        raise ValueError('Inventaire des ciels incomplet ou dupliqué')
    if not entries or len({e['file'] for e in entries}) != len(entries):
        raise ValueError('Inventaire vide ou doublon de nom')
    return entries


def margins(entry, scale=1):
    both = entry.get('wrap', 0)
    return scale * entry.get('wrap_x', both), scale * both


def prepare(entry, inputs):
    # Prolonger la couleur sous les pixels invisibles avant le passage du réseau.
    # Sans cela le noir des blocs DXT contamine les bords sur fond clair.
    file = entry['file']
    with Image.open(OUT / 'original' / file) as image:
        rgba = np.array(image)
    if entry['source'] in particles.SHEETS:
        particles.prepare(entry, rgba, inputs)
        return False
    rgb, alpha = rgba[:, :, :3], rgba[:, :, 3]
    clear = alpha == 0
    # Les flammes ont un halo coloré jusque dans les pixels transparents.
    # Ne pas étendre le feu sur le fond noir utilisé en mélange additif.
    if entry['source'] != FIRE and clear.any() and not clear.all():
        _, labels = cv2.distanceTransformWithLabels(
            clear.astype('uint8'), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        rgb[clear] = rgb[~clear][labels[clear] - 1]
    # La mer se répète sur les deux axes, les panoramas seulement en largeur.
    # Donner au réseau le bord opposé comme voisin avant de retirer la marge.
    px, py = margins(entry)
    if px or py:
        rgb = cv2.copyMakeBorder(rgb, py, py, px, px, cv2.BORDER_WRAP)
    Image.fromarray(rgb).save(inputs / file)
    # Le DXT1 ne laisse qu'un bit de transparence. Lisser le masque séparément.
    use_mask = ((entry['format'] == 'DXT1' and clear.any()) or entry['group'] == 'Polices'
                or entry['source'] == FIRE)
    if use_mask:
        Image.fromarray(alpha).convert('RGB').save(inputs / ('mask-' + file))
    return use_mask


def restore_pencil(src, hd):
    """Réinjecte les hachures et le grain du papier perdus à l'agrandissement."""
    # Comparer les luminances à la même échelle pour ne reprendre que les
    # détails manquants, sans doubler les traits déjà reconstruits.
    original = np.asarray(src.convert('L'), dtype=np.float32)
    reduced = cv2.resize(np.asarray(hd.convert('L'), dtype=np.float32),
                         src.size, interpolation=cv2.INTER_AREA)
    delta = original - reduced
    detail = delta - cv2.GaussianBlur(delta, (0, 0), 2.0)

    # Écarter les contours francs et les bords transparents des découpes.
    span = cv2.dilate(reduced, None) - cv2.erode(reduced, None)
    weight = np.clip((80 - span) / 60, 0, 1)
    weight[cv2.erode(np.asarray(src.getchannel('A')), None) < 255] = 0
    residual = cv2.resize(weight * np.clip(detail, -32, 32), hd.size,
                          interpolation=cv2.INTER_CUBIC)
    pixels = np.array(hd)
    # Même correction sur chaque canal, sans modifier la transparence.
    for channel in range(3):
        value = pixels[:, :, channel] + residual
        pixels[:, :, channel] = np.clip(np.rint(value), 0, 255)
    return Image.fromarray(pixels)


def join_clouds(hd):
    """Raccord des calques de nuages dont l'opacité diffère aux deux bords."""
    # Le réseau ne traite pas l'alpha. Mélanger en couleurs prémultipliées
    # pour que le noir des pixels invisibles ne crée pas de trait sombre.
    width = 8
    left = hd.crop((0, 0, width, hd.height)).convert('RGBa')
    right = hd.crop((hd.width-width, 0, hd.width, hd.height)).convert('RGBa')
    mirror = Image.Transpose.FLIP_LEFT_RIGHT
    right = right.transpose(mirror)
    middle = Image.blend(left, right, 0.5)
    weights = np.linspace(0, 255, width, dtype='uint8')
    ramp = Image.fromarray(np.tile(weights, (hd.height, 1)))
    hd.paste(Image.composite(left, middle, ramp).convert('RGBA'), (0, 0))
    hd.paste(Image.composite(right, middle, ramp).transpose(mirror).convert('RGBA'),
             (hd.width-width, 0))


def finish(entry, results, dest, use_mask):
    file = entry['file']
    if entry['source'] in particles.SHEETS:
        with Image.open(OUT / 'original' / file) as src:
            particles.finish(entry, src, results, dest)
        return
    size = (entry['w'] * 4, entry['h'] * 4)
    with Image.open(results / file) as result, Image.open(OUT / 'original' / file) as src:
        px, py = margins(entry, 4)
        expected = (size[0] + 2*px, size[1] + 2*py)
        if result.size != expected or (not result.getbbox() and src.convert('RGB').getbbox()):
            raise ValueError(f'Résultat invalide pour {file}')
        hd = result.convert('RGB')
        if px or py:
            hd = hd.crop((px, py, px + size[0], py + size[1]))
        alpha = src.getchannel('A').resize(size, Image.Resampling.BICUBIC)
        mask = results / ('mask-' + file)
        if use_mask:
            with Image.open(mask) as inferred:
                if inferred.size != size or (not inferred.getbbox() and alpha.getbbox()):
                    raise ValueError(f'Masque invalide pour {file}')
                # Borner les écarts du réseau pour préserver les silhouettes.
                base = np.asarray(alpha, dtype=np.int16)
                refined = np.asarray(inferred.convert('L'))
                # Conserver les transitions progressives du feu d'une image à l'autre.
                limit = 24 if entry['source'] == FIRE else 72
                limited = np.clip(refined, base - limit, base + limit)
                fixed = (base == 0) | (base == 255)
                limited[fixed] = base[fixed]
                alpha = Image.fromarray(limited.astype('uint8'))
        hd.putalpha(alpha)
        if entry.get('scale') == 2:
            hd = hd.resize((2*entry['w'], 2*entry['h']), Image.Resampling.LANCZOS)
        if entry['source'] in LOADING:
            hd = restore_pencil(src, hd)
        if entry.get('wrap_x') and entry['format'] == 'DXT5':
            join_clouds(hd)
        hd.save(dest / file)


def texture_model(entry, model):
    # Le modèle d'interface découpe les nuages en aplats. Garder les nuances
    # avec le modèle photo, tout en produisant un seul dossier pour le pack.
    natural = entry['group'] in ('Ciels', 'Particules')
    return 'realesrgan-x4plus' if model == MODEL and natural else model


def upscale(entries, model, gpu):
    dest = OUT / model
    dest.mkdir(exist_ok=True)
    batches = {}
    for entry in entries:
        batches.setdefault(texture_model(entry, model), []).append(entry)
    with (dest / 'inference.log').open('wb') as log:
        for batch_model, batch in batches.items():
            upscale_batch(batch, batch_model, gpu, dest, log)


def upscale_batch(entries, model, gpu, dest, log):
    with tempfile.TemporaryDirectory(dir=ROOT / 'build') as temp:
        inputs, results = Path(temp) / 'in', Path(temp) / 'out'
        inputs.mkdir()
        results.mkdir()
        masks = [prepare(entry, inputs) for entry in entries]
        print(f'{len(entries)} textures, modèle {model}, GPU {gpu}', flush=True)
        subprocess.run([ENGINE, '-i', inputs, '-o', results, '-n', model,
                        '-s', '4', '-g', str(gpu), '-t', '256', '-f', 'png'],
                       cwd=ENGINE.parent, stdout=log, stderr=subprocess.STDOUT, check=True)
        for entry, use_mask in zip(entries, masks):
            finish(entry, results, dest, use_mask)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpu', type=int, default=0)
    parser.add_argument('--model', choices=[MODEL, 'realesrgan-x4plus', 'realesr-animevideov3'],
                        default=MODEL)
    args = parser.parse_args()
    if not ENGINE.exists():
        parser.error(f'Installer Real-ESRGAN dans {ENGINE.parent} (voir README.md)')
    entries = extract()
    upscale(entries, args.model, args.gpu)
    manifest = json.dumps(entries, ensure_ascii=False, indent=2)
    (OUT / 'manifest.json').write_text(manifest, encoding='utf-8')
    write_gallery(entries, args.model)


def write_gallery(entries, model=MODEL):
    template = Path(__file__).with_name('ui_gallery.html').read_text(encoding='utf-8')
    visible = [dict(e, model=texture_model(e, model)) for e in entries if not e['empty']]
    print(f'{len(visible)} textures visibles, {len(entries)-len(visible)} transparentes')
    page = template.replace('__MODEL__', model).replace('__ENTRIES__', json.dumps(visible))
    page = page.replace('__CONTROLS__', json.dumps((OUT / 'controls/xbox-360.png').exists()))
    translations = json.loads(Path(__file__).with_name('guides.json').read_text(encoding='utf-8'))
    languages = {code: text['name'] for code, text in translations.items()
                 if all((OUT / f'controls/{pad}-{code}.png').is_file() for pad in ('xbox', 'dual'))}
    page = page.replace('__LANGUAGES__', json.dumps(languages))
    gallery = OUT / 'index.html'
    gallery.write_text(page, encoding='utf-8')
    print(gallery)


if __name__ == '__main__':
    main()
