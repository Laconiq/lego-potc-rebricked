// d3d9.dll proxy for LEGO Pirates of the Caribbean (PC, 32-bit).
// Compiles each shader twice (original / remaster) and switches with F9 (F2 = player 2 in the game).
#include <windows.h>
#include <d3d9.h>
#include <cstdarg>
#include <cstdio>
#include <intrin.h>
#include <mutex>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>

struct D3DXMACRO { const char *Name, *Definition; };
struct ID3DXBuffer : IUnknown {
    virtual void *STDMETHODCALLTYPE GetBufferPointer() = 0;
    virtual DWORD STDMETHODCALLTYPE GetBufferSize() = 0;
};
struct ID3DXInclude {
    virtual HRESULT STDMETHODCALLTYPE Open(int type, const char *name, const void *parent, const void **data, UINT *bytes) = 0;
    virtual HRESULT STDMETHODCALLTYPE Close(const void *data) = 0;
};
using CompileFn = HRESULT(WINAPI *)(const char *, UINT, const D3DXMACRO *, ID3DXInclude *, const char *, const char *, DWORD,
                                    ID3DXBuffer **, ID3DXBuffer **, void **);
using SaveSurfaceFn = HRESULT(WINAPI *)(const char *, int, IDirect3DSurface9 *, const PALETTEENTRY *, const RECT *);
using Blob = std::vector<char>;

static std::string g_root;  // <game>\remaster\ 
static std::string IniPath();  // profile.h
static FILE *g_log;
static std::recursive_mutex g_mx;
static bool g_enabled = true, g_dump, g_windowed, g_borderless;
static HWND g_wnd;
static int g_key = VK_F9;
static CompileFn o_Compile;
static std::unordered_map<unsigned long long, Blob> g_mods;                       // original bytecode hash -> remaster bytecode
static std::unordered_map<IDirect3DPixelShader9 *, IDirect3DPixelShader9 *> g_ps;  // original shader -> remaster shader
static IDirect3DPixelShader9 *g_cur;
static std::unordered_map<void *, unsigned long long> g_hash;                      // shader -> hash of its bytecode
static unsigned g_nCompile, g_nFail, g_nSwap, g_frame;

static void Log(const char *f, ...) {
    std::lock_guard<std::recursive_mutex> l(g_mx);
    if (!g_log) return;
    va_list a; va_start(a, f); vfprintf(g_log, f, a); va_end(a);
    fputc('\n', g_log); fflush(g_log);
}
static bool ReadAll(const std::string &p, Blob &b) {
    FILE *f = fopen(p.c_str(), "rb");
    if (!f) return false;
    fseek(f, 0, SEEK_END); b.resize(ftell(f)); fseek(f, 0, SEEK_SET);
    size_t n = b.empty() ? 0 : fread(b.data(), 1, b.size(), f);
    fclose(f);
    return n == b.size();
}
static void WriteAll(const std::string &p, const void *d, size_t n) {
    if (FILE *f = fopen(p.c_str(), "wb")) { fwrite(d, 1, n, f); fclose(f); }
}
static unsigned long long Hash(const void *d, size_t n) {
    unsigned long long h = 14695981039346656037ull;
    for (size_t i = 0; i < n; i++) h = (h ^ ((const unsigned char *)d)[i]) * 1099511628211ull;
    return h;
}
static std::string Hex(unsigned long long h) { char b[20]; sprintf(b, "%016llx", h); return b; }
static size_t CodeSize(const DWORD *p) {  // length of a D3D9 bytecode, up to the END token
    size_t i = 1;
    while (p[i] != 0x0000FFFF) {
        if ((p[i] & 0xFFFF) == 0xFFFE) i += 1 + ((p[i] >> 16) & 0x7FFF);
        else if ((p[0] & 0xFFFF) >= 0x0200) i += 1 + ((p[i] >> 24) & 0xF);
        else i++;
    }
    return (i + 1) * 4;
}

