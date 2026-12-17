"""Extracts the pack textures and runs Real-ESRGAN without writing to the game."""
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
import minifigs
import particles
import skies

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'build/realesrgan/realesrgan-ncnn-vulkan.exe'
MODEL = 'realesrgan-x4plus-anime'
OUT = ROOT / 'extracted/ui'
THINGS = 'stuff/things_nxg.gsc'

# Artwork of the loading screens, without normal maps or light maps.
LOADING = {
    'levels/loading/loading_nxg.gsc': ('day', {
        'wavetex', 'lw_corrugatedcard', 'loadingback', 'cl_rope_diff', 'clouds',
        'black pearl new layout', 'captains', 'jack in sea', 'dutchman', 'empress',
        'sea serpent', 'qar', 'blackbeard',
    }),
    'levels/loadingnight/loadingnight_nxg.gsc': ('night', {
        'wavetex', 'lw_corrugatedcard', 'night sky', 'cl_rope_diff',
    }),
    'stuff/loading_nxg.gsc': ('film', {
        'film1_textures1', 'film1_textures2', 'film1_textures3', 'loadingback', 'lw_corrugatedcard',
    }),
}

# The common scene and the first film share the same sea. The pack index
# deduplicates identical DDS files, including the clouds of the other films.
SEA = {'lw_bigsolidcalmsea_diff', 'lw_bigsolidchoppysea1_diff'}
PROGRESS = {
    'levels/statusscreen/statusscreen_nxg.gsc': ('sea', SEA),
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
    'stuff/status_screen/status_screen_nxg.gsc': ('common', {'status_clouds', 'status_clouds_overlay'}),
}
SKIES = skies.scenes(dat.A)
FIRE = 'levels/vfx/vfx_fire/vfx_fire_nxg.gsc'
FLAMES = {f'flamea_anim_{i}' for i in range(32)}
PROPS = {
    'commonobjects/cut_compass_nxg.gsc': ('', {'compass_base', 'compass_needle'}),
    'commonobjects/cut_daveychestsmall_nxg.gsc': ('', {'chestdecal1', 'chestdecal2a', 'chestdecal2b', 'chestdecal3'}),
}
SCENES = LOADING | PROGRESS | SKIES | PROPS | {FIRE: ('fire', FLAMES)}

# This container also holds scene textures, masks and normal maps.
HUD_NAMES = {
    'icon_greyscale', 'icon_gold', 'icon_shadow', 'heart_full', 'heart_silver',
    'heart_water', 'tick2', 'coin_side', 'coin_sideadd', 'hint1', 'compassx',
    'piratestarget1', 'piratestarget2', 'standtarget', 'standtarget2',
    'standtarget_default', 'standtarget_sword', 'standtarget_torch',
    'standtargetcentre', 'fancyarrow', 'fancyarrowgreen', 'fancyarrowblue',
}


def texture_names(data, offsets):
    """Reads the GSC META table in DDS order, cubemaps included."""
    meta = data.rfind(b'ATEM', 0, offsets[0])
    if meta < 0 or struct.unpack_from('>I', data, meta+8)[0] != len(offsets):
        raise ValueError('Texture name table missing or incomplete')
    pos = meta + 12
    names = []
    for _ in offsets:
        length, = struct.unpack_from('>I', data, pos)
        pos += 4
        raw = data[pos:pos+length]
        pos += length
        if pos > offsets[0] or not raw.endswith(b'\0'):
            raise ValueError('Invalid GSC texture name')
        names.append(raw[:-1].decode('latin1').replace('\\', '/'))
    return names


# Playable characters and cutscene stand-ins draw from the same library.
# The tiny plastic color swatches stay as they are.
MINIFIGS = {p for p in dat.A if p.startswith(minifigs.ROOT)
            and p.endswith('_nxg.tex') and not minifigs.keep_original(p)}


def category(path):
    if path in PROPS:
        return 'Props'
    if path in MINIFIGS or minifigs.is_model(path):
        return 'Minifigs'
    if path == FIRE or path in particles.SHEETS:
        return 'Particles'
    if path in SKIES:
        return 'Skies'
    if path in PROGRESS:
        return 'Progress'
    if path in LOADING:
        return 'Loading'
    # The per-language archives only hold the logo.
    if re.fullmatch(r'levels/titles/titles_[a-z]+_nxg\.gsc', path):
        return 'Logos'
    if path.startswith('stuff/icons/') and path.endswith(('.tex', '_nxg.gsc')):
        return 'Portraits'
    if path.startswith('levels/compassicons/') and path.endswith('_nxg.gsc'):
        return 'Compass'
    if path in (THINGS, 'commonobjects/cut_hudbits_nxg.gsc'):
        return 'HUD'
    if path.startswith('framework-data/gui/textures/') and path.endswith('.tex'):
        return 'Menus'
    if path.startswith(('framework-data/gui/font/buttons_', 'gui/textures/controller_')):
        if path.endswith(('.ft2', '.tex')):
            return 'Controls'
    if path.startswith('gui/font/') and path.endswith('.ft2'):
        return 'Fonts'


