// Address space of the game: the exe is 32-bit, limited to 2 GB (its Steam protection refuses the "large addresses" option, #50).
// The log records the space used and the largest free hole: a big allocation fails when this hole is too small,
// even if there is room in total, and the game then crashes (0xc0000005 in the exe). [dev] reserve=<MB> occupies this
// space from loading to reproduce this shortage without playing for hours.
#pragma once

namespace Mem {
static SIZE_T reserved;  // bytes taken by [dev] reserve
struct Map { unsigned used, hole, total; };  // in MB, excluding the reserve
static Map Read() {
    SYSTEM_INFO s; GetSystemInfo(&s); auto top = (BYTE *)s.lpMaximumApplicationAddress;
    SIZE_T used = 0, hole = 0; MEMORY_BASIC_INFORMATION b;
    for (BYTE *p = nullptr; p < top && VirtualQuery(p, &b, sizeof b); p = (BYTE *)b.BaseAddress + b.RegionSize)
        if (b.State == MEM_FREE) hole = max(hole, b.RegionSize); else used += b.RegionSize;
    return {(unsigned)((used - reserved) >> 20), (unsigned)(hole >> 20), (unsigned)(((SIZE_T)top >> 20) + 1)};
}
static void Reserve(const char *ini) {  // from DllMain, before the game allocates most of its memory; in 16 MB blocks, at the top
    for (int n = GetPrivateProfileIntA("dev", "reserve", 0, ini) / 16; n > 0; n--)
        if (VirtualAlloc(nullptr, 16 << 20, MEM_RESERVE | MEM_TOP_DOWN, PAGE_NOACCESS)) reserved += 16 << 20;
}
static void Report() {
    Map m = Read();
    Log("memory: %u MB addressable, %u MB used, largest hole %u MB", m.total, m.used, m.hole);
    if (reserved) Log("memory: %u MB additionally reserved ([dev] reserve)", (unsigned)(reserved >> 20));
}
}
