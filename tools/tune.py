"""Live tuning of our shader parameters (shaders/tune.hlsl), in a development build; also tools/dev.sh tune ...

  python tools/tune.py                  every parameter: value being tried (*), default, range
  python tools/tune.py <name> <value>   tries a value: the running game shows it within a second
  python tools/tune.py reset [name]     back to the defaults
  python tools/tune.py save             writes the tried values as the new defaults in shaders/tune.hlsl, then resets

GAME=<folder>: isolated copy of the game, as for dev.sh. The values being tried live in <game>/remaster/tune.ini, which the
game watches. Wrappers compiled with the game's own shaders (.post.hlsl) only take a new value at the next launch.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'shaders/tune.hlsl'
NUMBER = r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?'
LINE = re.compile(rf'^TUNE\((\w+)\s*,\s*({NUMBER})\s*,\s*({NUMBER})\s*,\s*({NUMBER})\s*,\s*({NUMBER})\s*\)', re.M)


def declared(text=None):
    """name -> (default, minimum, maximum, step), in the order of the file."""
    text = SOURCE.read_text(encoding='utf-8') if text is None else text
    return {m[1]: tuple(float(x) for x in m.groups()[1:]) for m in LINE.finditer(text)}


def problems():
    """What is wrong in shaders/tune.hlsl, for tools/check.py: empty when every line is usable."""
    text, errors, seen = SOURCE.read_text(encoding='utf-8'), [], set()
    shaders = '\n'.join(p.read_text(encoding='utf-8', errors='replace') for p in sorted(SOURCE.parent.glob('*.hlsl')) if p != SOURCE)
    code = '\n'.join(p.read_text(encoding='utf-8', errors='replace') for p in sorted((ROOT / 'src').glob('*.h')))
    for n, line in enumerate(text.splitlines(), 1):
        if not line.startswith('TUNE('):
            continue
        m = LINE.match(line)
        if not m:
            errors.append(f'line {n}: expected TUNE(name, default, minimum, maximum, step)')
            continue
        name, (default, lo, hi, step) = m[1], (float(x) for x in m.groups()[1:])
        if name in seen:
            errors.append(f'line {n}: {name} declared twice')
        seen.add(name)
        if not lo <= default <= hi or step <= 0:
            errors.append(f'line {n}: {name} needs minimum <= default <= maximum and a step above 0')
        if not re.search(rf'\b{name}\b', shaders) and f'Tuned::{name}' not in code:
            errors.append(f'line {n}: {name} is used by no shader and no Tuned::{name} in src/')
    return errors, len(seen)


def number(value):
    text = f'{value:.6g}'
    return text if '.' in text or 'e' in text else text + '.0'


def main():
    import game  # resolves GAME; only needed to reach the copy's remaster folder
    ini = game.REMASTER / 'tune.ini'
    params = declared()
    tried = {}
    if ini.exists():
        for line in ini.read_text(encoding='ascii', errors='replace').splitlines():
            name, _, value = line.partition('=')
            if name.strip() in params and re.fullmatch(NUMBER, value.strip()):
                tried[name.strip()] = float(value)

    def write():
        text = ''.join(f'{name}={number(tried[name])}\r\n' for name in params if name in tried)
        if not text:
            ini.unlink(missing_ok=True)
            return
        tmp = ini.with_suffix('.tmp')
        tmp.write_bytes(text.encode('ascii'))
        tmp.replace(ini)  # in one step: the game never reads half a file

    args = sys.argv[1:]
    if not args:
        for name, (default, lo, hi, step) in params.items():
            value = min(hi, max(lo, tried.get(name, default)))
            print(f'{name:22}{number(value):>8} {"*" if name in tried else " "} default {number(default)}, {number(lo)} to {number(hi)}, step {number(step)}')
    elif args[0] == 'reset' and len(args) <= 2:
        if len(args) == 2 and args[1] not in params:
            sys.exit(f'tune.py: no parameter {args[1]} in shaders/tune.hlsl')
        tried = {} if len(args) == 1 else {k: v for k, v in tried.items() if k != args[1]}
        write()
    elif args[0] == 'save' and len(args) == 1:
        text = SOURCE.read_text(encoding='utf-8')
        for name, value in tried.items():
            default, lo, hi, step = params[name]
            value = min(hi, max(lo, value))
            text, n = re.subn(rf'^TUNE\({name}\s*,\s*{NUMBER}', f'TUNE({name}, {number(value)}', text, flags=re.M)
            print(f'{name}: {number(default)} -> {number(value)}')
        SOURCE.write_text(text, encoding='utf-8', newline='\n')
        if (game.REMASTER / 'shaders').is_dir():
            shutil.copyfile(SOURCE, game.REMASTER / 'shaders/tune.hlsl')
        tried = {}
        write()
        print('saved in shaders/tune.hlsl: commit it with a capture')
    elif len(args) == 2 and args[0] in params and re.fullmatch(NUMBER, args[1]):
        default, lo, hi, step = params[args[0]]
        value = min(hi, max(lo, float(args[1])))
        if value != float(args[1]):
            print(f'{args[0]}: {args[1]} is outside {number(lo)} to {number(hi)}, using {number(value)}')
        tried[args[0]] = value
        if value == default:
            del tried[args[0]]
        write()
    else:
        sys.exit(__doc__ if len(args) != 2 or args[0] in params else f'tune.py: no parameter {args[0]} in shaders/tune.hlsl')


if __name__ == '__main__':
    main()
