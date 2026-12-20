// Remaster rendering: twin textures (16-bit HDR, 4K shadows) and extra passes.
#pragma once
static const GUID kTwin = {0x6c65676f, 0x7274, 0x4d31, {1, 2, 3, 4, 5, 6, 7, 8}};
static const D3DFORMAT kINTZ = (D3DFORMAT)MAKEFOURCC('I', 'N', 'T', 'Z'), kNULL = (D3DFORMAT)MAKEFOURCC('N', 'U', 'L', 'L');
static int kShadowScale = 4;                     // 1, 2 or 4 ("Shadow definition" setting)
static void OptConstants(Dev *);
static float SunRays();
static float Wetness();
static bool WaterOn();
static bool AnisoOn();
static bool BloomOn();
static bool g_inner, g_noTwin;
static int g_scale = 150;                        // internal resolution, in % (150: 2560x1440 -> 3840x2160)
static UINT g_bbw, g_bbh;
static bool g_onBack = true;                     // the game is drawing into the final image
static float g_vs = 1;                           // viewport scale for the current target
static std::set<void *> g_twins;                 // quick filter, confirmed by GetPrivateData
static IDirect3DBaseTexture9 *g_bound[16];
static void *g_copy;                             // copy of the final image made by the game during this frame: already graded, read as is

static HRESULT(STDMETHODCALLTYPE *o_CreateTex)(Dev *, UINT, UINT, UINT, DWORD, D3DFORMAT, D3DPOOL, IDirect3DTexture9 **, HANDLE *);
static HRESULT(STDMETHODCALLTYPE *o_SetTex)(Dev *, DWORD, IDirect3DBaseTexture9 *);
static HRESULT(STDMETHODCALLTYPE *o_SetRT)(Dev *, DWORD, IDirect3DSurface9 *);
static HRESULT(STDMETHODCALLTYPE *o_SetDS)(Dev *, IDirect3DSurface9 *);
static HRESULT(STDMETHODCALLTYPE *o_SetVP)(Dev *, const D3DVIEWPORT9 *);
static HRESULT(STDMETHODCALLTYPE *o_SetSc)(Dev *, const RECT *);

static HRESULT(STDMETHODCALLTYPE *o_GetVP)(Dev *, D3DVIEWPORT9 *);
static UINT Up(UINT v) { return v * g_scale / 100; }
static bool IsShadow(UINT w, UINT h) { return w == 1024 && h == 4096; }
static IDirect3DTexture9 *Twin(IDirect3DBaseTexture9 *);
#include "ui.h"
static HRESULT STDMETHODCALLTYPE H_CreateTex(Dev *d, UINT w, UINT h, UINT l, DWORD u, D3DFORMAT f, D3DPOOL p, IDirect3DTexture9 **out, HANDLE *sh) {
    HRESULT hr = o_CreateTex(d, w, h, l, u, f, p, out, sh);
    if (FAILED(hr) || !out || !*out || g_inner) return hr;
    g_twins.erase(*out);
    Ui::Created(*out, w, h, f, u, p);
    if (g_noTwin || p != D3DPOOL_DEFAULT || !(u & (D3DUSAGE_RENDERTARGET | D3DUSAGE_DEPTHSTENCIL))) return hr;
    if (!g_bbw) { IDirect3DSurface9 *b = nullptr; D3DSURFACE_DESC q; if (SUCCEEDED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &b))) { b->GetDesc(&q); b->Release(); g_bbw = q.Width; g_bbh = q.Height; } }
    UINT W = w, H = h; D3DFORMAT F = f; bool full = w == g_bbw && h == g_bbh;
    if (IsShadow(w, h) && (f == kINTZ || f == kNULL)) W *= kShadowScale, H *= kShadowScale;
    else if (f == D3DFMT_A8R8G8B8 && (u & D3DUSAGE_RENDERTARGET) && w >= 16) { F = D3DFMT_A16B16G16R16F; if (full) W = Up(w), H = Up(h); }
    else if (f == kINTZ && full) W = Up(w), H = Up(h);
    else return hr;
    IDirect3DTexture9 *t = nullptr;
    HRESULT h2 = o_CreateTex(d, W, H, l, u, F, p, &t, nullptr);
    Log("twin %ux%u fmt %u -> %ux%u fmt %u hr=%08lx", w, h, f, W, H, F, h2);
    if (SUCCEEDED(h2) && t) { (*out)->SetPrivateData(kTwin, t, sizeof(IUnknown *), D3DSPD_IUNKNOWN); t->Release(); g_twins.insert(*out); }
    return hr;
}
// Returns the twin (borrowed reference) or nullptr.
static IDirect3DTexture9 *Twin(IDirect3DBaseTexture9 *t) {
    if (!t || !g_enabled || t == g_copy || !g_twins.count(t)) return nullptr;
    IUnknown *u = nullptr; DWORD n = sizeof u;
    if (FAILED(t->GetPrivateData(kTwin, &u, &n)) || !u) { g_twins.erase(t); return nullptr; }
    u->Release();
    return static_cast<IDirect3DTexture9 *>(u);
}
static IDirect3DSurface9 *TwinSurf(IDirect3DSurface9 *s) {  // reference to release
    IDirect3DTexture9 *t = nullptr; IDirect3DSurface9 *r = nullptr;
    if (!s || !g_enabled || FAILED(s->GetContainer(__uuidof(IDirect3DTexture9), (void **)&t)) || !t) return nullptr;
    if (auto w = Twin(t)) {  // same mip level as the requested surface
        DWORD lv = 0, n = t->GetLevelCount();
        for (DWORD i = 0; i < n && n > 1; i++) { IDirect3DSurface9 *q = nullptr; t->GetSurfaceLevel(i, &q); if (q) q->Release(); if (q == s) { lv = i; break; } }
        w->GetSurfaceLevel(lv, &r);
    }
    t->Release();
    return r;
}
static bool FromBack(Dev *d, IDirect3DSurface9 *s) { IDirect3DSurface9 *b = nullptr; d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &b); if (b) b->Release(); return b && b == s; }
static void NoteCopy(IDirect3DSurface9 *s) { IDirect3DTexture9 *t = nullptr; if (SUCCEEDED(s->GetContainer(__uuidof(IDirect3DTexture9), (void **)&t)) && t) { g_copy = static_cast<IDirect3DBaseTexture9 *>(t); t->Release(); } }
static float ScaleOf(IDirect3DSurface9 *s) {
    D3DSURFACE_DESC q; if (!s || FAILED(s->GetDesc(&q))) return 1;
    if (q.Width == 1024u * kShadowScale && q.Height == 4096u * kShadowScale) return (float)kShadowScale;
    return g_bbw && g_scale != 100 && q.Width == Up(g_bbw) && q.Height == Up(g_bbh) ? g_scale / 100.f : 1;
}
static LONG Sc(LONG v, float k) { return (LONG)floorf(v * k + 0.5f); }

static HRESULT STDMETHODCALLTYPE H_SetTex(Dev *d, DWORD i, IDirect3DBaseTexture9 *t) {
    if (g_inner) return o_SetTex(d, i, t);
    if (i < 16) return Ui::Bind(d, i, t);
    auto w = Twin(t);
    return o_SetTex(d, i, w ? w : t);
}
static HRESULT STDMETHODCALLTYPE H_SetRT(Dev *d, DWORD i, IDirect3DSurface9 *s) {
    if (g_inner) return o_SetRT(d, i, s);
    if (g_pendingDown && i == 0) FinishView(d);
    auto w = TwinSurf(s);
    HRESULT hr = o_SetRT(d, i, w ? w : s);
    if (i == 0) { g_vs = ScaleOf(w ? w : s); IDirect3DSurface9 *b = nullptr; d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &b); g_onBack = b == s; if (b) b->Release(); }
    if (w) w->Release();
    return hr;
}
static HRESULT STDMETHODCALLTYPE H_SetDS(Dev *d, IDirect3DSurface9 *s) {
    if (g_inner) return o_SetDS(d, s);
    auto w = TwinSurf(s);
    HRESULT hr = o_SetDS(d, w ? w : s);
    if (w) w->Release();
    return hr;
}
static HRESULT STDMETHODCALLTYPE H_SetVP(Dev *d, const D3DVIEWPORT9 *v) {
    if (g_inner || g_vs == 1 || !v) return o_SetVP(d, v);
    D3DVIEWPORT9 q = *v; q.X = Sc(v->X, g_vs); q.Y = Sc(v->Y, g_vs); q.Width = Sc(v->X + v->Width, g_vs) - q.X; q.Height = Sc(v->Y + v->Height, g_vs) - q.Y;
    return o_SetVP(d, &q);
}
static HRESULT STDMETHODCALLTYPE H_GetVP(Dev *d, D3DVIEWPORT9 *v) {  // the game must read back what it wrote
    HRESULT hr = o_GetVP(d, v);
    if (!g_inner && g_vs != 1 && v && SUCCEEDED(hr)) { float k = 1 / g_vs; v->X = Sc(v->X, k); v->Y = Sc(v->Y, k); v->Width = Sc(v->Width, k); v->Height = Sc(v->Height, k); }
    return hr;
}
static HRESULT STDMETHODCALLTYPE H_SetSc(Dev *d, const RECT *r) {
    if (g_inner || g_vs == 1 || !r) return o_SetSc(d, r);
    RECT q = {Sc(r->left, g_vs), Sc(r->top, g_vs), Sc(r->right, g_vs), Sc(r->bottom, g_vs)};
    return o_SetSc(d, &q);
}
static const RECT *ScRect(const RECT *r, IDirect3DSurface9 *twin, RECT &q) {
    float k = twin ? ScaleOf(twin) : 1; if (!r || k == 1) return r;
    q = {Sc(r->left, k), Sc(r->top, k), Sc(r->right, k), Sc(r->bottom, k)}; return &q;
}

