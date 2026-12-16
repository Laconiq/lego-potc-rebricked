// Rendu remaster : textures jumelles (HDR 16 bits, ombres 4K) et passes supplementaires.
#pragma once
static const GUID kTwin = {0x6c65676f, 0x7274, 0x4d31, {1, 2, 3, 4, 5, 6, 7, 8}};
static const D3DFORMAT kINTZ = (D3DFORMAT)MAKEFOURCC('I', 'N', 'T', 'Z'), kNULL = (D3DFORMAT)MAKEFOURCC('N', 'U', 'L', 'L');
static const unsigned long long kSun = 0xadcb50f37115df66ull;
static int kShadowScale = 4;                     // 1, 2 ou 4 (reglage "Definition des ombres")
static void OptConstants(Dev *);
static float SunRays();
static bool WaterOn();
static bool AnisoOn();
static bool BloomOn();
static bool g_inner, g_noTwin;
static int g_scale = 150;                        // resolution interne, en % (150 : 2560x1440 -> 3840x2160)
static UINT g_bbw, g_bbh;
static bool g_onBack = true;                     // le jeu dessine dans l'image finale
static float g_vs = 1;                           // echelle du viewport pour la cible courante
static std::set<void *> g_twins;                 // filtre rapide, confirme par GetPrivateData
static IDirect3DBaseTexture9 *g_bound[16];
static void *g_copy;                             // copie de l'image finale faite par le jeu pendant cette image : deja etalonnee, lue telle quelle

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
    if (!t || !g_enabled || t == g_copy || !g_twins.count(t)) return nullptr;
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

