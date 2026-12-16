// The game's own graphics settings that the remaster replaces or fixes. Their rows are hidden and their values forced in
// memory, while pcconfig.txt keeps the player's: without the mod, the game finds its configuration as it was.
// Addresses in LEGOPirates.exe (Steam), checked before touching anything:
// - 0xdb6520: pcconfig.txt key table, {name, setter}; each setter parses one line into a global.
// - 0x52d140: writes pcconfig.txt from those globals (thiscall on 0xdb7840).
// - 0xdff220: the Video Settings page {id, open, draw, input}; rows 3..6 are hidden, see VideoInput.
#pragma once
namespace GameConfig {
struct Forced { const char *name; DWORD addr; int size; DWORD value; DWORD player; bool seen; };
static Forced g_forced[] = {
    {"FSAA", 0xdb7c6c, 4, 0},                        // the mod smooths edges itself, after its own resolution
    {"AspectRatio", 0xdb7c70, 4, 3},                 // from the screen resolution: the mod handles wide screens
    {"TextureQuality", 0xdb7c74, 4, 1},              // high
    {"Brightness", 0xdb7c84, 4, 0x41200000},         // 10.0, shown as 1.0: neutral, the mod's brightness replaces it
    {"DesiredShadowMethod", 0xdb7ca4, 4, 2},
    {"ShadowsEnabled", 0xdb7ca8, 1, 1},              // the mod's shadows start from the game's shadow pass
    {"SoftShadowsEnabled", 0xdb7caa, 1, 1},
    {"ExposureControlEnabled", 0xe5871b, 1, 1},
    {"SpeedBlurEnabled", 0xe5871e, 1, 1},            // effects not replaced by the mod: the game's defaults
    {"ProcessColourEnabled", 0xe5871f, 1, 1},
    {"WaterDistortionEnabled", 0xe58720, 1, 1},
    {"SSAOEnabled", 0xe58721, 1, 0},                 // replaced by contact shadows
    {"EdgeAAEnabled", 0xe58722, 1, 0},               // replaced by the mod's edge smoothing
    {"RingEffectEnabled", 0xe58723, 1, 1},
    {"LensFilterEnabled", 0xe58724, 1, 1},
    {"UseHires", 0xdb7cb9, 1, 1},                    // the game's enhanced graphics
    {"UseHiresPending", 0xdb7cba, 1, 1},
};
static const int kForcedN = sizeof g_forced / sizeof *g_forced;
static bool g_on;
static bool Same(DWORD a, const void *sig, size_t n) { BYTE b[32]; SIZE_T got; return ReadProcessMemory(GetCurrentProcess(), (void *)a, b, n, &got) && got == n && !memcmp(b, sig, n); }
static DWORD Get(const Forced &f) { return f.size == 1 ? *(BYTE *)f.addr : *(DWORD *)f.addr; }
static void Put(const Forced &f, DWORD v) { if (f.size == 1) *(BYTE *)f.addr = (BYTE)v; else *(DWORD *)f.addr = v; }
static void Remember(Forced &f) { if (!f.seen) { f.player = Get(f); f.seen = true; } }
static void Apply() {  // every frame: a menu reset or an old configuration cannot bring a removed setting back
    if (!g_on) return;
    for (auto &f : g_forced) { Remember(f); Put(f, f.value); }
}

// Setters: the game's own parse, then the player's value is kept aside and ours put in its place.
typedef void(__cdecl *Setter)(const char *);
static Setter g_orig[kForcedN];
template <int I> static void __cdecl Set(const char *s) { g_orig[I](s); auto &f = g_forced[I]; f.player = Get(f); f.seen = true; Put(f, f.value); }
template <int... I> struct Setters { static constexpr Setter all[] = {Set<I>...}; };
template <int N, int... I> struct Make : Make<N - 1, N - 1, I...> {};
template <int... I> struct Make<0, I...> : Setters<I...> {};
static Setter Ours(int i) { return Make<kForcedN>::all[i]; }

// pcconfig.txt is written with the player's values, then ours come back.
typedef void(__fastcall *Writer)(void *, void *);
static BYTE *g_tramp;
static void __fastcall H_Write(void *self, void *edx) {
    for (auto &f : g_forced) if (f.seen) Put(f, f.player);
    ((Writer)g_tramp)(self, edx);
    for (auto &f : g_forced) if (f.seen) Put(f, f.value);
}

// Video Settings page: resolution, refresh rate, vertical sync, Back, Reset. Aspect ratio, texture quality, enhanced
// graphics and brightness are drawn no more and skipped by the cursor.
static void __cdecl NoLine(void *, const char *, int) {}
static const short kVis[] = {0, 1, 2, 7, 8}; static const int kVisN = 5;
typedef void(__cdecl *PageFn)(BYTE *);
static PageFn o_VideoInput;
static void __cdecl VideoInput(BYTE *menu) {
    short &cur = *(short *)(menu + 0xa); static short prev;
    if (*(int *)(menu + 0x68)) { o_VideoInput(menu); return; }  // Back: leaves the page, the cursor no longer matters
    if (cur < 0 || cur >= kVisN) cur = prev == kVisN - 1 && cur == kVisN ? 0 : kVisN - 1;  // the game counts 9 rows
    cur = kVis[cur]; o_VideoInput(menu);
    int o = cur; cur = o <= 2 ? (short)o : o >= 8 ? 4 : 3; prev = cur;
}

// The refresh rate row reads the selected display mode ({width, height, rate, format} at 0xf4652c, index 0xf46574):
// windowed, the game's mode has no rate and the row said 0 Hz. It shows the screen's own rate instead.
static PageFn o_VideoDraw;
static void __cdecl VideoDraw(BYTE *menu) {
    auto list = *(BYTE **)0xf4652c; int i = *(int *)0xf46574; DWORD *hz = list && i >= 0 ? (DWORD *)(list + i * 16 + 8) : nullptr, was = hz ? *hz : 1;
    if (hz && !was) {
        MONITORINFOEXA mi = {}; mi.cbSize = sizeof mi; DEVMODEA dm = {}; dm.dmSize = sizeof dm;
        if (GetMonitorInfoA(MonitorFromWindow(g_wnd, MONITOR_DEFAULTTONEAREST), &mi) && EnumDisplaySettingsA(mi.szDevice, ENUM_CURRENT_SETTINGS, &dm))
            *hz = dm.dmDisplayFrequency;
    }
    o_VideoDraw(menu);
    if (hz) *hz = was;
}

static void Init() {  // from DllMain: the key table is plain data, the game has not read pcconfig.txt yet
    if (!Same(0xdb6550, "\xe0\x97\xba\x00", 4) || !Same(0xdb6628, "\x14\x96\xba\x00", 4)) { Log("game settings: unknown game version, left as they are"); return; }
    DWORD at[kForcedN] = {}; int found = 0;
    for (DWORD e = 0xdb6520; e < 0xdb6670; e += 8)
        for (int i = 0; i < kForcedN; i++)
            if (!at[i] && !strcmp(*(const char **)e, g_forced[i].name)) at[i] = e + 4, found++;
    if (found != kForcedN) { Log("game settings: %d of %d keys found, left as they are", found, kForcedN); return; }
    for (int i = 0; i < kForcedN; i++) {
        DWORD o; VirtualProtect((void *)at[i], 4, PAGE_READWRITE, &o);
        g_orig[i] = *(Setter *)at[i]; *(Setter *)at[i] = Ours(i);
        VirtualProtect((void *)at[i], 4, o, &o);
    }
    g_on = true;
}
static void Patch(DWORD at, DWORD target) {  // call rel32
    DWORD o; VirtualProtect((void *)at, 5, PAGE_EXECUTE_READWRITE, &o);
    *(int *)(at + 1) = (int)target - (int)(at + 5);
    VirtualProtect((void *)at, 5, o, &o); FlushInstructionCache(GetCurrentProcess(), (void *)at, 5);
}
static void Hook() {  // when Direct3D is created: the exe's code is readable
    if (!g_on) return;
    static const BYTE start[] = {0x81, 0xec, 0x0c, 0x01, 0x00, 0x00, 0xa1, 0xd0, 0x7d, 0xe3, 0x00};
    if (Same(0x52d140, start, sizeof start) && (g_tramp = (BYTE *)VirtualAlloc(nullptr, 16, MEM_COMMIT, PAGE_EXECUTE_READWRITE))) {
        memcpy(g_tramp, start, 6); g_tramp[6] = 0xe9; *(int *)(g_tramp + 7) = 0x52d146 - (int)(g_tramp + 11);
        DWORD o; VirtualProtect((void *)0x52d140, 5, PAGE_EXECUTE_READWRITE, &o);
        *(BYTE *)0x52d140 = 0xe9; *(int *)0x52d141 = (int)&H_Write - 0x52d145;
        VirtualProtect((void *)0x52d140, 5, o, &o); FlushInstructionCache(GetCurrentProcess(), (void *)0x52d140, 5);
    } else {  // nothing forced, or the game would save our values as the player's
        for (auto &f : g_forced) if (f.seen) Put(f, f.player);
        g_on = false; Log("game settings: pcconfig.txt writer not recognized, left as they are"); return;
    }
    Apply();
    static const DWORD lines[] = {0x5b9a63, 0x5b9aa3, 0x5b9b23, 0x5b9b67};  // aspect ratio, textures, enhanced, brightness
    static const BYTE page[] = {0xe8, 0x03, 0x00, 0x00, 0xc0, 0x95, 0x5a, 0x00, 0xd0, 0x98, 0x5b, 0x00, 0xe0, 0x95, 0x5a, 0x00};
    bool ok = Same(0xdff220, page, sizeof page);
    for (DWORD a : lines) ok = ok && *(BYTE *)a == 0xe8 && a + 5 + *(int *)(a + 1) == 0x5b4520;
    if (!ok) { Log("game settings: video page not recognized, all its rows kept"); return; }
    for (DWORD a : lines) Patch(a, (DWORD)&NoLine);
    DWORD o; VirtualProtect((void *)0xdff22c, 4, PAGE_READWRITE, &o);
    VirtualProtect((void *)0xdff228, 8, PAGE_READWRITE, &o);
    o_VideoDraw = *(PageFn *)0xdff228; *(PageFn *)0xdff228 = &VideoDraw;
    o_VideoInput = *(PageFn *)0xdff22c; *(PageFn *)0xdff22c = &VideoInput;
    VirtualProtect((void *)0xdff228, 8, o, &o);
    Log("game settings: %d forced, video page trimmed", kForcedN);
}
static bool Command(const std::string &s) {  // dev: game <name> <value>, to compare a forced value with another
    char k[40]; unsigned v;
    if (sscanf(s.c_str(), "game %39s %u", k, &v) != 2) return false;
    for (auto &f : g_forced) if (!_stricmp(k, f.name)) { f.value = v; Log("game %s=%u", f.name, v); }
    return true;
}
}  // namespace GameConfig