// 16x anisotropic filtering for everything the game filters linearly with mipmaps.
static HRESULT(STDMETHODCALLTYPE *o_SetSS)(Dev *, DWORD, D3DSAMPLERSTATETYPE, DWORD);
static DWORD g_min[16], g_mip[16];
static void Aniso(Dev *d, DWORD i) {
    bool on = g_enabled && AnisoOn() && g_min[i] == D3DTEXF_LINEAR && g_mip[i] >= D3DTEXF_POINT;
    if (on) o_SetSS(d, i, D3DSAMP_MAXANISOTROPY, 16);
    if (g_min[i]) o_SetSS(d, i, D3DSAMP_MINFILTER, on ? D3DTEXF_ANISOTROPIC : g_min[i]);
}
static HRESULT STDMETHODCALLTYPE H_SetSS(Dev *d, DWORD i, D3DSAMPLERSTATETYPE t, DWORD v) {
    if (g_inner || i > 15 || (t != D3DSAMP_MINFILTER && t != D3DSAMP_MIPFILTER)) return o_SetSS(d, i, t, v);
    (t == D3DSAMP_MINFILTER ? g_min : g_mip)[i] = v;
    if (t == D3DSAMP_MIPFILTER) o_SetSS(d, i, t, v);
    Aniso(d, i);
    return S_OK;
}

// ---------------------------------------------------------------- our shaders (hot-reloadable)
static std::unordered_map<std::string, IUnknown *> g_fx;
static std::unordered_map<std::string, std::string> g_fxSrc;  // generated shaders: name -> source (includes a shaders\ file)
static IUnknown *Fx(Dev *d, const char *name, const char *profile) {
    auto it = g_fx.find(name);
    if (it != g_fx.end()) return it->second;
    Blob src; IUnknown *r = nullptr;
    auto gen = g_fxSrc.find(name);
    if (gen != g_fxSrc.end()) src.assign(gen->second.begin(), gen->second.end());
    if (!src.empty() || ReadAll(g_root + "shaders\\" + name + ".hlsl", src)) {
        Include inc; inc.base = nullptr; ID3DXBuffer *b = nullptr, *e = nullptr;
#ifndef RELEASE
        Tune::compiling = name;
#endif
        HRESULT hr = o_Compile(src.data(), (UINT)src.size(), nullptr, &inc, "main", profile, 0, &b, &e, nullptr);
#ifndef RELEASE
        Tune::compiling = nullptr;
#endif
        if (SUCCEEDED(hr) && b) {
            if (profile[0] == 'v') d->CreateVertexShader((const DWORD *)b->GetBufferPointer(), (IDirect3DVertexShader9 **)&r);
            else o_CreatePS(d, (const DWORD *)b->GetBufferPointer(), (IDirect3DPixelShader9 **)&r);
            if (g_dump) WriteAll(g_root + "dump\\fx_" + name + ".cso", b->GetBufferPointer(), b->GetBufferSize());  // to disassemble: fxc /dumpbin
            Log("shader %s ok (%lu bytes, %s)", name, b->GetBufferSize(), Hex(Hash(b->GetBufferPointer(), b->GetBufferSize())).c_str());
        } else Log("shader %s ERROR: %s", name, e ? (const char *)e->GetBufferPointer() : "?");
        if (b) b->Release(); if (e) e->Release();
    }
    return g_fx[name] = r;
}
static IDirect3DPixelShader9 *PS(Dev *d, const char *n, const char *prof = "ps_3_0") { return (IDirect3DPixelShader9 *)Fx(d, n, prof); }
#include "particles.h"

struct Target { IDirect3DTexture9 *t = nullptr; IDirect3DSurface9 *s = nullptr; };
static Target g_rt[19];                          // 6..11: bloom, 12..14: sky source and shafts, 15: cloud noise, 16..17: photo mode, 18: portrait
static struct WetView {
    bool water, rain;
    float view[4][4];
    float camera[3][4];  // inverse projection, up and near plane of this view
    float mist[4][4];    // tint and density, then world X, world Z and view translation
} g_wet;
// Capture the environment and its orientation together from an opaque draw.
// The game unbinds the cubemap before its deferred lighting pass.
static std::set<unsigned long long> g_environmentShaders;
static struct SceneProbe {
    IDirect3DBaseTexture9 *cube = nullptr;
    float data[4][4]{};
    void Clear() {
        if (cube) cube->Release();
        cube = nullptr;
    }
    void Capture(Dev *d, unsigned long long hash) {
        if (cube || !g_metal || g_onBack || !g_bound[3] || !g_environmentShaders.count(hash)) return;
        if (FAILED(d->GetTexture(3, &cube)) || !cube) return;
        if (cube->GetType() != D3DRTYPE_CUBETEXTURE || FAILED(d->GetPixelShaderConstantF(42, data[0], 3)))
            Clear();
    }
    void Bind(Dev *d) {
        const float strength[] = {0, 0.5f, 1, 1.65f};
        data[3][0] = cube ? strength[g_metal] : 0;
        d->SetPixelShaderConstantF(212, data[0], 4);
    }
} g_probe;
static IDirect3DStateBlock9 *g_sb;
static void FxRelease(bool shaders) {
    g_pendingDown = false;
    g_probe.Clear();
    g_wet = {};
    g_smokeSun.Clear();
    for (auto &r : g_rt) { if (r.s) r.s->Release(); if (r.t) r.t->Release(); r = {}; }
    if (g_sb) { g_sb->Release(); g_sb = nullptr; }
    if (!shaders) g_bbw = g_bbh = 0;
    if (shaders) { for (auto &p : g_fx) if (p.second) p.second->Release(); g_fx.clear(); }
}
static Target &RT(Dev *d, int i, UINT w, UINT h, D3DFORMAT f) {
    if (!g_rt[i].t && SUCCEEDED(o_CreateTex(d, w, h, 1, D3DUSAGE_RENDERTARGET, f, D3DPOOL_DEFAULT, &g_rt[i].t, nullptr))) g_rt[i].t->GetSurfaceLevel(0, &g_rt[i].s);
    return g_rt[i];
}
static void Samp(Dev *d, DWORD i, IDirect3DBaseTexture9 *t, D3DTEXTUREFILTERTYPE f) {
    o_SetTex(d, i, t);
    d->SetSamplerState(i, D3DSAMP_MINFILTER, f); d->SetSamplerState(i, D3DSAMP_MAGFILTER, f); d->SetSamplerState(i, D3DSAMP_MIPFILTER, D3DTEXF_NONE);
    d->SetSamplerState(i, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP); d->SetSamplerState(i, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP); d->SetSamplerState(i, D3DSAMP_SRGBTEXTURE, 0);
}
static void Save(Dev *d) { if (!g_sb) d->CreateStateBlock(D3DSBT_ALL, &g_sb); g_sb->Capture(); }
static void PassState(Dev *d) {
    const DWORD s[][2] = {{D3DRS_ZENABLE, 0}, {D3DRS_ZWRITEENABLE, 0}, {D3DRS_STENCILENABLE, 0}, {D3DRS_ALPHATESTENABLE, 0}, {D3DRS_ALPHABLENDENABLE, 0},
                          {D3DRS_CULLMODE, D3DCULL_NONE}, {D3DRS_COLORWRITEENABLE, 15}, {D3DRS_SCISSORTESTENABLE, 0}, {D3DRS_SRGBWRITEENABLE, 0}, {D3DRS_FILLMODE, D3DFILL_SOLID}};
    for (auto &p : s) d->SetRenderState((D3DRENDERSTATETYPE)p[0], p[1]);
}
static void Quad(Dev *d, UINT w, UINT h) {
    float x = -1.0f / w, y = 1.0f / h;
    float v[] = {-1 + x, 1 + y, 0, 1, 0, 0, 3 + x, 1 + y, 0, 1, 2, 0, -1 + x, -3 + y, 0, 1, 0, 2};
    d->SetFVF(D3DFVF_XYZW | D3DFVF_TEX1);
    d->SetVertexShader((IDirect3DVertexShader9 *)Fx(d, "quad.vs", "vs_3_0"));
    (o_DPUP ? o_DPUP(d, D3DPT_TRIANGLELIST, 1, v, 24) : d->DrawPrimitiveUP(D3DPT_TRIANGLELIST, 1, v, 24));
}

