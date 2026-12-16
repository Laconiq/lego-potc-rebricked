// Reglages du remaster. Une ligne dans g_opts = un reglage lu, sauvegarde et affiche dans la page
// "Parametres Effets" du jeu, que l'on reprend en memoire : ses lignes, sa police, sa navigation, nos textes.
#pragma once
#include "pads.h"
#include <atomic>
enum OptId { O_MODE, O_SCALE, O_SHADOWRES, O_SHADOWSOFT, O_AO, O_WATER, O_REFL, O_CAUSTIC, O_FOAM, O_PLASTIC, O_SAT, O_CONTRAST, O_BRIGHT, O_AA, O_SHARP, O_ANISO, O_UIHD, O_CONTROLLER, O_WINDOW, O_FORMAT, O_CINE, O_LOGOS, O_BACKUPS, O_JOIN, O_HUDSIZE, O_HUDALPHA, O_HUDHIDE, O_HUDEDGES, O_LIGHT, O_RAYS, O_COUNT };
struct OptRow { const char *key, *label; int value, lo, hi, step; const char *const *names; bool restart; int def; };
static const char *const kMode[] = {"Classique", "Rebricked"}, *const kRes[] = {"1024", "2048", "4096"}, *const kSoft[] = {"Très net", "Net", "Doux"},
                  *const kLvl[] = {"Non", "Léger", "Normal", "Fort"}, *const kWater[] = {"Originale", "Refaite"}, *const kYes[] = {"Non", "Oui"}, *const kUi[] = {"Origine", "HD"};
static const char *const kController[] = {"Xbox", "DualSense", "Auto"}, *const kLamp[] = {"D'origine", "Couleur du joueur"};
static const char *const kWin[] = {"Plein écran", "Fenêtre"}, *const kFormat[] = {"Libre", "16/9", "21/9", "32/9"}, *const kCine[] = {"Image large", "Bandes noires"}, *const kJoin[] = {"Au début du niveau", "Toujours"},
                  *const kHide[] = {"Toujours", "Quand il change"}, *const kEdges[] = {"Au centre", "Aux bords"};
static OptRow g_opts[O_COUNT] = {
    {"start", "Version", 1, 0, 1, 1, kMode},
    {"scale", "Résolution interne", 150, 100, 200, 25, nullptr, true},
    {"shadowres", "Définition des ombres", 2, 0, 2, 1, kRes, true},
    {"shadowsoft", "Bord des ombres", 1, 0, 2, 1, kSoft},
    {"ao", "Ombres de contact", 2, 0, 3, 1, kLvl},
    {"water", "Eau", 1, 0, 1, 1, kWater},
    {"reflections", "Reflets", 2, 0, 3, 1, kLvl},
    {"caustics", "Lumière au fond", 2, 0, 3, 1, kLvl},
    {"foam", "Écume", 2, 0, 3, 1, kLvl},
    {"plastic", "Vernis du plastique", 2, 0, 3, 1, kLvl},
    {"saturation", "Saturation", 5, 0, 10, 1, nullptr},
    {"contrast", "Contraste", 5, 0, 10, 1, nullptr},
    {"brightness", "Luminosité", 5, 0, 10, 1, nullptr},
    {"aa", "Lissage des contours", 1, 0, 1, 1, kYes},
    {"sharpness", "Netteté", 2, 0, 3, 1, kLvl},
    {"aniso", "Textures nettes de biais", 1, 0, 1, 1, kYes},
    {"hud", "Interface", 1, 0, 1, 1, kUi},
    {"dualsense", "Icônes de manette", 2, 0, 2, 1, kController},
    {"window", "Affichage", 0, 0, 1, 1, kWin, true},
    {"format", "Format de la fenêtre", 0, 0, 3, 1, kFormat},
    {"cinematics", "Cinématiques", 0, 0, 1, 1, kCine},
    {"logos", "Logos au lancement", 1, 0, 1, 1, kYes, true},
    {"backups", "Copies de la sauvegarde", 10, 0, 50, 5, nullptr, true},  // lu aussi par backup.h, au chargement
    {"join", "Invitation du joueur 2", 0, 0, 1, 1, kJoin},
    {"hudsize", "Taille du HUD", 80, 60, 120, 10, nullptr},  // 100 : taille du jeu d'origine
    {"hudopacity", "Opacité du HUD", 100, 30, 100, 10, nullptr},
    {"hudhide", "Afficher le HUD", 0, 0, 1, 1, kHide},
    {"hudedges", "HUD en écran large", 0, 0, 1, 1, kEdges},
    {"lightbar", "Lumière de la DualSense", 1, 0, 1, 1, kLamp},
    {"sunrays", "Rayons de soleil", 2, 0, 3, 1, kLvl},
};
static int Opt(OptId i) { return g_opts[i].value; }

