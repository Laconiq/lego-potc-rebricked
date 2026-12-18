// Photo mode: last line of the pause menu. The game stays paused and draws its scene live, without the menu or the HUD
// (g_photo, wide.h). A small panel sets a filter, the brightness, a depth of field focused on the center of the image and a
// vignette; the photo is the image before the interface, at the internal resolution (up to 200 % of the screen), saved as
// PNG in Pictures\LEGO Pirates Rebricked. A free camera moves around the game's view. Meanwhile the game sees released
// controls, until every button and key is up again.
#pragma once
#include <shlobj.h>
#include <wincodec.h>
#include <thread>
#pragma comment(lib, "ole32")
#pragma comment(lib, "shell32")
#pragma comment(lib, "windowscodecs")

namespace Photo {
enum Row { FILTER, BRIGHT, BLUR, VIGNETTE, ROWS };
static const Tx *const kFilters[] = {&tNoFilter, &tMono, &tSepia, &tWarm, &tCool, &tVivid, &tFaded};
static const int kFilterN = sizeof kFilters / sizeof *kFilters;
static const int kHi[ROWS] = {kFilterN - 1, 10, 10, 10};
static std::atomic<bool> on, enter;     // enter: asked from the pause menu, on the game's thread
static int row, value[ROWS] = {0, 5, 0, 0};  // kept until the game closes
static bool hidden, keys, muted;        // panel hidden; last input from the keyboard; game input still masked
static bool shoot;                      // a photo is wanted this frame
static int before = ~0;                 // controls held at the previous frame; ~0: what is held when the mode opens does not count
static int views, lastViews;            // post-processing passes of the frame: one per split-screen view
static std::atomic<int> result;         // 0 nothing to show, 1 saved, 2 failed
static DWORD resultAt;
static int pauseLine = -1;              // our line in the pause menu, -1 when absent
static void Init();

static bool Active() { return on; }
static bool Filtering() { return on && (value[FILTER] || value[BRIGHT] != 5 || value[BLUR] || value[VIGNETTE]); }

static std::wstring Folder() {
    PWSTR p = nullptr; std::wstring dir;
    if (SUCCEEDED(SHGetKnownFolderPath(FOLDERID_Pictures, KF_FLAG_CREATE, nullptr, &p))) dir = p;
    CoTaskMemFree(p);
    if (dir.empty()) return dir;
    dir += L"\\LEGO Pirates Rebricked";
    CreateDirectoryW(dir.c_str(), nullptr);
    return dir;
}
// PNG through WIC, on its own thread: the game keeps drawing while it is written.
static void Write(std::vector<BYTE> px, UINT w, UINT h) {
    bool ok = false;
    std::wstring dir = Folder();
    if (!dir.empty() && SUCCEEDED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) {
        SYSTEMTIME t; GetLocalTime(&t); wchar_t name[96]; std::wstring path;
        for (int i = 1; i < 100; i++) {
            swprintf(name, 96, i > 1 ? L"\\LEGO Pirates %04u-%02u-%02u %02u-%02u-%02u (%d).png" : L"\\LEGO Pirates %04u-%02u-%02u %02u-%02u-%02u.png",
                     t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond, i);
            path = dir + name;
            if (GetFileAttributesW(path.c_str()) == INVALID_FILE_ATTRIBUTES) break;
        }
        IWICImagingFactory *f = nullptr; IWICStream *s = nullptr; IWICBitmapEncoder *e = nullptr; IWICBitmapFrameEncode *fr = nullptr; IPropertyBag2 *bag = nullptr;
        WICPixelFormatGUID fmt = GUID_WICPixelFormat24bppBGR;
        ok = SUCCEEDED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&f))) && SUCCEEDED(f->CreateStream(&s)) &&
             SUCCEEDED(s->InitializeFromFilename(path.c_str(), GENERIC_WRITE)) && SUCCEEDED(f->CreateEncoder(GUID_ContainerFormatPng, nullptr, &e)) &&
             SUCCEEDED(e->Initialize(s, WICBitmapEncoderNoCache)) && SUCCEEDED(e->CreateNewFrame(&fr, &bag)) && SUCCEEDED(fr->Initialize(bag)) &&
             SUCCEEDED(fr->SetSize(w, h)) && SUCCEEDED(fr->SetPixelFormat(&fmt)) && fmt == GUID_WICPixelFormat24bppBGR &&
             SUCCEEDED(fr->WritePixels(h, w * 3, (UINT)px.size(), px.data())) && SUCCEEDED(fr->Commit()) && SUCCEEDED(e->Commit());
        for (IUnknown *u : {(IUnknown *)bag, (IUnknown *)fr, (IUnknown *)e, (IUnknown *)s, (IUnknown *)f}) if (u) u->Release();
        if (!ok) DeleteFileW(path.c_str());
        CoUninitialize();
        char a[MAX_PATH * 3]; WideCharToMultiByte(CP_UTF8, 0, path.c_str(), -1, a, sizeof a, nullptr, nullptr);
        Log("photo %ux%u %s: %s", w, h, ok ? "saved" : "FAILED", a);
    }
    result = ok ? 1 : 2; resultAt = GetTickCount();
}
// Reads back a render target the size of the image (8 bits per channel) and hands it to Write.
static bool Save(Dev *d, IDirect3DSurface9 *src) {
    D3DSURFACE_DESC q; IDirect3DSurface9 *m = nullptr; D3DLOCKED_RECT r;
    if (FAILED(src->GetDesc(&q)) || (q.Format != D3DFMT_A8R8G8B8 && q.Format != D3DFMT_X8R8G8B8) ||
        FAILED(d->CreateOffscreenPlainSurface(q.Width, q.Height, q.Format, D3DPOOL_SYSTEMMEM, &m, nullptr))) return false;
    bool ok = SUCCEEDED(d->GetRenderTargetData(src, m)) && SUCCEEDED(m->LockRect(&r, nullptr, D3DLOCK_READONLY));
    if (ok) {
        std::vector<BYTE> px((size_t)q.Width * q.Height * 3);
        for (UINT y = 0; y < q.Height; y++) {
            auto in = (const BYTE *)r.pBits + (size_t)y * r.Pitch; auto out = &px[(size_t)y * q.Width * 3];
            for (UINT x = 0; x < q.Width; x++) memcpy(out + x * 3, in + x * 4, 3);
        }
        m->UnlockRect();
        std::thread(Write, std::move(px), q.Width, q.Height).detach();
    }
    m->Release();
    return ok;
}

