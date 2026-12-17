// Level of detail: full models at any distance. The game swaps characters, what they carry and some
// scene objects for simpler models with distance: usually from 1 unit to the camera, then from 5 (a character is 0.3 tall), so
// even the player's own character never shows its full model in play. Cutscenes do not go through this choice.
//   0x48fbc0  model whose variants are chained at +0x73c, the full one first; squared limit of each at +0x98 of its header (+0x6a8)
//   0x5846c0  scene object: squared limits at +0xbc of its model (+0x34), +0xc0 of them, the farthest first; gives the variant, 0 for the full one
//   0x56f8a6  characters are animated until a total per frame (0xdf9aac), the others wait for the next one, the farthest first.
//             Full models weigh more: with the game's 1500, some characters of the London banquet moved every other frame
#pragma once
namespace Lod {
static bool active, full = true;  // full: dev command, to compare with the game's choice without leaving the remaster
static const int kBudget = 1500;
static bool On() { return g_enabled && full; }
static BYTE *__cdecl Model(BYTE *model, float *at, int *level, float *distance) {
    auto simple = ((BYTE *(__cdecl *)(BYTE *, float *, int *, float *))0x48fbc0)(model, at, level, distance);
    if (!On()) return simple;
    if (level) *level = 0;
    return model;
}
static int __fastcall Object(BYTE *object, void *) {
    int variant = ((int(__thiscall *)(BYTE *))0x5846c0)(object);
    return On() && variant > 0 ? 0 : variant;
}
static void Frame() { if (active) Menu::I(0xdf9aac) = On() ? kBudget * 4 : kBudget; }
static void Init() {
    BYTE c[5] = {0xe8};
    auto put = [&](DWORD at, const char *was, void *to) { *(int *)(c + 1) = (int)to - (int)(at + 5); return Code(at, was, c, 5); };
    if (Menu::Same(0x48fbc0, "\x55\x8b\xec\x83\xe4\xf0\x83\xec\x54", 9) && Menu::Same(0x5846c0, "\x55\x8b\xec\x83\xe4\xf0\x81\xec\x84", 9) &&
        Menu::Same(0x543311, "\xe8\xaa\xc8\xf4\xff", 5) && Menu::Same(0x55b3e7, "\xe8\xd4\x47\xf3\xff", 5) &&
        Menu::Same(0x543399, "\xe8\x22\x13\x04\x00", 5) && Menu::Same(0x56f8a6, "\xa1\xac\x9a\xdf\x00", 5) && Menu::I(0xdf9aac) == kBudget) {
        active = put(0x543311, "\xe8\xaa\xc8\xf4\xff", (void *)Model) && put(0x55b3e7, "\xe8\xd4\x47\xf3\xff", (void *)Model) &&
                 put(0x543399, "\xe8\x22\x13\x04\x00", (void *)Object);
    }
    Log("level of detail: %s", active ? "ok" : "unknown game version, nothing changed");
}
static bool Command(const std::string &s) {  // dev: "lod off", the game's choice; "lod on"
    if (s != "lod on" && s != "lod off") return false;
    full = s == "lod on"; return true;
}
}  // namespace Lod