// ---------------------------------------------------------------- compilation
struct Include : ID3DXInclude {
    ID3DXInclude *base; std::set<const void *> mine;
    HRESULT STDMETHODCALLTYPE Open(int t, const char *name, const void *parent, const void **data, UINT *n) override {
        Blob b;
        if (ReadAll(g_root + "shaders\\" + name, b)) {
            char *p = new char[b.size() + 1]; memcpy(p, b.data(), b.size());
            *data = p; *n = (UINT)b.size(); mine.insert(p);
            return S_OK;
        }
        return base ? base->Open(t, name, parent, data, n) : E_FAIL;
    }
    HRESULT STDMETHODCALLTYPE Close(const void *d) override {
        if (mine.erase(d)) { delete[] (char *)d; return S_OK; }
        return base ? base->Close(d) : S_OK;
    }
};

static HRESULT WINAPI H_Compile(const char *src, UINT len, const D3DXMACRO *def, ID3DXInclude *inc, const char *entry, const char *profile,
                                DWORD flags, ID3DXBuffer **out, ID3DXBuffer **err, void **table) {
    HRESULT hr = o_Compile(src, len, def, inc, entry, profile, flags, out, err, table);
    if (FAILED(hr) || !out || !*out || !entry || !profile || profile[0] != 'p') return hr;
    auto h = Hash((*out)->GetBufferPointer(), (*out)->GetBufferSize());
    g_nCompile++;
    if (g_dump) {
        std::string s = "// entry=" + std::string(entry) + " profile=" + profile + "\n";
        for (auto d = def; d && d->Name; d++) s += "#define " + std::string(d->Name) + " " + (d->Definition ? d->Definition : "") + "\n";
        WriteAll(g_root + "dump\\" + Hex(h) + ".txt", s.data(), s.size());
        WriteAll(g_root + "dump\\" + entry + ".src.hlsl", src, len);
    }
    Blob post;
    if (!ReadAll(g_root + "shaders\\" + entry + ".post.hlsl", post)) return hr;
    // The original is renamed, then wrapped by our entry point of the same name.
    std::string e(entry), s = "#define " + e + " original_" + e + "\n";
    s.append(src, strnlen(src, len));
    s += "\n#undef " + e + "\n"; s.append(post.data(), post.size()); s += "\n";
    Include mine; mine.base = inc;
    ID3DXBuffer *mo = nullptr, *me = nullptr;
    HRESULT h2 = o_Compile(s.c_str(), (UINT)s.size(), def, &mine, entry, profile, flags, &mo, &me, nullptr);
    if (SUCCEEDED(h2) && mo) {
        auto p = (const char *)mo->GetBufferPointer();
        Blob b(p, p + mo->GetBufferSize());
        WriteAll(g_root + "cache\\" + Hex(h) + ".cso", b.data(), b.size());
        std::lock_guard<std::recursive_mutex> l(g_mx);
        g_mods[h] = std::move(b);
    } else {
        g_nFail++;
        Log("FAILED %s %s %s: %s", Hex(h).c_str(), entry, profile, me ? (const char *)me->GetBufferPointer() : "?");
    }
    if (mo) mo->Release();
    if (me) me->Release();
    return hr;
}

template <class F> static void Hook(void *obj, int i, F mine, F &orig) {
    void **vt = *(void ***)obj;
    if (vt[i] == (void *)mine) return;
    DWORD o; VirtualProtect(&vt[i], 4, PAGE_EXECUTE_READWRITE, &o);
    orig = (F)vt[i]; vt[i] = (void *)mine;
    VirtualProtect(&vt[i], 4, o, &o);
}
using Dev = IDirect3DDevice9;
static HRESULT(STDMETHODCALLTYPE *o_CreatePS)(Dev *, const DWORD *, IDirect3DPixelShader9 **);
static HRESULT(STDMETHODCALLTYPE *o_SetPS)(Dev *, IDirect3DPixelShader9 *);
static bool FxDraw(Dev *, D3DPRIMITIVETYPE, UINT, UINT);
static IDirect3DSurface9 *TwinSurf(IDirect3DSurface9 *);
static void FxRelease(bool);
template <class F> static bool WaterPass(Dev *, F);
static void WaterDetect(const DWORD *, unsigned long long);
struct WaterSeen; static WaterSeen *WaterCount(Dev *, UINT); static void WaterReport();
static const RECT *ScRect(const RECT *, IDirect3DSurface9 *, RECT &);
static IDirect3DPixelShader9 *Pick(IDirect3DPixelShader9 *);
static void WindowFormat(); static float FormatRatio(); static bool CineBars();  // settings, defined after menu.h
#include "version.h"
#include "memory.h"
#include "bench.h"
#include "dev.h"
#include "fx.h"
#include "wind.h"
#include "canvas.h"
#include "profile.h"
#include "padsearch.h"
#include "input.h"
#include "backup.h"
#include "wide.h"
#include "gameconfig.h"
#include "framerate.h"

