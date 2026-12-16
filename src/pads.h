// Le jeu PC ne demande que l'état et les capacités XInput. SDL reste facultative.
// Seul le thread de rendu manipule SDL, sauf End() à la fermeture. Le jeu lit un instantané par image.
#pragma once
#include <xinput.h>

namespace Pads {
using StateFn = DWORD (WINAPI *)(DWORD, XINPUT_STATE *);
using CapsFn = DWORD (WINAPI *)(DWORD, DWORD, XINPUT_CAPABILITIES *);
struct Backend { StateFn state; CapsFn caps; };
static Backend original, modern, testPad;
static int mode; // 0 = jeu, 1 = auto, 2 = SDL (coop mixte)
static bool sony;

// Sous-ensemble de l'ABI C SDL 3, pour que le mod se compile sans SDK.
// Les tests utilisent les en-têtes et de vraies manettes virtuelles SDL.
struct Api {
    bool (__cdecl *InitSubSystem)(unsigned);
    void (__cdecl *SetGamepadEventsEnabled)(bool);
    void (__cdecl *SetJoystickEventsEnabled)(bool);
    unsigned *(__cdecl *GetGamepads)(int *);
    void (__cdecl *free)(void *);
    void (__cdecl *UpdateGamepads)();
    void *(__cdecl *OpenGamepad)(unsigned);
    void (__cdecl *CloseGamepad)(void *);
    bool (__cdecl *GamepadConnected)(void *);
    int (__cdecl *GetGamepadType)(void *);
    unsigned short (__cdecl *GetGamepadVendor)(void *);
    short (__cdecl *GetGamepadAxis)(void *, int);
    bool (__cdecl *GetGamepadButton)(void *, int);
    int (__cdecl *GetGamepadTypeForID)(unsigned);
    bool (__cdecl *SetGamepadLED)(void *, BYTE, BYTE, BYTE);
    bool (__cdecl *SendGamepadEffect)(void *, const void *, int);
    bool (__cdecl *SetHintWithPriority)(const char *, const char *, int);
    // Steam Input cache à SDL les manettes qu'il présente déjà en XInput, par une liste « 0xVVVV/0xPPPP,... ». On en retire les
    // DualSense, pour leur lumière. Leurs commandes ne sont lues que si XInput ne voit rien : aucune entrée en double.
    void Unhide() {
        static const char name[] = "SDL_GAMECONTROLLER_IGNORE_DEVICES";
        std::string list(GetEnvironmentVariableA(name, nullptr, 0), 0), kept;
        if (list.empty()) return;
        list.resize(GetEnvironmentVariableA(name, &list[0], (DWORD)list.size()));
        for (size_t i = 0, e; i < list.size(); i = e + 1) {
            e = min(list.find(',', i), list.size());
            auto id = list.substr(i, e - i);
            if (_stricmp(id.c_str(), "0x054c/0x0ce6") && _stricmp(id.c_str(), "0x054c/0x0df2")) kept += id + ',';
        }
        SetHintWithPriority(name, kept.c_str(), 2);
        SetHintWithPriority("SDL_GAMECONTROLLER_ALLOW_STEAM_VIRTUAL_GAMEPAD", "0", 2);  // la même, vue par Steam : XInput la donne déjà
    }
    bool Load(const std::string &path, bool unhide) {
        HMODULE lib = LoadLibraryA(path.c_str());
        if (!lib) return false;
#define PAD_API(name) if (!(name = (decltype(name))GetProcAddress(lib, "SDL_" #name))) return false
        PAD_API(InitSubSystem); PAD_API(SetGamepadEventsEnabled); PAD_API(SetJoystickEventsEnabled);
        PAD_API(GetGamepads); PAD_API(free); PAD_API(UpdateGamepads); PAD_API(OpenGamepad);
        PAD_API(CloseGamepad); PAD_API(GamepadConnected); PAD_API(GetGamepadType);
        PAD_API(GetGamepadVendor); PAD_API(GetGamepadAxis); PAD_API(GetGamepadButton);
        PAD_API(GetGamepadTypeForID); PAD_API(SetGamepadLED); PAD_API(SendGamepadEffect);
        PAD_API(SetHintWithPriority);
#undef PAD_API
        if (unhide) Unhide();
        if (!InitSubSystem(0x2000)) return false;
        SetGamepadEventsEnabled(false);
        SetJoystickEventsEnabled(false);
        return true;
    }
};
static Api api;
struct Slot { unsigned id; void *pad; bool ps; XINPUT_STATE sample; };
static Slot slots[4];
static bool ready, scanned;
static DWORD nextScan;
static Backend selected;
struct Snapshot { Backend native; XINPUT_STATE state[4]; bool connected[4]; };
static Snapshot frame;
static SRWLOCK lock = SRWLOCK_INIT;
static volatile long present; // manettes vues par le jeu, un bit par place

// Barre lumineuse des DualSense, ouvertes ici en plus des places ci-dessus : SDL compte les ouvertures d'une même manette,
// et le jeu peut lire celle-ci par XInput (Steam Input) pendant que SDL ne sert qu'à la lumière.
static const unsigned kFree = 1u << 24, kUnset = ~0u;  // lumière rendue à la manette ; rien d'envoyé
struct Lamp { unsigned id; void *pad; unsigned shown; DWORD at; };
static Lamp lamps[4];
static bool light = true, hidden;  // hidden : toutes les manettes XInput sont des DualSense
static unsigned tint[4] = {0x0000ff, 0x00ff00, kFree, kFree};  // couleur voulue par joueur, RRGGBB
static SRWLOCK sdl = SRWLOCK_INIT;
static bool ended;

static DWORD WINAPI State(DWORD i, XINPUT_STATE *s) {
    if (i >= 4 || !s) return ERROR_BAD_ARGUMENTS;
    AcquireSRWLockShared(&lock);
    auto fn = frame.native.state;
    bool ok = frame.connected[i];
    if (!fn && ok) *s = frame.state[i];
    ReleaseSRWLockShared(&lock);
    DWORD r = fn ? fn(i, s) : ok ? ERROR_SUCCESS : ERROR_DEVICE_NOT_CONNECTED;
    if (r) _InterlockedAnd(&present, ~(1L << i)); else _InterlockedOr(&present, 1L << i);
    return r;
}
static DWORD WINAPI Caps(DWORD i, DWORD flags, XINPUT_CAPABILITIES *c) {
    if (i >= 4 || !c || (flags & ~XINPUT_FLAG_GAMEPAD)) return ERROR_BAD_ARGUMENTS;
    AcquireSRWLockShared(&lock);
    auto fn = frame.native.caps;
    bool ok = frame.connected[i];
    ReleaseSRWLockShared(&lock);
    if (fn) return fn(i, flags, c);
    if (!ok) return ERROR_DEVICE_NOT_CONNECTED;
    *c = {};
    c->Type = XINPUT_DEVTYPE_GAMEPAD;
    c->SubType = XINPUT_DEVSUBTYPE_GAMEPAD;
    c->Gamepad = {0xf3ff, 255, 255, -64, -64, -64, -64};
    return ERROR_SUCCESS;
}
static bool Any(Backend b) {
    if (!b.state || !b.caps) return false;
    XINPUT_STATE s{};
    for (DWORD i = 0; i < 4; ++i) if (!b.state(i, &s)) return true;
    return false;
}
static void Scan() {
    // Une seule source pour tous les joueurs. Steam Input peut déjà présenter
    // le même périphérique comme une Xbox, même si SDL voit aussi le HID.
    selected = {};
    if (mode != 2 || !ready) {
        if (Any(original)) selected = original;
        else if (Any(modern)) selected = modern;
        else if (!ready && !testPad.state) selected = original;
    }
    for (auto &s : slots) if (s.pad && (selected.state || !api.GamepadConnected(s.pad))) {
        api.CloseGamepad(s.pad);
        s = {};
    }
    if (selected.state || !ready) return;
    int count = 0;
    auto ids = api.GetGamepads(&count);
    for (int j = 0; ids && j < count; ++j) {
        Slot *vacant = nullptr;
        for (auto &s : slots) {
            if (s.id == ids[j]) { vacant = nullptr; break; }
            if (!s.pad && !vacant) vacant = &s;
        }
        if (!vacant) continue;
        if (auto pad = api.OpenGamepad(ids[j])) {
            int type = api.GetGamepadType(pad);
            bool ps = (type >= 4 && type <= 6) || api.GetGamepadVendor(pad) == 0x054c;
            *vacant = {ids[j], pad, ps, {1, {}}};
            Log("SDL3 manette %d %s", int(vacant - slots + 1), ps ? "PlayStation" : "standard");
        }
    }
    api.free(ids);
}
static void Paint(Lamp &l, unsigned c) {
    DWORD now = GetTickCount();
    if (l.shown == c && (c == kFree || now - l.at < 5000)) return;  // répétée, car Steam règle parfois la sienne
    l.shown = c; l.at = now;
    if (c != kFree) { api.SetGamepadLED(l.pad, BYTE(c >> 16), BYTE(c >> 8), BYTE(c)); return; }
    // Rapport de sortie DualSense, sans son en-tête : le bit 3 du deuxième octet rend les lumières au micrologiciel.
    BYTE effect[47] = {0, 0x08};
    api.SendGamepadEffect(l.pad, effect, sizeof effect);
}
static void Drop(Lamp &l) { if (l.pad) { Paint(l, kFree); api.CloseGamepad(l.pad); } l = {}; }
static void ScanLamps() {
    for (auto &l : lamps) if (l.pad && !api.GamepadConnected(l.pad)) { api.CloseGamepad(l.pad); l = {}; }
    int count = 0, n = 0, seen = 0;
    auto ids = api.GetGamepads(&count);
    unsigned want[4] = {};
    if (!selected.state) for (int i = 0; i < 4; i++) { if (slots[i].pad && api.GetGamepadType(slots[i].pad) == 6) want[i] = slots[i].id; }
    else {
        // XInput ne dit pas quelle manette est la DualSense (Steam Input la présente comme une Xbox) : icônes et lumière
        // ne la reconnaissent que s'il n'y a aucun doute, toutes les manettes l'étant.
        int at[4];
        XINPUT_STATE s{};
        for (DWORD i = 0; i < 4; i++) if (!selected.state(i, &s)) at[seen++] = i;
        for (int j = 0; ids && j < count; j++) if (api.GetGamepadTypeForID(ids[j]) == 6 && n++ < seen) want[at[n - 1]] = ids[j];
        if (n != seen || !light) memset(want, 0, sizeof want);
        static int logged = -1;
        if (logged != (seen << 8 | n)) { logged = seen << 8 | n; Log("manettes : %d par XInput, %d DualSense par SDL", seen, n); }
    }
    hidden = selected.state && seen && n == seen;
    api.free(ids);
    for (int i = 0; i < 4; i++) if (lamps[i].id != want[i]) {
        Drop(lamps[i]);
        if (want[i]) if (auto pad = api.OpenGamepad(want[i])) { lamps[i] = {want[i], pad, kUnset, 0}; Log("DualSense du joueur %d : lumiere%s", i + 1, selected.state ? ", commandes par XInput" : ""); }
    }
}
// Fermeture du jeu : les lumières reviennent à la manette. Fermer une manette attend que SDL ait tout envoyé.
static void End() {
    for (int i = 0; !TryAcquireSRWLockExclusive(&sdl); i++) { if (i >= 50) return; Sleep(10); }
    if (!ended && ready) {
        int n = 0;
        for (int i = 0; i < 4; i++) {
            if (lamps[i].pad) n++;
            Drop(lamps[i]);
            if (slots[i].pad) { api.CloseGamepad(slots[i].pad); slots[i] = {}; }
        }
        Log("manettes : %d lumiere(s) rendue(s)", n);
    }
    ended = true;
    ReleaseSRWLockExclusive(&sdl);
}
static XINPUT_GAMEPAD Read(void *pad) {
    // SDL_GAMEPAD_BUTTON_SOUTH ... DPAD_RIGHT, par position physique.
    static constexpr WORD buttons[] = {0x1000,0x2000,0x4000,0x8000,32,0,16,64,128,256,512,1,2,4,8};
    XINPUT_GAMEPAD g{};
    for (int i = 0; i < 15; i++) if (buttons[i] && api.GetGamepadButton(pad, i)) g.wButtons |= buttons[i];
    if (api.GetGamepadButton(pad, 20)) g.wButtons |= XINPUT_GAMEPAD_BACK; // clic pavé tactile
    auto axis = [pad](int i) { return api.GetGamepadAxis(pad, i); };
    auto invert = [](short y) -> short { return y == -32768 ? 32767 : -y; };
    g.sThumbLX = axis(0); g.sThumbLY = invert(axis(1));
    g.sThumbRX = axis(2); g.sThumbRY = invert(axis(3));
    g.bLeftTrigger = BYTE(axis(4) >> 7); g.bRightTrigger = BYTE(axis(5) >> 7);
    return g;
}
// Journal : ce que voient XInput et SDL, à chaque changement. Sert à comprendre une manette ignorée.
static void Seen() {
    auto count = [](Backend b) { int n = 0; XINPUT_STATE s{}; for (DWORD i = 0; b.state && i < 4; i++) n += !b.state(i, &s); return n; };
    std::string line = "manettes vues : XInput " + std::to_string(count(original)) + ", XInput 1.4 " + std::to_string(count(modern)) + ", SDL";
    int n = 0;
    auto ids = ready ? api.GetGamepads(&n) : nullptr;
    for (int j = 0; ids && j < n; j++) line += " type" + std::to_string(api.GetGamepadTypeForID(ids[j]));
    if (ready) api.free(ids);
    if (!n) line += " aucune";
    static std::string last;
    if (line != last) { last = line; Log("%s", line.c_str()); }
}
static void Refresh(bool focus) {
    DWORD now = GetTickCount();
    bool scan = !scanned || (LONG)(now - nextScan) >= 0;
    if (ready && (!selected.state || scan)) api.UpdateGamepads();
    if (scan) { Scan(); if (ready) ScanLamps(); Seen(); scanned = true; nextScan = now + 500; }
    for (int i = 0; i < 4; ++i) if (lamps[i].pad) Paint(lamps[i], light ? tint[i] : kFree);
    Snapshot snap{selected};
    sony = false;
    bool first = true;
    for (int i = 0; i < 4; ++i) {
        auto &s = slots[i];
        if (!s.pad || !api.GamepadConnected(s.pad)) continue;
        if (first) { sony = s.ps; first = false; }
        auto g = focus ? Read(s.pad) : XINPUT_GAMEPAD{};
        if (memcmp(&g, &s.sample.Gamepad, sizeof g)) { ++s.sample.dwPacketNumber; s.sample.Gamepad = g; }
        snap.connected[i] = true;
        snap.state[i] = s.sample;
    }
    if (selected.state) sony = hidden;
    // [dev] pad=1 reste disponible pour les essais sans masquer une vraie manette.
    if (testPad.state && first && !selected.state) snap.native = testPad;
    AcquireSRWLockExclusive(&lock);
    frame = snap;
    ReleaseSRWLockExclusive(&lock);
}
static void Update(bool focus) {
    if (!mode) return;
    AcquireSRWLockExclusive(&sdl);
    if (!ended) Refresh(focus);
    ReleaseSRWLockExclusive(&sdl);
}
static void Init(Backend legacy, int setting, const std::string &path) {
    original = legacy;
    frame.native = original;
    mode = setting;
    if (!mode) {
        if (testPad.state) frame.native = testPad;
        return;
    }
    if (HMODULE m = LoadLibraryExW(L"xinput1_4.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32)) {
        modern = {(StateFn)GetProcAddress(m, "XInputGetState"), (CapsFn)GetProcAddress(m, "XInputGetCapabilities")};
    }
    ready = api.Load(path, mode == 1);
    Log("Manettes mode %d, SDL3 %s, XInput 1.4 %s", mode, ready ? "OK" : "absente", modern.state ? "OK" : "absent");
    Update(true);
}
}