// Post-processing, once per view: the filters, between anti-aliasing (in) and the downsample (out).
static void Pass(Dev *d, IDirect3DTexture9 *in, IDirect3DSurface9 *out, IDirect3DBaseTexture9 *depth, bool linear, UINT w, UINT h) {
    auto ps = PS(d, "photo");
    if (!ps || FAILED(o_SetRT(d, 0, out))) return;
    bool hasDepth = depth && g_wet.camera[0][0];
    float c[3][4] = {{1.f / w, 1.f / h, (float)w, (float)h}, {}, {}};
    d->SetPixelShaderConstantF(216, c[0], 1);
    if (hasDepth) d->SetPixelShaderConstantF(217, g_wet.camera[0], 3);
    float look[2][4] = {{(float)value[FILTER], (value[BRIGHT] - 5) / 5.f, value[BLUR] / 10.f, value[VIGNETTE] / 10.f},
                        {linear ? 1.f : 0.f, hasDepth ? 1.f : 0.f, (float)w / h, 0}};
    d->SetPixelShaderConstantF(220, look[0], 2);
    Samp(d, 0, in, D3DTEXF_LINEAR); Samp(d, 1, hasDepth ? depth : nullptr, D3DTEXF_POINT);
    o_SetPS(d, ps); Quad(d, w, h);
    o_SetTex(d, 1, nullptr);
}
// The photo itself, from the finished image of a single view (img), before the downsample to the screen and the interface.
static void Capture(Dev *d, IDirect3DTexture9 *img, UINT w, UINT h) {
    views++;

    if (!shoot || lastViews != 1) return;
    shoot = false;
    auto copy = PS(d, "copy"); auto &C = RT(d, 17, w, h, D3DFMT_A8R8G8B8);
    D3DSURFACE_DESC q;
    if (!copy || !C.s || FAILED(C.s->GetDesc(&q)) || q.Width != w || q.Height != h || FAILED(o_SetRT(d, 0, C.s))) { result = 2; resultAt = GetTickCount(); return; }
    Samp(d, 0, img, D3DTEXF_POINT); o_SetPS(d, copy); Quad(d, w, h);
    if (!Save(d, C.s)) { result = 2; resultAt = GetTickCount(); }
}