// Sun pass: ambient occlusion and contact shadows, then our lighting.
static float g_sunDir[4], g_sunCol[4];
#include "clouds.h"
static bool SunPass(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {
    g_smokeSun.Capture(d);
    d->GetPixelShaderConstantF(180, g_sunDir, 1); d->GetPixelShaderConstantF(181, g_sunCol, 1);
    auto ao = PS(d, "ao"), blur = PS(d, "blur"), app = PS(d, "ao_apply"), sun = PS(d, "sun");
    if (!ao || !blur || !app || !sun) return false;
    g_inner = true;
    IDirect3DSurface9 *rt = nullptr; d->GetRenderTarget(0, &rt);
    D3DSURFACE_DESC q; rt->GetDesc(&q); UINT W = q.Width, H = q.Height, w = W * 100 / g_scale, h = H * 100 / g_scale;  // occlusion at screen resolution
    float cam[4][4]; d->GetVertexShaderConstantF(9, cam[0], 4);
    float view[4][4]; d->GetVertexShaderConstantF(4, view[0], 4);
    memcpy(g_wet.view, view, sizeof view);
    static bool once; if (!once) { once = true; Log("proj c9=(%g,%g,%g,%g) c10=(%g,%g,%g,%g) c12=(%g) up=(%g,%g,%g)", cam[0][0], cam[0][1], cam[0][2], cam[0][3], cam[1][0], cam[1][1], cam[1][2], cam[1][3], cam[3][0], view[1][0], view[1][1], view[1][2]); }
    Target A = RT(d, 0, w, h, D3DFMT_A16B16G16R16F), B = RT(d, 1, w, h, D3DFMT_A16B16G16R16F);
    Save(d);
    float c[4][4] = {{1.0f / w, 1.0f / h, (float)w, (float)h}, {cam[1][0], cam[1][1], cam[1][2], cam[1][3]}, {view[1][0], view[1][1], view[1][2], (float)(g_frame % 64)}, {cam[0][0], cam[0][3], cam[3][0], 0}};
    d->SetPixelShaderConstantF(216, c[0], 4); OptConstants(d);
    IDirect3DBaseTexture9 *depth = nullptr; d->GetTexture(0, &depth);
    PassState(d);
    IDirect3DSurface9 *ds = nullptr; d->GetDepthStencilSurface(&ds); o_SetDS(d, nullptr);
    Clouds::Prepare(d);
    Samp(d, 0, depth, D3DTEXF_POINT);
    // B is free until the blur. March at half resolution in its top left corner,
    // then store the rays in A's alpha to share the bilateral filter.
    float rays[4] = {};
    float power = SunRays();
    if (power > 0 && B.s && g_smokeSun.shadow && g_smokeSun.data[10][0] > 0 &&
        g_sunCol[0] > g_sunCol[2] * 0.72f) {
        if (auto ps = PS(d, g_sunDir[2] < 0 ? "sun_gaps" : "sunrays")) {
            UINT rw = (w + 1) / 2, rh = (h + 1) / 2;
            D3DVIEWPORT9 rayVP = {0, 0, rw, rh, 0, 1};
            if (SUCCEEDED(o_SetRT(d, 0, B.s)) && SUCCEEDED(o_SetVP(d, &rayVP))) {
                o_SetPS(d, ps); Quad(d, rw, rh);
                rays[0] = (float)rw / w; rays[1] = (float)rh / h; rays[2] = power;
            }
        }
    }
    o_SetRT(d, 0, A.s);
    d->SetPixelShaderConstantF(221, rays, 1);
    Samp(d, 1, rays[2] ? B.t : nullptr, D3DTEXF_POINT);
    o_SetPS(d, ao); Quad(d, w, h);
    o_SetTex(d, 1, nullptr);
    for (int i = 0; i < 2; i++) {
        float dir[4] = {i ? 0.f : 1.f / w, i ? 1.f / h : 0.f, 0, 0}; d->SetPixelShaderConstantF(220, dir, 1);
        o_SetRT(d, 0, i ? A.s : B.s); Samp(d, 1, i ? B.t : A.t, D3DTEXF_POINT); o_SetPS(d, blur); Quad(d, w, h);
    }
    o_SetRT(d, 0, rt); Samp(d, 1, A.t, D3DTEXF_LINEAR); o_SetPS(d, app);
    d->SetRenderState(D3DRS_ALPHABLENDENABLE, 1); d->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_ZERO); d->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_SRCCOLOR); d->SetRenderState(D3DRS_COLORWRITEENABLE, 7);
    Quad(d, W, H);
    o_SetDS(d, ds);
    D3DVIEWPORT9 vp; g_sb->Apply(); d->GetViewport(&vp);
    d->SetPixelShaderConstantF(216, c[0], 4); OptConstants(d);
    memcpy(g_wet.camera, c[1], sizeof g_wet.camera);
    Samp(d, 9, A.t, D3DTEXF_LINEAR);
    g_probe.Bind(d);
    if (g_probe.cube) Samp(d, 13, g_probe.cube, D3DTEXF_LINEAR);
    Clouds::Sun(d, view);
    o_SetPS(d, sun); (o_DP ? o_DP : nullptr)(d, t, s, n);
    g_sb->Apply();
    if (depth) depth->Release(); if (ds) ds->Release(); rt->Release();
    g_inner = false;
    return true;
}
// Water: the game's shader is recognized by its textures, then replaced by water_core.hlsl, or sea_core.hlsl on open sea (same inputs).
static std::unordered_map<unsigned long long, std::string> g_water;  // fingerprint -> name of our shader, generated for it
struct SeaTex { int a, b; };
static std::unordered_map<unsigned long long, SeaTex> g_sea;  // open sea: indices of its two wave textures (b < 0: unconditional)
static bool g_waterReady;
static int (*g_waterZoneOf)(Dev *), g_waterZone;  // seamless harbor: the scene a water draw belongs to (0 elsewhere)
// Census: every shader that looks like water, replaced or not. "water" in cmd.txt writes it to the log and resets it.
struct WaterSeen { unsigned draws, tris, done; DWORD blend; const char *why; };
static std::unordered_map<unsigned long long, WaterSeen> g_waterSeen;
static bool IsWater(unsigned long long h) { return g_waterSeen.count(h) != 0; }
static WaterSeen *WaterCount(Dev *d, UINT n) {
    if (g_waterSeen.empty() || g_inner || !g_cur) return nullptr;
    auto h = g_hash.find(g_cur); if (h == g_hash.end()) return nullptr;
    auto s = g_waterSeen.find(h->second); if (s == g_waterSeen.end()) return nullptr;
    s->second.draws++; s->second.tris += n; d->GetRenderState(D3DRS_ALPHABLENDENABLE, &s->second.blend);
    return &s->second;
}
static void WaterReport() {
    for (auto &s : g_waterSeen) if (s.second.draws) {
        Log("water seen %s draws=%u tris=%u replaced=%u blend=%u %s", Hex(s.first).c_str(), s.second.draws, s.second.tris, s.second.done, (unsigned)s.second.blend, s.second.why ? s.second.why : "");
        s.second = {};
    }
    Log("water light %.2f %.2f %.2f direction %.2f %.2f %.2f", g_sunCol[0], g_sunCol[1], g_sunCol[2], g_sunDir[0], g_sunDir[1], g_sunDir[2]);
    Log("water end");
}
static bool Has(const char *p, size_t n, const char *w) { size_t k = strlen(w); for (size_t i = 0; i + k <= n; i++) if (!memcmp(p + i, w, k)) return true; return false; }
// Registers (constant table) and inputs (dcl) of a game shader, as #defines. A texture read with the second pair of
// coordinates of TEXCOORD4 also gets "#define ZW_<name>": from one water to another, the waves and the materials swap pairs.
static std::string WaterLayout(const DWORD *code, size_t n) {
    std::string s, names[16]; size_t words = n / 4; int coords = -1;
    for (size_t i = 1; i < words;) {
        DWORD t = code[i], op = t & 0xffff;
        if (op == 0xfffe) {
            size_t len = (t >> 16) & 0x7fff;
            if (len > 8 && i + 1 + len <= words && code[i + 1] == MAKEFOURCC('C', 'T', 'A', 'B')) {
                auto base = (const BYTE *)&code[i + 2]; size_t size = (len - 1) * 4; auto head = (const DWORD *)base;
                for (DWORD k = 0; k < head[3] && head[4] + (k + 1) * 20 <= size; k++) {
                    auto c = base + head[4] + k * 20; DWORD nm = *(const DWORD *)c; WORD set = *(const WORD *)(c + 4), reg = *(const WORD *)(c + 6);
                    if (nm < size && (set == 2 || set == 3)) {
                        s += "#define R_" + std::string((const char *)base + nm) + (set == 3 ? " s" : " c") + std::to_string(reg) + "\n";
                        if (set == 3 && reg < 16) names[reg] = (const char *)base + nm;
                    }
                }
            }
            i += 1 + len; continue;
        }
        if (op == 0xffff) break;
        if (op == 31 && i + 2 < words && ((code[i + 2] >> 28) & 7) == 1) {  // dcl of an input
            DWORD use = code[i + 1] & 31; auto ix = std::to_string((code[i + 1] >> 16) & 15);
            if (use == D3DDECLUSAGE_TEXCOORD) s += "#define IN_TEXCOORD" + ix + "\n"; else if (use == D3DDECLUSAGE_COLOR) s += "#define IN_COLOR" + ix + "\n";
            if (use == D3DDECLUSAGE_TEXCOORD && ((code[i + 1] >> 16) & 15) == 4) coords = code[i + 2] & 0x7ff;
            DWORD mask = (code[i + 2] >> 16) & 15;  // components the vertex shader really sends
            if (use == D3DDECLUSAGE_TEXCOORD && !(mask & 12)) s += "#define IN_TEXCOORD" + ix + "_XY\n"; else if (use == D3DDECLUSAGE_COLOR && mask == 1) s += "#define IN_COLOR" + ix + "_X\n";
        }
        if (op == 66 && i + 3 < words) {  // texld dst, src, sampler
            DWORD src = code[i + 2], smp = code[i + 3] & 0x7ff;
            if (((src >> 28) & 7) == 1 && (int)(src & 0x7ff) == coords && ((src >> 16) & 15) == 14 && smp < 16 && !names[smp].empty())
                s += "#define ZW_" + names[smp] + "\n";
        }
        i += 1 + ((t >> 24) & 15);
    }
    return s;
}
static void WaterDetect(const DWORD *code, unsigned long long h) {
    auto p = (const char *)code; size_t n = CodeSize(code);
    if (Has(p, n, "sceneEnvmap_samplerCube") && Has(p, n, "fs_envRotation0")) {
        auto layout = WaterLayout(code, n);
        if (layout.find("R_sceneEnvmap_samplerCube s3\n") != std::string::npos &&
            layout.find("R_fs_envRotation0 c42\n") != std::string::npos)
            g_environmentShaders.insert(h);
    }
    if (!Has(p, n, "backBuffer_sampler") && !Has(p, n, "lightmap0") && !Has(p, n, "sceneEnvmap") && Has(p, n, "envmap_samplerCube") && Has(p, n, "fs_fresnel_params") && Has(p, n, "fs_specular_specular")) {
        std::string s = WaterLayout(code, n); auto reg = [&](const char *w) { auto i = s.find(std::string("R_") + w + " s"); return i == std::string::npos ? -1 : atoi(s.c_str() + i + strlen(w) + 4); };
        bool two = reg("surface2_sampler") >= 0 && reg("layer1_sampler") >= 0, vtf = reg("vtfNormal_sampler") >= 0 && reg("layer0_sampler") < 0;
        if (reg("surface_sampler") >= 0 && (two || vtf) && Has(p, n, "fs_layer0_diffuse") && s.find("IN_COLOR0") != std::string::npos) {
            auto name = "sea@" + Hex(h); g_fxSrc[name] = s + "#include \"sea_core.hlsl\"\n";
            g_water[h] = name; g_sea[h] = {reg("surface_sampler"), two ? reg("surface2_sampler") : -1}; g_waterSeen[h] = {};
        }
        return;
    }
    if (Has(p, n, "backBuffer_sampler") || Has(p, n, "vtfNormal_sampler")) g_waterSeen[h] = {};
    if (!Has(p, n, "backBuffer_sampler")) return;
    std::string s = WaterLayout(code, n);
    // Ponds and canals: leaves and silt lie on the surface, and the waves slide over them with their own coordinates. Their middle
    // has a single layer: left to the game, it would show as a patch of another color.
    bool pond = s.find("R_layer0_sampler ") != std::string::npos && s.find("ZW_surface_sampler\n") != std::string::npos && s.find("ZW_layer0_sampler\n") == std::string::npos;
    if (pond) s += "#define POND\n";
    if (!pond && !Has(p, n, "vtfNormal_sampler") && !(Has(p, n, "surface2_sampler") && Has(p, n, "layer1_sampler"))) return;
    for (auto need : {"R_fs_specular_params ", "R_fs_surface_params ", "R_fs_refraction_color ", "R_fs_envRotation0 ", "R_fs_exposure ", "R_surface_sampler "})
        if (s.find(need) == std::string::npos) { Log("water %s not replaced: no %s", Hex(h).c_str(), need); return; }
    auto name = "water@" + Hex(h);
    g_fxSrc[name] = s + "#include \"water_core.hlsl\"\n"; g_water[h] = name; Log("water %s recognized", Hex(h).c_str());
}
// The first bloom target is unused until post-processing. Project the actual
// water mesh into it, even behind the rocks. Keep the original vertex shader.
template <class F> static void WaterHeight(Dev *d, F draw, IDirect3DSurface9 *rt, IDirect3DSurface9 *ds,
                                           UINT w, UINT h, const float *up) {
    auto ps = PS(d, "water_height");
    if (!ps) return;
    auto mask = RT(d, 6, w / 2, h / 2, D3DFMT_A16B16G16R16F);
    if (!mask.s) return;
    Save(d);
    IDirect3DSurface9 *extra[2]{};
    for (int i = 0; i < 2; ++i) {
        d->GetRenderTarget(i + 1, &extra[i]);
        if (extra[i]) o_SetRT(d, i + 1, nullptr);
    }
    o_SetDS(d, nullptr);
    if (SUCCEEDED(o_SetRT(d, 0, mask.s))) {
        PassState(d);
        if (!g_wet.water) o_Clear(d, 0, nullptr, D3DCLEAR_TARGET, 0, 1.f, 0);
        d->SetPixelShaderConstantF(218, up, 1);
        o_SetPS(d, ps);
        draw();
        g_wet.water = true;
    }
    o_SetRT(d, 0, rt);
    for (int i = 0; i < 2; ++i) if (extra[i]) { o_SetRT(d, i + 1, extra[i]); extra[i]->Release(); }
    o_SetDS(d, ds);
    g_sb->Apply();
}
// Water shader plus level lighting distinguishes the jungle from the sunny
// Pelegosto beach. Heights are the measured water planes in world coordinates.
static void CaptureMist(unsigned long long shader, const float view[4][4]) {
    Rules::Each(Rules::kMist, [&](const Rules::Rule &site) {  // MIST rules of shaders\effects.def
        if (site.hash != shader || fabsf(g_sunCol[0] - site.v[0]) > .015f ||
            fabsf(g_sunCol[1] - site.v[1]) > .015f || fabsf(g_sunCol[2] - site.v[2]) > .015f) return false;
        const float strength[] = {0, .55f, 1, 1.65f};
        auto &m = g_wet.mist;
        memcpy(m[0], g_sunCol, sizeof g_sunCol);
        m[0][3] = site.v[4] * strength[g_mist];
        memcpy(m[1], view[0], sizeof m[1]);
        memcpy(m[2], view[2], sizeof m[2]);
        memcpy(m[3], view[3], sizeof m[3]);
        m[1][3] = site.v[3];
        m[2][3] = (Ticks() % 42000) * (6.2831853f / 42000);
        return true;
    });
}
// Calm water: lakes, ponds, rivers, swamps, canals and cave pools have no swell rolling to the shore. The fingerprint
// alone does not tell them apart (the same shader draws the Fountain jungle and the Shipwreck Cove bay): the level
// counts, and where one shader draws both in a level, the shader too. Anything else is sea.
struct Calm { const char *level; unsigned shader; };  // shader: first 8 hex digits, 0 = any
static const Calm g_calmWater[] = {
    {"1-4JacksIsland_B", 0},          // pool of the cave
    {"1-5IslaDeMuerta_A", 0},         // treasure grotto
    {"1-5IslaDeMuerta_B", 0},
    {"1-5IslaDeMuerta_D", 0},
    {"2-1Pelegosto_C", 0xf52b73d4},   // river down the gorge; the beach stays sea
    {"2-2Upriver_A", 0},              // river and swamp
    {"2-2Upriver_B", 0},              // pond
    {"2-2Upriver_C", 0},              // Tia Dalma's shack
    {"3-1Singapore_A", 0},            // canals
    {"3-1Singapore_B", 0},
    {"Hub_A", 0xc0675de2},            // crocodile pond of the mansion's garden, in the merged harbor; the sea stays sea
    {"Hub_A_Freeplay", 0xc0675de2},
    {"Hub_B", 0xc0675de2},
    {"Hub_B_Freeplay", 0xc0675de2},
    {"4-5Fountain_A", 0},             // jungle streams and the pools of the fountain
    {"4-5Fountain_B", 0},
    {"4-5Fountain_D", 0},
    {"TheRide_C", 0},                 // channel of the ride
};
static bool IsCalm(unsigned long long shader) {
    if (g_calmForce) return g_calmForce == 2;
    const char *level = Ambient::Level();
    if (level) for (auto &c : g_calmWater)
        if (!_stricmp(c.level, level) && (!c.shader || c.shader == (unsigned)(shader >> 32))) return true;
    return false;
}
template <class F> static bool WaterPass(Dev *d, F draw) {
    if (!g_enabled || g_inner || !g_cur) return false;
    auto h = g_hash.find(g_cur); if (h == g_hash.end()) return false;
    g_probe.Capture(d, h->second);
    // Rain sheets in Maelstrom. Check the streak texture as well as the shader.
    if (!g_wet.rain && Rules::NameOf(h->second) == Rules::rain_sheet && g_bound[5] && g_bound[5]->GetType() == D3DRTYPE_TEXTURE) {
        D3DSURFACE_DESC q{};
        if (SUCCEEDED(static_cast<IDirect3DTexture9 *>(g_bound[5])->GetLevelDesc(0, &q)))
            g_wet.rain = q.Width == 128 && q.Height == 64 && q.Format == D3DFMT_DXT5;
    }
    if (!WaterOn() || g_water.empty()) return false;
    auto k = g_water.find(h->second); if (k == g_water.end()) return false;
    auto sea = g_sea.find(h->second);
    // Wet rocks share this shader: only the sea slides the same wave texture twice.
    if (sea != g_sea.end() && sea->second.b >= 0 && g_bound[sea->second.a] != g_bound[sea->second.b]) return false;
    auto ps = PS(d, k->second.c_str()), lin = PS(d, "lindepth");
    if (!ps || !lin) return false;
    IDirect3DSurface9 *rt = nullptr, *ds = nullptr; IDirect3DTexture9 *dt = nullptr;
    d->GetRenderTarget(0, &rt); d->GetDepthStencilSurface(&ds);
    if (ds) ds->GetContainer(__uuidof(IDirect3DTexture9), (void **)&dt);
    D3DSURFACE_DESC q{}; if (rt) rt->GetDesc(&q);
    bool ok = rt && dt && q.Format == D3DFMT_A16B16G16R16F && q.Width == Up(g_bbw);
    if (auto s = g_waterSeen.find(h->second); s != g_waterSeen.end()) {
        if (ok) s->second.done++;
        else {
            auto why = !dt ? "unreadable depth" : q.Format != D3DFMT_A16B16G16R16F ? "non-HDR target" : "target of another size";
            static std::unordered_map<unsigned long long, const char *> told;
            if (told[h->second] != why) { told[h->second] = why; Log("water %s kept original: %s (%ux%u)", Hex(h->second).c_str(), why, q.Width, q.Height); }
            s->second.why = why;
        }
    }
    if (ok) {
        g_inner = true;
        UINT w = q.Width, hh = q.Height;
        float cam[4][4], view[4][4]; d->GetVertexShaderConstantF(9, cam[0], 4); d->GetVertexShaderConstantF(4, view[0], 4);
        float c[8][4] = {{1.0f / w, 1.0f / hh, (float)w, (float)hh}, {cam[1][0], cam[1][1], cam[1][2], cam[1][3]}, {view[1][0], view[1][1], view[1][2], (Ticks() % 3600000) / 1000.0f},
                         {cam[0][0], cam[0][3], cam[3][0], 0}, {view[0][0], view[0][1], view[0][2], view[3][0]}, {view[2][0], view[2][1], view[2][2], view[3][1]},
                         {g_sunDir[0], g_sunDir[1], g_sunDir[2], view[3][2]}, {g_sunCol[0], g_sunCol[1], g_sunCol[2], 0}};
        c[3][3] = IsCalm(h->second) ? 1.f : 0.f;
        if (g_mist && !g_wet.mist[0][3]) CaptureMist(h->second, view);
        if (Wetness() > 0 || g_wet.mist[0][3]) WaterHeight(d, draw, rt, ds, w, hh, c[2]);
        // Caves and the harbor panoramas can have water without a preceding sun pass.
        memcpy(g_wet.view, view, sizeof view);
        memcpy(g_wet.camera, c[1], sizeof g_wet.camera);
        // Once per view: copy of the scene and the depth. The merged harbor draws three scenes one after the other, each
        // with its own water: the copy is taken again when the water of another scene comes, or it would lack the sea
        // bed of the scenes drawn since, and their water would show nothing under it.
        int zone = g_waterZoneOf ? g_waterZoneOf(d) : 0;
        if (sea == g_sea.end() && (!g_waterReady || zone != g_waterZone)) {
            g_waterZone = zone;
            Target S = RT(d, 4, w, hh, D3DFMT_A16B16G16R16F), Z = RT(d, 5, w, hh, D3DFMT_R32F);
            g_waterReady = true;
            o_SR(d, rt, nullptr, S.s, nullptr, D3DTEXF_NONE);
            Save(d); PassState(d);
            d->SetPixelShaderConstantF(216, c[0], 8);
            o_SetDS(d, nullptr); o_SetRT(d, 0, Z.s); Samp(d, 0, dt, D3DTEXF_POINT); o_SetPS(d, lin); Quad(d, w, hh);
            o_SetRT(d, 0, rt); o_SetDS(d, ds); g_sb->Apply();
        }
        const D3DSAMPLERSTATETYPE ss[] = {D3DSAMP_MINFILTER, D3DSAMP_MAGFILTER, D3DSAMP_MIPFILTER, D3DSAMP_ADDRESSU, D3DSAMP_ADDRESSV, D3DSAMP_SRGBTEXTURE};
        DWORD old[3][6]; float oc[16][4]; d->GetPixelShaderConstantF(208, oc[0], 16);
        IDirect3DBaseTexture9 *ot[3] = {};
        int slots = sea == g_sea.end() ? 3 : 1;
        for (int i = 0; i < slots; i++) { d->GetTexture(13 + i, &ot[i]); for (int j = 0; j < 6; j++) d->GetSamplerState(13 + i, ss[j], &old[i][j]); }
        Clouds::Bind(d);
        if (slots == 3) { Samp(d, 14, g_rt[4].t, D3DTEXF_LINEAR); Samp(d, 15, g_rt[5].t, D3DTEXF_POINT); }
        d->SetPixelShaderConstantF(216, c[0], 8); OptConstants(d);
        o_SetPS(d, ps); draw(); o_SetPS(d, Pick(g_cur));
        d->SetPixelShaderConstantF(208, oc[0], 16);
        for (int i = 0; i < slots; i++) { o_SetTex(d, 13 + i, ot[i]); if (ot[i]) ot[i]->Release(); for (int j = 0; j < 6; j++) d->SetSamplerState(13 + i, ss[j], old[i][j]); }
        g_inner = false;
    }
    if (dt) dt->Release(); if (ds) ds->Release(); if (rt) rt->Release();
    return ok;
}
// Bloom. The game does its own at 256 x 256, before the flames and particles, and many levels turn it off; in
// remaster its extraction renders black (bloom_cut.hlsl, by a rule of effects.def) and ours starts from the final HDR image: a pyramid of 6
// half-size reductions, then back up. Only what exceeds white glows: it runs in every level, as long as the game's
// "Bloom" setting is On, with the tint the level gives its own if it has one.
static const int kBloomLevels = 6;
static unsigned g_bloomFrame = ~0u;                 // last frame where the game extracted its bloom
static float g_bloomTint[4] = {1, 1, 1, 1};         // tint the level gives its bloom
static IDirect3DTexture9 *BloomPass(Dev *d, IDirect3DBaseTexture9 *scene, UINT w, UINT h) {
    if (!BloomOn()) return nullptr;
    static const float white[4] = {1, 1, 1, 1};
    auto dn = PS(d, "bloom_down"), up = PS(d, "bloom_up");
    if (!dn || !up) return nullptr;
    Target L[kBloomLevels]; UINT lw[kBloomLevels], lh[kBloomLevels];
    for (int i = 0; i < kBloomLevels; i++) {
        lw[i] = max(1u, w >> (i + 1)); lh[i] = max(1u, h >> (i + 1));
        L[i] = RT(d, 6 + i, lw[i], lh[i], D3DFMT_A16B16G16R16F);
        if (!L[i].s) return nullptr;
    }
    d->SetPixelShaderConstantF(222, g_frame - g_bloomFrame <= 1 ? g_bloomTint : white, 1);
    o_SetPS(d, dn);
    for (int i = 0; i < kBloomLevels; i++) {
        UINT sw = i ? lw[i - 1] : w, sh = i ? lh[i - 1] : h;
        float c[4] = {1.0f / sw, 1.0f / sh, i ? 0.f : 1.f, 0}; d->SetPixelShaderConstantF(221, c, 1);
        o_SetRT(d, 0, L[i].s); Samp(d, 0, i ? (IDirect3DBaseTexture9 *)L[i - 1].t : scene, D3DTEXF_LINEAR); Quad(d, lw[i], lh[i]);
    }
    o_SetPS(d, up);
    d->SetRenderState(D3DRS_ALPHABLENDENABLE, 1); d->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_ONE); d->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_ONE);
    for (int i = kBloomLevels - 2; i >= 0; i--) {
        float c[4] = {1.0f / lw[i + 1], 1.0f / lh[i + 1], 1.0f, 0}; d->SetPixelShaderConstantF(221, c, 1);
        o_SetRT(d, 0, L[i].s); Samp(d, 0, L[i + 1].t, D3DTEXF_LINEAR); Quad(d, lw[i], lh[i]);
    }
    d->SetRenderState(D3DRS_ALPHABLENDENABLE, 0);
    return L[0].t;
}
#include "ambient.h"
#include "dive.h"
// The game redraws moving objects after composition. At screen resolution
// their depth tests hit the wrong part of the supersampled depth buffer.
// Keep this pass at scene resolution and blur the graded image (s1).
template<class Draw> static bool MotionDraw(Dev *d, Draw draw) {
    auto h = g_hash.find(g_cur);
    int name = h == g_hash.end() ? -1 : Rules::NameOf(h->second);
    if (name != Rules::figure_color && name != Rules::moving_object) return false;
    // A still scene (photo mode, clock.h): the objects are already in it. Redrawn over a stopped clock, they smear more and
    // more, and this pass would skip the photo's filters.
    if (Photo::Active() || g_still) return true;
    IDirect3DBaseTexture9 *prev = nullptr;
    d->GetTexture(1, &prev);
    o_SetTex(d, 1, g_rt[2].t);
    draw();
    o_SetTex(d, 1, prev);
    if (prev) prev->Release();
    return true;
}
// Original mode (F9) keeps the game's own redraw, straight onto the final image: over a still scene, it smears there too.
static bool StillRedraw() {
    if (g_enabled || !g_onBack || !(Photo::Active() || g_still)) return false;
    auto h = g_hash.find(g_cur);
    int name = h == g_hash.end() ? -1 : Rules::NameOf(h->second);
    return name == Rules::figure_color || name == Rules::moving_object;
}
static void FinishView(Dev *d) {
    g_pendingDown = false;
    IDirect3DSurface9 *bb = nullptr, *ds = nullptr;
    if (FAILED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb))) return;
    // The game may already have set up a viewport for its next draw.
    D3DVIEWPORT9 vp;
    bool restore = SUCCEEDED(H_GetVP(d, &vp));
    RECT sc;
    bool clipped = SUCCEEDED(d->GetScissorRect(&sc));
    float k = 1 / g_vs;
    g_inner = true;
    d->GetDepthStencilSurface(&ds);
    o_SetDS(d, nullptr);
    o_SetRT(d, 0, bb);
    g_vs = 1;
    Save(d); PassState(d);
    float o[] = {1.f / g_bbw, 1.f / g_bbh, (float)g_bbw, (float)g_bbh};
    d->SetPixelShaderConstantF(217, o, 1); OptConstants(d);
    Samp(d, 0, g_rt[3].t, D3DTEXF_LINEAR); o_SetPS(d, PS(d, "down")); Quad(d, g_bbw, g_bbh);
    o_SetDS(d, ds); g_sb->Apply();
    if (restore) o_SetVP(d, &vp);
    if (clipped) {
        RECT r = {Sc(sc.left, k), Sc(sc.top, k), Sc(sc.right, k), Sc(sc.bottom, k)};
        o_SetSc(d, &r);
    }
    if (ds) ds->Release();
    bb->Release();
    g_inner = false;
    HudComposed(d);
}
static HRESULT(STDMETHODCALLTYPE *o_EndScene)(Dev *);
static HRESULT STDMETHODCALLTYPE H_EndScene(Dev *d) {
    if (g_pendingDown) FinishView(d);
    return o_EndScene(d);
}
// The moon painted into the sky can be opposite the game's shadow light.
// Locate the visible disk per view, before bloom or the interface.
static IDirect3DTexture9 *SkyRays(Dev *d, IDirect3DBaseTexture9 *input, UINT bw, UINT bh) {
    float power = SunRays();
    if (power <= 0 || !input || input == g_rt[4].t) return nullptr;  // underwater has its own rays
    // The sea-only sunrise and sunset shots lack the deferred sun pass.
    bool horizon = !g_smokeSun.depth;
    if (horizon) {
        const char *level = Ambient::Level();
        if (!level || (_stricmp(level, "Hub_Sunset") && _stricmp(level, "Hub_Sunrise"))) return nullptr;
    } else if (g_sunDir[2] >= 0 && g_sunCol[0] >= g_sunCol[2] * 0.9f) return nullptr;

    auto find = PS(d, "disc"), reduce = PS(d, "disc_center"), march = PS(d, "disc_rays");
    if (!find || !reduce || !march) return nullptr;
    UINT w = max(1u, bw / 2), h = max(1u, bh / 2);
    auto mask = RT(d, 12, 16, 9, D3DFMT_A16B16G16R16F);
    auto source = RT(d, 13, 1, 1, D3DFMT_A16B16G16R16F);
    auto beams = RT(d, 14, w, h, D3DFMT_A16B16G16R16F);
    if (!mask.s || !source.s || !beams.s || FAILED(o_SetRT(d, 0, mask.s))) return nullptr;
    float cfg[] = {power, g_waterReady ? 1.f : 0.f, (float)bw / bh, horizon ? 1.f : 0.f};
    d->SetPixelShaderConstantF(217, g_wet.camera[0], 3);
    d->SetPixelShaderConstantF(220, cfg, 1);
    d->SetPixelShaderConstantF(221, g_sunCol, 1);
    Samp(d, 0, input, D3DTEXF_LINEAR);
    Samp(d, 1, g_waterReady ? g_rt[5].t : g_smokeSun.depth, D3DTEXF_POINT);
    o_SetPS(d, find); Quad(d, 16, 9);
    if (FAILED(o_SetRT(d, 0, source.s))) return nullptr;
    Samp(d, 2, mask.t, D3DTEXF_POINT); o_SetPS(d, reduce); Quad(d, 1, 1);
    if (FAILED(o_SetRT(d, 0, beams.s))) { o_SetTex(d, 2, nullptr); return nullptr; }
    Samp(d, 2, source.t, D3DTEXF_POINT); o_SetPS(d, march); Quad(d, w, h);
    o_SetTex(d, 2, nullptr);
    return beams.t;
}