// ---------------------------------------------------------------- device
static HRESULT(STDMETHODCALLTYPE *o_Present)(Dev *, const RECT *, const RECT *, HWND, const RGNDATA *);
static HRESULT(STDMETHODCALLTYPE *o_Reset)(Dev *, D3DPRESENT_PARAMETERS *);
static HRESULT(STDMETHODCALLTYPE *o_CreateDevice)(IDirect3D9 *, UINT, D3DDEVTYPE, HWND, DWORD, D3DPRESENT_PARAMETERS *, Dev **);

static HRESULT STDMETHODCALLTYPE H_CreatePS(Dev *d, const DWORD *code, IDirect3DPixelShader9 **out) {
    HRESULT hr = o_CreatePS(d, code, out);
    if (FAILED(hr) || !out || !*out) return hr;
    auto h = Hash(code, CodeSize(code));
    if (g_dump) WriteAll(g_root + "dump\\" + Hex(h) + ".pso", code, CodeSize(code));
    std::lock_guard<std::recursive_mutex> l(g_mx);
    g_hash[*out] = h;
    WaterDetect(code, h);
    if (auto own = PS(d, ("ps_" + Hex(h)).c_str(), "ps_2_0")) { own->AddRef(); auto o2 = g_ps.find(*out); if (o2 != g_ps.end()) o2->second->Release(); g_ps[*out] = own; return hr; }
    auto old = g_ps.find(*out);  // address reused by a new shader
    if (old != g_ps.end()) { old->second->Release(); g_ps.erase(old); }
    auto it = g_mods.find(h);
    Blob b;
    if (it != g_mods.end()) b = it->second;
    else if (!ReadAll(g_root + "cache\\" + Hex(h) + ".cso", b)) return hr;
    IDirect3DPixelShader9 *m = nullptr;
    if (SUCCEEDED(o_CreatePS(d, (const DWORD *)b.data(), &m)) && m) g_ps[*out] = m;
    return hr;
}
static IDirect3DPixelShader9 *Pick(IDirect3DPixelShader9 *p) {
    if (!g_enabled || !p) return p;
    std::lock_guard<std::recursive_mutex> l(g_mx);
    auto it = g_ps.find(p);
    if (it == g_ps.end()) return p;
    g_nSwap++;
    return it->second;
}
// Restoring a state block calls back here with our own replacement shader. Kept as the game's, its address could carry
// the identity of a game shader destroyed since: the next sea tiles were then drawn with the lightmaps of the scenery.
static HRESULT STDMETHODCALLTYPE H_SetPS(Dev *d, IDirect3DPixelShader9 *p) {
    if (g_inner) return o_SetPS(d, p);
    g_cur = p;
    return o_SetPS(d, Pick(p));
}