// ---------------------------------------------------------------- nos shaders (rechargeables a chaud)
static std::unordered_map<std::string, IUnknown *> g_fx;
static std::unordered_map<std::string, std::string> g_fxSrc;  // shaders generes : nom -> source (inclut un fichier de shaders\)
static IUnknown *Fx(Dev *d, const char *name, const char *profile) {
    auto it = g_fx.find(name);
    if (it != g_fx.end()) return it->second;
    Blob src; IUnknown *r = nullptr;
    auto gen = g_fxSrc.find(name);
    if (gen != g_fxSrc.end()) src.assign(gen->second.begin(), gen->second.end());
    if (!src.empty() || ReadAll(g_root + "shaders\\" + name + ".hlsl", src)) {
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
#include "particles.h"

struct Target { IDirect3DTexture9 *t = nullptr; IDirect3DSurface9 *s = nullptr; };
static Target g_rt[6 + 6];                       // 6..11 : niveaux du halo
static IDirect3DStateBlock9 *g_sb;
static void FxRelease(bool shaders) {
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

// Passe du soleil : occlusion ambiante et ombres de contact, puis notre eclairage.
static float g_sunDir[4], g_sunCol[4];
static bool SunPass(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {
    g_smokeSun.Capture(d);
    d->GetPixelShaderConstantF(180, g_sunDir, 1); d->GetPixelShaderConstantF(181, g_sunCol, 1);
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
    d->SetPixelShaderConstantF(216, c[0], 4); OptConstants(d);
    IDirect3DBaseTexture9 *depth = nullptr; d->GetTexture(0, &depth);
    PassState(d);
    IDirect3DSurface9 *ds = nullptr; d->GetDepthStencilSurface(&ds); o_SetDS(d, nullptr);
    Samp(d, 0, depth, D3DTEXF_POINT);
    // B est libre jusqu'au flou. Marcher a demi-resolution dans son coin haut gauche,
    // puis ranger les rayons dans l'alpha de A pour partager le filtre bilateral.
    float rays[4] = {};
    float power = SunRays();
    if (power > 0 && B.s && g_smokeSun.shadow && g_smokeSun.data[10][0] > 0 &&
        g_sunCol[0] > g_sunCol[2] * 0.72f) {
        if (auto ps = PS(d, "sunrays")) {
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
    Samp(d, 9, A.t, D3DTEXF_LINEAR);
    o_SetPS(d, sun); (o_DP ? o_DP : nullptr)(d, t, s, n);
    g_sb->Apply();
    if (depth) depth->Release(); if (ds) ds->Release(); rt->Release();
    g_inner = false;
    return true;
}
// Eau : le shader du jeu est reconnu par ses textures, puis remplace par water_core.hlsl, ou sea_core.hlsl en pleine mer (memes entrees).
static std::unordered_map<unsigned long long, std::string> g_water;  // empreinte -> nom de notre shader, genere pour elle
struct SeaTex { int a, b; };
static std::unordered_map<unsigned long long, SeaTex> g_sea;  // pleine mer : numeros de ses deux textures de vagues (b < 0 : sans condition)
static bool g_waterReady;
// Recensement : tout shader qui ressemble a de l'eau, remplace ou non. "eau" dans cmd.txt l'ecrit au journal et le remet a zero.
struct WaterSeen { unsigned draws, tris, done; DWORD blend; const char *why; };
static std::unordered_map<unsigned long long, WaterSeen> g_waterSeen;
static WaterSeen *WaterCount(Dev *d, UINT n) {
    if (g_waterSeen.empty() || g_inner || !g_cur) return nullptr;
    auto h = g_hash.find(g_cur); if (h == g_hash.end()) return nullptr;
    auto s = g_waterSeen.find(h->second); if (s == g_waterSeen.end()) return nullptr;
    s->second.draws++; s->second.tris += n; d->GetRenderState(D3DRS_ALPHABLENDENABLE, &s->second.blend);
    return &s->second;
}
static void WaterReport() {
    for (auto &s : g_waterSeen) if (s.second.draws) {
        Log("eau vue %s dessins=%u tris=%u remplaces=%u melange=%u %s", Hex(s.first).c_str(), s.second.draws, s.second.tris, s.second.done, (unsigned)s.second.blend, s.second.why ? s.second.why : "");
        s.second = {};
    }
    Log("eau lumiere %.2f %.2f %.2f direction %.2f %.2f %.2f", g_sunCol[0], g_sunCol[1], g_sunCol[2], g_sunDir[0], g_sunDir[1], g_sunDir[2]);
    Log("eau fin");
}
static bool Has(const char *p, size_t n, const char *w) { size_t k = strlen(w); for (size_t i = 0; i + k <= n; i++) if (!memcmp(p + i, w, k)) return true; return false; }
// Registres (table des constantes) et entrees (dcl) d'un shader du jeu, sous forme de #define.
static std::string WaterLayout(const DWORD *code, size_t n) {
    std::string s; size_t words = n / 4;
    for (size_t i = 1; i < words;) {
        DWORD t = code[i], op = t & 0xffff;
        if (op == 0xfffe) {
            size_t len = (t >> 16) & 0x7fff;
            if (len > 8 && i + 1 + len <= words && code[i + 1] == MAKEFOURCC('C', 'T', 'A', 'B')) {
                auto base = (const BYTE *)&code[i + 2]; size_t size = (len - 1) * 4; auto head = (const DWORD *)base;
                for (DWORD k = 0; k < head[3] && head[4] + (k + 1) * 20 <= size; k++) {
                    auto c = base + head[4] + k * 20; DWORD nm = *(const DWORD *)c; WORD set = *(const WORD *)(c + 4), reg = *(const WORD *)(c + 6);
                    if (nm < size && (set == 2 || set == 3)) s += "#define R_" + std::string((const char *)base + nm) + (set == 3 ? " s" : " c") + std::to_string(reg) + "\n";
                }
            }
            i += 1 + len; continue;
        }
        if (op == 0xffff) break;
        if (op == 31 && i + 2 < words && ((code[i + 2] >> 28) & 7) == 1) {  // dcl d'une entree
            DWORD use = code[i + 1] & 31; auto ix = std::to_string((code[i + 1] >> 16) & 15);
            if (use == D3DDECLUSAGE_TEXCOORD) s += "#define IN_TEXCOORD" + ix + "\n"; else if (use == D3DDECLUSAGE_COLOR) s += "#define IN_COLOR" + ix + "\n";
        }
        i += 1 + ((t >> 24) & 15);
    }
    return s;
}
static void WaterDetect(const DWORD *code, unsigned long long h) {
    auto p = (const char *)code; size_t n = CodeSize(code);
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
    if (!Has(p, n, "vtfNormal_sampler") && !(Has(p, n, "surface2_sampler") && Has(p, n, "layer1_sampler"))) return;
    std::string s = WaterLayout(code, n);
    for (auto need : {"R_fs_specular_params ", "R_fs_surface_params ", "R_fs_refraction_color ", "R_fs_envRotation0 ", "R_fs_exposure ", "R_surface_sampler "})
        if (s.find(need) == std::string::npos) { Log("eau %s non remplacee : pas de %s", Hex(h).c_str(), need); return; }
    auto name = "water@" + Hex(h);
    g_fxSrc[name] = s + "#include \"water_core.hlsl\"\n"; g_water[h] = name; Log("eau %s reconnue", Hex(h).c_str());
}
template <class F> static bool WaterPass(Dev *d, F draw) {
    if (!g_enabled || !WaterOn() || g_inner || g_water.empty() || !g_cur) return false;
    auto h = g_hash.find(g_cur); if (h == g_hash.end()) return false;
    auto k = g_water.find(h->second); if (k == g_water.end()) return false;
    auto sea = g_sea.find(h->second);
    // Les rochers mouilles partagent ce shader : seule la mer fait glisser deux fois la meme texture de vagues.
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
            auto why = !dt ? "profondeur illisible" : q.Format != D3DFMT_A16B16G16R16F ? "cible non HDR" : "cible d'une autre taille";
            static std::unordered_map<unsigned long long, const char *> told;
            if (told[h->second] != why) { told[h->second] = why; Log("eau %s gardee d'origine : %s (%ux%u)", Hex(h->second).c_str(), why, q.Width, q.Height); }
            s->second.why = why;
        }
    }
    if (ok) {
        g_inner = true;
        UINT w = q.Width, hh = q.Height;
        float cam[4][4], view[4][4]; d->GetVertexShaderConstantF(9, cam[0], 4); d->GetVertexShaderConstantF(4, view[0], 4);
        float c[8][4] = {{1.0f / w, 1.0f / hh, (float)w, (float)hh}, {cam[1][0], cam[1][1], cam[1][2], cam[1][3]}, {view[1][0], view[1][1], view[1][2], (GetTickCount() % 3600000) / 1000.0f},
                         {cam[0][0], cam[0][3], cam[3][0], 0}, {view[0][0], view[0][1], view[0][2], view[3][0]}, {view[2][0], view[2][1], view[2][2], view[3][1]},
                         {g_sunDir[0], g_sunDir[1], g_sunDir[2], view[3][2]}, {g_sunCol[0], g_sunCol[1], g_sunCol[2], 0}};
        if (sea == g_sea.end()) {
        Target S = RT(d, 4, w, hh, D3DFMT_A16B16G16R16F), Z = RT(d, 5, w, hh, D3DFMT_R32F);
        if (!g_waterReady) {  // une fois par image : copie de la scene et de la profondeur
            g_waterReady = true;
            o_SR(d, rt, nullptr, S.s, nullptr, D3DTEXF_NONE);
            Save(d); PassState(d);
            d->SetPixelShaderConstantF(216, c[0], 8);
            o_SetDS(d, nullptr); o_SetRT(d, 0, Z.s); Samp(d, 0, dt, D3DTEXF_POINT); o_SetPS(d, lin); Quad(d, w, hh);
            o_SetRT(d, 0, rt); o_SetDS(d, ds); g_sb->Apply();
        }
        const D3DSAMPLERSTATETYPE ss[] = {D3DSAMP_MINFILTER, D3DSAMP_MAGFILTER, D3DSAMP_MIPFILTER, D3DSAMP_ADDRESSU, D3DSAMP_ADDRESSV, D3DSAMP_SRGBTEXTURE};
        DWORD old[2][6]; float oc[16][4]; d->GetPixelShaderConstantF(208, oc[0], 16);
        IDirect3DBaseTexture9 *ot[2] = {};
        for (int i = 0; i < 2; i++) { d->GetTexture(14 + i, &ot[i]); for (int j = 0; j < 6; j++) d->GetSamplerState(14 + i, ss[j], &old[i][j]); }
        Samp(d, 14, S.t, D3DTEXF_LINEAR); Samp(d, 15, Z.t, D3DTEXF_POINT);
        d->SetPixelShaderConstantF(216, c[0], 8); OptConstants(d);
        o_SetPS(d, ps); draw(); o_SetPS(d, Pick(g_cur));
        d->SetPixelShaderConstantF(208, oc[0], 16);
        for (int i = 0; i < 2; i++) { o_SetTex(d, 14 + i, ot[i]); if (ot[i]) ot[i]->Release(); for (int j = 0; j < 6; j++) d->SetSamplerState(14 + i, ss[j], old[i][j]); }
        } else {  // surface opaque : ni copie de la scene ni profondeur
            float oc[16][4]; d->GetPixelShaderConstantF(208, oc[0], 16);
            d->SetPixelShaderConstantF(216, c[0], 8); OptConstants(d);
            o_SetPS(d, ps); draw(); o_SetPS(d, Pick(g_cur));
            d->SetPixelShaderConstantF(208, oc[0], 16);
        }
        g_inner = false;
    }
    if (dt) dt->Release(); if (ds) ds->Release(); if (rt) rt->Release();
    return ok;
}
// Halo lumineux. Le jeu fait le sien en 256 x 256, avant les flammes et les particules, et beaucoup de niveaux le coupent ; en
// remaster son extraction rend du noir (ps_c096e9990c669669.hlsl) et le notre part de l'image finale en HDR : pyramide de 6
// reductions de moitie, puis remontee. Seul ce qui depasse le blanc rayonne : il tourne dans tous les niveaux, tant que le
// reglage "Halos lumineux" du jeu est a Oui, avec la teinte que le niveau donne au sien s'il en a un.
static const unsigned long long kBloomCut = 0xc096e9990c669669ull;
static const int kBloomLevels = 6;
static unsigned g_bloomFrame = ~0u;                 // derniere image ou le jeu a extrait son halo
static float g_bloomTint[4] = {1, 1, 1, 1};         // teinte que le niveau donne a son halo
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
// Image finale, juste avant l'interface : halo, etalonnage filmique puis anticrenelage. En ecran partage, une fois par vue, dans sa zone.
static bool PostPass(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {
    auto grade = PS(d, "grade"), aa = PS(d, "fxaa"), dn = PS(d, "down");
    if (!grade || !aa || !dn) return false;
    g_inner = true;
    IDirect3DSurface9 *rt = nullptr; d->GetRenderTarget(0, &rt);
    D3DSURFACE_DESC q; rt->GetDesc(&q); UINT bw = q.Width, bh = q.Height, w = Up(bw), h = Up(bh);
    Target T = RT(d, 3, w, h, D3DFMT_A16B16G16R16F);
    Target L = RT(d, 2, w, h, D3DFMT_A16B16G16R16F);
    Save(d);
    IDirect3DBaseTexture9 *scene = nullptr; d->GetTexture(0, &scene);
    float c[4] = {1.0f / w, 1.0f / h, (float)w, (float)h}; d->SetPixelShaderConstantF(216, c, 1); OptConstants(d);
    IDirect3DSurface9 *ds = nullptr; d->GetDepthStencilSurface(&ds); o_SetDS(d, nullptr);
    PassState(d);
    auto bloom = BloomPass(d, scene, w, h);
    float k[4] = {bloom ? 1.f : 0.f, 0, 0, 0}; d->SetPixelShaderConstantF(223, k, 1);
    o_SetRT(d, 0, L.s); Samp(d, 0, scene, D3DTEXF_LINEAR); Samp(d, 1, bloom, D3DTEXF_LINEAR); o_SetPS(d, grade); Quad(d, w, h);
    o_SetRT(d, 0, T.s); Samp(d, 0, L.t, D3DTEXF_LINEAR); o_SetPS(d, aa); Quad(d, w, h);
    float o[4] = {1.0f / bw, 1.0f / bh, (float)bw, (float)bh}; d->SetPixelShaderConstantF(217, o, 1);
    o_SetRT(d, 0, rt);
    if (n <= 2) { Samp(d, 0, T.t, D3DTEXF_LINEAR); o_SetPS(d, dn); Quad(d, bw, bh); o_SetDS(d, ds); }
    else {  // maillage du jeu : la moitie d'ecran de cette vue
        o_SetDS(d, ds); g_sb->Apply();
        d->SetPixelShaderConstantF(217, o, 1); OptConstants(d); Samp(d, 0, T.t, D3DTEXF_LINEAR); o_SetPS(d, dn); o_DP(d, t, s, n);
    }
    if (ds) ds->Release();
    g_sb->Apply(); if (scene) scene->Release(); rt->Release();
    g_inner = false;
    return true;
}
// Exposition automatique : le jeu compte, par une requete d'occlusion, les pixels lumineux d'un carre de 256 x 256 au centre de
// l'image. Le carre grandit avec la resolution interne : sans correction, l'image s'assombrit quand elle monte. L'etalonnage du
// mod est regle a 150 % : on ramene donc toujours le compte a cette echelle.
static const unsigned long long kMeter = 0xdf774eb6986346f0ull;
static const float kMeterScale = 1.5f;
static IDirect3DQuery9 *g_query;                                  // requete en cours
static std::unordered_map<IDirect3DQuery9 *, float> g_meter;      // requetes d'exposition -> facteur du compte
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

static bool g_posted;
static bool FxDraw(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {  // vrai si le dessin du jeu est remplace
    if (!g_enabled || g_inner || !g_cur) return false;
    auto h = g_hash.find(g_cur); if (h == g_hash.end()) return false;
    if (h->second == 0x203e4808fb4e70dfull && !g_onBack) return ParticlePass(d, t, s, n);
    if (h->second == kSun) return SunPass(d, t, s, n);
    if (h->second == kBloomCut) { g_bloomFrame = g_frame; d->GetPixelShaderConstantF(30, g_bloomTint, 1); return false; }
    if (h->second == kMeter) { if (g_query) g_meter[g_query] = kMeterScale * kMeterScale / (g_vs * g_vs); return false; }
    // Composition d'une vue : un grand triangle, ou en ecran partage un maillage par joueur, avec le meme shader.
    static IDirect3DPixelShader9 *composer;
    if (n > 2 && !g_onBack) return false;
    if ((g_posted && (n <= 2 || g_cur != composer)) || !Twin(g_bound[0])) return false;
    IDirect3DSurface9 *rt = nullptr, *bb = nullptr; d->GetRenderTarget(0, &rt); d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb);
    bool last = rt == bb; D3DSURFACE_DESC q{}, p{}; ((IDirect3DTexture9 *)g_bound[0])->GetLevelDesc(0, &q); if (bb) bb->GetDesc(&p);
    if (rt) rt->Release(); if (bb) bb->Release();
    if (!last || q.Width != p.Width) return false;
    if (!PostPass(d, t, s, n)) return false;
    g_posted = true; composer = g_cur;
    g_waterReady = false; g_smokeSun.Clear();  // la vue suivante a sa propre scene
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
    Hook(d, 23, H_CreateTex, o_CreateTex); Hook(d, 65, H_SetTex, o_SetTex); Hook(d, 37, H_SetRT, o_SetRT); Hook(d, 39, H_SetDS, o_SetDS);
    Hook(d, 47, H_SetVP, o_SetVP); Hook(d, 48, H_GetVP, o_GetVP); Hook(d, 75, H_SetSc, o_SetSc); Hook(d, 81, H_DP, o_DP); Hook(d, 82, H_DIP, o_DIP); Hook(d, 43, H_Clear, o_Clear); Hook(d, 34, H_SR, o_SR); Hook(d, 69, H_SetSS, o_SetSS); Hook(d, 118, H_CreateQuery, o_CreateQuery);
}