// --- free camera. The game calls a function on each camera once it is placed (camera.sway_hook, see menu.h); in photo mode
// that is ours, and it replaces the main camera's matrix: rows right, up, forward, then the position. The game rebuilds the
// camera from its own state at every frame, so the view comes back as soon as we stop.
static const float kReach = 30;          // how far from the game's camera, in world units (it stands about 2.6 from the player)
static DWORD camSlot;                    // the function the game had there, put back when photo mode closes
static bool camHooked;
static std::atomic<bool> camSet;         // false: take the game's camera again at the next call
static float camHome[3], camPos[3], camYaw, camPitch;
static void __cdecl Camera(void *a, BYTE *cam) {
    if (!on || lastViews != 1 || cam != *(BYTE **)0xf79308) { if (camSlot) ((void(__cdecl *)(void *, BYTE *))camSlot)(a, cam); return; }
    float *m = (float *)(cam + 0xc0);
    if (!camSet) {
        memcpy(camHome, m + 12, sizeof camHome); memcpy(camPos, camHome, sizeof camPos);
        camYaw = atan2f(m[8], m[10]); camPitch = asinf(max(-1.f, min(1.f, m[9])));
        camSet = true;
    }
    float f[3] = {cosf(camPitch) * sinf(camYaw), sinf(camPitch), cosf(camPitch) * cosf(camYaw)};
    float n = sqrtf(f[0] * f[0] + f[2] * f[2]), r[3] = {f[2] / n, 0, -f[0] / n};
    float u[3] = {f[1] * r[2] - f[2] * r[1], f[2] * r[0] - f[0] * r[2], f[0] * r[1] - f[1] * r[0]};
    for (int i = 0; i < 3; i++) m[i] = r[i], m[4 + i] = u[i], m[8 + i] = f[i], m[12 + i] = camPos[i];
    // The view is then built towards the point the camera looks at (+0x130, and +0x13c that follows it): put it ahead.
    for (int t : {0x130, 0x13c}) for (int i = 0; i < 3; i++) ((float *)(cam + t))[i] = camPos[i] + f[i] * 3;
}
static void CameraHook(bool want) {
    auto &slot = *(DWORD *)0xf7f630;
    if (want && !camHooked) { camSlot = slot; slot = (DWORD)&Camera; camHooked = true; camSet = false; }
    if (!want && camHooked) { if (slot == (DWORD)&Camera) slot = camSlot; camHooked = false; }
}
// Moves the free camera by the sticks and the keyboard, as it flies: forward (z) where it looks, sideways (x), up (y);
// then turns it (yaw, pitch). At the edge of its reach, a step that goes farther is refused rather than bent around it.
static float Away(const float *p) { float d[3] = {p[0] - camHome[0], p[1] - camHome[1], p[2] - camHome[2]}; return sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); }
static void CameraMove(float mx, float my, float mz, float yaw, float pitch) {
    if (!camSet) return;
    camYaw += yaw; camPitch = max(-1.4f, min(1.4f, camPitch + pitch));
    float s = sinf(camYaw), c = cosf(camYaw), cp = cosf(camPitch), sp = sinf(camPitch);
    float p[3] = {camPos[0] + mx * c + mz * cp * s, camPos[1] + my + mz * sp, camPos[2] - mx * s + mz * cp * c};
    if (Away(p) <= kReach || Away(p) < Away(camPos)) memcpy(camPos, p, sizeof p);
}
// The keys at the places of W, A, S, D, Q, E and R on a US keyboard, whatever the layout (ZQSD... on AZERTY).
enum { K_FWD, K_LEFT, K_BACK, K_RIGHT, K_DOWN, K_UP, K_RESET, KEYS };
static int KeyAt(int k) {
    static const UINT sc[KEYS] = {0x11, 0x1e, 0x1f, 0x20, 0x10, 0x12, 0x13};
    UINT vk = MapVirtualKeyW(sc[k], MAPVK_VSC_TO_VK);
    return vk ? (int)vk : "WASDQER"[k];
}
static std::string KeyName(int k) { int vk = KeyAt(k); return std::string(1, vk >= 'A' && vk <= 'Z' || vk >= '0' && vk <= '9' ? (char)vk : "WASDQER"[k]); }