// Final image, just before the interface: bloom, filmic grading then antialiasing. In split screen, once per view, in its area.
static bool PostPass(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {
    auto grade = PS(d, "grade"), aa = PS(d, "fxaa"), dn = PS(d, "down");
    if (!grade || !aa || !dn) return false;
    g_inner = true;
    IDirect3DSurface9 *rt = nullptr; d->GetRenderTarget(0, &rt);
    D3DSURFACE_DESC q; rt->GetDesc(&q); UINT bw = q.Width, bh = q.Height, w = Up(bw), h = Up(bh);
    Target T = RT(d, 3, w, h, D3DFMT_A16B16G16R16F);
    Target L = RT(d, 2, w, h, D3DFMT_A16B16G16R16F);
    if (!T.s || !L.s) { rt->Release(); g_inner = false; return false; }
    Save(d);
    IDirect3DBaseTexture9 *scene = nullptr; d->GetTexture(0, &scene);
    float c[4] = {1.0f / w, 1.0f / h, (float)w, (float)h}; d->SetPixelShaderConstantF(216, c, 1); OptConstants(d);
    IDirect3DSurface9 *ds = nullptr; d->GetDepthStencilSurface(&ds); o_SetDS(d, nullptr);
    PassState(d);
    // Opaque sea is drawn before the sun, transparent water after it. In both
    // cases use the depth of the solid scenery, before the transparent layers.
    IDirect3DBaseTexture9 *input = scene;
    auto depth = g_waterReady ? g_rt[5].t : g_smokeSun.depth;
    auto wet = depth && (Wetness() > 0 || g_wet.mist[0][3]) && (g_wet.rain || g_wet.water) ? PS(d, "wet") : nullptr;
    Clouds::Draw(d, input, depth, wet ? L : T, w, h, g_waterReady);
    if (wet && SUCCEEDED(o_SetRT(d, 0, T.s))) {
        float params[] = {Wetness(), g_wet.rain ? 1.f : 0.f, g_wet.water ? 1.f : 0.f, g_waterReady ? 1.f : 0.f};
        float sky[] = {input == L.t ? 1.f : 0.f, 0, 0, 0};
        d->SetPixelShaderConstantF(217, g_wet.camera[0], 3);
        d->SetPixelShaderConstantF(220, params, 1);
        d->SetPixelShaderConstantF(221, sky, 1);
        d->SetPixelShaderConstantF(212, g_wet.mist[0], 4);
        Samp(d, 0, input, D3DTEXF_LINEAR);
        Samp(d, 1, depth, D3DTEXF_POINT);
        Samp(d, 2, g_wet.water ? g_rt[6].t : nullptr, D3DTEXF_POINT);
        o_SetPS(d, wet); Quad(d, w, h);
        o_SetTex(d, 2, nullptr);
        input = T.t;
    } else if (input == L.t) input = scene;
    Ambient::Draw(d, input, T, w, h);
    Dive::Draw(d, input, w, h);
    // Portrait studio: a flat background behind the character, without the glow or the rays the scenery would bring.
    bool keyed = Portrait::Key(d, input, depth, g_waterReady, w, h);
    auto shafts = keyed ? nullptr : SkyRays(d, input, bw, bh);
    auto bloom = keyed ? nullptr : BloomPass(d, input, w, h);
    float k[4] = {bloom ? 1.f : 0.f, shafts ? 1.f : 0.f, 0, 0}; d->SetPixelShaderConstantF(223, k, 1);
    Samp(d, 2, shafts, D3DTEXF_LINEAR);
    o_SetRT(d, 0, L.s); Samp(d, 0, input, D3DTEXF_LINEAR); Samp(d, 1, bloom, D3DTEXF_LINEAR); o_SetPS(d, grade); Quad(d, w, h);
    o_SetTex(d, 2, nullptr);
    o_SetTex(d, 0, nullptr);
    // Photo mode: anti-aliasing into a target of its own, the filters from there back into T.
    Target P = Photo::Filtering() ? RT(d, 16, w, h, D3DFMT_A8R8G8B8) : Target{};
    o_SetRT(d, 0, P.s ? P.s : T.s); Samp(d, 0, L.t, D3DTEXF_LINEAR); o_SetPS(d, aa); Quad(d, w, h);
    if (P.s) Photo::Pass(d, P.t, T.s, depth, g_waterReady, w, h);
    Photo::Capture(d, T.t, w, h);
    if (n <= 2) {
        o_SetDS(d, ds); g_sb->Apply();
        g_vs = ScaleOf(T.s);
        D3DVIEWPORT9 vp = {0, 0, w, h, 0, 1};
        o_SetVP(d, &vp);
        RECT sc = {0, 0, (LONG)w, (LONG)h};
        o_SetSc(d, &sc);
        g_pendingDown = true;
    } else {  // game mesh: the half screen of this view
        float o[4] = {1.0f / bw, 1.0f / bh, (float)bw, (float)bh};
        o_SetRT(d, 0, rt);
        o_SetDS(d, ds); g_sb->Apply();
        d->SetPixelShaderConstantF(217, o, 1); OptConstants(d); Samp(d, 0, T.t, D3DTEXF_LINEAR); o_SetPS(d, dn); o_DP(d, t, s, n);
        g_sb->Apply();
    }
    if (ds) ds->Release();
    if (scene) scene->Release(); rt->Release();
    g_inner = false;
    return true;
}
// Auto exposure: the game counts, with an occlusion query, the bright pixels of a 256 x 256 square at the center of the
// image. The square grows with the internal resolution: without correction, the image darkens as it rises. The mod's
// grading is tuned at 150 %: so the count is always brought back to that scale.
static const float kMeterScale = 1.5f;
static IDirect3DQuery9 *g_query;                                  // query in progress
static std::unordered_map<IDirect3DQuery9 *, float> g_meter;      // exposure queries -> count factor
static HRESULT(STDMETHODCALLTYPE *o_CreateQuery)(Dev *, D3DQUERYTYPE, IDirect3DQuery9 **);
static HRESULT(STDMETHODCALLTYPE *o_Issue)(IDirect3DQuery9 *, DWORD);
static HRESULT(STDMETHODCALLTYPE *o_GetData)(IDirect3DQuery9 *, void *, DWORD, DWORD);
static HRESULT STDMETHODCALLTYPE H_Issue(IDirect3DQuery9 *q, DWORD f) {
    if (f & D3DISSUE_BEGIN) { g_query = q; g_meter.erase(q); }
    else if (g_query == q) g_query = nullptr;
    return o_Issue(q, f);
}
static HRESULT STDMETHODCALLTYPE H_GetData(IDirect3DQuery9 *q, void *p, DWORD n, DWORD f) {
    HRESULT hr = o_GetData(q, p, n, f);
    if (hr != S_OK || !p || n < sizeof(DWORD)) return hr;
    auto m = g_meter.find(q);
    if (m != g_meter.end()) *(DWORD *)p = (DWORD)(*(DWORD *)p * m->second + 0.5f);
    return hr;
}
static HRESULT STDMETHODCALLTYPE H_CreateQuery(Dev *d, D3DQUERYTYPE t, IDirect3DQuery9 **out) {
    HRESULT hr = o_CreateQuery(d, t, out);
    if (SUCCEEDED(hr) && out && *out) { g_meter.erase(*out); Hook(*out, 6, H_Issue, o_Issue); Hook(*out, 7, H_GetData, o_GetData); }
    return hr;
}

// The flame is a world-space billboard. Expand it on the GPU so the light
// follows the original draw, including in separate views and cutscenes.
static void LanternPass(Dev *d, UINT first) {
    if (!g_lanterns || !g_smokeSun.depth || !g_bound[5] || g_bound[5]->GetType() != D3DRTYPE_TEXTURE) return;
    D3DSURFACE_DESC q{};
    if (FAILED(static_cast<IDirect3DTexture9 *>(g_bound[5])->GetLevelDesc(0, &q)) ||
        q.Width != 128 || q.Height != 128 || q.Format != D3DFMT_DXT5) return;
    DWORD blend = 0, dest = 0, write = 1;
    d->GetRenderState(D3DRS_ALPHABLENDENABLE, &blend);
    d->GetRenderState(D3DRS_DESTBLEND, &dest);
    d->GetRenderState(D3DRS_ZWRITEENABLE, &write);
    if (!blend || dest != D3DBLEND_ONE || write) return;
    IDirect3DSurface9 *ds = nullptr;
    if (FAILED(d->GetDepthStencilSurface(&ds)) || !ds) return;
    IDirect3DTexture9 *depth = nullptr;
    ds->GetDesc(&q);
    ds->GetContainer(__uuidof(IDirect3DTexture9), (void **)&depth);
    ds->Release();
    if (!depth) return;
    bool same = depth == g_smokeSun.depth && q.Format == kINTZ;
    depth->Release();
    if (!same) return;
    auto vertex = (IDirect3DVertexShader9 *)Fx(d, "lantern.vs", "vs_3_0");
    auto pixel = PS(d, "lantern");
    if (!vertex || !pixel) return;
    // Keep the flame's own vertex stream and texture. A full state block
    // would rebind the replacement shader halfway through a batch of flames.
    IDirect3DVertexShader9 *vs = nullptr;
    if (FAILED(d->GetVertexShader(&vs)) || !vs) return;
    g_inner = true;
    IDirect3DBaseTexture9 *old = nullptr;
    d->GetTexture(13, &old);
    const D3DSAMPLERSTATETYPE ss[] = {D3DSAMP_MINFILTER, D3DSAMP_MAGFILTER, D3DSAMP_MIPFILTER, D3DSAMP_SRGBTEXTURE};
    DWORD prev[4]{}, z, src, cull;
    for (int i = 0; i < 4; ++i) {
        d->GetSamplerState(13, ss[i], &prev[i]);
        o_SetSS(d, 13, ss[i], i < 2 ? D3DTEXF_POINT : 0);
    }
    d->GetRenderState(D3DRS_ZENABLE, &z);
    d->GetRenderState(D3DRS_SRCBLEND, &src);
    d->GetRenderState(D3DRS_CULLMODE, &cull);
    d->SetRenderState(D3DRS_ZENABLE, 0);
    d->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_DESTCOLOR);
    d->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
    float saved[4][4];
    d->GetPixelShaderConstantF(216, saved[0], 4);
    float power[] = {0, 0.5f, 1.f, 1.65f};
    float params[] = {1.f/q.Width, 1.f/q.Height, (Ticks() % 3600000) / 1000.f, power[g_lanterns]};
    d->SetPixelShaderConstantF(216, params, 1);
    d->SetPixelShaderConstantF(217, g_wet.camera[0], 3);
    if (SUCCEEDED(o_SetTex(d, 13, g_smokeSun.depth)) && SUCCEEDED(d->SetVertexShader(vertex)) && SUCCEEDED(o_SetPS(d, pixel)))
        o_DP(d, D3DPT_TRIANGLELIST, first, 2);
    d->SetVertexShader(vs);
    vs->Release();
    o_SetPS(d, Pick(g_cur));
    d->SetPixelShaderConstantF(216, saved[0], 4);
    d->SetRenderState(D3DRS_ZENABLE, z);
    d->SetRenderState(D3DRS_SRCBLEND, src);
    d->SetRenderState(D3DRS_CULLMODE, cull);
    for (int i = 0; i < 4; ++i) o_SetSS(d, 13, ss[i], prev[i]);
    o_SetTex(d, 13, old);
    if (old) old->Release();
    g_inner = false;
}