static void Shot(Dev *d, const std::string &name) {
    auto save = (SaveSurfaceFn)GetProcAddress(GetModuleHandleA("d3dx9_41.dll"), "D3DXSaveSurfaceToFileA");
    IDirect3DSurface9 *s = nullptr;
    if (!save || FAILED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &s))) return;
    HRESULT hr = save((g_root + "shots\\" + name + ".png").c_str(), 3 /*PNG*/, s, nullptr, nullptr);
    s->Release();
    Log("capture %s hr=%08lx remaster=%d swaps=%u", name.c_str(), hr, g_enabled, g_nSwap);
}
static void InstallDevice(Dev *d) {
    if (Ui::hasFoliage) Hook(d, 91, Wind::Created, Wind::create);
    Hook(d, 106, H_CreatePS, o_CreatePS);
    Hook(d, 107, H_SetPS, o_SetPS);
    FxHooks(d);
}
static void Toggle(Dev *, bool);
static bool g_thinDrawn;
#include "menu.h"
static float FormatRatio() { static const float k[] = {0, 16 / 9.f, 43 / 18.f, 32 / 9.f}; return k[Opt(O_FORMAT)]; }
static bool CineBars() { return Opt(O_CINE) != 0; }
// The audited material programs use c48.x only to encode the character bit
// in albedo alpha. Mark known HD cutouts between the original integer codes
// in the FP16 buffer. Neither the opacity nor the depth pass is changed.
template<class F> static HRESULT ThinSurface(Dev *d, F draw) {
    if ((!Ui::leaf[5] && !Ui::sail5) || !g_enabled || !Ui::enabled || g_inner || !Opt(O_TRANSMISSION))
        return draw();
    auto shader = g_hash.find(g_cur);
    if (shader == g_hash.end()) return draw();
    switch (shader->second) {
        case 0x0bb45b9858d32f4cull:
        case 0xce402373c203a5feull:
        case 0xeb82cb741cec0fcbull:
        case 0xee1ff177311e208eull:
        case 0xeb1dafc3902f32feull:
        case 0xb432a11b4ac19150ull:
        case 0x6215e64c8f747bffull:
        case 0x4a5d20db991eaddaull:
        case 0xddf74d03a305a606ull:
        case 0xf133c919349cbb97ull:
        case 0xd6de0ac8275c5567ull:
            break;
        default: return draw();
    }
    float flags[4];
    if (FAILED(d->GetPixelShaderConstantF(48, flags, 1)) || flags[0] != 0) return draw();
    // Keep both tags above the plastic wear range (4..44) and below the character threshold (57.6).
    flags[0] = (Ui::sail5 ? 52.5f : 48.5f) / 64.f;
    if (FAILED(d->SetPixelShaderConstantF(48, flags, 1))) return draw();
    HRESULT hr = draw();
    if (SUCCEEDED(hr)) g_thinDrawn = true;
    flags[0] = 0;
    d->SetPixelShaderConstantF(48, flags, 1);
    return hr;
}
#include "startup.h"
#include "cutscenes.h"
#include "join.h"
#include "title.h"
#include "lod.h"
static bool WaterOn() { return Opt(O_WATER) != 0; }
static bool AnisoOn() { return Opt(O_ANISO) != 0; }
static bool BloomOn() { return Menu::Game(Menu::G_BLOOM) != 0; }  // "Bloom", game setting
// The active world and level row are the same ones used by drive.h.
static const char *Ambient::Level() {
    static const bool known = Menu::Same(0x7cf680, "\x6a\xff\x68\x48\x9c\xa1\x00", 7);
    if (!known) return nullptr;
    DWORD world = Menu::I(0xf76554);
    DWORD row = world ? Menu::I(world + 0x14) : 0;
    return row ? *(const char **)(row + 0x48) : nullptr;
}
// Same controlled character slots and position as drive.h. Read only on a dive.
static const float *Dive::Player(int i) {
    static const bool known = Menu::Same(0x706400, "\x55\x8b\xec\x83\xe4\xf0\x83\xec\x14\x53\x56\x8b\xf1", 13);
    if (!known) return nullptr;
    BYTE *p = ((BYTE **)0xf772f0)[i];
    return p && (*(DWORD *)(p + 0x50) & 0x400) ? (const float *)(p + 0x24) : nullptr;
}
// Released build: a single mode, the remaster. Neither F9, the menu, cmd.txt nor remaster.ini bring classic mode back.
static void Toggle(Dev *d, bool on) {
#ifdef RELEASE
    if (!on) return;
#endif
    g_enabled = on; g_opts[O_MODE].value = on; o_SetPS(d, Pick(g_cur)); FxToggled(d); Log("remaster=%d", on); }

