// Outfits: the character selection grid shows one slot per character, its outfits behind it. LB and RB on a slot
// go through the outfits of that character, those not bought shown locked; the slot keeps the one shown, and opens on the one played.
// Only the selection grid changes: the shop, the completion count and the save still see every outfit on its own.
//   0xe1401c  "Characters" list of the grid, 0x1c bytes, built from chars/collection.txt: +4 slots (0x20 each: +0 character
//             number, +8 flags), +8 columns (u16), +0xa count (u16), +0x18 count again; 0xe1d704 "CharsWithCats",
//             the same, chosen when 0xe13fe8 is set. Eight places of the grid pick one of the two: they get ours instead.
//   0x419560  grid update (thiscall, no argument), each frame: +4 + player, the grid is open for that player
//   0xf76730  slot of each player in the grid (int); 0xf778a4 character of each player (short): the one hovered while it is open
//   0xc93a10  controller of each player (short, -1 none); 0x6abf40 character number of a name, -1 if unknown
//   0xf764e4  the save's characters: a byte per character at +0x58, set when owned; a bit per character at +0, for sale
//   0x7cfdf0  cdecl(area, -1 for all): puts on sale the characters of chars/collection.txt whose area is completed
#pragma once
#include "pads.h"
namespace Outfits {
// The characters with several outfits, by definition name. A name missing from the grid is left out, so a character
// added to chars/collection.txt later joins its group by itself. The first one stands for the group.
static const char *const kGroups[][10] = {
    {"JackSparrow_Captain", "JackSparrow_Waistcoat", "JackSparrow_Cannibal", "JackSparrow_Undead", "JackSparrow_Skeleton",
     "JackSparrow_Groovy"},
    {"Elizabeth_RedGown", "Elizabeth_Child", "Elizabeth_GoldGown", "Elizabeth_Undergarments", "Elizabeth_RedCoat", "Elizabeth_Trader",
     "Elizabeth_Pirate", "Elizabeth_Robes", "Elizabeth_Brethren"},
    {"Hector_Brethren", "Hector_Barbossa_Cursed", "Hector_Navy"},
    {"James_Commodore", "James_Young", "JamesDisgraced"},
    {"WillTurner", "WillTurner_Child"},
    {"Weatherby_Governor", "Weatherby_Young"},
    {"MrGibbs", "MrGibbs_Sailor"},
    {"Pintell", "Pintell_Cursed", "Pintell_Dress"},
    {"Ragetti", "Ragetti_Cursed", "Ragetti_Dress"},
    {"BoSun", "BoSun_Cursed"},
    {"Clubba", "Clubba_Cursed"},
    {"Jacoby", "Jacoby_Cursed"},
    {"Koehler", "Koehler_Cursed"},
    {"Twigg", "Twigg_Cursed"},
    {"Grapple", "Grapple_Cursed"},
    {"Mallot", "Mallot_Cursed"},
    {"Angelica", "Angelica_Disguised"},
};
static const int kGroupN = sizeof kGroups / sizeof *kGroups;
static const DWORD kLists[2] = {0xe1401c, 0xe1d704};
static const DWORD kSites[2][8] = {{0x402eb3, 0x4195d5, 0x448986, 0x44f9ad, 0x4502dd, 0x450629, 0x450a87, 0x450d4c},
                                   {0x402eac, 0x4195ce, 0x44897f, 0x44f9a6, 0x4502d6, 0x450622, 0x450a80, 0x450d45}};
static const int kSlot = 0x20;
struct Slot { std::vector<int> of; int shown; };  // indexes in the game's list: the outfits, the one shown
struct List {
    BYTE desc[0x1c]; std::vector<BYTE> slots; std::vector<Slot> map;
    BYTE *from = nullptr; int count = -1;  // the game's slots it was built from
};
static List lists[2];
static std::unordered_map<int, int> groupOf;  // character number -> group
static bool active;
static BYTE *tramp;
static WORD down[2];
// The hovered name: 0x5af6b0 (text, x, y, size, ... 17 words in all) from 0x44fe74, at (0, .2) in a frame that follows the
// board, which moves with the camera. Drawn right after it, in the same frame, the hint stays around the portrait.
typedef void(__cdecl *Text17)(const char *, float, float, float, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD);
static const float kPortrait = .23f, kSide = .17f, kCount = .42f;  // from the name: portrait centre, its sides, above it
static int hintAt, hintOf; static DWORD shownAt;  // player 1's hovered slot: place of the outfit shown among those owned, and how many; 0 for no hint
static short Character(const BYTE *slot) { return *(const short *)slot; }
// Owned: a byte per character at +0x58 of the save's characters (0xf764e4, drive.h); the slots' flags do not follow it.
static bool Owned(const BYTE *slot) { const BYTE *own = *(const BYTE *const *)0xf764e4; short c = Character(slot); return own && c >= 0 && c < 704 && own[0x58 + c]; }
static void Build(List &l, const BYTE *desc) {
    BYTE *from = *(BYTE **)(desc + 4); int n = *(const WORD *)(desc + 0xa);
    l.from = from; l.count = n; l.map.clear();
    std::unordered_map<int, int> slotOfGroup;
    for (int i = 0; i < n; i++) {
        auto g = groupOf.find(Character(from + i * kSlot));
        if (g == groupOf.end()) { l.map.push_back({{i}, i}); continue; }
        auto s = slotOfGroup.find(g->second);
        if (s == slotOfGroup.end()) { slotOfGroup[g->second] = (int)l.map.size(); l.map.push_back({{i}, i}); }
        else l.map[s->second].of.push_back(i);
    }
    // The group in its own order, whatever the order of chars/collection.txt.
    for (auto &s : l.map) if (s.of.size() > 1) {
        int g = groupOf[Character(from + s.of[0] * kSlot)];
        std::sort(s.of.begin(), s.of.end(), [&](int a, int b) {
            auto rank = [&](int i) { int c = Character(from + i * kSlot); for (int k = 0; kGroups[g][k]; k++)
                if (((int(__cdecl *)(const char *))0x6abf40)(kGroups[g][k]) == c) return k; return 99; };
            return rank(a) < rank(b);
        });
        s.shown = s.of[0];
    }
    l.slots.assign(l.map.size() * kSlot, 0);
    for (auto &x : l.map) memcpy(l.slots.data() + (&x - l.map.data()) * kSlot, from + x.shown * kSlot, kSlot);
    memcpy(l.desc, desc, sizeof l.desc);
    *(BYTE **)(l.desc + 4) = l.slots.data();
    *(WORD *)(l.desc + 0xa) = *(WORD *)(l.desc + 0x18) = (WORD)l.map.size();
    Log("outfits: %s, %d slots shown for %d", desc == (const BYTE *)kLists[0] ? "Characters" : "CharsWithCats", (int)l.map.size(), n);
}
static void Show(List &l, Slot &s, int i) { s.shown = i; memcpy(l.slots.data() + (&s - l.map.data()) * kSlot, l.from + i * kSlot, kSlot); }
// Before each frame of the grid: follow the game's list (owned flags change), the played outfits, and LB / RB.
static void Groups();
static bool Follow() {  // rebuild our lists when the game's change; false while the game has none yet
    for (int k = 0; k < 2; k++) {
        List &l = lists[k]; const BYTE *desc = (const BYTE *)kLists[k];
        if (!*(BYTE *const *)(desc + 4) || !*(const WORD *)(desc + 0xa)) return false;
        if (*(BYTE *const *)(desc + 4) != l.from || *(const WORD *)(desc + 0xa) != l.count) { Groups(); Build(l, desc); }
    }
    return true;
}
static void Sync(BYTE *grid) {
    if (!Follow()) return;
    for (int k = 0; k < 2; k++) {
        List &l = lists[k];
        for (auto &s : l.map) {
            int i = s.shown;
            for (int p = 0; p < 2; p++)  // grid closed: show the outfit each player plays, the one the grid opens on
                if (!grid[4] && !grid[5] && ((short *)0xc93a10)[p] >= 0)
                    for (int o : s.of) if (Character(l.from + o * kSlot) == ((short *)0xf778a4)[p]) i = o;
            // Closed, a slot opens on an outfit owned; open, the player may be looking at one to buy.
            if (!grid[4] && !grid[5] && !Owned(l.from + i * kSlot)) for (int o : s.of) if (Owned(l.from + o * kSlot)) { i = o; break; }
            Show(l, s, i);
        }
    }
    List &l = lists[*(BYTE *)0xe13fe8 ? 1 : 0];
    hintOf = 0;
    for (int p = 0; p < 2; p++) {
        int pad = ((short *)0xc93a10)[p];
        WORD b = pad >= 0 && pad < 4 ? (WORD)Pads::held[pad] : 0, pressed = b & ~down[p]; down[p] = b;
        int at = ((int *)0xf76730)[p], step = pressed & XINPUT_GAMEPAD_RIGHT_SHOULDER ? 1 : pressed & XINPUT_GAMEPAD_LEFT_SHOULDER ? -1 : 0;
        if (!grid[4 + p] || !step || at < 0 || at >= (int)l.map.size()) continue;
        Slot &s = l.map[at]; int n = (int)s.of.size(), cur = 0;
        if (n < 2) continue;
        while (cur < n && s.of[cur] != s.shown) cur++;
        int o = s.of[((cur + step) % n + n) % n];  // every outfit, those not bought shown locked: the shop sells them
        Show(l, s, o); ((short *)0xf778a4)[p] = Character(l.from + o * kSlot);
    }
    int at = ((int *)0xf76730)[0];
    if (grid[4] && at >= 0 && at < (int)l.map.size()) {
        Slot &s = l.map[at];
        for (int o : s.of) { hintOf++; if (o == s.shown) hintAt = hintOf; }
        if (hintOf < 2) hintOf = 0;
    }
    shownAt = GetTickCount();
}
static void __cdecl Name(const char *t, float x, float y, float size, DWORD a, DWORD b, DWORD c, DWORD d, DWORD e, DWORD f, DWORD g, DWORD h, DWORD i, DWORD j, DWORD k, DWORD l, DWORD m) {
    auto text = (Text17)0x5af6b0;
    text(t, x, y, size, a, b, c, d, e, f, g, h, i, j, k, l, m);
    if (!active || !hintOf || GetTickCount() - shownAt > 200) return;
    // A shoulder button on each side of the portrait, the count above it: clear of the name, which can take two lines.
    bool sony = Ui::dualSense; std::string n = std::to_string(hintAt) + " / " + std::to_string(hintOf);
    text((std::string(sony ? "L1" : "LB") + " <").c_str(), x - kSide, y + kPortrait, size * .8f, a, b, c, d, e, f, g, h, i, j, k, l, m);
    text((std::string("> ") + (sony ? "R1" : "RB")).c_str(), x + kSide, y + kPortrait, size * .8f, a, b, c, d, e, f, g, h, i, j, k, l, m);
    text(n.c_str(), x, y + kCount, size * .7f, a, b, c, d, e, f, g, h, i, j, k, l, m);
}
static void Frame() { if (active) Follow(); }  // each Present: our lists exist before any part of the grid reads them
// The game puts characters on sale when an area is completed: in a save that completed it before they were added to
// chars/collection.txt, they would never be. Asking again for every area does it, and changes nothing else.
// Done on the game's thread, as it reads the pads, a few times a second.
static void OnSale() {
    static DWORD window, last;
    if (!window && g_wnd) window = GetWindowThreadProcessId(g_wnd, nullptr);
    if (!window || GetCurrentThreadId() != window || GetTickCount() - last < 250) return;
    last = GetTickCount(); ((void(__cdecl *)(int))0x7cfdf0)(-1);
}
static void __fastcall Update(BYTE *grid, void *) {
    if (active) Sync(grid);
    ((void(__thiscall *)(BYTE *))tramp)(grid);
}
static void Init() {  // when Direct3D is created: the exe's code is readable, the character list not loaded yet
    static const BYTE start[] = {0x83, 0xec, 0x50, 0xa1, 0xd0, 0x7d, 0xe3, 0x00};
    bool ok = Menu::Same(0x419560, (const char *)start, sizeof start);
    for (int k = 0; k < 2; k++) for (DWORD a : kSites[k]) ok = ok && *(BYTE *)(a - 1) >= 0xb8 && *(BYTE *)(a - 1) <= 0xbf && *(DWORD *)a == kLists[k];
    if (!ok || !(tramp = (BYTE *)VirtualAlloc(nullptr, 16, MEM_COMMIT, PAGE_EXECUTE_READWRITE))) { Log("outfits: unknown game version, grid left as it is"); return; }
    memcpy(tramp, start, sizeof start); tramp[8] = 0xe9; *(int *)(tramp + 9) = 0x419568 - (int)(tramp + 13);
    for (int k = 0; k < 2; k++) {
        memcpy(lists[k].desc, (void *)kLists[k], sizeof lists[k].desc);  // until the first frame of the grid
        DWORD ours = (DWORD)lists[k].desc;
        for (DWORD a : kSites[k]) Code(a, (const char *)&kLists[k], &ours, 4);
    }
    BYTE name[5] = {0xe8}, was[5] = {0xe8}; *(int *)(name + 1) = (int)&Name - (0x44fe74 + 5); *(int *)(was + 1) = 0x5af6b0 - (0x44fe74 + 5);
    bool named = Code(0x44fe74, (const char *)was, name, 5);  // the name of a character owned, then of one locked
    *(int *)(name + 1) = (int)&Name - (0x44febd + 5); *(int *)(was + 1) = 0x5af6b0 - (0x44febd + 5);
    if (!(named && Code(0x44febd, (const char *)was, name, 5))) Log("outfits: name of the grid not found, no hint");
    BYTE jump[5] = {0xe9}; *(int *)(jump + 1) = (int)&Update - 0x419565;
    if (!Code(0x419560, (const char *)start, jump, 5)) { Log("outfits: grid update not hooked"); return; }
    static const BYTE sale[] = {0x83, 0x3d, 0x24, 0xb2, 0xf6, 0x00, 0x00};
    bool onSale = Menu::Same(0x7cfdf0, (const char *)sale, sizeof sale);
    if (onSale) Pads::onRead = OnSale;
    active = true; Log(onSale ? "outfits: grid hooked, characters put on sale by completed areas" : "outfits: grid hooked");
}
// The groups need the character list, loaded after the grid is hooked: done on the first frame of the grid.
static void Groups() {
    static bool done; if (done) return; done = true;
    for (int g = 0; g < kGroupN; g++) for (int k = 0; kGroups[g][k]; k++) {
        int c = ((int(__cdecl *)(const char *))0x6abf40)(kGroups[g][k]);
        if (c >= 0) groupOf[c] = g;
    }
}
}  // namespace Outfits