// --- controls, read at each Present
static void Leave() {
    on = false; g_photo = g_noHud = false; Clock::Still(false);  // the menu takes a new copy of the scene (wide.h)
    CameraHook(false);
    Log("photo mode: off");
}
static void Frame(Dev *d, bool focus) {
    Init();
    lastViews = views; views = 0;
    // Split screen: the views only sit side by side in the final image, which is the photo then, at the screen's size. Asked
    // at the previous frame, this one was drawn without the panel.
    if (shoot && lastViews != 1) {
        shoot = false; IDirect3DSurface9 *bb = nullptr;
        if (FAILED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb)) || !Save(d, bb)) { result = 2; resultAt = GetTickCount(); }
        if (bb) bb->Release();
    }
    if (enter.exchange(false)) {
        // The game's clock stops, the world and the mod's animations with it, without motion blur (clock.h); g_photo has the
        // scene drawn live instead of the menu's still copy.
        on = true; row = 0; hidden = false; g_photo = g_noHud = true; Pads::mute = Input::mute = muted = true; result = 0; before = ~0; Clock::Still(true);
        CameraHook(true);
        Log("photo mode: on");
    }
    if (on && !IsPaused()) Leave();
    // What is held now: the game's controllers (pads.h), and the keyboard while the window has focus.
    WORD b = 0; float lx = 0, ly = 0, rx = 0, ry = 0;
    auto most = [](float &to, float v) { if (fabsf(v) > fabsf(to)) to = v; };
    for (int i = 0; i < 4; i++) {
        unsigned long long v = Pads::held[i]; unsigned w = Pads::heldRight[i]; b |= (WORD)v;
        most(lx, (short)(WORD)(v >> 16) / 32767.f); most(ly, (short)(WORD)(v >> 32) / 32767.f);
        most(rx, (short)(WORD)w / 32767.f); most(ry, (short)(WORD)(w >> 16) / 32767.f);
    }
    auto key = [&](int vk) { return focus && (GetAsyncKeyState(vk) & 0x8000) != 0; };
    enum { UP = 1, DOWN = 2, LEFT = 4, RIGHT = 8, SHOOT = 16, HIDE = 32, BACK = 64, RESET = 128 };
    // The panel takes the directional pad and the arrows; the sticks, the shoulder buttons and the letters move the camera.
    int pad = (b & XINPUT_GAMEPAD_DPAD_UP ? UP : 0) | (b & XINPUT_GAMEPAD_DPAD_DOWN ? DOWN : 0) | (b & XINPUT_GAMEPAD_DPAD_LEFT ? LEFT : 0) |
              (b & XINPUT_GAMEPAD_DPAD_RIGHT ? RIGHT : 0) | (b & XINPUT_GAMEPAD_A ? SHOOT : 0) | (b & XINPUT_GAMEPAD_Y ? HIDE : 0) |
              (b & (XINPUT_GAMEPAD_B | XINPUT_GAMEPAD_START) ? BACK : 0) | (b & XINPUT_GAMEPAD_X ? RESET : 0);
    int kb = (key(VK_UP) ? UP : 0) | (key(VK_DOWN) ? DOWN : 0) | (key(VK_LEFT) ? LEFT : 0) | (key(VK_RIGHT) ? RIGHT : 0) |
             (key(VK_RETURN) || key(VK_SPACE) ? SHOOT : 0) | (key('H') ? HIDE : 0) | (key(VK_ESCAPE) || key(VK_BACK) ? BACK : 0) |
             (key(KeyAt(K_RESET)) ? RESET : 0);
    int now = pad | kb;
    static DWORD since;
    int pressed = now & ~before;
    if (pressed) keys = (kb & pressed) != 0;
    if (now != before) since = GetTickCount();
    bool repeat = (now & (LEFT | RIGHT)) && GetTickCount() - since > 350;  // held left or right: the value keeps moving
    static DWORD lastRepeat;
    if (repeat && GetTickCount() - lastRepeat > 90) { lastRepeat = GetTickCount(); pressed |= now & (LEFT | RIGHT); }
    before = now;
    if (!on) {
        if (muted && !now && !b) { Pads::mute = Input::mute = muted = false; before = ~0; }
        return;
    }
    if (pressed & BACK) { Leave(); return; }
    if (pressed & HIDE) hidden = !hidden;
    if (pressed & SHOOT) shoot = true;
    if (pressed & RESET) camSet = false;
    // The camera, in real time: the game's clock is stopped.
    static DWORD last; DWORD t = GetTickCount(); float dt = min(.1f, (t - last) / 1000.f); last = t;
    auto dead = [](float v) { return fabsf(v) < .2f ? 0 : (v - (v > 0 ? .2f : -.2f)) / .8f; };
    float mx = dead(lx), mz = dead(ly), my = (b & XINPUT_GAMEPAD_RIGHT_SHOULDER ? 1.f : 0) - (b & XINPUT_GAMEPAD_LEFT_SHOULDER ? 1.f : 0);
    float yaw = dead(rx) * 1.8f * dt, pitch = dead(ry) * 1.4f * dt;
    if (mx || mz || my || yaw || pitch) keys = false;  // the hints follow what was used last
    float kx = (key(KeyAt(K_RIGHT)) ? 1.f : 0) - (key(KeyAt(K_LEFT)) ? 1.f : 0), kz = (key(KeyAt(K_FWD)) ? 1.f : 0) - (key(KeyAt(K_BACK)) ? 1.f : 0),
          ky = (key(KeyAt(K_UP)) ? 1.f : 0) - (key(KeyAt(K_DOWN)) ? 1.f : 0);
    if (kx || ky || kz) keys = true, mx += kx, my += ky, mz += kz;
    // The mouse turns the camera while its right button is held.
    static POINT was; static bool dragging;
    if (key(VK_RBUTTON)) {
        POINT c; GetCursorPos(&c);
        if (dragging) yaw += (c.x - was.x) * .004f, pitch -= (c.y - was.y) * .004f;
        was = c; dragging = keys = true;
    } else dragging = false;
    float speed = 4 * dt;
    CameraMove(max(-1.f, min(1.f, mx)) * speed, max(-1.f, min(1.f, my)) * speed, max(-1.f, min(1.f, mz)) * speed, yaw, pitch);
    if (hidden) return;  // the panel only answers while it shows
    if (pressed & UP) row = (row + ROWS - 1) % ROWS;
    if (pressed & DOWN) row = (row + 1) % ROWS;
    if (pressed & (LEFT | RIGHT)) {
        int v = value[row] + (pressed & RIGHT ? 1 : -1);
        value[row] = row == FILTER ? (v + kFilterN) % kFilterN : max(0, min(kHi[row], v));
    }
}