// Before / after: the displayed mode is taken right away, its exposure is already its own. The other mode only is once
// the game has finished adapting its exposure: we wait until the average brightness of the image stops moving. Copies in memory
// first, PNG afterwards, so the game does not advance.
static std::string g_shot, g_pair; static int g_pairT;
static float BackLuma(Dev *d) {  // average brightness of the displayed image, 0..255, or -1 if unreadable
    static IDirect3DSurface9 *sys; static D3DSURFACE_DESC sd;
    IDirect3DSurface9 *b = nullptr; D3DSURFACE_DESC q; if (FAILED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &b))) return -1;
    b->GetDesc(&q);
    if (q.Format != D3DFMT_X8R8G8B8 && q.Format != D3DFMT_A8R8G8B8) { b->Release(); return -1; }
    if (sys && (sd.Width != q.Width || sd.Height != q.Height || sd.Format != q.Format)) { sys->Release(); sys = nullptr; }
    if (!sys && FAILED(d->CreateOffscreenPlainSurface(q.Width, q.Height, q.Format, D3DPOOL_SYSTEMMEM, &sys, nullptr))) { b->Release(); return -1; }
    sd = q; HRESULT hr = d->GetRenderTargetData(b, sys); b->Release();
    D3DLOCKED_RECT r; if (FAILED(hr) || FAILED(sys->LockRect(&r, nullptr, D3DLOCK_READONLY))) return -1;
    double s = 0; int n = 0;
    for (UINT y = q.Height / 128; y < q.Height; y += q.Height / 64 + 1)
        for (UINT x = q.Width / 256; x < q.Width; x += q.Width / 128 + 1) {
            auto p = (const BYTE *)r.pBits + y * r.Pitch + x * 4; s += 0.0722 * p[0] + 0.7152 * p[1] + 0.2126 * p[2]; n++;
        }
    sys->UnlockRect(); return n ? float(s / n) : -1;
}
static void PairFrame(Dev *d) {
    static IDirect3DSurface9 *keep[2]; static bool was; static std::vector<float> seen; static DWORD t0, next;
    if (g_pair.empty()) return;
    int t = g_pairT++;
    auto grab = [&](int i) {
        IDirect3DSurface9 *b = nullptr; D3DSURFACE_DESC q; if (FAILED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &b))) return;
        b->GetDesc(&q); d->CreateOffscreenPlainSurface(q.Width, q.Height, q.Format, D3DPOOL_SYSTEMMEM, &keep[i], nullptr);
        HRESULT hr = keep[i] ? d->GetRenderTargetData(b, keep[i]) : E_FAIL; b->Release(); Log("pair %d hr=%08lx remaster=%d", i, hr, g_enabled);
    };
    DWORD now = GetTickCount();
    if (t == 0) { was = g_enabled; grab(was); Toggle(d, !was); t0 = now; next = now + 500; seen.clear(); return; }
    // Stable: four measurements half a second apart fit within 1 % (about 6 s at 200 frames/s in the port).
    bool stable = false, late = now - t0 >= 20000;
    if (now >= next && !late) {
        next = now + 500; float m = BackLuma(d); seen.push_back(m);
        if (m < 0) late = now - t0 >= 3000;
        else if (seen.size() >= 4) {
            auto [lo, hi] = std::minmax_element(seen.end() - 4, seen.end());
            stable = *lo >= 0 && *hi - *lo <= 0.01f * max(m, 8.f);
        }
    }
    if (stable || late) {
        std::string curve; for (float v : seen) curve += " " + std::to_string(int(v + 0.5f));
        Log("pair exposure %s after %lu ms (%d frames), brightness:%s", stable ? "stable" : "not stabilized", now - t0, t, curve.c_str());
        grab(!was); Toggle(d, was);
        auto save = (SaveSurfaceFn)GetProcAddress(GetModuleHandleA("d3dx9_41.dll"), "D3DXSaveSurfaceToFileA");
        for (int i = 0; i < 2; i++) if (keep[i]) { if (save) save((g_root + "shots\\" + g_pair + (i ? "_1.png" : "_0.png")).c_str(), 3, keep[i], nullptr, nullptr); keep[i]->Release(); keep[i] = nullptr; }
        Log("pair %s ok", g_pair.c_str()); g_pair.clear();
    }
}