def dds_digest(data, start, w, h, fmt):
    """Digest of the compressed top level, without header or mipmaps."""
    size = ((w+3)//4) * ((h+3)//4) * (8 if fmt == 'DXT1' else 16)
    blocks = memoryview(data)[start+128:start+128+size]
    if len(blocks) != size:
        raise ValueError(f'DDS truncated at position {start}')
    return hashlib.sha256(blocks).hexdigest()


def extract():
    originals = OUT / 'original'
    originals.mkdir(parents=True, exist_ok=True)
    entries = []
    for path in sorted(dat.A):
        default_group = category(path)
        if not default_group:
            continue
        data = dat.load(path)
        offsets = [m.start() for m in re.finditer(rb'DDS \x7c\x00\x00\x00', data)]
        model = minifigs.is_model(path)
        if not offsets and model and path not in minifigs.EXTRAS:
            continue  # animated expressions can be pure geometry
        if not offsets:
            raise ValueError(f'No DDS in {path}')
        names = texture_names(data, offsets) if model or path == THINGS or path in SCENES else None
        for index, start in enumerate(offsets):
            group = default_group
            name = Path(path).stem.removesuffix('_nxg')
            # Two different images are named head_clanker in body and heads.
            if path in MINIFIGS and '/body/' in path and not name.startswith('body_'):
                name = 'body_' + name
            if model:
                name = minifigs.print_name(path, names[index])
                if not name:
                    continue
            elif path in SCENES:
                scene, selected = SCENES[path]
                # The first flame frame is named flameA, the following ones flamea.
                stem = Path(names[index]).stem.lower()
                if stem not in selected:
                    continue
                name = (scene + '-' if scene else '') + stem.replace(' ', '_')
            elif names:
                name = Path(names[index]).stem
                stud = re.fullmatch(r'stud_pickup_(silver|blue|purple)_64\.(\d+)', name)
                if stud:
                    group = 'Studs'
                    name = f'{stud[1]}_{int(stud[2]):02d}'
                elif name not in HUD_NAMES:
                    continue
            elif len(offsets) > 1:
                name += f'_{index+1}'
            end = offsets[index+1] if index+1 < len(offsets) else len(data)
            dds = data[start:end]
            fmt = dds[84:88].decode('ascii')
            if fmt not in ('DXT1', 'DXT5'):
                raise ValueError(f'{path} has format {fmt}')
            with Image.open(io.BytesIO(dds)) as image:
                w, h = image.size
                prefix = group.lower()
                filename = f'{prefix}-{name}.png'
                rgba = image.convert('RGBA')
                if path in MINIFIGS and rgba.getcolors(1):
                    continue
                empty = rgba.getchannel('A').getbbox() is None
                rgba.save(originals / filename)
            digest = dds_digest(dds, 0, w, h, fmt)
            entries.append(dict(file=filename, name=name, group=group, source=path,
                                offset=start, format=fmt, w=w, h=h, sha256=digest,
                                empty=empty))
            if names:
                entries[-1]['texture'] = names[index]
            # Several large sheets coexist in the 32-bit process.
            if path in SKIES:
                skies.configure(entries[-1], stem)
            elif group == 'Minifigs' and max(w, h) >= 512:
                entries[-1]['scale'] = 2
            elif path in SCENES and max(w, h) >= 1024:
                entries[-1]['scale'] = 2
            if path in PROGRESS and stem in SEA:
                entries[-1]['wrap'] = 32
    minifigs.validate(entries)
    if {Path(e['texture']).stem.lower() for e in entries if e['source'] == FIRE} != FLAMES:
        raise ValueError('Incomplete flame sequence')
    if particles.SHEETS.keys() - {e['source'] for e in entries if not e['empty']}:
        raise ValueError('Incomplete particle sheets')
    expected = sum(len(names) for _, names in SKIES.values())
    found = [e for e in entries if e['source'] in SKIES and not e['empty']]
    if len(found) != expected or len({e['sha256'] for e in found}) != expected:
        raise ValueError('Sky inventory incomplete or duplicated')
    if not entries or len({e['file'] for e in entries}) != len(entries):
        raise ValueError('Empty inventory or duplicate name')
    return entries


def margins(entry, scale=1):
    both = entry.get('wrap', 0)
    return scale * entry.get('wrap_x', both), scale * both


def extend_color(rgb, clear):
    """Keep black DXT blocks from bleeding into cutout edges during upscaling."""
    if clear.any() and not clear.all():
        _, labels = cv2.distanceTransformWithLabels(
            clear.astype('uint8'), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        rgb[clear] = rgb[~clear][labels[clear] - 1]


def prepare(entry, inputs):
    file = entry['file']
    with Image.open(OUT / 'original' / file) as image:
        rgba = np.array(image)
    if entry['source'] in particles.SHEETS:
        particles.prepare(entry, rgba, inputs)
        return False
    rgb, alpha = rgba[:, :, :3], rgba[:, :, 3]
    clear = alpha == 0
    # Flames have a colored halo even in the transparent pixels.
    # Do not extend the fire over the black background used for additive blending.
    if entry['source'] != FIRE:
        extend_color(rgb, clear)
    # The sea repeats on both axes, panoramas only in width.
    # Give the network the opposite edge as a neighbor before removing the margin.
    px, py = margins(entry)
    if px or py:
        rgb = cv2.copyMakeBorder(rgb, py, py, px, px, cv2.BORDER_WRAP)
    Image.fromarray(rgb).save(inputs / file)
    # DXT1 only keeps one bit of transparency. Smooth the mask separately.
    use_mask = ((entry['format'] == 'DXT1' and clear.any()) or entry['group'] == 'Fonts'
                or entry['source'] == FIRE)
    if use_mask:
        Image.fromarray(alpha).convert('RGB').save(inputs / ('mask-' + file))
    return use_mask


def restore_pencil(src, hd):
    """Puts back the hatching and paper grain lost in the upscale."""
    # Compare the luminances at the same scale so that only the missing
    # details are restored, without doubling strokes already rebuilt.
    original = np.asarray(src.convert('L'), dtype=np.float32)
    reduced = cv2.resize(np.asarray(hd.convert('L'), dtype=np.float32),
                         src.size, interpolation=cv2.INTER_AREA)
    delta = original - reduced
    detail = delta - cv2.GaussianBlur(delta, (0, 0), 2.0)

    # Skip sharp outlines and the transparent edges of cutouts.
    span = cv2.dilate(reduced, None) - cv2.erode(reduced, None)
    weight = np.clip((80 - span) / 60, 0, 1)
    weight[cv2.erode(np.asarray(src.getchannel('A')), None) < 255] = 0
    residual = cv2.resize(weight * np.clip(detail, -32, 32), hd.size,
                          interpolation=cv2.INTER_CUBIC)
    pixels = np.array(hd)
    # Same correction on each channel, leaving the transparency alone.
    for channel in range(3):
        value = pixels[:, :, channel] + residual
        pixels[:, :, channel] = np.clip(np.rint(value), 0, 255)
    return Image.fromarray(pixels)


def join_clouds(hd):
    """Joins cloud layers whose opacity differs at the two edges."""
    # The network ignores alpha. Blend in premultiplied colors so that the
    # black of the invisible pixels does not create a dark line.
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
            raise ValueError(f'Invalid result for {file}')
        hd = result.convert('RGB')
        if px or py:
            hd = hd.crop((px, py, px + size[0], py + size[1]))
        alpha = src.getchannel('A').resize(size, Image.Resampling.BICUBIC)
        mask = results / ('mask-' + file)
        if use_mask:
            with Image.open(mask) as inferred:
                if inferred.size != size or (not inferred.getbbox() and alpha.getbbox()):
                    raise ValueError(f'Invalid mask for {file}')
                # Bound the network deviations to preserve the silhouettes.
                base = np.asarray(alpha, dtype=np.int16)
                refined = np.asarray(inferred.convert('L'))
                # Keep the gradual fire transitions from one frame to the next.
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
        if entry['group'] == 'Skies':
            hd = skies.relight(entry, hd)
        hd.save(dest / file)


def texture_model(entry, model):
    # The interface model cuts clouds into flat areas. Keep the shades with
    # the photo model, while still producing a single folder for the pack.
    natural = entry['group'] in ('Skies', 'Particles')
    return 'realesrgan-x4plus' if model == MODEL and natural else model


def upscale(entries, model, gpu, missing=False):
    dest = OUT / model
    dest.mkdir(exist_ok=True)
    batches = {}
    for entry in entries:
        # Empty textures are never shipped.
        if missing and (entry['empty'] or (dest / entry['file']).exists()):
            continue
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
        print(f'{len(entries)} textures, model {model}, GPU {gpu}', flush=True)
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
    parser.add_argument('--missing', action='store_true',
                        help='only upscale textures that have no result yet; the inventory is always rebuilt')
    args = parser.parse_args()
    if not ENGINE.exists():
        parser.error(f'Install Real-ESRGAN in {ENGINE.parent} (see README.md)')
    entries = extract()
    upscale(entries, args.model, args.gpu, args.missing)
    manifest = json.dumps(entries, ensure_ascii=False, indent=2)
    (OUT / 'manifest.json').write_text(manifest, encoding='utf-8')
    write_gallery(entries, args.model)


def write_gallery(entries, model=MODEL):
    template = Path(__file__).with_name('ui_gallery.html').read_text(encoding='utf-8')
    visible = [dict(e, model=texture_model(e, model)) for e in entries if not e['empty']]
    print(f'{len(visible)} visible textures, {len(entries)-len(visible)} transparent')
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
