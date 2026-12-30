"""Run the game's own reader of one gizmo type on every .giz, in the emulator of tools/re/emu.py.

A section of a .giz is a version, a count and that many records. The game reads a record at 0x75fa80 (slot 45 of
the record class, the same for every type): it calls the type's own function (slot 46: version tests, optional
texts, lists), then reads the part every type shares, which depends on the version of the file
(level_tables.gizmo_end, written from that code). This runs the type's function on each record and checks that the
section ends on its last byte; the sizes of the reads, in order, give the layout, which tools/level_tables.py then
reads without the emulator (`obstacles`).

    python tools/re/emu_giz.py GizObstacle 6db7d0 810ac0 [file name part] [class table]

Arguments: the type, the address of its record reader (thiscall(record, level, version); found from the type's name
in the exe: the reader passes it to 0x863400), then the functions to stand in for with an empty object, comma
separated (0x810ac0 looks a scene object up by name). main() also takes the record class's function table (the
reader is its slot 46) and the bytes between the count and the first record (28 for GizmoPickup). The game's file reads all go through 0xa05070(dst, n), which is
served from the section here. Writes build/giz/shapes_<type>.pkl: how many records have each sequence of read sizes.

The class table (last argument) is for the readers that call their own functions, e.g.
`GizSpellIt 737de0 810ac0 "" a789ac`. GizObstacle: the 131 files end on their last byte, the older versions (29 to
34) included. The readers found so far are listed in docs/level-files.md.
"""
import collections
import pickle
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import guard  # noqa: E402

NOTHING = {0x7F80B0: 8, 0x7F05C0: 8, 0x62B0D0: 0}  # functions that need the running level: they return nothing here (address: argument bytes)


def main(kind, reader, stand_ins, only="", table=0, preamble=0):
    import dat
    import emu
    import level_tables
    from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
    e = emu.Emu(b"", 0)

    def read():
        dst, n = e.arg(0), e.arg(1)
        chunk = e.data[e.pos:e.pos + n]
        if len(chunk) != n:
            raise EOFError(f"{e.pos} wants {n}")
        e.uc.mem_write(dst, chunk)
        e.log.append((e.pos, n))
        e.pos += n
        return 0

    e.stub(0xA05070, read, 0)
    for address in stand_ins:
        e.stub(address, lambda: e.alloc(0x400, "stand-in"), 0)
    for address, pop in NOTHING.items():
        e.stub(address, lambda: 0, pop)
    e.stub(0x7F0230, lambda: 0, 12)  # the level's list of gizmos of a type: none
    e.uc.mem_map(0, 0x10000)  # what the running level would have set is null here: let it read as zeros,
    e.stub(0, lambda: 0, 0)  # and a call through it return nothing
    characters = e.alloc(0x100, "character types")  # a door looks the characters it names up in a table of 0x40 entries
    e.uc.mem_write(characters, b"\xff" * 0x100)
    e.uc.mem_write(0xF6B234, struct.pack("<I", characters))
    level = e.alloc(0x10000, "level")
    stack = e.uc.reg_read(UC_X86_REG_ESP)
    results, shapes = collections.Counter(), collections.Counter()
    for path in sorted(p for p in dat.A if p.endswith(".giz") and only in p):
        file_version, sections, _ = level_tables.giz_sections(dat.load(path))
        payload = dict(sections).get(kind)
        if payload is None or len(payload) < 3:
            continue
        version, count, start = level_tables.giz_header(payload)
        e.data, e.pos, e.heap = payload, start + preamble, emu.HEAP + 0x100000
        e.uc.reg_write(UC_X86_REG_ESP, stack)
        done = 0
        try:
            for _ in range(count):
                e.log.clear()
                record = e.alloc(0x2000, "record")
                e.uc.mem_write(record, struct.pack("<I", table))  # its class: some readers call their own functions
                e.call(reader, record, level, version)
                shapes[(version, " ".join(str(n) for _, n in e.log))] += 1
                e.pos = level_tables.gizmo_end(payload, e.pos, file_version)[-1]  # the name, the position, what it rides
                done += 1
            result = "whole" if e.pos == len(payload) else f"ends at {e.pos} of {len(payload)}"
        except Exception as error:  # the emulator's own errors included
            result = f"stopped in record {done} of {count}: {error} (eip {e.uc.reg_read(UC_X86_REG_EIP):#x})"
        results[(version, result if result == "whole" else "not whole")] += 1
        if result != "whole":
            print(path.rsplit("/", 1)[-1], "version", version, result)
    for key, n in sorted(results.items()):
        print(n, *key)
    out = Path(__file__).resolve().parents[2] / f"build/giz/shapes_{kind}.pkl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(pickle.dumps(shapes))
    print(len(shapes), "sequences of reads ->", out)


if __name__ == "__main__":
    guard.limit(minutes=25)
    a = sys.argv[1:]
    main(a[0], int(a[1], 16), [int(x, 16) for x in a[2].split(",") if x] if len(a) > 2 else [], a[3] if len(a) > 3 else "",
         int(a[4], 16) if len(a) > 4 else 0)
