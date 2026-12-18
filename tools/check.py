"""Runs every check of the repository that does not need the game running; one summary line per check.

    python tools/check.py [--fast] [name...]

ok, FAILED (with the end of its output) or skipped (with what is missing). Exit code 1 when a check failed.
--fast skips anything slower than a few seconds: the build and the tests that compile. A name runs only that check.
"""
import guard
guard.limit(gb=6, space=12, minutes=20)  # ui rewrites the 1.7 GB pack in build/ui
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
# Claude sessions set this variable, which stops cmd from finding a .bat in the current folder.
ENV = {k: v for k, v in os.environ.items() if k != 'NoDefaultCurrentDirectoryInExePath'}
VCVARS = Path(r'C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvarsall.bat')
LANGUAGES = 13


class Skip(Exception):
    pass


def run(command):
    """Runs a command line from the root; raises with the end of its output when it fails."""
    done = subprocess.run(command, cwd=ROOT, env=ENV, shell=True, capture_output=True)
    out, err = (b.decode('oem', errors='replace').strip().splitlines() for b in (done.stdout, done.stderr))
    noise = [i for i, line in enumerate(err) if 'vswhere' in line]  # vcvarsall looks for it, and works without
    err = [line for i, line in enumerate(err) if not any(i in (n, n + 1) for n in noise)]
    if done.returncode:
        raise AssertionError('\n'.join((out + err)[-12:]) or f'exit code {done.returncode}')
    return out[-1] if out else ''


def need(path, hint):
    if not (ROOT / path).exists():
        raise Skip(f'{path} missing ({hint})')


def compiler():
    if not VCVARS.is_file():
        raise Skip('Visual Studio 2022 missing (vcvarsall.bat)')


# --- rule checks: no build, no archive

