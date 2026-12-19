// Rebricked settings. One row in g_opts = one setting read, saved and shown in the game's
// effects settings page, which we take over in memory: its rows, its font, its navigation, our texts.
// Texts follow the game's language (texts.h).
#pragma once
#include "pads.h"
#include "texts.h"
#include <atomic>
enum OptId { O_MODE, O_SCALE, O_SHADOWRES, O_SHADOWSOFT, O_AO, O_WATER, O_REFL, O_CAUSTIC, O_FOAM, O_PLASTIC, O_SAT, O_CONTRAST, O_BRIGHT, O_AA, O_SHARP, O_ANISO, O_UIHD, O_CONTROLLER, O_WINDOW, O_FORMAT, O_CINE, O_LOGOS, O_BACKUPS, O_JOIN, O_HUDSIZE, O_HUDALPHA, O_HUDHIDE, O_HUDEDGES, O_LIGHT, O_RAYS, O_WET, O_WIND, O_FPSCAP, O_FPS, O_TRANSMISSION, O_SWAY, O_PARTING, O_HINTS, O_COUNT };
struct OptRow { const char *key; Tx label; int value, lo, hi, step; const Tx *names; bool restart; int def; };
static const Tx kMode[] = {tClassic, {"Rebricked"}}, kRes[] = {{"1024"}, {"2048"}, {"4096"}}, kSoft[] = {tVerySharp, tSharp, tSoft},
                kLvl[] = {tOff, tLight, tNormal, tStrong}, kWater[] = {tWaterOriginal, tReworked}, kYes[] = {tNo, tYes}, kUi[] = {tUiOriginal, {"HD"}};
static const Tx kController[] = {{"Xbox"}, {"DualSense"}, tAuto}, kLamp[] = {tLampOriginal, tPlayerColour};
static const Tx kWin[] = {tFullscreen, tWindowed, tBorderless}, kCap[] = {tOff, {"60"}, {"120"}, {"144"}}, kFormat[] = {tFree, t16x9, t21x9, t32x9}, kCine[] = {tWidescreen, tBlackBars},
                kJoin[] = {tLevelStart, tAlways}, kHide[] = {tAlways, tOnChange}, kEdges[] = {tCentered, tAtEdges};
static OptRow g_opts[O_COUNT] = {
    {"start", tVersion, 1, 0, 1, 1, kMode},
    {"scale", tScale, 150, 100, 200, 25, nullptr, true},
    {"shadowres", tShadowRes, 2, 0, 2, 1, kRes, true},
    {"shadowsoft", tShadowSoft, 1, 0, 2, 1, kSoft},
    {"ao", tAo, 2, 0, 3, 1, kLvl},
    {"water", tWater, 1, 0, 1, 1, kWater},
    {"reflections", tReflections, 2, 0, 3, 1, kLvl},
    {"caustics", tCaustics, 2, 0, 3, 1, kLvl},
    {"foam", tFoam, 2, 0, 3, 1, kLvl},
    {"plastic", tPlastic, 2, 0, 3, 1, kLvl},
    {"saturation", tSaturation, 5, 0, 10, 1, nullptr},
    {"contrast", tContrast, 5, 0, 10, 1, nullptr},
    {"brightness", tBrightness, 5, 0, 10, 1, nullptr},
    {"aa", tAa, 1, 0, 1, 1, kYes},
    {"sharpness", tSharpness, 2, 0, 3, 1, kLvl},
    {"aniso", tAniso, 1, 0, 1, 1, kYes},
    {"hud", tInterface, 1, 0, 1, 1, kUi},
    {"dualsense", tIcons, 2, 0, 2, 1, kController},
    {"window", tDisplay, 0, 0, 2, 1, kWin, true},
    {"format", tFormat, 0, 0, 3, 1, kFormat},
    {"cinematics", tCine, 0, 0, 1, 1, kCine},
    {"logos", tLogos, 1, 0, 1, 1, kYes, true},
    {"backups", tBackups, 10, 0, 50, 5, nullptr, true},  // also read by backup.h, at load
    {"join", tJoin, 0, 0, 1, 1, kJoin},
    {"hudsize", tHudSize, 80, 60, 120, 10, nullptr},  // 100: original game size
    {"hudopacity", tHudAlpha, 100, 30, 100, 10, nullptr},
    {"hudhide", tHudHide, 0, 0, 1, 1, kHide},
    {"hudedges", tHudEdges, 0, 0, 1, 1, kEdges},
    {"lightbar", tLightbar, 1, 0, 1, 1, kLamp},
    {"sunrays", tSunRays, 2, 0, 3, 1, kLvl},
    {"wetness", tWet, 2, 0, 3, 1, kLvl},
    {"wind", tWind, 5, 0, 10, 1, nullptr},
    {"fpslimit", tFpsLimit, 0, 0, 3, 1, kCap},
    {"fpscounter", tFpsCounter, 0, 0, 1, 1, kYes},
    {"transmission", tTransmission, 2, 0, 3, 1, kLvl},
    {"camerasway", tCameraSway, 1, 0, 1, 1, kYes},
    {"parting", tParting, 2, 0, 3, 1, kLvl},
    {"hints", tHints, 1, 0, 1, 1, kYes},
};
static int Opt(OptId i) { return g_opts[i].value; }

