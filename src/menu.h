// Rebricked settings. One row in g_opts = one setting read, saved and shown in the game's
// effects settings page, which we take over in memory: its rows, its font, its navigation, our texts.
// Legacy settings use French and English. New labels follow the game's LanguageVal.
#pragma once
#include "pads.h"
#include <atomic>
enum OptId { O_MODE, O_SCALE, O_SHADOWRES, O_SHADOWSOFT, O_AO, O_WATER, O_REFL, O_CAUSTIC, O_FOAM, O_PLASTIC, O_SAT, O_CONTRAST, O_BRIGHT, O_AA, O_SHARP, O_ANISO, O_UIHD, O_CONTROLLER, O_WINDOW, O_FORMAT, O_CINE, O_LOGOS, O_BACKUPS, O_JOIN, O_HUDSIZE, O_HUDALPHA, O_HUDHIDE, O_HUDEDGES, O_LIGHT, O_RAYS, O_WET, O_WIND, O_COUNT };
static const DWORD g_language = Guides::GameLanguage();
static const bool g_french = (g_language & 0x3ff) == LANG_FRENCH;  // LanguageVal is a Windows LCID
struct Tx { const char *en, *fr; const char *operator()() const { return g_french ? fr : en; } };
struct OptRow { const char *key; Tx label; int value, lo, hi, step; const Tx *names; bool restart; int def; };
static const Tx kMode[] = {{"Classic", "Classique"}, {"Rebricked", "Rebricked"}}, kRes[] = {{"1024", "1024"}, {"2048", "2048"}, {"4096", "4096"}},
                kSoft[] = {{"Very sharp", "Très net"}, {"Sharp", "Net"}, {"Soft", "Doux"}},
                kLvl[] = {{"Off", "Non"}, {"Light", "Léger"}, {"Normal", "Normal"}, {"Strong", "Fort"}}, kWater[] = {{"Original", "Originale"}, {"Reworked", "Refaite"}},
                kYes[] = {{"No", "Non"}, {"Yes", "Oui"}}, kUi[] = {{"Original", "Origine"}, {"HD", "HD"}};
static const Tx kController[] = {{"Xbox", "Xbox"}, {"DualSense", "DualSense"}, {"Auto", "Auto"}}, kLamp[] = {{"Original", "D'origine"}, {"Player color", "Couleur du joueur"}};
static const Tx kWin[] = {{"Fullscreen", "Plein écran"}, {"Windowed", "Fenêtre"}}, kFormat[] = {{"Free", "Libre"}, {"16:9", "16/9"}, {"21:9", "21/9"}, {"32:9", "32/9"}},
                kCine[] = {{"Widescreen", "Image large"}, {"Black bars", "Bandes noires"}}, kJoin[] = {{"At level start", "Au début du niveau"}, {"Always", "Toujours"}},
                kHide[] = {{"Always", "Toujours"}, {"When it changes", "Quand il change"}}, kEdges[] = {{"Centered", "Au centre"}, {"At the edges", "Aux bords"}};