def tracked():
    """Game content and work folders never enter git."""
    files = subprocess.run(['git', 'ls-files', '--', 'extracted', 'captures', 'backup', 'build'], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.split()
    assert not files, f'{len(files)} tracked files of game content, first: {files[0]}'
    return 'nothing from extracted/, captures/, backup/, build/'


def symbols():
    """docs/memory/symbols.tsv: name, address, type and optional note; unique names; addresses in hexadecimal."""
    names, errors = set(), []
    for n, line in enumerate((ROOT / 'docs/memory/symbols.tsv').read_text(encoding='utf-8').splitlines(), 1):
        if not line or line.startswith('#'):
            continue
        row = line.split('\t')
        if len(row) not in (3, 4):
            errors.append(f'line {n}: {len(row)} columns')
        elif not re.fullmatch(r'[\w.]+', row[0]) or row[0] in names:
            errors.append(f'line {n}: bad or repeated name {row[0]!r}')
        elif not re.fullmatch(r'0x[0-9a-f]+(\+[0-9a-f]+)*', row[1]):
            errors.append(f'line {n}: bad address {row[1]!r}')
        elif not re.fullmatch(r'[a-z]\w*', row[2]):
            errors.append(f'line {n}: bad type {row[2]!r}')
        names.add(row[0])
    assert not errors, '\n'.join(errors[:8])
    return f'{len(names)} symbols'


def texts():
    """Name -> the strings of each Tx in src/texts.h (None for nullptr)."""
    source = (ROOT / 'src/texts.h').read_text(encoding='utf-8')
    found = {}
    for name, body in re.findall(r'constexpr Tx (\w+)\{(.*?)\};', source, re.S):
        found[name] = [None if null else text for text, null in re.findall(r'"((?:[^"\\]|\\.)*)"|(nullptr)', body)]
    return found


def settings():
    """Every row of g_opts (src/menu.h) has its label and value names in every language."""
    menu, known, errors = (ROOT / 'src/menu.h').read_text(encoding='utf-8'), texts(), []
    ids = re.search(r'enum OptId \{(.*?)\}', menu, re.S).group(1).replace(' ', '').split(',')
    rows = re.findall(r'^\s*\{"(\w+)", (\w+), [^}]*?(k\w+|nullptr)(?:, true)?\},', menu[menu.index('g_opts[O_COUNT] = {'):], re.M)
    lists = dict(re.findall(r'(k\w+)\[\] = \{((?:[^{}]|\{[^{}]*\})*)\}', menu))
    assert len(rows) == len(ids) - 1, f'{len(rows)} rows parsed for {len(ids) - 1} settings'

    def complete(name, where):
        values = known.get(name)
        if values is None:
            errors.append(f'{where}: {name} is not in src/texts.h')
        elif len(values) > 1 and (len(values) < LANGUAGES or not all(values[:LANGUAGES])):
            errors.append(f'{where}: {name} has {sum(bool(v) for v in values[:LANGUAGES])} of {LANGUAGES} languages')

    for key, label, names in rows:
        complete(label, key)
        if names != 'nullptr':
            if names not in lists:
                errors.append(f'{key}: {names} not found')
                continue
            for item in re.findall(r'\{[^{}]*\}|\w+', lists[names]):
                if not item.startswith('{'):  # {"HD"}: the same word in every language
                    complete(item, key)
    assert not errors, '\n'.join(errors)
    return f'{len(rows)} settings'


def tune():
    """shaders/tune.hlsl: every tunable parameter is well formed, inside its range and used by a shader."""
    import tune as tuning
    errors, count = tuning.problems()
    assert not errors, '\n'.join(errors)
    return f'{count} parameters'


def effects():
    """shaders/effects.def: every rule is well formed, names a shader once per kind, and its replacement file exists."""
    import re
    number = r'-?(?:\d+\.?\d*|\.\d+)'
    kinds = {'REPLACE': r'(\w+)', 'THIN': None, 'WIND': r'(\d+)\s*,\s*(\d+)', 'NAME': r'([a-z_][a-z0-9_]*)',
             'MIST': r'\s*,\s*'.join([number] * 5)}
    code = '\n'.join(p.read_text(encoding='utf-8', errors='replace') for p in sorted((ROOT / 'src').glob('*.h')))
    errors, seen = [], set()
    for n, line in enumerate((ROOT / 'shaders/effects.def').read_text(encoding='utf-8').splitlines(), 1):
        line = line.split('//')[0].strip()
        if not line:
            continue
        m = re.fullmatch(r'([A-Z]+)\(\s*([0-9a-f]{16})\s*(?:,\s*(.*?))?\s*\)', line)
        if not m or m[1] not in kinds:
            errors.append(f'line {n}: expected KIND(16 lowercase hexadecimal digits, ...) with KIND in {", ".join(kinds)}')
            continue
        kind, shader, rest = m.groups()
        args = re.fullmatch(kinds[kind], rest or '') if kinds[kind] else (not rest)
        if not args:
            errors.append(f'line {n}: wrong arguments for {kind}')
        elif kind == 'REPLACE' and not (ROOT / f'shaders/{rest}.hlsl').is_file():
            errors.append(f'line {n}: shaders/{rest}.hlsl does not exist')
        elif kind == 'NAME' and f'Rules::{rest}' not in code:
            errors.append(f'line {n}: no Rules::{rest} in src/: the name is not used')
        if kind == 'NAME' and ('name', rest) in seen:
            errors.append(f'line {n}: the name {rest} appears twice')
        if (kind, shader) in seen and kind != 'MIST':  # one water shader serves several levels, told apart by the sun
            errors.append(f'line {n}: {kind} {shader} appears twice')
        seen.add((kind, shader))
        if kind == 'NAME':
            seen.add(('name', rest))
    errors += [f'{p.name}: a replaced shader is now a REPLACE rule of shaders/effects.def' for p in (ROOT / 'shaders').glob('ps_*.hlsl')]
    assert not errors, '\n'.join(errors)
    return f'{sum(1 for k, _ in seen if k != "name")} rules'


# --- tools that run without the game

def pack():
    need('build/ui/index.txt', 'python -B tools/ui_pack.py')
    sides = ['scenery.txt', 'foliage.txt', 'sails.txt', 'animals/index.txt']
    if not any((ROOT / 'build/ui' / side).exists() for side in sides):  # what the ui test alone prepares, in a worktree
        raise Skip('build/ui holds the base pack only (generators: README, "HD texture pack in game")')
    return run('python -B tools/pack_check.py')


def build():
    compiler()
    out = run(r'.\build.bat')
    need('build/d3d9.dll', 'the compiler printed: ' + out)
    return 'build/d3d9.dll'


def texts_test():
    compiler()
    return run(r'tools\test_texts.bat')


def costumes():
    compiler()
    (ROOT / 'build/costumes-test').mkdir(parents=True, exist_ok=True)
    run(f'call "{VCVARS}" x86 >nul && cl /nologo /std:c++17 /EHsc /W3 tools\\test_costumes.cpp '
        r'/Fobuild\costumes-test\ /Febuild\costumes-test\test_costumes.exe && build\costumes-test\test_costumes.exe')
    return 'pairings'


def saves():
    compiler()
    return run(r'tools\test_saves.bat')


def pads():
    compiler()
    need('build/SDL3-3.4.22', './tools/setup_pads.ps1')
    need('build/SDL3.dll', './tools/setup_pads.ps1')
    return run(r'tools\test_pads.bat')


def ui():
    compiler()
    need('extracted/ui', 'python -B tools/ui_hd.py; in a worktree, link the main folder\'s extracted/')
    return run(r'tools\test_ui.bat')


CHECKS = [('tracked', tracked, False), ('symbols', symbols, False), ('settings', settings, False), ('tune', tune, False), ('effects', effects, False),
          ('build', build, True), ('texts', texts_test, True), ('costumes', costumes, True), ('saves', saves, True),
          ('pads', pads, True), ('ui', ui, True), ('pack', pack, False)]  # ui prepares build/ui, pack counts it


def main():
    args = sys.argv[1:]
    fast, wanted = '--fast' in args, [a for a in args if not a.startswith('-')]
    unknown = set(wanted) - {name for name, _, _ in CHECKS}
    if unknown or set(args) - set(wanted) - {'--fast'}:
        sys.exit(__doc__)
    failed = 0
    for name, check, slow in CHECKS:
        if wanted and name not in wanted:
            continue
        start = time.monotonic()
        try:
            if slow and fast:
                raise Skip('--fast')
            state, detail = 'ok', check()
        except Skip as e:
            state, detail = 'skipped', str(e)
        except (AssertionError, subprocess.CalledProcessError, OSError) as e:
            state, detail, failed = 'FAILED', str(e), failed + 1
        first, *rest = (detail or '').splitlines() or ['']
        print(f'{state:8}{name:10}{first}' + (f'  ({time.monotonic() - start:.0f} s)' if time.monotonic() - start >= 1 else ''), flush=True)
        for line in rest:
            print(' ' * 18 + line)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
