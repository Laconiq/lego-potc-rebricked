"""Do two compiled shaders compute the same thing? python tools/shader_diff.py <before.cso> <after.cso>

For a change that should not alter a shader, such as moving a number to shaders/tune.hlsl. The hash of the bytecode
changes as soon as the compiler stores its constants in another order, so the two are disassembled (fxc /dumpbin, from
the Windows SDK) and compared with each constant written in place of its register and the temporaries left unnamed.
[dev] dump=1 writes the bytecode of our shaders to remaster/dump/fx_<name>.cso each time one is compiled.
Exit code 0: same instructions. 1: the instructions that differ are listed, to be judged or checked by a capture.
"""
import collections
import glob
import re
import subprocess
import sys


def fxc():
    found = sorted(glob.glob(r'C:\Program Files (x86)\Windows Kits\10\bin\*\x64\fxc.exe'))
    if not found:
        sys.exit('shader_diff.py: fxc.exe not found (Windows SDK)')
    return found[-1]


def instructions(path):
    text = subprocess.run([fxc(), '/nologo', '/dumpbin', path], capture_output=True, text=True, errors='replace').stdout
    constants, lines = {}, []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('//'):
            continue
        m = re.match(r'def (c\d+), (.*)', line)
        if m:
            constants[m[1]] = [v.strip() for v in m[2].split(',')]
        else:
            lines.append(line)
    out = []
    for line in lines:
        mask = re.match(r'\S+ [a-z]+\d*\.([xyzw]+)', line)  # components the instruction writes
        written = mask[1] if mask else 'xyzw'

        def value(m):
            if m[1] not in constants:
                return m[0]  # set by the program, not by the shader
            swizzle = m[2][1:] if m[2] else 'xyzw'
            if not m[2] or len(swizzle) == 4:  # only the components written are read
                swizzle = ''.join(swizzle['xyzw'.index(c)] for c in written)
            return '{' + ','.join(constants[m[1]]['xyzw'.index(c)] for c in swizzle) + '}'
        out.append(re.sub(r'\br\d+', 'r', re.sub(r'\b(c\d+)(\.[xyzw]+)?', value, line)))
    return out


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    before, after = (collections.Counter(instructions(p)) for p in sys.argv[1:])
    gone, new = before - after, after - before
    print(f'{sum(before.values())} instructions before, {sum(after.values())} after')
    if not gone and not new:
        print('same instructions, constants in place and temporaries unnamed')
        return 0
    for line in gone.elements():
        print('  -', line)
    for line in new.elements():
        print('  +', line)
    return 1


if __name__ == '__main__':
    sys.exit(main())