// LanguageVal uses Windows LCIDs. Regional variants share these short labels.
static const char *WindLabel(DWORD language) {
    switch (PRIMARYLANGID(language)) {
        case LANG_FRENCH: return "Vent (végétation HD)";
        case LANG_GERMAN: return "Wind (HD-Pflanzen)";
        case LANG_SPANISH: return "Viento (plantas HD)";
        case LANG_ITALIAN: return "Vento (piante HD)";
        case LANG_DANISH: return "Vind (HD-planter)";
        case LANG_RUSSIAN: return "Ветер (растения HD)";
        case LANG_CZECH: return "Vítr (HD rostliny)";
        case LANG_POLISH: return "Wiatr (rośliny HD)";
        case LANG_SWEDISH: return "Vind (HD-växter)";
        case LANG_NORWEGIAN: return "Vind (HD-planter)";
        case LANG_PORTUGUESE: return "Vento (plantas HD)";
        case LANG_DUTCH: return "Wind (HD-planten)";
        case LANG_ENGLISH: return "Wind (HD plants)";
        default: return "Wind (HD plants)";
    }
}
static const char *const kWind = WindLabel(g_language);
static OptRow g_opts[O_COUNT] = {
    {"start", {"Version", "Version"}, 1, 0, 1, 1, kMode},
    {"scale", {"Internal resolution", "Résolution interne"}, 150, 100, 200, 25, nullptr, true},
    {"shadowres", {"Shadow resolution", "Définition des ombres"}, 2, 0, 2, 1, kRes, true},
    {"shadowsoft", {"Shadow edges", "Bord des ombres"}, 1, 0, 2, 1, kSoft},
    {"ao", {"Contact shadows", "Ombres de contact"}, 2, 0, 3, 1, kLvl},
    {"water", {"Water", "Eau"}, 1, 0, 1, 1, kWater},
    {"reflections", {"Reflections", "Reflets"}, 2, 0, 3, 1, kLvl},
    {"caustics", {"Underwater light", "Lumière au fond"}, 2, 0, 3, 1, kLvl},
    {"foam", {"Foam", "Écume"}, 2, 0, 3, 1, kLvl},
    {"plastic", {"Plastic gloss", "Vernis du plastique"}, 2, 0, 3, 1, kLvl},
    {"saturation", {"Saturation", "Saturation"}, 5, 0, 10, 1, nullptr},
    {"contrast", {"Contrast", "Contraste"}, 5, 0, 10, 1, nullptr},
    {"brightness", {"Brightness", "Luminosité"}, 5, 0, 10, 1, nullptr},
    {"aa", {"Edge smoothing", "Lissage des contours"}, 1, 0, 1, 1, kYes},
    {"sharpness", {"Sharpness", "Netteté"}, 2, 0, 3, 1, kLvl},
    {"aniso", {"Sharp textures at an angle", "Textures nettes de biais"}, 1, 0, 1, 1, kYes},
    {"hud", {"Interface", "Interface"}, 1, 0, 1, 1, kUi},
    {"dualsense", {"Controller icons", "Icônes de manette"}, 2, 0, 2, 1, kController},
    {"window", {"Display", "Affichage"}, 0, 0, 1, 1, kWin, true},
    {"format", {"Window format", "Format de la fenêtre"}, 0, 0, 3, 1, kFormat},
    {"cinematics", {"Cutscenes", "Cinématiques"}, 0, 0, 1, 1, kCine},
    {"logos", {"Startup logos", "Logos au lancement"}, 1, 0, 1, 1, kYes, true},
    {"backups", {"Save backups", "Copies de la sauvegarde"}, 10, 0, 50, 5, nullptr, true},  // also read by backup.h, at load
    {"join", {"Player 2 invitation", "Invitation du joueur 2"}, 0, 0, 1, 1, kJoin},
    {"hudsize", {"HUD size", "Taille du HUD"}, 80, 60, 120, 10, nullptr},  // 100: original game size
    {"hudopacity", {"HUD opacity", "Opacité du HUD"}, 100, 30, 100, 10, nullptr},
    {"hudhide", {"Show HUD", "Afficher le HUD"}, 0, 0, 1, 1, kHide},
    {"hudedges", {"HUD on wide screens", "HUD en écran large"}, 0, 0, 1, 1, kEdges},
    {"lightbar", {"DualSense light", "Lumière de la DualSense"}, 1, 0, 1, 1, kLamp},
    {"sunrays", {"Sun rays", "Rayons de soleil"}, 2, 0, 3, 1, kLvl},
    {"wetness", {"Wet surfaces", "Surfaces mouillées"}, 2, 0, 3, 1, kLvl},
    {"wind", {kWind, kWind}, 5, 0, 10, 1, nullptr},
};
static int Opt(OptId i) { return g_opts[i].value; }

