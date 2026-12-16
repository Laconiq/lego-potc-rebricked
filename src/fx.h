// Rendu remaster : textures jumelles (HDR 16 bits, ombres 4K) et passes supplementaires.
#pragma once
static const GUID kTwin = {0x6c65676f, 0x7274, 0x4d31, {1, 2, 3, 4, 5, 6, 7, 8}};
static const D3DFORMAT kINTZ = (D3DFORMAT)MAKEFOURCC('I', 'N', 'T', 'Z'), kNULL = (D3DFORMAT)MAKEFOURCC('N', 'U', 'L', 'L');
static const unsigned long long kSun = 0xadcb50f37115df66ull;
static const int kShadowScale = 4;
static bool g_inner, g_noTwin;
static int g_scale = 150;                        // resolution interne, en % (150 : 2560x1440 -> 3840x2160)
static UINT g_bbw, g_bbh;
static float g_vs = 1;                           // echelle du viewport pour la cible courante
static std::set<void *> g_twins;                 // filtre rapide, confirme par GetPrivateData
static IDirect3DBaseTexture9 *g_bound[16];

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
    Log("jumelle %ux%u fmt %u -> %ux%u fmt %u hr=%08lx", w, h, f, W, H, F, h2);
    if (SUCCEEDED(h2) && t) { (*out)->SetPrivateData(kTwin, t, sizeof(IUnknown *), D3DSPD_IUNKNOWN); t->Release(); g_twins.insert(*out); }
    return hr;
}
// Renvoie la jumelle (reference empruntee) ou nullptr.
static IDirect3DTexture9 *Twin(IDirect3DBaseTexture9 *t) {
    if (!t || !g_enabled || !g_twins.count(t)) return nullptr;
    IUnknown *u = nullptr; DWORD n = sizeof u;
    if (FAILED(t->GetPrivateData(kTwin, &u, &n)) || !u) { g_twins.erase(t); return nullptr; }
    u->Release();
    return static_cast<IDirect3DTexture9 *>(u);
}
static IDirect3DSurface9 *TwinSurf(IDirect3DSurface9 *s) {  // reference a liberer
    IDirect3DTexture9 *t = nullptr; IDirect3DSurface9 *r = nullptr;
    if (!s || !g_enabled || FAILED(s->GetContainer(__uuidof(IDirect3DTexture9), (void **)&t)) || !t) return nullptr;
    if (auto w = Twin(t)) {  // meme niveau de mip que la surface demandee
        DWORD lv = 0, n = t->GetLevelCount();
        for (DWORD i = 0; i < n && n > 1; i++) { IDirect3DSurface9 *q = nullptr; t->GetSurfaceLevel(i, &q); if (q) q->Release(); if (q == s) { lv = i; break; } }
        w->GetSurfaceLevel(lv, &r);
    }
    t->Release();
    return r;
}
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
    auto w = TwinSurf(s);
    HRESULT hr = o_SetRT(d, i, w ? w : s);
    if (i == 0) g_vs = ScaleOf(w ? w : s);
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
static HRESULT STDMETHODCALLTYPE H_GetVP(Dev *d, D3DVIEWPORT9 *v) {  // le jeu doit relire ce qu'il a ecrit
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

// Filtrage anisotrope 16x pour tout ce que le jeu filtre en lineaire avec mipmaps.
static HRESULT(STDMETHODCALLTYPE *o_SetSS)(Dev *, DWORD, D3DSAMPLERSTATETYPE, DWORD);
static DWORD g_min[16], g_mip[16];
static void Aniso(Dev *d, DWORD i) {
    bool on = g_enabled && g_min[i] == D3DTEXF_LINEAR && g_mip[i] >= D3DTEXF_POINT;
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

// ---------------------------------------------------------------- nos shaders (rechargeables a chaud)
static std::unordered_map<std::string, IUnknown *> g_fx;
static IUnknown *Fx(Dev *d, const char *name, const char *profile) {
    auto it = g_fx.find(name);
    if (it != g_fx.end()) return it->second;
    Blob src; IUnknown *r = nullptr;
    if (ReadAll(g_root + "shaders\\" + name + ".hlsl", src)) {
        Include inc; inc.base = nullptr; ID3DXBuffer *b = nullptr, *e = nullptr;
        HRESULT hr = o_Compile(src.data(), (UINT)src.size(), nullptr, &inc, "main", profile, 0, &b, &e, nullptr);
        if (SUCCEEDED(hr) && b) {
            if (profile[0] == 'v') d->CreateVertexShader((const DWORD *)b->GetBufferPointer(), (IDirect3DVertexShader9 **)&r);
            else o_CreatePS(d, (const DWORD *)b->GetBufferPointer(), (IDirect3DPixelShader9 **)&r);
            Log("shader %s ok (%lu octets)", name, b->GetBufferSize());
        } else Log("shader %s ERREUR: %s", name, e ? (const char *)e->GetBufferPointer() : "?");
        if (b) b->Release(); if (e) e->Release();
    }
    return g_fx[name] = r;
}
static IDirect3DPixelShader9 *PS(Dev *d, const char *n, const char *prof = "ps_3_0") { return (IDirect3DPixelShader9 *)Fx(d, n, prof); }

struct Target { IDirect3DTexture9 *t = nullptr; IDirect3DSurface9 *s = nullptr; };
static Target g_rt[4];
static IDirect3DStateBlock9 *g_sb;
static void FxRelease(bool shaders) {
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

// Passe du soleil : occlusion ambiante et ombres de contact, puis notre eclairage.
static bool SunPass(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {
    auto ao = PS(d, "ao"), blur = PS(d, "blur"), app = PS(d, "ao_apply"), sun = PS(d, "sun");
    if (!ao || !blur || !app || !sun) return false;
    g_inner = true;
    IDirect3DSurface9 *rt = nullptr; d->GetRenderTarget(0, &rt);
    D3DSURFACE_DESC q; rt->GetDesc(&q); UINT W = q.Width, H = q.Height, w = W * 100 / g_scale, h = H * 100 / g_scale;  // occlusion a la resolution de l'ecran
    float cam[4][4]; d->GetVertexShaderConstantF(9, cam[0], 4);
    float view[4][4]; d->GetVertexShaderConstantF(4, view[0], 4);
    static bool once; if (!once) { once = true; Log("proj c9=(%g,%g,%g,%g) c10=(%g,%g,%g,%g) c12=(%g) haut=(%g,%g,%g)", cam[0][0], cam[0][1], cam[0][2], cam[0][3], cam[1][0], cam[1][1], cam[1][2], cam[1][3], cam[3][0], view[1][0], view[1][1], view[1][2]); }
    Target A = RT(d, 0, w, h, D3DFMT_A16B16G16R16F), B = RT(d, 1, w, h, D3DFMT_A16B16G16R16F);
    Save(d);
    float c[4][4] = {{1.0f / w, 1.0f / h, (float)w, (float)h}, {cam[1][0], cam[1][1], cam[1][2], cam[1][3]}, {view[1][0], view[1][1], view[1][2], (float)(g_frame % 64)}, {cam[0][0], cam[0][3], cam[3][0], 0}};
    d->SetPixelShaderConstantF(216, c[0], 4);
    IDirect3DBaseTexture9 *depth = nullptr; d->GetTexture(0, &depth);
    PassState(d);
    IDirect3DSurface9 *ds = nullptr; d->GetDepthStencilSurface(&ds); o_SetDS(d, nullptr);
    o_SetRT(d, 0, A.s); Samp(d, 0, depth, D3DTEXF_POINT); o_SetPS(d, ao); Quad(d, w, h);
    for (int i = 0; i < 2; i++) {
        float dir[4] = {i ? 0.f : 1.f / w, i ? 1.f / h : 0.f, 0, 0}; d->SetPixelShaderConstantF(220, dir, 1);
        o_SetRT(d, 0, i ? A.s : B.s); Samp(d, 1, i ? B.t : A.t, D3DTEXF_POINT); o_SetPS(d, blur); Quad(d, w, h);
    }
    o_SetRT(d, 0, rt); Samp(d, 1, A.t, D3DTEXF_LINEAR); o_SetPS(d, app);
    d->SetRenderState(D3DRS_ALPHABLENDENABLE, 1); d->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_ZERO); d->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_SRCCOLOR); d->SetRenderState(D3DRS_COLORWRITEENABLE, 7);
    Quad(d, W, H);
    o_SetDS(d, ds);
    D3DVIEWPORT9 vp; g_sb->Apply(); d->GetViewport(&vp);
    d->SetPixelShaderConstantF(216, c[0], 4);
    Samp(d, 9, A.t, D3DTEXF_LINEAR);
    o_SetPS(d, sun); (o_DP ? o_DP : nullptr)(d, t, s, n);
    g_sb->Apply();
    if (depth) depth->Release(); if (ds) ds->Release(); rt->Release();
    g_inner = false;
    return true;
}
// Image finale, juste avant l'interface : etalonnage filmique puis anticrenelage.
static bool PostPass(Dev *d) {
    auto grade = PS(d, "grade"), aa = PS(d, "fxaa"), dn = PS(d, "down");
    if (!grade || !aa || !dn) return false;
    g_inner = true;
    IDirect3DSurface9 *rt = nullptr; d->GetRenderTarget(0, &rt);
    D3DSURFACE_DESC q; rt->GetDesc(&q); UINT bw = q.Width, bh = q.Height, w = Up(bw), h = Up(bh);
    Target T = RT(d, 3, w, h, D3DFMT_A16B16G16R16F);
    Target L = RT(d, 2, w, h, D3DFMT_A16B16G16R16F);
    Save(d);
    IDirect3DBaseTexture9 *scene = nullptr; d->GetTexture(0, &scene);
    float c[4] = {1.0f / w, 1.0f / h, (float)w, (float)h}; d->SetPixelShaderConstantF(216, c, 1);
    IDirect3DSurface9 *ds = nullptr; d->GetDepthStencilSurface(&ds); o_SetDS(d, nullptr);
    PassState(d);
    o_SetRT(d, 0, L.s); Samp(d, 0, scene, D3DTEXF_LINEAR); o_SetPS(d, grade); Quad(d, w, h);
    o_SetRT(d, 0, T.s); Samp(d, 0, L.t, D3DTEXF_LINEAR); o_SetPS(d, aa); Quad(d, w, h);
    float o[4] = {1.0f / bw, 1.0f / bh, (float)bw, (float)bh}; d->SetPixelShaderConstantF(217, o, 1);
    o_SetRT(d, 0, rt); Samp(d, 0, T.t, D3DTEXF_LINEAR); o_SetPS(d, dn); Quad(d, bw, bh);
    o_SetDS(d, ds); if (ds) ds->Release();
    g_sb->Apply(); if (scene) scene->Release(); rt->Release();
    g_inner = false;
    return true;
}
static bool g_posted;
static bool FxDraw(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {  // vrai si le dessin du jeu est remplace
    if (!g_enabled || g_inner || n > 2 || !g_cur) return false;
    auto h = g_hash.find(g_cur); if (h == g_hash.end()) return false;
    if (h->second == kSun) return SunPass(d, t, s, n);
    if (g_posted || !Twin(g_bound[0])) return false;
    IDirect3DSurface9 *rt = nullptr, *bb = nullptr; d->GetRenderTarget(0, &rt); d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb);
    bool last = rt == bb; D3DSURFACE_DESC q{}, p{}; ((IDirect3DTexture9 *)g_bound[0])->GetLevelDesc(0, &q); if (bb) bb->GetDesc(&p);
    if (rt) rt->Release(); if (bb) bb->Release();
    if (!last || q.Width != p.Width) return false;
    g_posted = PostPass(d);
    return g_posted;
}
static void FxToggled(Dev *d) {
    for (int i = 0; i < 16; i++) {
        Aniso(d, i);
        auto t = g_bound[i];
        if (t && (g_twins.count(t) || Ui::bound[i] || Ui::candidates.count(t))) Ui::Bind(d, i, t);
    }
}
static void FxHooks(Dev *d) {
    Hook(d, 23, H_CreateTex, o_CreateTex); Hook(d, 65, H_SetTex, o_SetTex); Hook(d, 37, H_SetRT, o_SetRT); Hook(d, 39, H_SetDS, o_SetDS);
    Hook(d, 47, H_SetVP, o_SetVP); Hook(d, 48, H_GetVP, o_GetVP); Hook(d, 75, H_SetSc, o_SetSc); Hook(d, 81, H_DP, o_DP); Hook(d, 34, H_SR, o_SR); Hook(d, 69, H_SetSS, o_SetSS);
}
