"""Run the game's own scene readers in an x86 emulator, on the memory image of the exe (build/exe_mem.bin).

The serializer of a scene is symmetric code with hundreds of version tests and one-byte bitfields: mirroring it by
hand is slow and easy to get wrong. This runs the real function on a fake stream that serves the scene file and logs
every read: where in the file, how many bytes, and where in memory the value went. The log gives the exact layout of a
chunk (offset in the file -> object and field), which tools/nu20.py then reads without the emulator.

    python tools/re/emu.py <archive path> <chunk> [--limit N]    e.g. levels/compassicons/icon_torch_nxg.gsc UMTL

<chunk> is SCENE (the whole scene, from 0x4d7a90), MESH, UMTL, DISP or TXGH. build/exe_mem.bin comes from
`python tools/re/exe.py dump` with the game running.

Needs: pip install unicorn capstone. Allocation, the object table and the stream are done in Python (hooks below);
any other call that reaches outside the image stops the run with its address.
"""
import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import guard  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
IMAGE = ROOT / "build/exe_mem.bin"
BASE = 0x400000
STACK, STACK_SIZE = 0x20000000, 0x100000
HEAP, HEAP_SIZE = 0x30000000, 0x10000000
TRAP, TRAP_SIZE = 0x7F000000, 0x10000
FS = 0x7E000000

# The chunk readers: address of the function that reads the tag, version and body (thiscall(owner, serializer)).
READERS = {"SCENE": 0x4D7A90, "MESH": 0x4CE510, "UMTL": 0x48C100, "DISP": 0x4D22E0, "TXGH": 0x4D2580}


