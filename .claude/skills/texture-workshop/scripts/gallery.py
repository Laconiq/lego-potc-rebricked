"""Build a local, offline comparison from captures/atelier-textures/<number>/v<number>.json."""
import argparse
import hashlib
import html
import json
import re
from pathlib import Path

from PIL import Image


def build(manifest, publish, vote):
    root = Path('captures/atelier-textures').resolve()
    folder = manifest.parent
    if folder.parent != root or not folder.name.isdecimal() or not re.fullmatch(r'v[1-9]\d*\.json', manifest.name):
        raise ValueError('Expected captures/atelier-textures/<number>/v<number>.json')

    def local(name):
        path = (folder / name).resolve(strict=True)
        if not path.is_file() or path.parent != folder or not re.fullmatch(r'[\w.-]+', name):
            raise ValueError(f'Expected a local filename: {name}')
        return path

    data = json.loads(manifest.read_text(encoding='utf-8-sig'))
    for key in ('title', 'texture', 'summary', 'context', 'views'):
        if not data.get(key):
            raise ValueError(f'Missing {key}')
    payload = local(data['candidate'])
    digest = hashlib.sha256(payload.read_bytes()).hexdigest()
    if data['revision'] != digest:
        raise ValueError(f'Candidate changed. Verify the captured bytes and revision: {digest}')
    if vote:
        record = json.loads(vote.read_text(encoding='utf-8-sig'))
        if (record.get('texture') != data['texture'] or record.get('revision') != digest
                or record.get('vote') not in ('yes', 'no', 'revise')):
            raise ValueError('Vote does not match this candidate')
        print(f"Matching vote: {record['vote']} for {data['texture']} {digest}")
        return
    if data.get('decision') not in (None, 'yes', 'no', 'revise'):
        raise ValueError('Invalid decision')
    for link in ('source', 'prompt'):
        if link in data:
            local(data[link])
    for view in data['views']:
        with Image.open(local(view['a'])) as a, Image.open(local(view['b'])) as b:
            if a.size != b.size or not view.get('label') or not view.get('caption'):
                raise ValueError(f'Check view: {view}')
            view['size'] = a.size
    slug = f'{folder.name}-{manifest.stem}'
    archive = root / (slug + '.html')
    index = root / 'index.html'
    marker = f'<!-- workshop {slug} {digest} -->'
    if archive.exists() and not archive.read_text(encoding='utf-8').startswith(marker):
        raise ValueError('This attempt already exists. Use a new version number.')
    history = {}
    for page in sorted(root.glob('*.html'), reverse=True):
        if page in (archive, index):
            continue
        title = re.search(r'<title>(.*?)</title>', page.read_text(encoding='utf-8'))
        if title:
            history[page.name] = html.unescape(title[1].split(' · Atelier')[0])
    data.update(folder=folder.name, attempt=manifest.stem[1:], history=history)
    template = Path(__file__).with_name('review.html').read_text(encoding='utf-8')
    title = html.escape(f"{data['title']} · {slug}")
    doc = marker + '\n' + template.replace('REVIEW_TITLE', title).replace(
        'REVIEW_DATA', json.dumps(data, ensure_ascii=False).replace('<', r'\u003c'))
    if publish and index.exists():
        old = index.read_text(encoding='utf-8')
        if not old.startswith(marker) and not any(
                page != index and page.read_text(encoding='utf-8') == old for page in root.glob('*.html')):
            raise ValueError('Archive the current index before replacing it.')
    archive.write_text(doc, encoding='utf-8')
    if publish:
        index.write_text(doc, encoding='utf-8')
    print(index if publish else archive)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--publish', action='store_true', help='also make this the local index')
    options.add_argument('--check-vote', type=Path, help='verify an exported vote without changing any files')
    args = parser.parse_args()
    build(args.manifest.resolve(strict=True), args.publish, args.check_vote)