namespace Menu {
static int atStart[O_COUNT]; static std::string ini;
static std::atomic<int> want[O_COUNT]; static std::atomic<bool> gameChanged;  // a game setting (bloom, blurs) changed  // menu request + 1, applied at the next Present, on the render thread
static void Load(const std::string &path) {
    ini = path; g_lang = LangOf(Guides::GameLanguage()); Log("menu language %d (LanguageVal %lu)", g_lang, Guides::GameLanguage());
    for (auto &o : g_opts) { o.def = o.value; o.value = min(o.hi, max(o.lo, (int)GetPrivateProfileIntA("remaster", o.key, o.value, path.c_str()))); }
#ifdef RELEASE
    g_opts[O_MODE].value = 1;
#endif
    g_opts[O_ANISO].value = 1;  // no row: always on, its cost is negligible (dev: set aniso 0 to compare)
    for (int i = 0; i < O_COUNT; i++) atStart[i] = g_opts[i].value;
    Ui::SetController(Opt(O_CONTROLLER) == 1); g_hudSize = Opt(O_HUDSIZE) / 100.f; g_hudEdges = Opt(O_HUDEDGES) != 0;
}
static void Set(Dev *d, int i, int v) {
    auto &o = g_opts[i]; v = min(o.hi, max(o.lo, v));
#ifdef RELEASE
    if (i == O_MODE) return;  // a single mode in the released build
#endif
    if (i == O_MODE && g_enabled != !!v) Toggle(d, !!v);
    o.value = v; WritePrivateProfileStringA("remaster", o.key, std::to_string(v).c_str(), ini.c_str());
    if (i == O_UIHD) Ui::enabled = !!v;
    if (i == O_CONTROLLER) Ui::SetController(v == 2 ? Pads::sony : v == 1);
    if (i == O_UIHD || i == O_ANISO || i == O_CONTROLLER) FxToggled(d);
    if (i == O_FORMAT) WindowFormat();
    if (i == O_HUDSIZE) g_hudSize = v / 100.f;
    if (i == O_HUDEDGES) g_hudEdges = !!v;
    if (!o.restart) Thaw();
}
static void Lights(); static void Sway();
static void Frame(Dev *d, bool focus) {
    Lights(); Sway(); Pads::Update(focus);
    if (Opt(O_CONTROLLER) == 2 && Ui::dualSense != Pads::sony) { Ui::SetController(Pads::sony); FxToggled(d); }
    for (int i = 0; i < O_COUNT; i++) if (int w = want[i].exchange(0)) Set(d, i, w - 1);
    if (gameChanged.exchange(false)) Thaw();
}
static void HookPads() {
    HMODULE x = LoadLibraryA("xinput1_3.dll");
    if (!x) return;
    if (g_devpad) Pads::testPad = {H_PadState, H_PadCaps};
    Pads::Backend legacy{(Pads::StateFn)GetProcAddress(x, (char *)2), (Pads::CapsFn)GetProcAddress(x, (char *)4)};
    if (!legacy.state || !legacy.caps) return;
    int pads = GetPrivateProfileIntA("remaster", "pads", 1, ini.c_str());
#ifndef RELEASE
    pads = GetPrivateProfileIntA("dev", "pads", pads, ini.c_str());  // what dev.sh and game.py write: "start pads=0"
#endif
    Pads::Init(legacy, pads, g_root + "SDL3.dll");
    auto base = (BYTE *)GetModuleHandleA(nullptr); auto nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    for (auto imp = (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[1].VirtualAddress); imp->Name; imp++)
        for (auto t = (void **)(base + imp->FirstThunk); *t; t++)
            if (*t == (void *)legacy.state || *t == (void *)legacy.caps) {
                DWORD o;
                if (!VirtualProtect(t, sizeof *t, PAGE_READWRITE, &o)) continue;
                *t = *t == (void *)legacy.state ? (void *)Pads::State : (void *)Pads::Caps;
                VirtualProtect(t, sizeof *t, o, &o);
            }
}

// --- the game's page. Addresses in LEGOPirates.exe (Steam), checked by signature before touching anything.
enum { G_BLOOM = 100, G_DOF, G_BLUR, RESET, PRESET };  // original game settings, kept; then two actions
static const int kGameOff[] = {0x0c, 0x10, 0x28}; static const Tx kGameName[] = {tBloom, tDof, tMotionBlur};
struct Page { Tx name; int row[6]; int n = 5; };
static const Page kPages[] = {
#ifdef RELEASE
    {tGeneral, {PRESET, O_UIHD, RESET}, 3},  // "Version" row: development build only
#else
    {tGeneral, {O_MODE, PRESET, O_UIHD, RESET}, 4},
#endif
    {tScreen, {O_WINDOW, O_FORMAT, O_CINE, O_SCALE, RESET}},
    {tFrameRate, {O_FPSCAP, O_FPS, RESET}, 3},
    {tShadows, {O_SHADOWRES, O_SHADOWSOFT, O_AO, RESET}, 4},
    {tLighting, {G_BLOOM, O_RAYS, O_TRANSMISSION, O_CAUSTIC, RESET}},
    {tWater, {O_WATER, O_REFL, O_FOAM, O_WET, RESET}},
    {tPlants, {O_WIND, O_PARTING, RESET}, 3},
    {tColours, {O_SAT, O_CONTRAST, O_BRIGHT, O_PLASTIC, RESET}},
    {tDetail, {O_AA, O_SHARP, G_DOF, G_BLUR, RESET}},
    {tController, {O_CONTROLLER, O_LIGHT, RESET}, 3},
    {tHud, {O_HUDSIZE, O_HUDALPHA, O_HUDHIDE, O_HUDEDGES, O_HINTS, RESET}, 6},
    {tComfort, {O_JOIN, O_SWAY, O_LOGOS, O_BACKUPS, RESET}},
};
static const int kPageN = sizeof kPages / sizeof *kPages; static int page;
static int &I(DWORD a) { return *(int *)a; }
static int &Game(int id) { return I(0xf57644 + kGameOff[id - G_BLOOM]); }
// Graphics presets: what costs the most, internal resolution first. Quality is the default.
static const int kPresetOpt[] = {O_SCALE, O_SHADOWRES, O_AO, O_REFL, O_CAUSTIC, O_RAYS};
static const int kPreset[][6] = {{100, 0, 0, 1, 1, 0}, {125, 1, 2, 2, 2, 2}, {150, 2, 2, 2, 2, 2}, {200, 2, 2, 2, 2, 2}};
static const Tx kPresetName[] = {tPerformance, tBalanced, tQuality, tUltra};
static const int kPresetN = sizeof kPreset / sizeof *kPreset;
static int PresetNow() {  // -1: custom
    for (int p = 0; p < kPresetN; p++) {
        bool same = true;
        for (int i = 0; i < 6; i++) { int w = want[kPresetOpt[i]]; same &= (w ? w - 1 : g_opts[kPresetOpt[i]].value) == kPreset[p][i]; }
        if (same) return p;
    }
    return -1;
}
static void Describe(int line, std::string &name, std::string &value) {
    if (!line) { name = tCategory(); value = kPages[page].name(); return; }
    int id = kPages[page].row[line - 1];
    if (id == RESET) { name = page ? tResetPage() : tResetAll(); value.clear(); return; }
    if (id == PRESET) {
        int p = PresetNow(); name = tPreset(); value = p < 0 ? tCustom() : kPresetName[p]();
        for (int o : kPresetOpt) if (g_opts[o].restart && g_opts[o].value != atStart[o]) { value += tNextLaunch(); break; }
        return;
    }
    if (id >= G_BLOOM) { name = kGameName[id - G_BLOOM](); value = kYes[!!Game(id)](); return; }
    auto &o = g_opts[id]; name = o.label();
    value = o.names ? o.names[o.value]() : std::to_string(o.value) + (id == O_SCALE || id == O_HUDSIZE || id == O_HUDALPHA ? " %" : id == O_BACKUPS ? "" : "/10");
    if (o.restart && o.value != atStart[id]) value += tNextLaunch();
}
static void Reset(int id) { if (id < O_COUNT) want[id] = g_opts[id].def + 1; else if (id >= G_BLOOM && id < RESET) { Game(id) = 1; gameChanged = true; } }
static void Change(int line, int dir) {
    if (!line) { page = (page + dir + kPageN) % kPageN; return; }
    int id = kPages[page].row[line - 1];
    if (id == RESET) { for (int p = page ? page : 0; p < (page ? page + 1 : kPageN); p++) for (int r = 0; r < kPages[p].n; r++) Reset(kPages[p].row[r]); return; }
    if (id == PRESET) {
        int p = PresetNow(); p = p < 0 ? (dir > 0 ? 0 : kPresetN - 1) : (p + dir + kPresetN) % kPresetN;
        for (int i = 0; i < 6; i++) want[kPresetOpt[i]] = kPreset[p][i] + 1;
        return;
    }
    if (id >= G_BLOOM) { Game(id) = !Game(id); gameChanged = true; return; }
    auto &o = g_opts[id]; int v = o.value + dir * o.step;
    if (o.names) v = v > o.hi ? o.lo : v < o.lo ? o.hi : v;
    want[id] = min(o.hi, max(o.lo, v)) + 1;
}
static std::string LineText(int line) { std::string n, v; Describe(line, n, v); return v.empty() ? n : n + ": " + v; }

static void __cdecl Draw(void *menu) {
    auto add = (void(__cdecl *)(void *, const char *, int))0x5b4520; int alpha = *(BYTE *)0xf576d0;
    // The game draws lines +0xe to +0x12 only, and sets +0x12 once, from the category open when the page opens (0x5a5c2f):
    // a longer category chosen afterwards would lose its last lines, "Back" first.
    *(short *)((BYTE *)menu + 0xe) = 0; *(short *)((BYTE *)menu + 0x12) = (short)(kPages[page].n + 1);
    for (int i = 0; i <= kPages[page].n; i++) add(menu, LineText(i).c_str(), alpha);
    add(menu, *(const char **)0xf67998, alpha);  // "Back", in the game's language
}
static void __cdecl Input(BYTE *menu) {
    short &cur = *(short *)(menu + 0xa); int last = kPages[page].n + 1;
    if (cur > last) cur = (short)last;  // the cursor can still point past a shorter category
    int line = cur; bool left = I((DWORD)menu + 0x5c) != 0, right = I((DWORD)menu + 0x60) != 0, ok = I((DWORD)menu + 0x64) != 0, back = I((DWORD)menu + 0x68) != 0;
    if (back || (line == last && ok)) {
        int depth = I(0xdff1c8);
        ((void(__cdecl *)(int))0x5a9400)(0);  // applies and saves the original settings if they changed
        I(0xdff1c4) = I(0xdff1dc);
        if (I(0xdff1c8) == depth) ((void(__cdecl *)(void *))0x5a5e40)(menu);
        return;
    }
    if (line < 0 || line >= last) return;
    bool reset = line && kPages[page].row[line - 1] == RESET;
    if (!reset) *(BYTE *)0xf576ba = 1;  // "Adjust" hint instead of "Select"
    if (reset ? ok : left || right || ok) { Change(line, left ? -1 : 1); I(0xdff1c4) = I(0xdff1d8); }
}

static bool Same(DWORD a, const char *sig, size_t n) { BYTE b[16]; SIZE_T got; return ReadProcessMemory(GetCurrentProcess(), (void *)a, b, n, &got) && got == n && !memcmp(b, sig, n); }
// DualSense color: the player's ring color, red on the last heart. Heart math taken from the game's drawing code (0x7cd020):
// +0xe25 maximum health points, +0xe26 remaining; a heart is worth two in some modes, except when driving (+0x6ec).
static bool LastHeart(int player) {
    static const bool known = Same(0x7cd143, "\x8a\x87\x25\x0e\x00\x00", 6) && Same(0x7cd16f, "\x0f\xbe\x8f\x26\x0e\x00\x00", 7) && Same(0x7cd1fd, "\x83\x3d\x58\xd2\xf6\x00\x02", 7);
    auto who = known ? ((BYTE **)0xf772f0)[player] : nullptr;
    if (!who || !(*(DWORD *)(who + 0x50) & 0x400)) return false;  // not controlled by a player
    int most = who[0xe25], left = (signed char)who[0xe26];
    if (I(0xf6d258) == 2 || (I(0xf77548) && !*(void **)(who + 0x6ec))) most = (most + 1) / 2, left = (left + 1) / 2;
    return most > 1 && left <= 1;
}
// Whoever presses first becomes player 1, with any controller: the game keeps at 0xc93a10 each player's controller number, or -1.
static void Lights() {
    static const unsigned ring[] = {0x0000ff, 0x00ff00};
    static const bool known = Same(0x4723ed, "\x66\x89\x3c\x75\x10\x3a\xc9\x00", 8);
    Pads::light = Opt(O_LIGHT) != 0;
    auto port = (const short *)0xc93a10;
    for (int i = 0; i < 4; i++) {
        bool held = known && (port[0] == i || port[1] == i);
        int player = held ? port[0] != i : known && port[0] >= 0 ? 1 : i > 0;  // not in the game yet: the slot it would take
        Pads::tint[i] = (held || !known) && LastHeart(player) ? 0xff0000 : ring[player];
    }
}
// "Camera sway": the two ways the game moves a camera nobody touches. Deliberate shakes go through other code.
// - Always: three slow sines added to its position (0x42cbb0), through a pointer set once by the game and skipped when null.
// - After 10 s without playing: it turns towards random angles (0x7fc1d2). The jump that skips this while playing becomes
//   unconditional (je -> nop, jmp: same length, same target), and the camera eases back as it does when the player returns.
static bool still;  // [dev] stillcamera=1: no sway in either mode, so that before / after takes line up
static void Sway() {
    static const bool known = Same(0x42cbda, "\xf6\x41\x74\x20\x56\x0f\x84", 7) && Same(0x9301b5, "\xa1\x30\xf6\xf7\x00\x5f\x85\xc0\x74", 9) &&
                              Same(0x7fc1ca, "\x85\xf6\x0f\x84\x92\x01\x00\x00", 8);
    static bool told, off; const bool want = still || (!Opt(O_SWAY) && g_enabled);
    if (!known) { if (!told) told = true, Log("camera sway: unknown game version, setting ignored"); return; }
    if (want && I(0xf7f630) == 0x42cbb0) I(0xf7f630) = 0;  // every frame: the game may set it after us
    if (want == off) return;
    auto jump = (WORD *)0x7fc1cc; DWORD o;
    if (!VirtualProtect(jump, 2, PAGE_EXECUTE_READWRITE, &o)) return;
    *jump = want ? 0xe990 : 0x840f; VirtualProtect(jump, 2, o, &o); FlushInstructionCache(GetCurrentProcess(), jump, 2);
    if (!want) I(0xf7f630) = 0x42cbb0;
    off = want; Log("camera sway: %s", want ? "off" : "on");
}
static void WINAPI H_Exit(UINT code) { Pads::End(); ExitProcess(code); }
static void HookExit() {  // normal game exit, whatever the path
    auto base = (BYTE *)GetModuleHandleA(nullptr); auto nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    void *real = (void *)GetProcAddress(GetModuleHandleA("kernel32.dll"), "ExitProcess");
    for (auto imp = (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[1].VirtualAddress); imp->Name; imp++)
        for (auto t = (void **)(base + imp->FirstThunk); *t; t++)
            if (*t == real) { DWORD o; if (VirtualProtect(t, sizeof *t, PAGE_READWRITE, &o)) { *t = (void *)H_Exit; VirtualProtect(t, sizeof *t, o, &o); } return; }
}

// Hints, the sentences at the bottom with a skull: the game draws the current one with the opacity this function gives,
// and the texts that make way for it read the same value. 0 when the player turned them off: nothing drawn, and the
// hint itself still runs (scripts that wait for it go on). Saves and controller messages are other systems.
static float __cdecl HintAlpha() { return g_enabled && !Opt(O_HINTS) ? 0.f : ((float(__cdecl *)())0x7e1d80)(); }
static void HookHints() {
    static const DWORD calls[] = {0x7e1e79, 0x948c96, 0x95b6df};  // draw of the hint, and the two texts that fade out under it
    bool ok = Same(0x7e1d80, "\x8b\x0d\x54\x79\xf7\x00\x83\xec\x08", 9);
    for (DWORD a : calls) ok = ok && *(BYTE *)a == 0xe8 && a + 5 + *(int *)(a + 1) == 0x7e1d80;
    if (!ok) { Log("hints: unknown game version, always shown"); return; }
    for (DWORD a : calls) {
        DWORD o; VirtualProtect((void *)a, 5, PAGE_EXECUTE_READWRITE, &o);
        *(int *)(a + 1) = (int)&HintAlpha - (int)(a + 5);
        VirtualProtect((void *)a, 5, o, &o); FlushInstructionCache(GetCurrentProcess(), (void *)a, 5);
    }
}
static void HookPage() {
    // Pause page table: { number, open, draw, input... }
    if (!Same(0xdff23c, "\xe9\x03\x00\x00\xb0\x99\x5a\x00\x70\x9c\x5b\x00\xc0\x99\x5a\x00", 16) || !Same(0x5b4520, "\x8a\x44\x24\x0c\x83\xec\x14", 7) ||
        !Same(0x5a9400, "\x51\x80\x7c\x24\x08\x00", 6) || !Same(0x5a5e40, "\x53\x57\x8b\x3d", 4)) {
        Log("menu: unknown game version, original page kept; settings in remaster.ini"); return;
    }
    DWORD o; VirtualProtect((void *)0xdff244, 8, PAGE_READWRITE, &o);
    I(0xdff244) = (int)&Draw; I(0xdff248) = (int)&Input;
    Log("menu: effects page taken over");
}
static bool Command(const std::string &s) {  // dev control: set <key> <value>
    char k[32]; int v;
#ifndef RELEASE
    if (sscanf(s.c_str(), "language %d", &v) == 1 && v >= 0 && v < L_COUNT) { g_lang = (Lang)v; return true; }  // the mod's texts only, in the order of Lang
#endif
    if (sscanf(s.c_str(), "set %31s %d", k, &v) != 2) return false;
    for (int i = 0; i < O_COUNT; i++) if (!strcmp(k, g_opts[i].key)) want[i] = v + 1;
    return true;
}
}  // namespace Menu

