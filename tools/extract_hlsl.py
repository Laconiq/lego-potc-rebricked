"""Extracts the plain-text HLSL sources from LEGOPirates.exe (stays local, never committed)."""
import re, sys, pathlib
exe, out = sys.argv[1], pathlib.Path(sys.argv[2])
d = open(exe, 'rb').read()
for m in re.finditer(rb'[\t\r\n -~]{300,}', d):
    b = m.group()
    if re.search(rb'#include|#if|float4|half4', b):
        (out / f'{m.start():x}.hlsl').write_bytes(b.replace(b'\r\n', b'\n'))