class Emu:
    def __init__(self, data, start, log=None):
        from unicorn import UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED, Uc
        from unicorn.x86_const import UC_X86_REG_ESP
        self.data, self.pos, self.log = data, start, log if log is not None else []
        image = IMAGE.read_bytes()
        self.uc = uc = Uc(UC_ARCH_X86, UC_MODE_32)
        size = (len(image) + 0xFFF) & ~0xFFF
        uc.mem_map(BASE, size)
        uc.mem_write(BASE, image)
        uc.mem_map(STACK, STACK_SIZE)
        uc.mem_map(HEAP, HEAP_SIZE)
        uc.mem_map(TRAP, TRAP_SIZE)
        uc.mem_write(TRAP, b"\xc3" * TRAP_SIZE)
        uc.mem_map(FS, 0x2000)
        # fs:[0] (exception frames): a GDT with flat code and data segments, and one data segment based at FS.
        from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_FS, UC_X86_REG_GDTR,
                                       UC_X86_REG_SS)
        gdt = FS + 0x1000
        seg = lambda base, access: 0xFFFF | (base & 0xFFFFFF) << 16 | access << 40 | 0xF << 48 | 0xC << 52 | (base >> 24) << 56
        uc.mem_write(gdt, struct.pack("<4Q", 0, seg(0, 0x9A), seg(0, 0x92), seg(FS, 0x92)))
        uc.reg_write(UC_X86_REG_GDTR, (0, gdt, 0x1F, 0x0))
        uc.reg_write(UC_X86_REG_CS, 1 << 3)
        for r in (UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
            uc.reg_write(r, 2 << 3)
        uc.reg_write(UC_X86_REG_FS, 3 << 3)
        uc.reg_write(UC_X86_REG_ESP, STACK + STACK_SIZE - 0x100)
        self.heap = HEAP
        self.traps = {}
        self.zero_pages = []
        self.objects = []  # registered pointers, in order (0x483da0)
        self.allocs = []  # (address, size, name)
        # Imports: point every slot outside the image at a trap that says which one was called.
        for slot in range(0xA32000, 0xA33000, 4):
            v = struct.unpack("<I", uc.mem_read(slot, 4))[0]
            if not (BASE <= v < BASE + size):
                uc.mem_write(slot, struct.pack("<I", self.trap(lambda s=slot: self.imported(s), 4)))
        self.hooks = {}
        uc.hook_add(UC_HOOK_CODE, self.on_code, begin=TRAP, end=TRAP + TRAP_SIZE - 1)
        uc.hook_add(UC_HOOK_MEM_UNMAPPED, self.on_unmapped)
        self.stream = self.make_stream()
        self.ser = self.alloc(0x200, "serializer")
        uc.mem_write(self.ser, b"\x01")  # reading
        uc.mem_write(self.ser + 4, struct.pack("<I", self.stream))
        # The object table (+0xc) is a list of pages of 0x400 pointers; give it one page per 0x400 objects.
        for page in range(32):
            uc.mem_write(self.ser + 0xC + 4 * page, struct.pack("<I", self.alloc(0x1000, "objects")))
        self.stub(0x483DA0, self.register, 4)
        self.stub(0x468140, self.lookup, 4)
        self.stub(0x481C70, self.allocate, 0x10)
        self.stub(0x47F090, lambda: 0, 8)  # free
        self.stub(0x9C309B, lambda: 0, 4)  # a memory tag name
        self.stub(0x4A0870, lambda: 0, 0)  # renderer lock / unlock
        self.stub(0x4A08A0, lambda: 0, 0)
        self.stub(0x520540, lambda: 0, 0)  # builds the render meshes after MESH
        self.stub(0x51D240, lambda: 0, 0)  # finishes a draw (render state), after its last field
        # UMTL hands BCSH the renderer's shader cache ([[0xd1b48c] + 0x911d4]), null in an image taken before a level is
        # drawn: BCSH then clears 0x120 bytes at 0x2c. Give the renderer a cache of its own.
        renderer, cache = self.alloc(0x92000, "renderer"), self.alloc(0x20000, "shader cache")
        uc.mem_write(0xD1B48C, struct.pack("<I", renderer))
        uc.mem_write(renderer + 0x911D4, struct.pack("<I", cache))
        self.stub(0x518010, self.vertex_memory, 0xC)
        self.stub(0x517F80, self.index_memory, 0xC)

    # --- memory ------------------------------------------------------------------------------------------------------
    def alloc(self, n, name=""):
        a = (self.heap + 0xF) & ~0xF
        self.heap = a + max(n, 4)
        self.uc.mem_write(a, b"\0" * max(n, 4))
        self.allocs.append((a, n, name))
        return a

    def u32(self, a):
        return struct.unpack("<I", self.uc.mem_read(a, 4))[0]

    def arg(self, i):
        from unicorn.x86_const import UC_X86_REG_ESP
        return self.u32(self.uc.reg_read(UC_X86_REG_ESP) + 4 + 4 * i)

    def trap(self, fn, pop=0):
        a = TRAP + 4 * len(self.traps)
        self.traps[a] = (fn, pop)
        return a

    def stub(self, address, fn, pop):
        from unicorn import UC_HOOK_CODE
        self.hooks[address] = (fn, pop)
        self.uc.hook_add(UC_HOOK_CODE, self.on_code, begin=address, end=address)

    def mark(self, address, name):
        """Log ("mark", name) in the read log each time the code reaches address (a function entry)."""
        from unicorn import UC_HOOK_CODE

        def hit(uc, addr, size, user):
            self.log.append((self.pos, 0, name, address))
        self.uc.hook_add(UC_HOOK_CODE, hit, begin=address, end=address)

    def finish(self, value, pop):
        """Return from a hooked function: eax = value, pop the return address and `pop` bytes of arguments."""
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP
        esp = self.uc.reg_read(UC_X86_REG_ESP)
        ret = self.u32(esp)
        if value is not None:
            self.uc.reg_write(UC_X86_REG_EAX, value & 0xFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_ESP, esp + 4 + pop)
        self.uc.reg_write(UC_X86_REG_EIP, ret)

    def on_code(self, uc, address, size, _):
        hit = self.hooks.get(address) or self.traps.get(address)
        if hit:
            fn, pop = hit
            self.finish(fn(), pop)

    def on_unmapped(self, uc, access, address, size, value, _):
        """Live heap of the game (pointers in the image): stand in with zero pages. Code there stops the run."""
        from unicorn import UC_MEM_FETCH_UNMAPPED
        from unicorn.x86_const import UC_X86_REG_EIP
        eip = uc.reg_read(UC_X86_REG_EIP)
        if access == UC_MEM_FETCH_UNMAPPED or address < 0x10000:
            print(f"unmapped access {address:#x} at eip {eip:#x}", file=sys.stderr)
            return False
        page = address & ~0xFFF
        uc.mem_map(page, 0x2000 if (address + size) > page + 0x1000 else 0x1000)
        self.zero_pages.append((page, eip))
        return True

    def imported(self, slot):
        from unicorn.x86_const import UC_X86_REG_ECX
        # The two seen so far: InterlockedIncrement / InterlockedDecrement (stdcall, one pointer).
        if slot in (0xA32164, 0xA32168):
            p = self.arg(0)
            v = (self.u32(p) + (1 if slot == 0xA32164 else -1)) & 0xFFFFFFFF
            self.uc.mem_write(p, struct.pack("<I", v))
            return v
        if slot in (0xA3215C, 0xA32160):  # EnterCriticalSection / LeaveCriticalSection
            return 0
        from unicorn.x86_const import UC_X86_REG_ESP
        raise RuntimeError(f"import {slot:#x} called from {self.u32(self.uc.reg_read(UC_X86_REG_ESP)):#x}")

    # --- hooked game functions ---------------------------------------------------------------------------------------
    def register(self):
        self.objects.append(self.arg(0))
        return len(self.objects) - 1

    def lookup(self):
        i = self.arg(0)
        if i < len(self.objects):
            return self.objects[i]
        return self.alloc(0x2000, f"unknown object {i}")  # read before the chunk: an empty stand-in

    def vertex_memory(self):
        """0x518010(count, stride, usage): the vertices go to plain memory instead of a Direct3D buffer."""
        from unicorn.x86_const import UC_X86_REG_ECX
        this, count, stride = self.uc.reg_read(UC_X86_REG_ECX), self.arg(0), self.arg(1)
        self.uc.mem_write(this, b"\0\0\1\0")
        self.uc.mem_write(this + 8, struct.pack("<H", stride))
        self.uc.mem_write(this + 0xC, struct.pack("<I", count * stride))
        self.uc.mem_write(this + 0x14, struct.pack("<I", self.alloc(count * stride, "vertices")))
        return 0

    def index_memory(self):
        """0x517f80(count, size, usage): indices at [this] + [0xf42374], in plain memory."""
        from unicorn.x86_const import UC_X86_REG_ECX
        this, count, size = self.uc.reg_read(UC_X86_REG_ECX), self.arg(0), self.arg(1)
        a = self.alloc(count * size, "indices")
        self.uc.mem_write(this, struct.pack("<III", (a - self.u32(0xF42374)) & 0xFFFFFFFF, count * size, 0))
        return 0

    def allocate(self):
        return self.alloc(self.arg(0), "game")

    # --- the stream --------------------------------------------------------------------------------------------------
    def make_stream(self):
        vtable = self.alloc(0x40, "stream vtable")
        entries = [self.trap(lambda: 0, 0), self.trap(self.peek, 0), self.trap(self.read, 8), self.trap(self.write, 8)]
        for i, e in enumerate(entries):
            self.uc.mem_write(vtable + 4 * i, struct.pack("<I", e))
        stream = self.alloc(0x40, "stream")
        self.uc.mem_write(stream, struct.pack("<I", vtable))
        return stream

    def peek(self):
        return struct.unpack_from("<I", self.data, self.pos)[0]

    def read(self):
        dst, n = self.arg(0), self.arg(1)
        chunk = self.data[self.pos:self.pos + n]
        if len(chunk) != n:
            raise EOFError(self.pos)
        self.uc.mem_write(dst, chunk)
        from unicorn.x86_const import UC_X86_REG_ESP
        caller = self.u32(self.uc.reg_read(UC_X86_REG_ESP))
        self.log.append((self.pos, n, dst, caller))
        self.pos += n
        return 0

    def write(self):
        raise RuntimeError("write in read mode")

    # --- running -----------------------------------------------------------------------------------------------------
    def call(self, function, this, *args, limit=0):
        """thiscall function(this, *args); returns when it returns to a trap."""
        from unicorn.x86_const import UC_X86_REG_ECX, UC_X86_REG_ESP
        done = TRAP + TRAP_SIZE - 4
        esp = self.uc.reg_read(UC_X86_REG_ESP)
        for a in reversed(args):
            esp -= 4
            self.uc.mem_write(esp, struct.pack("<I", a))
        esp -= 4
        self.uc.mem_write(esp, struct.pack("<I", done))
        self.uc.reg_write(UC_X86_REG_ESP, esp)
        self.uc.reg_write(UC_X86_REG_ECX, this)
        self.uc.emu_start(function, done, count=limit)

    def owner(self, address):
        """The allocation that holds an address, and the offset in it."""
        for a, n, name in reversed(self.allocs):
            if a <= address < a + max(n, 4):
                return a, address - a, name
        return None, address, "?"


def run(data, chunk, at, strict=True, marks=None):
    emu = Emu(data, at)
    for address, name in (marks or {}).items():
        emu.mark(address, name)
    owner = emu.alloc(0x2000, chunk)
    try:
        emu.call(READERS[chunk], owner, emu.ser)
    except Exception as e:
        from unicorn.x86_const import UC_X86_REG_EIP
        from unicorn.x86_const import UC_X86_REG_ESP
        esp = emu.uc.reg_read(UC_X86_REG_ESP)
        stack = [emu.u32(esp + 4 * i) for i in range(64)]
        calls = [hex(v) for v in stack if 0x401000 <= v < 0xA32000][:10]
        emu.error = f"{e} at eip {emu.uc.reg_read(UC_X86_REG_EIP):#x}, file offset {emu.pos:#x}, stack {calls}"
        if strict:
            raise
    return emu, owner


if __name__ == "__main__":
    guard.limit(gb=0.5)
    import dat
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("chunk")
    ap.add_argument("--limit", type=int, default=200)
    a = ap.parse_args()
    data = dat.load(a.path)
    tag = ("NU20" if a.chunk == "SCENE" else a.chunk)[::-1].encode()
    at = data.find(tag + b"\0\0\0")
    emu, owner = run(data, a.chunk, at, strict=False)
    print(f"{a.chunk} at {at:#x} ends at {emu.pos:#x}, {len(emu.log)} reads, {len(emu.objects)} objects")
    if getattr(emu, "error", None):
        print("stopped:", emu.error)
    for pos, n, dst, caller in emu.log[:a.limit]:
        base, off, name = emu.owner(dst)
        value = data[pos:pos + n].hex()
        print(f"{pos:#09x} {n:3} {value[:24]:24} -> {name} +{off:#x} (from {caller:#x})")