// --- the panel, drawn with the game's font right after its interface (title.h)
static void Text(const std::string &s, float x, float y, float size, BYTE r, BYTE g, BYTE b, BYTE a = 0xff) {
    ((void(__cdecl *)(const char *, float, float, float, float, float, float, int, int, int, int, int))0x5a8510)(s.c_str(), x, y, size, .4f, .4f, .4f, 2, r, g, b, a);
}
static std::string Value(int i) {
    if (i == FILTER) return (*kFilters[value[i]])();
    return std::to_string(value[i]) + "/10";
}
static void Overlay() {
    if (!on) return;
    Text(".", .985f, .985f, .5f, 0, 0, 0);  // markers, not drawn: the panel is what the game draws between them (wide.h)
    float x = -.94f, y = -.30f, dy = .085f;
    bool clean = shoot && lastViews != 1;  // split screen: this frame is the photo
    if (!clean && result && GetTickCount() - resultAt < 4000) {
        bool ok = result == 1;
        // Above the panel: the top corners belong to the player panels, which wide.h moves.
        Text(ok ? tPhotoSaved() : tPhotoFailed(), x, y + dy * 2.2f, 1, 0xff, ok ? 0xe0 : 0x60, ok ? 0x66 : 0x40);
        if (ok) Text(std::string(tPictures()) + " / LEGO Pirates Rebricked", x, y + dy * 1.2f, .8f, 0xd0, 0xd0, 0xd0);
    }
    if (!hidden && !clean) {
        Text(tPhotoMode(), x, y, 1, 0xff, 0xe0, 0x66);
        static const Tx *const label[ROWS] = {&tFilter, &tBrightness, &tDof, &tVignette};
        for (int i = 0; i < ROWS; i++) {
            bool sel = i == row;
            std::string s = std::string((*label[i])()) + ": " + (sel ? "< " + Value(i) + " >" : Value(i));
            Text(s, x, y - dy * (i + 1.2f), 1, sel ? 0xff : 0x40, sel ? 0xff : 0xb0, 0xff);
        }
        std::string back = *(const char **)0xf67998;
        std::string hint = keys ? std::string(tKeyEnter()) + ": " + tTakePhoto() + "   H: " + tHideHelp() + "   " + tKeyEsc() + ": " + back
                                : std::string("[[JUMP]] ") + tTakePhoto() + "   [[TAG]] " + tHideHelp() + "   [[SPECIAL]] " + back;
        Text(hint, x, y - dy * (ROWS + 1.6f), .8f, 0xd0, 0xd0, 0xd0);
        std::string move = KeyName(K_FWD) + KeyName(K_LEFT) + KeyName(K_BACK) + KeyName(K_RIGHT);
        hint = keys ? move + ", " + tMouseRight() + ": " + tCamera() + "   " + KeyName(K_DOWN) + " / " + KeyName(K_UP) + ": " + tHeight() + "   " +
                          KeyName(K_RESET) + ": " + tResetCamera()
                    : std::string(tSticks()) + ": " + tCamera() + "   [[L1]] [[R1]] " + tHeight() + "   [[ACTION]] " + tResetCamera();
        Text(hint, x, y - dy * (ROWS + 2.4f), .8f, 0xd0, 0xd0, 0xd0);
    }
    Text(".", .985f, .985f, .5f, 0, 0, 0);
}