static Dev *g_dev;  // device of the frame being presented
static bool Command(const std::string &s) {  // dev control, from cmd.txt or ask.txt (drive.h); false: unknown
    auto d = g_dev;
#ifndef RELEASE
    if (s == "ambient off" || s == "ambient on") { Ambient::enabled = s == "ambient on"; return true; }
    if (s == "dive off" || s == "dive on") { Dive::enabled = s == "dive on"; return true; }
#endif
    if (s == "on") Toggle(d, true);
    else if (s == "off") Toggle(d, false);
    else if (s == "ui on" || s == "ui off") {
        Ui::enabled = s == "ui on"; FxToggled(d); Log("UI active=%d", Ui::enabled);
    }
    else if (s.rfind("shot ", 0) == 0) g_shot = s.substr(5);
    else if (s.rfind("pair ", 0) == 0) { g_pair = s.substr(5); g_pairT = 0; }
    else if (sscanf(s.c_str(), "hud %f %f", &g_hudSize, &g_hudMargin) == 2) { g_hudSize /= 100; g_hudMargin /= 100; }
    else return Lod::Command(s) || Menu::Command(s) || GameConfig::Command(s) || DevCommand(s);
    return true;
}
#include "drive.h"

static HRESULT STDMETHODCALLTYPE H_Present(Dev *d, const RECT *a, const RECT *b, HWND w, const RGNDATA *r) {
    static bool down; g_dev = d;
    DWORD pid = 0; GetWindowThreadProcessId(GetForegroundWindow(), &pid);
#ifdef RELEASE
    bool k = false;
#else
    bool k = pid == GetCurrentProcessId() && (GetAsyncKeyState(g_key) & 0x8000);
#endif
    if (k && !down) Toggle(d, !g_enabled);
    down = k;
    Menu::Frame(d, pid == GetCurrentProcessId());
    GameConfig::Apply();
    if (Ui::hasFoliage || Ui::hasSails) Wind::Frame(Opt(O_WIND));
    Startup::Frame();
    Cutscenes::Frame();
    Lod::Frame();
    if (++g_frame % 30 == 0) {  // dev control: remaster\cmd.txt contains on | off | shot <name>
        Blob c; std::string p = g_root + "cmd.txt";
        if (GetFileAttributesA(p.c_str()) != INVALID_FILE_ATTRIBUTES && ReadAll(p, c)) {
            DeleteFileA(p.c_str());
            std::string s(c.begin(), c.end()); s.erase(s.find_last_not_of("\r\n ") + 1);
            if (!Command(s)) Log("unknown command: %s", s.c_str());
        }
    }
    static DWORD t0 = GetTickCount();
    if (g_frame % 600 == 0) { DWORD t = GetTickCount(); auto m = Mem::Read(); Log("%.1f frames/s addresses=%uMB hole=%uMB", 600000.0 / max(1ul, t - t0), m.used, m.hole); t0 = t; }
    if (g_frame % 600 == 0) Log("frame %u compiles=%u failures=%u shaders=%u swaps=%u", g_frame, g_nCompile, g_nFail, (unsigned)g_ps.size(), g_nSwap);
    g_nSwap = g_frame % 600 == 0 ? 0 : g_nSwap;
    if (g_frame % 300 == 0) Ui::Sweep();
    if (g_frame % 600 == 0 && !Ui::files.empty()) {
        Log("UI tests=%u unreadable=%u loaded=%u swaps=%u", Ui::checked, Ui::failed, Ui::loaded, Ui::swaps);
        Ui::swaps = 0;
    }
    Costumes::EndFrame();
    g_smokeSun.Clear();
    g_probe.Clear();
    g_thinDrawn = false;
    g_posted = false; g_waterReady = false; g_copy = nullptr;
    g_wet = {};
    InstallDevice(d);
    DevFrame(d);
    FrameRate::Draw(d, Opt(O_FPS) != 0);  // before the screenshot, which shows it
    if (!g_shot.empty()) { Shot(d, g_shot); g_shot.clear(); }
#ifndef RELEASE
    Drive::Frame();
#endif
    PairFrame(d);
    FrameRate::Limit(FrameRate::kCaps[Opt(O_FPSCAP)]);
    Bench::End(); auto t1 = Bench::Now();
    HRESULT hr = o_Present(d, a, b, w, r);
    Bench::Presented(t1); Bench::Begin(d);
    WideFrame();
    Join::Frame();
    return hr;
}
static void Fix(D3DPRESENT_PARAMETERS *p) {
    if (g_windowed && p) { p->Windowed = TRUE; p->FullScreen_RefreshRateInHz = 0; }
}
static HRESULT STDMETHODCALLTYPE H_Reset(Dev *d, D3DPRESENT_PARAMETERS *p) {
    Fix(p);
    Canvas::Reset();
    Ui::Reset(d);
    Bench::Free(); FrameRate::Release();
    FxRelease(false);
    HRESULT hr = o_Reset(d, p);
    if (SUCCEEDED(hr)) { InstallDevice(d); g_onBack = true; if (p) WideSize(p->BackBufferWidth, p->BackBufferHeight); }
    Log("Reset %ux%u hr=%08lx", p ? p->BackBufferWidth : 0, p ? p->BackBufferHeight : 0, hr);
    return hr;
}
static HRESULT STDMETHODCALLTYPE H_CreateDevice(IDirect3D9 *o, UINT a, D3DDEVTYPE t, HWND w, DWORD f, D3DPRESENT_PARAMETERS *p, Dev **out) {
    Fix(p);
    HRESULT hr = o_CreateDevice(o, a, t, w, f, p, out);
    Log("CreateDevice %ux%u flags=%08lx hr=%08lx", p ? p->BackBufferWidth : 0, p ? p->BackBufferHeight : 0, f, hr);
    if (SUCCEEDED(hr) && out && *out) {
        g_wnd = w;
        if (w) SetWindowTextW(w, L"LEGO\u00AE Pirates of the Caribbean \u2014 Rebricked");
        InstallDevice(*out);
        Hook(*out, 16, H_Reset, o_Reset);
        Hook(*out, 17, H_Present, o_Present);
        if (p) WideSize(p->BackBufferWidth, p->BackBufferHeight);
        SmallWindow(w);
    }
    return hr;
}

