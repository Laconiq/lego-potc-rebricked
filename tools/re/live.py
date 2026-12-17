"""Reads the memory of the running game, from outside and read-only. GAME=<folder>: an isolated copy, as for dev.sh.

  python tools/re/live.py <name|address>[+offset...] [type] [count]

A name comes from docs/memory/symbols.tsv, whose type is used by default. "a+b+c" follows pointers: value at a, plus b, value there,
plus c. Types: u8 i8 u16 i16 u32 i32 u64 f32 ptr str bytes. Example: live.py players+24 f32 3 is the position of player 1.
Offsets and addresses are hexadecimal.
"""
import ctypes
import os
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game  # noqa: E402

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenProcess.restype = ctypes.c_void_p
FORMATS = {"u8": "B", "i8": "b", "u16": "H", "i16": "h", "u32": "I", "i32": "i", "u64": "Q", "f32": "f", "ptr": "I"}
handle = None


def opened():
    global handle
    code = ctypes.c_ulong()
    if handle and not (k32.GetExitCodeProcess(handle, ctypes.byref(code)) and code.value == 259):  # that game has closed: 259 is "still running"
        k32.CloseHandle(handle)
        handle = None
    if handle is None:
        exe = next(game.GAME.glob("LEGOPirates*.exe")).name
        row = subprocess.run(["tasklist", "/nh", "/fo", "csv", "/fi", f"IMAGENAME eq {exe}"], capture_output=True, text=True, errors="replace").stdout
        if exe.lower() not in row.lower():
            raise game.Refused("the game is not running (game.py start)")
        handle = ctypes.c_void_p(k32.OpenProcess(0x410, 0, int(row.split('","')[1])))  # query and read only
        if not handle.value:
            raise game.Refused("the game's memory cannot be opened")
    return handle


def read(address, size):
    """Bytes at an address; a page that cannot be read is returned as zeros, unless it is the first one."""
    out = bytearray()
    while len(out) < size:
        n = min(size - len(out), 0x1000 - (address + len(out)) % 0x1000)
        b, got = ctypes.create_string_buffer(n), ctypes.c_size_t()
        if not k32.ReadProcessMemory(opened(), ctypes.c_void_p(address + len(out)), b, n, ctypes.byref(got)) and not out:
            raise game.Refused(f"nothing readable at {address:#x}")
        out += b.raw[:n]
    return bytes(out)


def u32(address):
    return struct.unpack("<I", read(address, 4))[0]


def resolve(path):
    """("a+b+c") -> address, and the symbol's own type when it is asked for alone."""
    import exe
    names, parts = exe.symbols(), path.split("+")
    kind = "u32"
    if parts[0] in names:
        where, kind, _ = names[parts[0]]
        parts = where.split("+") + parts[1:]
    try:
        address = int(parts[0], 16)
        for p in parts[1:]:
            address = u32(address) + int(p, 16)
    except ValueError:
        raise game.Refused(f"unknown name: {path} (docs/memory/symbols.tsv)") from None
    return address, kind


def peek(path, kind=None, count=1):
    address, own = resolve(path)
    kind = kind or own
    if kind == "str":
        return address, read(address, 80).split(b"\0")[0].decode("latin1")
    if kind == "bytes":
        return address, read(address, max(16, count)).hex(" ")
    if kind not in FORMATS:
        raise game.Refused(f"{path} is a {kind}, not a value: give a type ({' '.join(FORMATS)} str bytes)")
    size = struct.calcsize(FORMATS[kind])
    values = struct.unpack(f"<{count}{FORMATS[kind]}", read(address, size * count))
    return address, " ".join(f"{v:#x}" if kind == "ptr" else f"{v:g}" if kind == "f32" else str(v) for v in values)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    try:
        where, value = peek(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
        print(f"{where:#x}: {value}")
    except game.Refused as e:
        sys.exit(f"live.py: {e}")