static float Wetness() {
    static const float power[] = {0, 0.5f, 1, 1.6f};
    return power[Opt(O_WET)];
}
static float SunRays() {
    static const float power[] = {0, 0.5f, 1, 1.8f};
    return power[Opt(O_RAYS)];
}
// Setting values for our shaders, in c208..c211.
static void OptConstants(Dev *d) {
    static const float lv[] = {0, 0.5f, 1, 1.7f}, soft[] = {0.4f, 1, 3.5f};
    float c[4][4] = {{soft[Opt(O_SHADOWSOFT)], lv[Opt(O_AO)], lv[Opt(O_PLASTIC)], 1024.f * kShadowScale},
                     {lv[Opt(O_REFL)], lv[Opt(O_CAUSTIC)], lv[Opt(O_FOAM)], 0},
                     {1 + (Opt(O_SAT) - 5) * 0.12f, 1 + (Opt(O_CONTRAST) - 5) * 0.05f, 1 + (Opt(O_BRIGHT) - 5) * 0.05f, lv[Opt(O_SHARP)] * 0.35f},
                     {(float)Opt(O_AA), g_thinDrawn ? lv[Opt(O_TRANSMISSION)] : 0.f, 0, 0}};
    d->SetPixelShaderConstantF(208, c[0], 4);
}
