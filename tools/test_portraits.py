"""Exercise both hook events and stale review handling without any game data."""
import guard
guard.limit()

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HOOK = '.claude/hooks/portrait_sync.py'


def run(folder):
    def command(*args, data=None, success=True):
        result = subprocess.run(args, cwd=folder, text=True, capture_output=True, input=data)
        assert (result.returncode == 0) == success, result.stderr
        return result.stdout.strip()

    def event(name='Stop', active=False):
        data = dict(hook_event_name=name, session_id='fixture', stop_hook_active=active)
        return command(sys.executable, '-B', HOOK, data=json.dumps(data))

    def git(*args):
        return command('git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                       '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=NUL', *args)

    for name in (HOOK, 'tools/portrait_check.py', 'tools/portraits.cjs', 'tools/portrait_review.html'):
        (folder / name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / name, folder / name)
    portraits = folder / 'assets/portraits'
    portraits.mkdir(parents=True)
    (portraits / 'approved.json').write_text('{}')
    batch = folder / 'extracted/ui/realesrgan-x4plus-anime'
    batch.mkdir(parents=True)
    (folder / 'captures').mkdir()
    (folder / 'assets/hats').mkdir()
    (folder / '.gitignore').write_text('build/\ncaptures/\nextracted/\n')
    layout = dict(reference=['ref.png', .5, .5, .2], variants={'a': 'A', 'b': 'B'},
                  plates=[['hats/test.png', 0, 0, 512, 512, 0, 1]])
    (portraits / 'layouts.json').write_text(json.dumps({'pair': layout}))
    names = ['portraits-a.png', 'portraits-b.png']
    entries = [dict(group='Portraits', file=file, sha256=file) for file in names]
    (batch.parent / 'manifest.json').write_text(json.dumps(entries))

    # Use solid synthetic swatches. No extracted images or real approvals enter this fixture.
    module = ROOT / 'build/portraits/node_modules/pngjs'
    command('node', '-e', """
        const {PNG} = require(process.argv[1]), fs = require('fs')
        const image = new PNG({width:512, height:512})
        image.data.fill(255)
        for (const file of process.argv.slice(2)) fs.writeFileSync(file, PNG.sync.write(image))
    """, module, 'captures/ref.png', *(batch / f for f in names))
    git('init', '-q')
    git('add', '.')
    git('commit', '-qm', 'test: set up portrait fixture')
    event('SessionStart')
    assert not event()
    face = folder / 'assets/faces'
    face.mkdir()
    (face / 'new.png').write_bytes(b'new')
    assert 'unmapped' in event()
    assert not event(active=True)
    (face / 'new.png').unlink()
    part = 'assets/hats/test.png'
    shutil.copyfile(folder / 'captures/ref.png', folder / part)
    assert all(f in event() for f in names)
    git('add', part)
    assert json.loads(event())['decision'] == 'block'
    git('commit', '-qm', 'test: change shared part')
    assert 'test.png' in event()
    command('node', 'tools/portraits.cjs', 'review')
    assert not event()
    gallery = folder / 'captures/portraits'
    proofs = json.loads((gallery / 'proofs.json').read_bytes())
    (gallery / names[1]).write_bytes(b'bad')
    assert 'test.png' in event()
    votes = [dict(file=f, revision=proofs[f]['revision'], vote=v) for f, v in zip(names, ['yes', 'no'])]
    (folder / 'votes.json').write_text(json.dumps(votes))
    command('node', 'tools/portraits.cjs', 'approve', '.', 'votes.json')
    assert list(json.loads((portraits / 'approved.json').read_bytes())) == [names[0]]
    dest = folder / 'build/ui'
    dest.mkdir()
    command('node', '-e', "require('./tools/portraits.cjs').build(process.argv[1], process.argv[2])", batch, dest)
    assert [p.name for p in dest.iterdir()] == names[:1]
    assert (dest / names[0]).read_bytes() == (gallery / names[0]).read_bytes()
    (dest / 'hats').mkdir()
    shutil.copyfile(folder / part, dest / 'hats/test.png')
    assert names[1] in event() and names[0] not in event()
    (dest / 'hats/test.png').write_bytes(b'wrong plate')
    assert names[0] in event()
    votes[0]['revision'] = 'obsolete'
    (folder / 'votes.json').write_text(json.dumps(votes))
    command('node', 'tools/portraits.cjs', 'approve', '.', 'votes.json', success=False)
    (folder / part).unlink()
    assert 'test.png' in event()
    command(sys.executable, '-B', HOOK, '--outside', 'Only a hidden surface changed', part)
    assert not event()
    (folder / part).write_bytes(b'revised')
    assert 'test.png' in event()


if __name__ == '__main__':
    parent = ROOT / 'build/portraits'
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        run(Path(tmp))
    print('Portrait checks passed')