static void HookCompile() {  // import table of the exe
    if (o_Compile) return;
    auto base = (BYTE *)GetModuleHandleA(nullptr);
    auto nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    auto target = (void *)GetProcAddress(LoadLibraryA("d3dx9_41.dll"), "D3DXCompileShader");
    auto imp = (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[1].VirtualAddress);
    for (; imp->Name; imp++)
        for (auto t = (void **)(base + imp->FirstThunk); *t; t++)
            if (*t == target) {
                DWORD o; VirtualProtect(t, 4, PAGE_READWRITE, &o);
                o_Compile = (CompileFn)*t; *t = (void *)H_Compile;
                VirtualProtect(t, 4, o, &o);
                Log("D3DXCompileShader intercepted");
                return;
            }
    Log("D3DXCompileShader NOT FOUND in the imports");
}

// Mod update: shaders compiled by the previous version, ours (remaster\cache) and the game's (CachedShaders, next to the
// saves, which are never touched), are thrown away once, at the first launch.
static void NewVersion() {
    static const char kStamp[] = VERSION " " TEXT_OF2(BUILD);
    Blob b; std::string p = g_root + "cache\\version.txt";
    if (ReadAll(p, b) && std::string(b.begin(), b.end()) == kStamp) return;
    std::string game = g_profile;
    if (game.empty()) { char a[MAX_PATH]; DWORD n = GetEnvironmentVariableA("APPDATA", a, MAX_PATH); if (n && n < MAX_PATH) game = a; }
    int k = 0;
    for (auto dir : {g_root + "cache\\", game.empty() ? std::string() : game + kGameDir + "\\CachedShaders\\"}) {
        if (dir.empty()) continue;
        WIN32_FIND_DATAA f; HANDLE h = FindFirstFileA((dir + (k++ ? "*.shader" : "*.cso")).c_str(), &f);
        if (h == INVALID_HANDLE_VALUE) continue;
        do DeleteFileA((dir + f.cFileName).c_str()); while (FindNextFileA(h, &f));
        FindClose(h);
    }
    WriteAll(p, kStamp, sizeof kStamp - 1);
    Log("new version (%s): shader caches cleared", kStamp);
}