// --- our line in the pause menu: added after the game's own, handled before the game's input reads it
static const auto kPauseDraw = (void(__cdecl *)(BYTE *))0x9351a0;
static const auto kPauseInput = (void(__cdecl *)(BYTE *))0x934f20;
static void __cdecl PauseDraw(BYTE *menu) {
    kPauseDraw(menu);
    // +0x8c: number of the next line (the menu starts it at +0xe, the first line shown); +0x12: last line shown, which
    // the game has just set to its own last one. A line past it is laid out but not drawn. This page never scrolls.
    int next = *(int *)(menu + 0x8c); short &last = *(short *)(menu + 0x12);
    pauseLine = -1;
    if (*(short *)(menu + 0xe) || last != next - 1) return;
    last = (short)next;
    ((void(__cdecl *)(BYTE *, const char *))0x7e0b60)(menu, tPhotoMode());
    pauseLine = next;
}
static void __cdecl PauseInput(BYTE *menu) {
    if (pauseLine >= 0 && *(int *)(menu + 0x64) && *(int *)(menu + 0x34) == pauseLine) { enter = true; return; }
    kPauseInput(menu);
}
// The game fills this row once it runs: tried at each frame, for ten seconds at most.
static void Init() {
    static int tries; if (tries < 0 || ++tries > 600) return;
    if (!Menu::Same(0xdff2ac, "\x02\x00\x00\x00\xd0\x5e\x7e\x00\xa0\x51\x93\x00\x20\x4f\x93\x00", 16) || !Menu::Same(0x7e0b60, "\xa1\x14\x7a\xf6\x00", 5) ||
        !Menu::Same(0x5a8510, "\x8b\x44\x24\x30\xd9\x44\x24\x1c", 8)) {
        if (tries == 600) Log("photo mode: unknown game version, absent");
        return;
    }
    tries = -1;
    DWORD o; VirtualProtect((void *)0xdff2b4, 8, PAGE_READWRITE, &o);
    Menu::I(0xdff2b4) = (int)&PauseDraw; Menu::I(0xdff2b8) = (int)&PauseInput;
    Log("photo mode: pause menu line added");
}
}  // namespace Photo