// Collectible studs are rotating sprites. Match the original sheet dimensions
// even when the HD pack has replaced the texture actually bound to sampler 5.
static bool StudPass(Dev *d, D3DPRIMITIVETYPE t, UINT first) {
    if (!g_metal || !g_probe.cube || !g_bound[5] || g_bound[5]->GetType() != D3DRTYPE_TEXTURE) return false;
    D3DSURFACE_DESC q{};
    if (FAILED(static_cast<IDirect3DTexture9 *>(g_bound[5])->GetLevelDesc(0, &q)) ||
        q.Width != 64 || q.Height != 64 || q.Format != D3DFMT_DXT1) return false;
    auto ps = PS(d, "stud");
    if (!ps) return false;
    IDirect3DBaseTexture9 *old = nullptr;
    float saved[4][4]{};
    d->GetPixelShaderConstantF(212, saved[0], 4);
    d->GetTexture(13, &old);
    const D3DSAMPLERSTATETYPE ss[] = {D3DSAMP_MINFILTER, D3DSAMP_MAGFILTER, D3DSAMP_MIPFILTER, D3DSAMP_SRGBTEXTURE};
    DWORD prev[4]{};
    for (int i = 0; i < 4; ++i) {
        d->GetSamplerState(13, ss[i], &prev[i]);
        o_SetSS(d, 13, ss[i], i < 2 ? D3DTEXF_LINEAR : 0);
    }
    g_probe.Bind(d);
    bool drawn = SUCCEEDED(o_SetTex(d, 13, g_probe.cube)) && SUCCEEDED(o_SetPS(d, ps)) && SUCCEEDED(o_DP(d, t, first, 2));
    o_SetPS(d, Pick(g_cur));
    for (int i = 0; i < 4; ++i) o_SetSS(d, 13, ss[i], prev[i]);
    o_SetTex(d, 13, old);
    if (old) old->Release();
    d->SetPixelShaderConstantF(212, saved[0], 4);
    return drawn;
}

