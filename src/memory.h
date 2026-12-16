// Espace d'adresses du jeu : l'exe est en 32 bits, limite a 2 Go (sa protection Steam refuse l'option "grandes adresses", #50).
// Le journal releve la place prise et le plus grand trou libre : une grosse allocation echoue quand ce trou est trop petit,
// meme s'il reste de la place au total, et le jeu plante alors (0xc0000005 dans l'exe). [dev] reserve=<Mo> occupe cette
// place des le chargement pour reproduire ce manque sans jouer des heures.
#pragma once

namespace Mem {
static SIZE_T reserved;  // octets pris par [dev] reserve
struct Map { unsigned used, hole, total; };  // en Mo, hors reserve
static Map Read() {
    SYSTEM_INFO s; GetSystemInfo(&s); auto top = (BYTE *)s.lpMaximumApplicationAddress;
    SIZE_T used = 0, hole = 0; MEMORY_BASIC_INFORMATION b;
    for (BYTE *p = nullptr; p < top && VirtualQuery(p, &b, sizeof b); p = (BYTE *)b.BaseAddress + b.RegionSize)
        if (b.State == MEM_FREE) hole = max(hole, b.RegionSize); else used += b.RegionSize;
    return {(unsigned)((used - reserved) >> 20), (unsigned)(hole >> 20), (unsigned)(((SIZE_T)top >> 20) + 1)};
}
static void Reserve(const char *ini) {  // depuis DllMain, avant que le jeu n'alloue l'essentiel ; par blocs de 16 Mo, en haut
    for (int n = GetPrivateProfileIntA("dev", "reserve", 0, ini) / 16; n > 0; n--)
        if (VirtualAlloc(nullptr, 16 << 20, MEM_RESERVE | MEM_TOP_DOWN, PAGE_NOACCESS)) reserved += 16 << 20;
}
static void Report() {
    Map m = Read();
    Log("memoire : %u Mo adressables, %u Mo pris, plus grand trou %u Mo", m.total, m.used, m.hole);
    if (reserved) Log("memoire : %u Mo reserves en plus ([dev] reserve)", (unsigned)(reserved >> 20));
}
}
