// Keyboard and mouse: the game takes them through DirectInput in exclusive mode, Windows key disabled. Win + Shift + S, the Windows key
// and the cursor outside the window stopped responding. They are requested in shared mode: the game still reads them whenever it has focus.
#pragma once

namespace Input {
using CreateFn = HRESULT(WINAPI *)(HINSTANCE, DWORD, REFIID, void **, IUnknown *);
static CreateFn o_Create;
static HRESULT(STDMETHODCALLTYPE *o_CreateDevice)(void *, REFGUID, void **, IUnknown *);
static HRESULT(STDMETHODCALLTYPE *o_Coop)(void *, HWND, DWORD);
static HRESULT(STDMETHODCALLTYPE *o_State)(void *, DWORD, void *);
static HRESULT(STDMETHODCALLTYPE *o_Data)(void *, DWORD, void *, DWORD *, DWORD);
// Photo mode: the game reads a keyboard with no key down; the mod reads it with GetAsyncKeyState.
static void *keyboard; static std::atomic<bool> mute;
static const GUID kKeyboard = {0x6f1d2b61, 0xd5a0, 0x11cf, {0xbf, 0xc7, 0x44, 0x45, 0x53, 0x54, 0x00, 0x00}};  // GUID_SysKeyboard
static HRESULT STDMETHODCALLTYPE H_State(void *d, DWORD n, void *p) {
    HRESULT hr = o_State(d, n, p);
    if (mute && d == keyboard && SUCCEEDED(hr) && p) memset(p, 0, n);
    return hr;
}
static HRESULT STDMETHODCALLTYPE H_Data(void *d, DWORD size, void *data, DWORD *n, DWORD f) {
    HRESULT hr = o_Data(d, size, data, n, f);
    if (mute && d == keyboard && SUCCEEDED(hr) && n) *n = 0;
    return hr;
}

static HRESULT STDMETHODCALLTYPE H_Coop(void *d, HWND w, DWORD f) {
    enum { EXCLUSIVE = 1, NONEXCLUSIVE = 2, NOWINKEY = 0x10 };
    DWORD g = (f & ~(EXCLUSIVE | NOWINKEY)) | NONEXCLUSIVE;
    HRESULT hr = o_Coop(d, w, g);
    if (f != g) Log("DirectInput mode %02lx -> %02lx hr=%08lx", f, g, hr);
    return hr;
}
static HRESULT STDMETHODCALLTYPE H_CreateDevice(void *di, REFGUID g, void **out, IUnknown *u) {
    HRESULT hr = o_CreateDevice(di, g, out, u);
    if (SUCCEEDED(hr) && out && *out) Hook(*out, 13, H_Coop, o_Coop);  // IDirectInputDevice8::SetCooperativeLevel
    if (SUCCEEDED(hr) && out && *out && g == kKeyboard) { keyboard = *out; Hook(*out, 9, H_State, o_State); Hook(*out, 10, H_Data, o_Data); }  // GetDeviceState, GetDeviceData
    return hr;
}
static HRESULT WINAPI H_Create(HINSTANCE h, DWORD v, REFIID r, void **out, IUnknown *u) {
    HRESULT hr = o_Create(h, v, r, out, u);
    if (SUCCEEDED(hr) && out && *out) PadSearch::Watch(*out, h, v, r, o_Create);  // gamepad search without freezes
    if (SUCCEEDED(hr) && out && *out) Hook(*out, 3, H_CreateDevice, o_CreateDevice);  // IDirectInput8::CreateDevice
    return hr;
}
static void Init() {  // from DllMain, before the game creates DirectInput: the exe's import table
    auto a = (void *)GetProcAddress(GetModuleHandleA("dinput8.dll"), "DirectInput8Create");
    if (!a) return;
    auto base = (BYTE *)GetModuleHandleA(nullptr);
    auto nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    auto imp = (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[1].VirtualAddress);
    for (; imp->Name; imp++)
        for (auto t = (void **)(base + imp->FirstThunk); *t; t++)
            if (*t == a) { DWORD p; VirtualProtect(t, 4, PAGE_READWRITE, &p); o_Create = (CreateFn)a; *t = (void *)H_Create; VirtualProtect(t, 4, p, &p); return; }
}
}  // namespace Input
