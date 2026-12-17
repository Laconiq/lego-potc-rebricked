// Frame rate: limit ("Frame rate limit" setting) and counter ("FPS counter"), at each Present.
// The game moves by the time elapsed: it already runs anywhere from 60 frames per second (vertical sync) to several hundred.
#pragma once
#include <mmsystem.h>
#pragma comment(lib, "winmm")
namespace FrameRate {
static const int kCaps[] = {0, 60, 120, 144};
static double Seconds() { static LARGE_INTEGER f; if (!f.QuadPart) QueryPerformanceFrequency(&f); LARGE_INTEGER t; QueryPerformanceCounter(&t); return (double)t.QuadPart / f.QuadPart; }
static void Limit(int cap) {  // before Present: sleeps the bulk, spins the last millisecond
    static double next; static bool fine;
    double now = Seconds();
    if (!cap) { next = now; return; }
    if (!fine) { timeBeginPeriod(1); fine = true; }
    double step = 1.0 / cap;
    if (next - now > step || now - next > step) next = now;  // first frame, or a long load: start again from now
    while ((now = Seconds()) < next) { double left = next - now; if (left > 0.002) Sleep((DWORD)((left - 0.0015) * 1000)); }
    next += step;
}

// 3x5 digits, drawn as small squares in the top right corner of the back buffer.
static const char *kDigit[] = {"111101101101111", "010110010010111", "111001111100111", "111001111001111", "101101111001001",
                               "111100111001111", "111100111101111", "111001001001001", "111101111101111", "111101111001111"};
static IDirect3DStateBlock9 *g_sb;
static void Release() { if (g_sb) { g_sb->Release(); g_sb = nullptr; } }
static void Draw(Dev *d, bool on) {
    static int shown, frames; static double t0;
    double now = Seconds(); frames++;
    if (now - t0 >= 0.5) { shown = (int)(frames / (now - t0) + 0.5); frames = 0; t0 = now; }
    if (!on || !shown) return;
    IDirect3DSurface9 *bb = nullptr, *old = nullptr; D3DSURFACE_DESC s;
    if (FAILED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb)) || FAILED(bb->GetDesc(&s))) { if (bb) bb->Release(); return; }
    if (!g_sb && FAILED(d->CreateStateBlock(D3DSBT_ALL, &g_sb))) { bb->Release(); return; }
    g_sb->Capture(); d->GetRenderTarget(0, &old);
    o_SetRT(d, 0, bb);
    D3DVIEWPORT9 vp = {0, 0, s.Width, s.Height, 0, 1}; o_SetVP(d, &vp);
    const DWORD rs[][2] = {{D3DRS_ZENABLE, 0}, {D3DRS_ZWRITEENABLE, 0}, {D3DRS_STENCILENABLE, 0}, {D3DRS_ALPHATESTENABLE, 0}, {D3DRS_ALPHABLENDENABLE, 1},
                           {D3DRS_SRCBLEND, D3DBLEND_SRCALPHA}, {D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA}, {D3DRS_CULLMODE, D3DCULL_NONE},
                           {D3DRS_COLORWRITEENABLE, 15}, {D3DRS_SCISSORTESTENABLE, 0}, {D3DRS_SRGBWRITEENABLE, 0}, {D3DRS_FOGENABLE, 0}, {D3DRS_LIGHTING, 0}};
    for (auto &p : rs) d->SetRenderState((D3DRENDERSTATETYPE)p[0], p[1]);
    d->SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1); d->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_DIFFUSE);
    d->SetTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_SELECTARG1); d->SetTextureStageState(0, D3DTSS_ALPHAARG1, D3DTA_DIFFUSE);
    d->SetTextureStageState(1, D3DTSS_COLOROP, D3DTOP_DISABLE);
    o_SetTex(d, 0, nullptr); o_SetPS(d, nullptr); d->SetVertexShader(nullptr); d->SetFVF(D3DFVF_XYZRHW | D3DFVF_DIFFUSE);
    struct V { float x, y, z, w; DWORD c; };
    std::vector<V> v;
    auto box = [&](float x, float y, float w, float h, DWORD c) {
        V q[6] = {{x, y, 0, 1, c}, {x + w, y, 0, 1, c}, {x, y + h, 0, 1, c}, {x + w, y, 0, 1, c}, {x + w, y + h, 0, 1, c}, {x, y + h, 0, 1, c}};
        v.insert(v.end(), q, q + 6);
    };
    std::string n = std::to_string(min(shown, 9999));
    float k = max(2.f, floorf(s.Height / 270.f)), m = k * 3, W = n.size() * 4 * k - k, x0 = s.Width - m - W - k * 2, y0 = m;
    box(x0 - .5f, y0 - .5f, W + k * 4, 5 * k + k * 4, 0x90000000);
    for (size_t i = 0; i < n.size(); i++)
        for (int c = 0; c < 15; c++)
            if (kDigit[n[i] - '0'][c] == '1') box(x0 + k * 2 + (i * 4 + c % 3) * k - .5f, y0 + k * 2 + (c / 3) * k - .5f, k, k, 0xffffe066);
    (o_DPUP ? o_DPUP(d, D3DPT_TRIANGLELIST, (UINT)v.size() / 3, v.data(), sizeof(V)) : d->DrawPrimitiveUP(D3DPT_TRIANGLELIST, (UINT)v.size() / 3, v.data(), sizeof(V)));
    o_SetRT(d, 0, old); g_inner = true; g_sb->Apply(); g_inner = false;  // not a change made by the game
    if (old) old->Release();
    bb->Release();
}
}  // namespace FrameRate