namespace Menu {
static int atStart[O_COUNT]; static std::string ini;
static std::atomic<int> want[O_COUNT];  // demande du menu + 1, appliquee au Present suivant, sur le thread de rendu
static void Load(const std::string &path) {
    ini = path;
    for (auto &o : g_opts) { o.def = o.value; o.value = min(o.hi, max(o.lo, (int)GetPrivateProfileIntA("remaster", o.key, o.value, path.c_str()))); }
    for (int i = 0; i < O_COUNT; i++) atStart[i] = g_opts[i].value;
    Ui::SetController(Opt(O_CONTROLLER) == 1); g_hudSize = Opt(O_HUDSIZE) / 100.f; g_hudEdges = Opt(O_HUDEDGES) != 0;
}
static void Set(Dev *d, int i, int v) {
    auto &o = g_opts[i]; v = min(o.hi, max(o.lo, v));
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

// --- la page du jeu. Adresses de LEGOPirates.exe (Steam), verifiees par signature avant de toucher a quoi que ce soit.
enum { G_BLOOM = 100, G_DOF, G_BLUR, RESET };  // reglages du jeu d'origine, gardes
static const int kGameOff[] = {0x0c, 0x10, 0x28}; static const char *const kGameName[] = {"Halos lumineux", "Flou de profondeur", "Flou de mouvement"};
struct Page { const char *name; int row[5]; int n = 5; };
static const Page kPages[] = {
    {"Général", {O_MODE, O_SCALE, O_UIHD, RESET}, 4},
    {"Écran", {O_WINDOW, O_FORMAT, O_CINE, O_SCALE, RESET}},
    {"Ombres", {O_SHADOWRES, O_SHADOWSOFT, O_AO, RESET}, 4},
    {"Lumière", {G_BLOOM, O_RAYS, RESET}, 3},
    {"Eau", {O_WATER, O_REFL, O_CAUSTIC, O_FOAM, RESET}},
    {"Couleurs", {O_SAT, O_CONTRAST, O_BRIGHT, O_PLASTIC, RESET}},
    {"Finesse", {O_AA, O_SHARP, O_ANISO, G_DOF, G_BLUR}},
    {"Manette", {O_CONTROLLER, O_LIGHT, RESET}, 3},
    {"HUD", {O_HUDSIZE, O_HUDALPHA, O_HUDHIDE, O_HUDEDGES, RESET}},
    {"Confort", {O_JOIN, O_LOGOS, O_BACKUPS, RESET}, 4},
};
static const int kPageN = sizeof kPages / sizeof *kPages; static int page;
static int &I(DWORD a) { return *(int *)a; }
static int &Game(int id) { return I(0xf57644 + kGameOff[id - G_BLOOM]); }
static void Describe(int line, std::string &name, std::string &value) {
    if (!line) { name = "Catégorie"; value = kPages[page].name; return; }
    int id = kPages[page].row[line - 1];
    if (id == RESET) { name = page ? "Réinitialiser cette catégorie" : "Tout réinitialiser"; value.clear(); return; }
    if (id >= G_BLOOM) { name = kGameName[id - G_BLOOM]; value = kYes[!!Game(id)]; return; }
    auto &o = g_opts[id]; name = o.label;
    value = o.names ? o.names[o.value] : std::to_string(o.value) + (id == O_SCALE || id == O_HUDSIZE || id == O_HUDALPHA ? " %" : id == O_BACKUPS ? "" : "/10");
    if (o.restart && o.value != atStart[id]) value += " (au prochain lancement)";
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
    add(menu, *(const char **)0xf67998, alpha);  // "Retour", dans la langue du jeu
}
static void __cdecl Input(BYTE *menu) {
    short &cur = *(short *)(menu + 0xa); int last = kPages[page].n + 1;
    if (cur > last) cur = (short)last;  // le jeu compte toujours 7 lignes
    int line = cur; bool left = I((DWORD)menu + 0x5c) != 0, right = I((DWORD)menu + 0x60) != 0, ok = I((DWORD)menu + 0x64) != 0, back = I((DWORD)menu + 0x68) != 0;
    if (back || (line == last && ok)) {
        int depth = I(0xdff1c8);
        ((void(__cdecl *)(int))0x5a9400)(0);  // applique et enregistre les reglages d'origine s'ils ont change
        I(0xdff1c4) = I(0xdff1dc);
        if (I(0xdff1c8) == depth) ((void(__cdecl *)(void *))0x5a5e40)(menu);
        return;
    }
    if (line < 0 || line >= last) return;
    bool reset = line && kPages[page].row[line - 1] == RESET;
    if (!reset) *(BYTE *)0xf576ba = 1;  // aide "Regler" au lieu de "Selectionner"
    if (reset ? ok : left || right || ok) { Change(line, left ? -1 : 1); I(0xdff1c4) = I(0xdff1d8); }
}

static bool Same(DWORD a, const char *sig, size_t n) { BYTE b[16]; SIZE_T got; return ReadProcessMemory(GetCurrentProcess(), (void *)a, b, n, &got) && got == n && !memcmp(b, sig, n); }
// Couleur de la DualSense : celle de l'anneau du joueur, rouge au dernier coeur. Calcul des coeurs repris du dessin du jeu (0x7cd020) :
// +0xe25 points de vie au maximum, +0xe26 restants ; un coeur en vaut deux dans certains modes, sauf aux commandes (+0x6ec).
static bool LastHeart(int player) {
    static const bool known = Same(0x7cd143, "\x8a\x87\x25\x0e\x00\x00", 6) && Same(0x7cd16f, "\x0f\xbe\x8f\x26\x0e\x00\x00", 7) && Same(0x7cd1fd, "\x83\x3d\x58\xd2\xf6\x00\x02", 7);
    auto who = known ? ((BYTE **)0xf772f0)[player] : nullptr;
    if (!who || !(*(DWORD *)(who + 0x50) & 0x400)) return false;  // pas dirige par un joueur
    int most = who[0xe25], left = (signed char)who[0xe26];
    if (I(0xf6d258) == 2 || (I(0xf77548) && !*(void **)(who + 0x6ec))) most = (most + 1) / 2, left = (left + 1) / 2;
    return most > 1 && left <= 1;
}
// Le premier qui appuie devient le joueur 1, avec n'importe quelle manette : le jeu garde en 0xc93a10 le numero de celle de chaque joueur, ou -1.
static void Lights() {
    static const unsigned ring[] = {0x0000ff, 0x00ff00};
    static const bool known = Same(0x4723ed, "\x66\x89\x3c\x75\x10\x3a\xc9\x00", 8);
    Pads::light = Opt(O_LIGHT) != 0;
    auto port = (const short *)0xc93a10;
    for (int i = 0; i < 4; i++) {
        bool held = known && (port[0] == i || port[1] == i);
        int player = held ? port[0] != i : known && port[0] >= 0 ? 1 : i > 0;  // pas encore en jeu : la place qu'elle prendrait
        Pads::tint[i] = (held || !known) && LastHeart(player) ? 0xff0000 : ring[player];
    }
}
static void WINAPI H_Exit(UINT code) { Pads::End(); ExitProcess(code); }
static void HookExit() {  // fermeture normale du jeu, quel que soit le chemin
    auto base = (BYTE *)GetModuleHandleA(nullptr); auto nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    void *real = (void *)GetProcAddress(GetModuleHandleA("kernel32.dll"), "ExitProcess");
    for (auto imp = (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[1].VirtualAddress); imp->Name; imp++)
        for (auto t = (void **)(base + imp->FirstThunk); *t; t++)
            if (*t == real) { DWORD o; if (VirtualProtect(t, sizeof *t, PAGE_READWRITE, &o)) { *t = (void *)H_Exit; VirtualProtect(t, sizeof *t, o, &o); } return; }
}

static void HookPage() {
    // Table des pages de pause : { numero, ouverture, dessin, touches... }
    if (!Same(0xdff23c, "\xe9\x03\x00\x00\xb0\x99\x5a\x00\x70\x9c\x5b\x00\xc0\x99\x5a\x00", 16) || !Same(0x5b4520, "\x8a\x44\x24\x0c\x83\xec\x14", 7) ||
        !Same(0x5a9400, "\x51\x80\x7c\x24\x08\x00", 6) || !Same(0x5a5e40, "\x53\x57\x8b\x3d", 4)) {
        Log("menu : version du jeu inconnue, page d'origine gardee ; reglages dans remaster.ini"); return;
    }
    DWORD o; VirtualProtect((void *)0xdff244, 8, PAGE_READWRITE, &o);
    I(0xdff244) = (int)&Draw; I(0xdff248) = (int)&Input;
    Log("menu : page Effets reprise");
}
static bool Command(const std::string &s) {  // pilotage de dev : set <cle> <valeur>
    char k[32]; int v;
    if (sscanf(s.c_str(), "set %31s %d", k, &v) != 2) return false;
    for (int i = 0; i < O_COUNT; i++) if (!strcmp(k, g_opts[i].key)) want[i] = v + 1;
    return true;
}
}  // namespace Menu

static float SunRays() {
    static const float power[] = {0, 0.5f, 1, 1.8f};
    return power[Opt(O_RAYS)];
}
// Valeurs des reglages pour nos shaders, en c208..c211.
static void OptConstants(Dev *d) {
    static const float lv[] = {0, 0.5f, 1, 1.7f}, soft[] = {0.4f, 1, 3.5f};
    float c[4][4] = {{soft[Opt(O_SHADOWSOFT)], lv[Opt(O_AO)], lv[Opt(O_PLASTIC)], 1024.f * kShadowScale},
                     {lv[Opt(O_REFL)], lv[Opt(O_CAUSTIC)], lv[Opt(O_FOAM)], 0},
                     {1 + (Opt(O_SAT) - 5) * 0.12f, 1 + (Opt(O_CONTRAST) - 5) * 0.05f, 1 + (Opt(O_BRIGHT) - 5) * 0.05f, lv[Opt(O_SHARP)] * 0.35f},
                     {(float)Opt(O_AA), 0, 0, 0}};
    d->SetPixelShaderConstantF(208, c[0], 4);
}