static bool g_posted;
static bool FxDraw(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {  // true if the game's draw is replaced
    if (!g_enabled || g_inner || !g_cur) return false;
    auto h = g_hash.find(g_cur); if (h == g_hash.end()) return false;
    int name = Rules::NameOf(h->second);  // NAME rules of shaders\effects.def
    if (name == Rules::particle && !g_onBack) return ParticlePass(d, t, s, n);
    if (name == Rules::sprite && !g_onBack && t == D3DPT_TRIANGLELIST && n == 2) {
        LanternPass(d, s);
        return false;  // still draw the original flame
    }
    if (name == Rules::sun) return SunPass(d, t, s, n);
    if (name == Rules::stud && !g_onBack && n == 2) return StudPass(d, t, s);
    if (name == Rules::bloom_cut) { g_bloomFrame = g_frame; d->GetPixelShaderConstantF(30, g_bloomTint, 1); return false; }
    if (name == Rules::meter) { if (g_query) g_meter[g_query] = kMeterScale * kMeterScale / (g_vs * g_vs); return false; }
    // Composition of a view: one big triangle, or in split screen one mesh per player, with the same shader.
    static IDirect3DPixelShader9 *composer;
    if (n > 2 && !g_onBack) return false;
    if ((g_posted && (n <= 2 || g_cur != composer)) || !Twin(g_bound[0])) return false;
    IDirect3DSurface9 *rt = nullptr, *bb = nullptr; d->GetRenderTarget(0, &rt); d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb);
    bool last = rt == bb; D3DSURFACE_DESC q{}, p{}; ((IDirect3DTexture9 *)g_bound[0])->GetLevelDesc(0, &q); if (bb) bb->GetDesc(&p);
    if (rt) rt->Release(); if (bb) bb->Release();
    if (!last || q.Width != p.Width) return false;
    if (!PostPass(d, t, s, n)) return false;
    g_posted = true; composer = g_cur;
    g_wet = {};
    g_probe.Clear();
    g_waterReady = false; g_smokeSun.Clear();  // the next view has its own scene
    return true;
}
static void FxToggled(Dev *d) {
    for (int i = 0; i < 16; i++) {
        Aniso(d, i);
        auto t = g_bound[i];
        if (t && (g_twins.count(t) || Ui::bound[i] || Ui::candidates.count(t))) Ui::Bind(d, i, t);
    }
}
static void FxHooks(Dev *d) {
    Hook(d, 42, H_EndScene, o_EndScene);
    Hook(d, 23, H_CreateTex, o_CreateTex); Hook(d, 65, H_SetTex, o_SetTex); Hook(d, 37, H_SetRT, o_SetRT); Hook(d, 39, H_SetDS, o_SetDS);
    Hook(d, 47, H_SetVP, o_SetVP); Hook(d, 48, H_GetVP, o_GetVP); Hook(d, 75, H_SetSc, o_SetSc); Hook(d, 81, H_DP, o_DP); Hook(d, 82, H_DIP, o_DIP); Hook(d, 43, H_Clear, o_Clear); Hook(d, 34, H_SR, o_SR); Hook(d, 69, H_SetSS, o_SetSS); Hook(d, 118, H_CreateQuery, o_CreateQuery);
}
