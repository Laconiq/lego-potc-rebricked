// Before / after: the original and the remaster at the same instant, in shots\<name>_0.png and _1.png ("pair <name>").
// Each mode is first given the time to reach its own exposure, then the game's clock is stopped (clock.h) and both
// images are taken a few frames apart, each with the exposure it had reached. The last frames before a capture last a normal time:
// with hardly any time between two frames, the game's blur stretches floating objects, such as the boat of Isla Cruces, across the view.
// Development build only.
// Exposure in LEGOPirates.exe (Steam): 5 views at 0xf27074, 12 bytes each, whose first two floats are the exposure in use and
// the one being adapted, at the speed of the game's clock: stopped, they stay as they are.
#pragma once
#ifndef RELEASE
#include <array>
namespace Pair {
typedef std::array<float, 15> Exposure;
static std::string name; static int step, frames;
static Exposure reached[2];
static std::vector<Exposure> seen; static DWORD t0, next;
static IDirect3DSurface9 *keep[2]; static bool was;
static const int kSettle = 30, kMoving = 2;  // frames drawn after a switch before its capture; the last ones, 1/60 s long
static int blur;  // the game's motion blur setting, off meanwhile: a slow clock keeps characters blurred, in the original more than in the remaster

static Exposure &Live() { return *(Exposure *)0xf27074; }
static bool Known() { static const bool ok = Menu::Same(0x4a2178, "\xd9\x05\x80\x70\xf2\x00\xd9\x1d\x8c\x0f\xe6\x00", 12); return ok; }
static bool Command(const std::string &s) {
    if (s.rfind("pair ", 0) || s.size() < 6) return false;
    if (!Known() || !Clock::Command("clock 1")) { Log("pair: unknown game version"); return false; }
    if (name.empty()) blur = Menu::Game(Menu::G_BLUR);
    name = s.substr(5); Menu::Game(Menu::G_BLUR) = 0; step = frames = 0; was = g_enabled; return true;
}
static void Wait() { step++; frames = 0; seen.clear(); t0 = GetTickCount(); next = t0 + 500; }
// Reached: four readings half a second apart within 1 %. Rain or fire can keep it moving: 20 s at most.
static bool Settled() {
    DWORD now = GetTickCount(); if (now < next) return false;
    next = now + 500; seen.push_back(Live()); if (seen.size() < 4) return false;
    bool still = true;
    for (int v = 0; v < 5; v++) {
        float lo = 1e9f, hi = -1e9f; for (auto e = seen.end() - 4; e != seen.end(); e++) { lo = min(lo, (*e)[v * 3 + 1]); hi = max(hi, (*e)[v * 3 + 1]); }
        still &= hi - lo <= 0.01f * max(fabsf(hi), 0.01f);
    }
    if (!still && now - t0 < 20000) return false;
    auto &e = reached[g_enabled] = Live();
    Log("pair exposure %s after %lu ms, remaster=%d: %.3f %.3f %.3f %.3f %.3f", still ? "stable" : "not stabilized", now - t0, g_enabled, e[1], e[4], e[7], e[10], e[13]);
    return true;
}
static void Grab(Dev *d) {
    IDirect3DSurface9 *b = nullptr; D3DSURFACE_DESC q; auto &k = keep[g_enabled]; if (FAILED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &b))) return;
    b->GetDesc(&q); d->CreateOffscreenPlainSurface(q.Width, q.Height, q.Format, D3DPOOL_SYSTEMMEM, &k, nullptr);
    HRESULT hr = k ? d->GetRenderTargetData(b, k) : E_FAIL; b->Release(); Log("pair %d hr=%08lx", g_enabled, hr);
}
static void Save() {
    Menu::Game(Menu::G_BLUR) = blur; Clock::Set(g_still ? 0 : 1);  // before the slow part: writing the files; a still scene stays still
    auto save = (SaveSurfaceFn)GetProcAddress(GetModuleHandleA("d3dx9_41.dll"), "D3DXSaveSurfaceToFileA");
    for (int i = 0; i < 2; i++) if (keep[i]) { if (save) save((g_root + "shots\\" + name + (i ? "_1.png" : "_0.png")).c_str(), 3, keep[i], nullptr, nullptr); keep[i]->Release(); keep[i] = nullptr; }
    Log("pair %s ok", name.c_str()); name.clear();
}
static void Frame(Dev *d) {  // just before Present
    if (name.empty()) return;
    if (step == 0) return Wait();
    if (step == 1) { if (Settled()) { Toggle(d, !was); Wait(); } return; }
    if (step == 2) { if (Settled()) { Clock::Command("clock 0"); Wait(); } return; }
    if (++frames > kSettle) {
        Grab(d);
        if (step == 4) return Save();
        Toggle(d, was); Wait();
    }
    if (frames > kSettle - kMoving && step > 2) Clock::Advance(1 / 60.);
    Live() = reached[g_enabled];
}
}  // namespace Pair
#endif