extern "C" IDirect3D9 *WINAPI Proxy_Direct3DCreate9(UINT v) {
    static HMODULE real;
    if (!real) {
        char p[MAX_PATH]; GetModuleFileNameA(nullptr, p, MAX_PATH);
        g_root = p; g_root = g_root.substr(0, g_root.rfind('\\') + 1) + "remaster\\";
        for (auto s : {"", "cache", "dump", "shots", "shaders"}) CreateDirectoryA((g_root + s).c_str(), nullptr);
        DeleteFileA((g_root + "remaster.log").c_str()); g_log = fopen((g_root + "remaster.log").c_str(), "a");  // append: see Refuse
        auto ini = IniPath();
        if (DevIni()) Log("development settings: %s", ini.c_str());
        Log(g_profile.empty() ? "saves: the player's own" : "separate saves: %s", g_profile.c_str());
        Log("%s", kVersion);
        Log("%s", Backup::report.c_str());
        Mem::Report();
        NewVersion();
        Ui::Init(ini);
        g_key = GetPrivateProfileIntA("remaster", "key", VK_F9, ini.c_str());
        Menu::Load(ini); g_enabled = Opt(O_MODE) != 0; Ui::enabled = Opt(O_UIHD) != 0; kShadowScale = 1 << Opt(O_SHADOWRES);
        g_scale = Opt(O_SCALE);
        g_dump = GetPrivateProfileIntA("dev", "dump", 0, ini.c_str());
        g_devpad = GetPrivateProfileIntA("dev", "pad", 0, ini.c_str());
#ifndef RELEASE
        Menu::still = GetPrivateProfileIntA("dev", "stillcamera", 0, ini.c_str()) != 0;
#endif
        g_winW = GetPrivateProfileIntA("dev", "window", 0, ini.c_str());
        g_prevFg = GetForegroundWindow();
        char lv[128]; GetPrivateProfileStringA("dev", "level", "", lv, 128, ini.c_str()); g_level = lv;
        g_windowed = GetPrivateProfileIntA("dev", "windowed", 0, ini.c_str()) || Opt(O_WINDOW);
        g_borderless = Opt(O_WINDOW) == 2 && !g_winW;  // borderless window: the whole screen, without a frame
        if (GetPrivateProfileIntA("dev", "vulkan", 0, ini.c_str())) real = LoadVulkan();
        if (!real) { GetSystemDirectoryA(p, MAX_PATH); real = LoadLibraryA((std::string(p) + "\\d3d9.dll").c_str()); Log("renderer: Windows Direct3D 9"); }
    }
    HookCompile();
    WideInit();
    HookRead();
    static bool menu; if (!menu) { menu = true; Menu::HookPads(); Menu::HookExit(); Menu::HookPage(); GameConfig::Hook(); Join::Init(); Title::Init(); Lod::Init();
#ifndef RELEASE
        Pads::tick = Drive::OnGameThread;
#endif
    }
    auto o = ((IDirect3D9 * (WINAPI *)(UINT)) GetProcAddress(real, "Direct3DCreate9"))(v);
    if (o) Hook(o, 16, H_CreateDevice, o_CreateDevice);
    return o;
}
extern "C" int WINAPI Proxy_PerfBegin(D3DCOLOR, LPCWSTR) { return 0; }
extern "C" int WINAPI Proxy_PerfEnd() { return 0; }
extern "C" DWORD WINAPI Proxy_PerfStatus() { return 0; }
extern "C" void WINAPI Proxy_PerfOptions(DWORD) {}
extern "C" void WINAPI Proxy_PerfMarker(D3DCOLOR, LPCWSTR) {}
BOOL WINAPI DllMain(HINSTANCE h, DWORD r, void *) { if (r == 1) { DisableThreadLibraryCalls(h); ProfileInit(); GameConfig::Init(); Mem::Reserve(IniPath().c_str()); Input::Init(); PadSearch::Init(); Backup::Run(); } return TRUE; }
