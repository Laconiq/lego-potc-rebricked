"""Validate portrait revisions for the HD pack and the local agent hooks."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'assets/portraits'


def sha(path):
    if not path.is_file():
        raise ValueError(f'Missing portrait input or output: {path}')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def layouts():
    result = {}
    for layout in json.loads((ART / 'layouts.json').read_bytes()).values():
        for name in layout['variants']:
            file = f'portraits-{name}.png'
            if file in result:
                raise ValueError(f'Duplicate portrait: {file}')
            result[file] = layout
    return result


def sources(layout):
    return [f'assets/{plate[0]}' for plate in layout['plates']] + layout.get('sources', [])


def check_portraits(folder, batch=None, manifest=None):
    """Match the exact revisions rendered by portraits.cjs, including every shared plate."""
    targets = layouts()
    proofs = json.loads((manifest or ART / 'approved.json').read_bytes())
    for file, record in proofs.items():
        if file not in targets:
            raise ValueError(f'Missing portrait layout for {file}')
        layout = targets[file]
        offset = layout.get('offsets', {}).get(file[10:-4], [0, 0])
        inputs = {path: sha(ROOT / path) for path in sources(layout)}
        if batch and not layout.get("cutout"):
            base = sha(batch / file)
        elif manifest:
            base = sha(folder / ('before-' + file))
        else:
            base = record['base']
            for path, digest in inputs.items():
                if path.startswith(('assets/hats/', 'assets/animals/')) and sha(folder / path[7:]) != digest:
                    raise ValueError(f'Packed print differs from portrait source: {path}')
        proof = dict(base=base, inputs=inputs, png=sha(folder / file))
        data = json.dumps([file, layout['plates'], offset, proof], separators=(',', ':'), ensure_ascii=False)
        revision = hashlib.sha256(data.encode()).hexdigest()
        if record != dict(revision=revision, **proof):
            raise ValueError(f'Stale portrait: {file}. Run portrait-sync and rebuild the prints.')
    return set(proofs)
