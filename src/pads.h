// Le jeu PC ne demande que l'état et les capacités XInput. SDL reste facultative.
// Seul le thread de rendu manipule SDL. Le jeu lit un instantané par image.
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
    bool Load(const std::string &path) {
        HMODULE lib = LoadLibraryA(path.c_str());
        if (!lib) return false;
#define PAD_API(name) if (!(name = (decltype(name))GetProcAddress(lib, "SDL_" #name))) return false
        PAD_API(InitSubSystem); PAD_API(SetGamepadEventsEnabled); PAD_API(SetJoystickEventsEnabled);
        PAD_API(GetGamepads); PAD_API(free); PAD_API(UpdateGamepads); PAD_API(OpenGamepad);
        PAD_API(CloseGamepad); PAD_API(GamepadConnected); PAD_API(GetGamepadType);
        PAD_API(GetGamepadVendor); PAD_API(GetGamepadAxis); PAD_API(GetGamepadButton);
#undef PAD_API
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
static void Update(bool focus) {
    if (!mode) return;
    DWORD now = GetTickCount();
    bool scan = !scanned || (LONG)(now - nextScan) >= 0;
    if (ready && (!selected.state || scan)) api.UpdateGamepads();
    if (scan) { Scan(); scanned = true; nextScan = now + 500; }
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
    // [dev] pad=1 reste disponible pour les essais sans masquer une vraie manette.
    if (testPad.state && first && !selected.state) snap.native = testPad;
    AcquireSRWLockExclusive(&lock);
    frame = snap;
    ReleaseSRWLockExclusive(&lock);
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
    ready = api.Load(path);
    Log("Manettes mode %d, SDL3 %s, XInput 1.4 %s", mode, ready ? "OK" : "absente", modern.state ? "OK" : "absent");
    Update(true);
}
}
