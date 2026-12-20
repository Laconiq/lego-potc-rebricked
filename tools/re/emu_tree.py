"""The game's scene reader as a call tree: every function it reaches from the parts after UMTL, and every read, indented
by call depth, between two file offsets. A chunk's layout is read off it (then checked against the disassembly for the
version tests): Rebricked Studio's grammars for the end of a scene were written this way.

    python tools/re/emu_tree.py <scene file> <out.txt> <from> <to> [--callers] [function addresses to add as roots...]

--callers adds to each read the address it returns to, to tell apart reads of the same size in one function.

<scene file> is a file on disk (`rebricked extract` gives one). Needs what tools/re/emu.py needs.
"""
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import guard  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu  # noqa: E402

# readers of the parts after UMTL (0x4d7a90's order), from LMDT to the end
ROOTS = [0x4cdca0, 0x4d7a20, 0x4cdd50, 0x4cd770, 0x4cca40, 0x4d31f0, 0x4cde00, 0x4cebf0, 0x4d2700, 0x4d3530, 0x4d35a0,
         0x48b400, 0x4d40d0, 0x4cf870, 0x4cc520, 0x4cf6f0, 0x4cdeb0]
# primitives and allocation: their reads are shown under their caller
SKIP = {0x470040, 0x4700c0, 0x483da0, 0x482aa0, 0x481c70, 0x47f090, 0x9c3530, 0x468140, 0x4829b0}


def reachable(roots):
    from capstone import CS_ARCH_X86, CS_MODE_32, Cs
    img, md = emu.IMAGE.read_bytes(), Cs(CS_ARCH_X86, CS_MODE_32)
    seen, todo = set(), list(roots)
    while todo:
        a = todo.pop()
        if a in seen or a in SKIP or not (0x401000 <= a < 0x9C0000):
            continue
        seen.add(a)
        for i in md.disasm(img[a - emu.BASE:a - emu.BASE + 0x1400], a):
            if i.mnemonic == "int3":
                break
            if i.mnemonic == "call" and re.fullmatch(r"0x[0-9a-f]+", i.op_str):
                todo.append(int(i.op_str, 16))
    return seen


def main():
    guard.limit()
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_ESP
    path, out_path, lo, hi = sys.argv[1], sys.argv[2], int(sys.argv[3], 0), int(sys.argv[4], 0)
    extra = sys.argv[5:]
    callers = "--callers" in extra
    functions = reachable(ROOTS + [int(a, 16) for a in extra if a != "--callers"])
    events = []
    base_init, base_read = emu.Emu.__init__, emu.Emu.read

    def init(self, *a, **k):
        base_init(self, *a, **k)
        for f in functions:
            def hit(uc, addr, size, user, f=f):
                if not (lo <= self.pos < hi):
                    return
                esp = uc.reg_read(UC_X86_REG_ESP)
                events.append(("call", self.pos, f, esp))
                handle = []

                def back(uc, addr, size, user):
                    if uc.reg_read(UC_X86_REG_ESP) > esp:
                        events.append(("ret", self.pos, f, esp))
                        uc.hook_del(handle[0])
                ret = self.u32(esp)
                handle.append(uc.hook_add(UC_HOOK_CODE, back, begin=ret, end=ret))
            self.uc.hook_add(UC_HOOK_CODE, hit, begin=f, end=f)

    def read(self):
        esp = self.uc.reg_read(UC_X86_REG_ESP)
        events.append(("read", self.pos, (self.arg(1), self.u32(esp)), esp))
        return base_read(self)

    emu.Emu.__init__, emu.Emu.read = init, read
    data = Path(path).read_bytes()
    e, _ = emu.run(data, "SCENE", data.find(b"02UN"), strict=False)
    stack = []
    with open(out_path, "w") as out:
        for kind, pos, x, esp in events:
            if kind == "ret":
                while stack and stack.pop() != esp:
                    pass
            elif kind == "call":
                out.write(f"{pos:#09x} {'  ' * len(stack)}{x:#x}\n")
                stack.append(esp)
            elif lo <= pos < hi:
                size, caller = x
                at = f" @{caller:x}" if callers else ""
                out.write(f"{pos:#09x} {'  ' * len(stack)}{size} {data[pos:pos + min(size, 8)].hex()}{at}\n")
    print(f"{len(functions)} functions marked; {getattr(e, 'error', None) or 'read to the end'}")


if __name__ == "__main__":
    main()
