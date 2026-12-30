"""Run the game's own reader of a collision file (.dno) on every one, in the emulator of tools/re/emu.py.

    python tools/re/emu_dno.py [file name part]        every .dno, or those whose path holds the part
    python tools/re/emu_dno.py <archive path> log       the reads of one file: offset, size, bytes, list, caller

The reader is 0x9a03b0 (thiscall(the collision set, the serializer); found from the `SERIALISED` string it checks):
the version, then twelve lists, each read by its own function (LISTS). It reads through the same serializer as the
scenes, which the emulator serves from the file. For each file this checks that the game ends on the last byte, and
that tools/dno.py makes the very same reads: same offsets, same sizes, in the same order. 321 files, all the same.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import guard  # noqa: E402

READER = 0x9A03B0
# The function that reads each list, in the file's order (list 11 is read by the same one as list 3).
LISTS = (0x993C40, 0x9858C0, 0x993DD0, 0x99BBD0, 0x993F20, 0x994080, 0x994210, 0x9859A0, 0x9943A0, 0x994530,
         0x99BD20, 0x99BBD0)


def main(only="", log=False):
    import dat
    import dno
    import emu
    from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
    e = emu.Emu(b"", 4)
    for address in set(LISTS):
        e.mark(address, f"list read by {address:#x}")
    stack, heap = e.uc.reg_read(UC_X86_REG_ESP), e.heap
    same = different = 0
    for path in sorted(p for p in dat.A if p.endswith(".dno") and only in p):
        data = dat.load(path)
        e.data, e.pos, e.heap = data, 4, heap
        e.log.clear()
        e.allocs.clear()
        e.uc.reg_write(UC_X86_REG_ESP, stack)
        try:
            e.call(READER, e.alloc(0x2000, "collision set"), e.ser)
            result = "" if e.pos == len(data) else f"the game ends at {e.pos:#x} of {len(data):#x}"
        except Exception as error:  # the emulator's own errors included
            result = f"the game stops: {error} (eip {e.uc.reg_read(UC_X86_REG_EIP):#x}, offset {e.pos:#x})"
        game = [(r[0], r[1]) for r in e.log if r[1]]
        if log:
            number = -1
            for r in e.log:
                if not r[1]:
                    number += 1
                    continue
                print(f"{r[0]:#08x} {r[1]:3} {data[r[0]:r[0] + r[1]].hex()[:32]:32} list {number:2} from {r[3]:#x}")
        mine = []
        try:
            dno.read(data, mine)
        except ValueError as error:
            result = result or f"tools/dno.py: {error}"
        if not result and mine != game:
            k = next((i for i, (a, b) in enumerate(zip(mine, game)) if a != b), min(len(mine), len(game)))
            result = f"read {k} differs: tools/dno.py {mine[k:k + 1]}, the game {game[k:k + 1]}"
        same += not result
        different += bool(result)
        if result:
            print(path, result)
    print(f"{same} files read as the game reads them, {different} not")


if __name__ == "__main__":
    guard.limit(minutes=30)
    main(sys.argv[1] if len(sys.argv) > 1 else "", len(sys.argv) > 2 and sys.argv[2] == "log")