namespace Menu {
static int atStart[O_COUNT]; static std::string ini;
static std::atomic<int> want[O_COUNT];  // menu request + 1, applied at the next Present, on the render thread
static void Load(const std::string &path) {
    ini = path;
    for (auto &o : g_opts) { o.def = o.value; o.value = min(o.hi, max(o.lo, (int)GetPrivateProfileIntA("remaster", o.key, o.value, path.c_str()))); }
#ifdef RELEASE
    g_opts[O_MODE].value = 1;
#endif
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
}
static void Lights();
static void Frame(Dev *d, bool focus) {
    Lights(); Pads::Update(focus);
    if (Opt(O_CONTROLLER) == 2 && Ui::dualSense != Pads::sony) { Ui::SetController(Pads::sony); FxToggled(d); }
    for (int i = 0; i < O_COUNT; i++) if (int w = want[i].exchange(0)) Set(d, i, w - 1);
}
static void HookPads() {
    HMODULE x = LoadLibraryA("xinput1_3.dll");
    if (!x) return;
    if (g_devpad) Pads::testPad = {H_PadState, H_PadCaps};
    Pads::Backend legacy{(Pads::StateFn)GetProcAddress(x, (char *)2), (Pads::CapsFn)GetProcAddress(x, (char *)4)};
    if (!legacy.state || !legacy.caps) return;
    Pads::Init(legacy, GetPrivateProfileIntA("remaster", "pads", 1, ini.c_str()), g_root + "SDL3.dll");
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
enum { G_BLOOM = 100, G_DOF, G_BLUR, RESET };  // original game settings, kept
static const int kGameOff[] = {0x0c, 0x10, 0x28}; static const Tx kGameName[] = {{"Bloom", "Halos lumineux"}, {"Depth of field", "Flou de profondeur"}, {"Motion blur", "Flou de mouvement"}};
struct Page { Tx name; int row[5]; int n = 5; };
static const Page kPages[] = {
#ifdef RELEASE
    {{"General", "Général"}, {O_SCALE, O_UIHD, O_WIND, RESET}, 4},  // "Version" row: development build only
#else
    {{"General", "Général"}, {O_MODE, O_SCALE, O_UIHD, O_WIND, RESET}},
#endif
    {{"Screen", "Écran"}, {O_WINDOW, O_FORMAT, O_CINE, O_SCALE, RESET}},
    {{"Shadows", "Ombres"}, {O_SHADOWRES, O_SHADOWSOFT, O_AO, RESET}, 4},
    {{"Lighting", "Lumière"}, {G_BLOOM, O_RAYS, O_CAUSTIC, RESET}, 4},
    {{"Water", "Eau"}, {O_WATER, O_REFL, O_FOAM, O_WET, RESET}},
    {{"Colors", "Couleurs"}, {O_SAT, O_CONTRAST, O_BRIGHT, O_PLASTIC, RESET}},
    {{"Detail", "Finesse"}, {O_AA, O_SHARP, O_ANISO, G_DOF, G_BLUR}},
    {{"Controller", "Manette"}, {O_CONTROLLER, O_LIGHT, RESET}, 3},
    {{"HUD", "HUD"}, {O_HUDSIZE, O_HUDALPHA, O_HUDHIDE, O_HUDEDGES, RESET}},
    {{"Comfort", "Confort"}, {O_JOIN, O_LOGOS, O_BACKUPS, RESET}, 4},
};
static const int kPageN = sizeof kPages / sizeof *kPages; static int page;
static int &I(DWORD a) { return *(int *)a; }
static int &Game(int id) { return I(0xf57644 + kGameOff[id - G_BLOOM]); }
static void Describe(int line, std::string &name, std::string &value) {
    if (!line) { name = g_french ? "Catégorie" : "Category"; value = kPages[page].name(); return; }
    int id = kPages[page].row[line - 1];
    if (id == RESET) { name = page ? (g_french ? "Réinitialiser cette catégorie" : "Reset this category") : (g_french ? "Tout réinitialiser" : "Reset all"); value.clear(); return; }
    if (id >= G_BLOOM) { name = kGameName[id - G_BLOOM](); value = kYes[!!Game(id)](); return; }
    auto &o = g_opts[id]; name = o.label();
    value = o.names ? o.names[o.value]() : std::to_string(o.value) + (id == O_SCALE || id == O_HUDSIZE || id == O_HUDALPHA ? " %" : id == O_BACKUPS ? "" : "/10");
    if (o.restart && o.value != atStart[id]) value += g_french ? " (au prochain lancement)" : " (at next launch)";
}
static void Reset(int id) { if (id < O_COUNT) want[id] = g_opts[id].def + 1; else if (id != RESET) Game(id) = 1; }
static void Change(int line, int dir) {
    if (!line) { page = (page + dir + kPageN) % kPageN; return; }
    int id = kPages[page].row[line - 1];
    if (id == RESET) { for (int p = page ? page : 0; p < (page ? page + 1 : kPageN); p++) for (int r = 0; r < kPages[p].n; r++) Reset(kPages[p].row[r]); return; }
    if (id >= G_BLOOM) { Game(id) = !Game(id); return; }
    auto &o = g_opts[id]; int v = o.value + dir * o.step;
    if (o.names) v = v > o.hi ? o.lo : v < o.lo ? o.hi : v;
    want[id] = min(o.hi, max(o.lo, v)) + 1;
}
static std::string LineText(int line) { std::string n, v; Describe(line, n, v); return v.empty() ? n : n + ": " + v; }

static void __cdecl Draw(void *menu) {
    auto add = (void(__cdecl *)(void *, const char *, int))0x5b4520; int alpha = *(BYTE *)0xf576d0;
    for (int i = 0; i <= kPages[page].n; i++) add(menu, LineText(i).c_str(), alpha);
    add(menu, *(const char **)0xf67998, alpha);  // "Back", in the game's language
}
static void __cdecl Input(BYTE *menu) {
    short &cur = *(short *)(menu + 0xa); int last = kPages[page].n + 1;
    if (cur > last) cur = (short)last;  // the game always counts 7 rows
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
static void WINAPI H_Exit(UINT code) { Pads::End(); ExitProcess(code); }
static void HookExit() {  // normal game exit, whatever the path
    auto base = (BYTE *)GetModuleHandleA(nullptr); auto nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    void *real = (void *)GetProcAddress(GetModuleHandleA("kernel32.dll"), "ExitProcess");
    for (auto imp = (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[1].VirtualAddress); imp->Name; imp++)
        for (auto t = (void **)(base + imp->FirstThunk); *t; t++)
            if (*t == real) { DWORD o; if (VirtualProtect(t, sizeof *t, PAGE_READWRITE, &o)) { *t = (void *)H_Exit; VirtualProtect(t, sizeof *t, o, &o); } return; }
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
                     {(float)Opt(O_AA), 0, 0, 0}};
    d->SetPixelShaderConstantF(208, c[0], 4);
}
