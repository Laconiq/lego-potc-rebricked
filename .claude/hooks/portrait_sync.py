"""Claude Code and Codex SessionStart / Stop hook for character artwork."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import portrait_check as portraits

STATE = ROOT / 'build/portraits/hooks'
GALLERY = ROOT / 'captures/portraits'
# New art folders are included by default. Cutscene props are separate PC meshes.
EXCLUDED = ('assets/scenery/', 'assets/controls/', 'assets/props/', 'assets/print-lab/', 'assets/portraits/')
BUILDERS = {'tools/animals.py', 'tools/hats.py', 'tools/minifigs.py', 'src/animals.h',
            'src/costumes.h', 'src/costume_match.h', 'src/lod.h'}


def watched(path):
    if path.startswith('assets/'):
        return not path.startswith(EXCLUDED)
    return path in BUILDERS or bool(re.search(
        r'(^|/)(?:characters?|minifigs?|faces?|hair|head|hats?|beards?|costumes?|outfits?)(?:[._/-]|$)',
        path, re.I))


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, timeout=8).decode('utf-8')


def changed():
    paths = set(git('diff', '--name-only', '--no-renames', '-z', 'HEAD', '--').split('\0'))
    paths.update(git('diff', '--cached', '--name-only', '--no-renames', '-z', 'HEAD', '--').split('\0'))
    paths.update(git('ls-files', '--others', '--exclude-standard', '-z').split('\0'))
    return sorted(p for p in paths if watched(p))


def fingerprint(path):
    return portraits.sha(ROOT / path) if (ROOT / path).is_file() else 'deleted'


def exceptions():
    file = STATE / 'outside.json'
    return json.loads(file.read_bytes()) if file.exists() else {}


def missing(paths):
    layouts = portraits.layouts()
    notes = exceptions()
    available = set()
    # The user must be able to stop to vote. Only the approved manifest is used for packing.
    if (GALLERY / 'index.html').is_file() and (GALLERY / 'proofs.json').is_file():
        try:
            available = portraits.check_portraits(GALLERY, manifest=GALLERY / 'proofs.json')
        except ValueError:
            pass
    if (ROOT / 'build/ui').is_dir():
        try:
            available.update(portraits.check_portraits(ROOT / 'build/ui'))
        except ValueError:
            pass
    for path in paths:
        targets = {file for file, layout in layouts.items() if path in portraits.sources(layout)}
        if targets and targets <= available:
            continue
        if notes.get(path, {}).get('sha256') == fingerprint(path):
            continue
        yield path + (' -> ' + ', '.join(sorted(targets - available)) if targets else ' (unmapped)')


def hook(data):
    session = hashlib.sha256(data.get('session_id', '').encode()).hexdigest()
    marker = STATE / session
    if data['hook_event_name'] == 'SessionStart':
        STATE.mkdir(parents=True, exist_ok=True)
        start = git('rev-parse', 'HEAD').strip()
        dirty = {p: fingerprint(p) for p in changed()}
        marker.write_text(json.dumps([start, dirty]), encoding='ascii')
        return
    if data.get('stop_hook_active'):
        return  # Avoid a recursive Stop loop when the user has to make a decision.
    start, dirty = json.loads(marker.read_bytes()) if marker.exists() else ('HEAD', {})
    # Leave unrelated edits that predate the session alone unless they were committed here.
    committed = set(git('diff', '--name-only', '--no-renames', '-z', start, 'HEAD', '--').split('\0'))
    paths = sorted({p for p in committed if watched(p)} |
                   {p for p in changed() if p not in dirty or fingerprint(p) != dirty[p]})
    problems = list(missing(paths)) if paths else []
    if problems:
        print(json.dumps({'decision': 'block', 'reason':
            'Run .claude/skills/portrait-sync/SKILL.md before finishing. Review all visible variants '
            'or record a specific reason for unchanged portraits. ' + ' | '.join(problems)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--outside', metavar='REASON')
    parser.add_argument('paths', nargs='*')
    args = parser.parse_args()
    if args.outside is None:
        hook(json.load(sys.stdin))
        return
    if not args.paths or not args.outside.strip():
        parser.error('Give a reason and the exact paths reviewed')
    notes = exceptions()
    for path in args.paths:
        name = (ROOT / path).resolve().relative_to(ROOT).as_posix()
        if not watched(name):
            parser.error('Not a character source: ' + name)
        notes[name] = dict(sha256=fingerprint(name), reason=args.outside)
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / 'outside.json').write_text(json.dumps(notes, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
