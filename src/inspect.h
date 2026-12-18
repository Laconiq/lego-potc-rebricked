// Development inspector: which draw covers a pixel, with its shaders, textures and print key. Absent from the release build.
// "pick" in cmd.txt (under the mouse, or the screen center when the mouse is outside the window), "pick <x> <y>" (0..1),
// "pick tint" highlights the picked draw, "pick off" clears. With [dev] inspect=1, F8 picks; F8 again without moving tints.
//
// For one frame, each draw to the image is drawn a second time through a one-pixel scissor, without writing anything,
// inside an occlusion query: the draws that count a pixel cover it, and the last of them is the visible one. That frame is
// also traced (trace.txt), so "#n" is the same number in both.
#pragma once
#ifndef RELEASE
#pragma comment(lib, "gdi32")
namespace Inspect {
struct Rec {
    int index; char kind[5]; UINT prims, verts, start; INT base;
    IDirect3DQuery9 *at, *corner; bool whole;  // whole: also covers the corner of the image
    UINT w, h; D3DFORMAT format; int targets; bool back; DWORD blend;
    IDirect3DPixelShader9 *ps; IDirect3DVertexShader9 *vs; bool ours;
    IDirect3DBaseTexture9 *tex[16]; bool hd[16];
    std::string print;
};
static std::vector<Rec> recs;
static float fx = .5f, fy = .5f;       // picked point, as fractions of the image
static bool want, armed, tinted;
static int key; static POINT lastAt = {-1, -1};
static struct { bool valid; unsigned long long ps; void *tex0; UINT prims, verts, start; INT base; char kind[5]; } mark;
static std::string text;               // what the panel shows
static IDirect3DTexture9 *panel; static UINT panelW, panelH; static bool stale;
static IDirect3DStateBlock9 *sb;

static unsigned long long CodeHash(IUnknown *shader, bool vertex) {
    if (!shader) return 0;
    auto known = g_hash.find(shader);
    if (known != g_hash.end()) return known->second;
    UINT n = 0; std::vector<DWORD> code;
    if (vertex) { auto s = (IDirect3DVertexShader9 *)shader; if (FAILED(s->GetFunction(nullptr, &n)) || !n) return 0; code.resize((n + 3) / 4); s->GetFunction(code.data(), &n); }
    else { auto s = (IDirect3DPixelShader9 *)shader; if (FAILED(s->GetFunction(nullptr, &n)) || !n) return 0; code.resize((n + 3) / 4); s->GetFunction(code.data(), &n); }
    return Hash(code.data(), CodeSize(code.data()));
}
// Samplers a pixel shader declares: the game leaves old textures bound on the stages it does not read.
static unsigned Samplers(IDirect3DPixelShader9 *ps) {
    UINT n = 0; if (!ps || FAILED(ps->GetFunction(nullptr, &n)) || n < 8) return 0xffff;
    std::vector<DWORD> c((n + 3) / 4); ps->GetFunction(c.data(), &n);
    if ((c[0] & 0xffff) < 0x0200) return 0xffff;
    unsigned used = 0;
    for (size_t i = 1; i < c.size() && c[i] != 0x0000ffff;) {
        if ((c[i] & 0xffff) == 0xfffe) { i += 1 + ((c[i] >> 16) & 0x7fff); continue; }
        size_t len = (c[i] >> 24) & 0xf;
        if ((c[i] & 0xffff) == 31 && len == 2 && i + 2 < c.size()) {  // dcl
            DWORD r = c[i + 2]; if ((((r >> 28) & 7) | ((r >> 8) & 0x18)) == 10) used |= 1u << (r & 15);
        }
        i += 1 + len;
    }
    return used;
}
static const char *FormatName(D3DFORMAT f) {
    static char b[16];
    switch ((DWORD)f) {
    case D3DFMT_DXT1: return "DXT1"; case D3DFMT_DXT3: return "DXT3"; case D3DFMT_DXT5: return "DXT5";
    case D3DFMT_A8R8G8B8: return "ARGB8"; case D3DFMT_X8R8G8B8: return "XRGB8"; case D3DFMT_A16B16G16R16F: return "RGBA16F";
    case D3DFMT_R32F: return "R32F"; case D3DFMT_L8: return "L8"; case D3DFMT_A8: return "A8"; case D3DFMT_A8L8: return "A8L8";
    }
    if (f == kINTZ) return "INTZ"; if (f == kNULL) return "NULL";
    sprintf(b, "fmt%u", (unsigned)f); return b;
}
static std::string Describe(IDirect3DBaseTexture9 *b, bool hd) {
    char r[320]; IDirect3DTexture9 *t = nullptr;
    if (FAILED(b->QueryInterface(__uuidof(IDirect3DTexture9), (void **)&t)) || !t) return "cube map";
    D3DSURFACE_DESC q{}; t->GetLevelDesc(0, &q);
    std::string name;
    if (q.Usage & (D3DUSAGE_RENDERTARGET | D3DUSAGE_DEPTHSTENCIL)) name = "render target";
    else if ((q.Format == D3DFMT_DXT1 || q.Format == D3DFMT_DXT5) && q.Width <= 2048 && q.Height <= 2048) {
        char sha[65] = "";
        if (Ui::Fingerprint(t, q, sha)) {
            name = "sha " + std::string(sha, 16) + " not in the pack";
            auto group = Ui::files.find(Ui::Shape(q.Width, q.Height, q.Format));
            if (group != Ui::files.end()) { auto file = group->second.find(sha); if (file != group->second.end()) name = "sha " + std::string(sha, 16) + " pack: " + file->second; }
        }
    }
    sprintf(r, "%ux%u %s %s%s", q.Width, q.Height, FormatName(q.Format), name.c_str(), hd ? " [HD shown]" : "");
    t->Release();
    return r;
}
static IDirect3DQuery9 *Count(Dev *d, LONG x, LONG y, const RECT *clip) {
    if (clip && (x < clip->left || x >= clip->right || y < clip->top || y >= clip->bottom)) return nullptr;
    IDirect3DQuery9 *q = nullptr;
    if (FAILED(d->CreateQuery(D3DQUERYTYPE_OCCLUSION, &q)) || !q || !o_Issue) { if (q) q->Release(); return nullptr; }
    RECT one = {x, y, x + 1, y + 1}; o_SetSc(d, &one);
    return q;
}
template <class F> static void Probe(Dev *d, const char *kind, UINT prims, INT base, UINT verts, UINT start, F again) {
    if (g_query) return;  // the game is counting pixels itself (exposure meter): one occlusion query at a time
    IDirect3DSurface9 *rt = nullptr, *bb = nullptr;
    if (FAILED(d->GetRenderTarget(0, &rt)) || !rt) return;
    D3DSURFACE_DESC q; rt->GetDesc(&q);
    D3DSURFACE_DESC back{}; if (SUCCEEDED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb)) && bb) { bb->GetDesc(&back); bb->Release(); }
    rt->Release();
    // The image and its internal copies only: shadow maps and reflections have another size.
    if (!((q.Width == back.Width && q.Height == back.Height) || (q.Width == Up(back.Width) && q.Height == Up(back.Height)))) return;
    Rec r{}; r.index = g_draw - 1; strncpy(r.kind, kind, 4); r.prims = prims; r.base = base; r.verts = verts; r.start = start;
    r.w = q.Width; r.h = q.Height; r.format = q.Format; r.back = rt == bb;
    for (int i = 0; i < 4; i++) { IDirect3DSurface9 *s = nullptr; if (SUCCEEDED(d->GetRenderTarget(i, &s)) && s) { r.targets++; s->Release(); } }
    d->GetRenderState(D3DRS_ALPHABLENDENABLE, &r.blend);
    r.ps = g_cur; if (r.ps) r.ps->AddRef();
    d->GetVertexShader(&r.vs);
    { std::lock_guard<std::recursive_mutex> l(g_mx); r.ours = g_enabled && g_cur && g_ps.count(g_cur); }
    for (int i = 0; i < 16; i++) { r.tex[i] = g_bound[i]; if (r.tex[i]) r.tex[i]->AddRef(); r.hd[i] = Ui::bound[i] != nullptr; }
    r.print = print;

    static const D3DRENDERSTATETYPE kStates[] = {D3DRS_COLORWRITEENABLE, D3DRS_COLORWRITEENABLE1, D3DRS_COLORWRITEENABLE2, D3DRS_COLORWRITEENABLE3,
        D3DRS_ZWRITEENABLE, D3DRS_SCISSORTESTENABLE, D3DRS_STENCILFAIL, D3DRS_STENCILZFAIL, D3DRS_STENCILPASS,
        D3DRS_CCW_STENCILFAIL, D3DRS_CCW_STENCILZFAIL, D3DRS_CCW_STENCILPASS, D3DRS_ZFUNC};
    static const DWORD kProbe[] = {0, 0, 0, 0, 0, 1, D3DSTENCILOP_KEEP, D3DSTENCILOP_KEEP, D3DSTENCILOP_KEEP, D3DSTENCILOP_KEEP, D3DSTENCILOP_KEEP, D3DSTENCILOP_KEEP};
    DWORD old[13]; RECT clip;
    for (int i = 0; i < 13; i++) d->GetRenderState(kStates[i], &old[i]);
    d->GetScissorRect(&clip);
    for (int i = 0; i < 12; i++) d->SetRenderState(kStates[i], kProbe[i]);
    // The game's draw just wrote its depth: "less" would reject the same surface drawn again.
    d->SetRenderState(D3DRS_ZFUNC, old[12] == D3DCMP_LESS ? D3DCMP_LESSEQUAL : old[12] == D3DCMP_GREATER ? D3DCMP_GREATEREQUAL : old[12]);
    const RECT *within = old[5] ? &clip : nullptr;
    LONG x = min((LONG)q.Width - 1, (LONG)(fx * q.Width)), y = min((LONG)q.Height - 1, (LONG)(fy * q.Height));
    if ((r.at = Count(d, x, y, within))) { o_Issue(r.at, D3DISSUE_BEGIN); again(); o_Issue(r.at, D3DISSUE_END); }
    // A pass over the whole image also covers its corner; a HUD panel or a small object does not.
    if (r.at && prims <= 2 && (r.corner = Count(d, 2, 2, within))) { o_Issue(r.corner, D3DISSUE_BEGIN); again(); o_Issue(r.corner, D3DISSUE_END); }
    o_SetSc(d, &clip);
    for (int i = 0; i < 13; i++) d->SetRenderState(kStates[i], old[i]);
    recs.push_back(r);
}
static bool Marked(const char *kind, UINT prims, INT base, UINT verts, UINT start) {
    if (!mark.valid || mark.prims != prims || mark.base != base || mark.verts != verts || mark.start != start || strcmp(mark.kind, kind) || mark.tex0 != g_bound[0]) return false;
    auto h = g_hash.find(g_cur);
    return (h == g_hash.end() ? 0 : h->second) == mark.ps;
}
// The picked draw again, in pulsing pink over what it drew. Only the first target: the others hold normals and depth.
template <class F> static void Paint(Dev *d, F again) {
    IDirect3DVertexShader9 *vs = nullptr; d->GetVertexShader(&vs);
    IDirect3DPixelShader9 *flat = nullptr;
    if (vs) {
        UINT n = 0; std::vector<DWORD> code; if (SUCCEEDED(vs->GetFunction(nullptr, &n)) && n >= 4) { code.resize((n + 3) / 4); vs->GetFunction(code.data(), &n); }
        bool three = !code.empty() && (code[0] & 0xffff) >= 0x0300;
        g_fxSrc["inspect_tint"] = g_fxSrc["inspect_tint2"] = "float4 main() : COLOR { return float4(1, .1, .7, 1); }";
        flat = PS(d, three ? "inspect_tint" : "inspect_tint2", three ? "ps_3_0" : "ps_2_0");
        vs->Release();
        if (!flat) return;
    }
    static const D3DRENDERSTATETYPE kStates[] = {D3DRS_COLORWRITEENABLE, D3DRS_COLORWRITEENABLE1, D3DRS_COLORWRITEENABLE2, D3DRS_COLORWRITEENABLE3,
        D3DRS_ZWRITEENABLE, D3DRS_ALPHABLENDENABLE, D3DRS_SRCBLEND, D3DRS_DESTBLEND, D3DRS_SEPARATEALPHABLENDENABLE, D3DRS_BLENDOP, D3DRS_BLENDFACTOR,
        D3DRS_TEXTUREFACTOR, D3DRS_ZFUNC};
    int level = 0x50 + (int)(0x60 * (.5f + .5f * sinf(GetTickCount() * .008f)));
    const DWORD paint[] = {7, 0, 0, 0, 0, 1, D3DBLEND_BLENDFACTOR, D3DBLEND_INVBLENDFACTOR, 0, D3DBLENDOP_ADD, (DWORD)(level * 0x01010101), 0xffff1ab3};
    DWORD old[13]; for (int i = 0; i < 13; i++) d->GetRenderState(kStates[i], &old[i]);
    for (int i = 0; i < 12; i++) d->SetRenderState(kStates[i], paint[i]);
    d->SetRenderState(D3DRS_ZFUNC, old[12] == D3DCMP_LESS ? D3DCMP_LESSEQUAL : old[12] == D3DCMP_GREATER ? D3DCMP_GREATEREQUAL : old[12]);
    DWORD stage[4]; const D3DTEXTURESTAGESTATETYPE kStage[] = {D3DTSS_COLOROP, D3DTSS_COLORARG1, D3DTSS_ALPHAOP, D3DTSS_ALPHAARG1};
    IDirect3DPixelShader9 *was = nullptr; d->GetPixelShader(&was);
    if (!flat) {  // fixed pipeline: the HUD's textured quads
        for (int i = 0; i < 4; i++) d->GetTextureStageState(0, kStage[i], &stage[i]);
        d->SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1); d->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_TFACTOR);
        d->SetTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_SELECTARG1); d->SetTextureStageState(0, D3DTSS_ALPHAARG1, D3DTA_TFACTOR);
    }
    o_SetPS(d, flat);
    again();
    o_SetPS(d, was); if (was) was->Release();
    if (!flat) for (int i = 0; i < 4; i++) d->SetTextureStageState(0, kStage[i], stage[i]);
    for (int i = 0; i < 13; i++) d->SetRenderState(kStates[i], old[i]);
}
template <class F> static void Drawn(Dev *d, const char *kind, UINT prims, INT base, UINT verts, UINT start, F again) {
    seen = true;
    if (armed) Probe(d, kind, prims, base, verts, start, again);
    else if (tinted && Marked(kind, prims, base, verts, start)) Paint(d, again);
}

static std::string Line(const Rec &r) {
    char b[200];
    sprintf(b, "#%d %s %u prims, target %ux%u %s%s%s", r.index, r.kind, r.prims, r.w, r.h, FormatName(r.format),
            r.targets > 1 ? (" x" + std::to_string(r.targets)).c_str() : "", r.back ? " (final image)" : "");
    return b;
}
static void Resolve(Dev *d) {  // the probed frame is drawn: read the counts
    armed = false;
    std::vector<const Rec *> hits; const Rec *top = nullptr;
    DWORD until = GetTickCount() + 2000;
    for (auto &r : recs) {
        DWORD n = 0, c = 0;
        if (r.at) { while (o_GetData(r.at, &n, sizeof n, D3DGETDATA_FLUSH) == S_FALSE && GetTickCount() < until) Sleep(0); r.at->Release(); }
        if (r.corner) { while (o_GetData(r.corner, &c, sizeof c, D3DGETDATA_FLUSH) == S_FALSE && GetTickCount() < until) Sleep(0); r.corner->Release(); }
        if (!n) continue;
        r.whole = c != 0;
        hits.push_back(&r);
        if (!c) top = &r;  // the last draw that covers the point without covering the whole image
    }
    char b[400];
    sprintf(b, "pick at %.3f %.3f: %u draws probed, %u cover the point", fx, fy, (unsigned)recs.size(), (unsigned)hits.size());
    Log("%s", b);
    for (auto r : hits) Log("  %s ps=%s%s%s", Line(*r).c_str(), Hex(CodeHash(r->ps, false)).c_str(), r->whole ? " whole image" : "", r == top ? "  <- picked" : "");
    text = b;
    mark.valid = false;
    if (top) {
        auto ps = CodeHash(top->ps, false), vs = CodeHash(top->vs, true);
        Rules::Rule rule;
        bool file = Rules::Get(Rules::kReplace, ps, rule);
        std::vector<std::string> lines = {Line(*top) + (top->blend ? ", blended" : "")};
        lines.push_back("ps " + (top->ps ? Hex(ps) : std::string("none")) + (g_enabled && g_water.count(ps) ? "  drawn by our water shader" : !top->ours ? "  original" :
                        file ? "  replaced by " + std::string(rule.shader) + ".hlsl (effects.def)" : "  remaster variant (.post.hlsl)"));
        Rules::Rule known;
        if (Rules::Get(Rules::kName, ps, known)) lines.back() += std::string("  named ") + known.shader;
        lines.push_back("vs " + (top->vs ? Hex(vs) : std::string("none (fixed pipeline)")));
        auto textures = [&](const Rec &r) {
            unsigned used = Samplers(r.ps);
            for (int i = 0; i < 16; i++) if (r.tex[i] && (used >> i & 1)) lines.push_back("  s" + std::to_string(i) + " " + Describe(r.tex[i], r.hd[i]));
        };
        textures(*top);
        if (!strcmp(top->kind, "DIP")) {
            sprintf(b, "print key %d %u %u", top->base, top->verts, top->prims);
            std::string row = b;
            auto group = Animals::pieces.find(Animals::Id(top->base, top->verts, top->prims));
            if (top->base >= 0 && top->base < 65536 && group != Animals::pieces.end()) {
                row += ": index rows";
                for (auto &p : group->second) row += " " + p.art->name;
            } else row += ": no index row";
            for (auto r : hits) if (r->base == top->base && r->verts == top->verts && r->prims == top->prims && !r->print.empty()) { row += ", print " + r->print + " applied in #" + std::to_string(r->index); break; }
            lines.push_back(row);
        }
        int others = 0;  // earlier passes of the same object, what lies behind it, then the passes over the whole image
        for (auto r = hits.rbegin(); r != hits.rend(); ++r)
            if (*r != top && !(*r)->whole && others++ < 5) {
                // Same vertices drawn earlier: another pass of the picked object (pre-pass, depth), with its own textures.
                bool same = (*r)->base == top->base && (*r)->verts == top->verts && (*r)->prims == top->prims && (*r)->start == top->start;
                sprintf(b, "%s: #%d %s %u prims ps %s", same ? "earlier pass" : "behind it", (*r)->index, (*r)->kind, (*r)->prims, Hex(CodeHash((*r)->ps, false)).c_str());
                lines.push_back(b);
                if (same) textures(**r);
            }
        for (auto &l : lines) { Log("  %s", l.c_str()); text += "\n" + l; }
        mark.valid = true; mark.ps = ps; mark.tex0 = top->tex[0]; mark.prims = top->prims; mark.verts = top->verts; mark.start = top->start; mark.base = top->base;
        strcpy(mark.kind, top->kind);
    } else text += "\nnothing but whole-image passes here";
    Log("pick done");
    for (auto &r : recs) { if (r.ps) r.ps->Release(); if (r.vs) r.vs->Release(); for (auto t : r.tex) if (t) t->Release(); }
    recs.clear(); stale = true;
}

// The panel: text drawn by Windows into a bitmap, shown as one textured quad on the final image.
static void Bake(Dev *d, float scale) {
    stale = false;
    if (panel) { panel->Release(); panel = nullptr; }
    if (text.empty()) return;
    HDC dc = CreateCompatibleDC(nullptr);
    HFONT font = CreateFontA(-(int)(15 * scale + .5f), 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, ANTIALIASED_QUALITY, FIXED_PITCH, "Consolas");
    HGDIOBJ oldFont = SelectObject(dc, font);
    RECT r = {0, 0, 0, 0}; DrawTextA(dc, text.c_str(), -1, &r, DT_CALCRECT | DT_NOPREFIX);
    int pad = (int)(8 * scale); panelW = r.right + 2 * pad; panelH = r.bottom + 2 * pad;
    BITMAPINFO bi{}; bi.bmiHeader = {sizeof(BITMAPINFOHEADER), (LONG)panelW, -(LONG)panelH, 1, 32, BI_RGB};
    void *bits = nullptr; HBITMAP bmp = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (bmp && bits) {
        HGDIOBJ oldBmp = SelectObject(dc, bmp);
        memset(bits, 0, panelW * panelH * 4);
        SetBkMode(dc, TRANSPARENT); SetTextColor(dc, 0xffffff);
        RECT at = {pad, pad, (LONG)panelW, (LONG)panelH}; DrawTextA(dc, text.c_str(), -1, &at, DT_NOPREFIX);
        GdiFlush();
        g_inner = true;  // not a game texture: no HD lookup, no twin
        HRESULT hr = d->CreateTexture(panelW, panelH, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_MANAGED, &panel, nullptr);
        g_inner = false;
        D3DLOCKED_RECT lock;
        if (SUCCEEDED(hr) && panel && SUCCEEDED(panel->LockRect(0, &lock, nullptr, 0))) {
            for (UINT y = 0; y < panelH; y++) {
                auto src = (const DWORD *)bits + y * panelW; auto dst = (DWORD *)((BYTE *)lock.pBits + y * lock.Pitch);
                for (UINT x = 0; x < panelW; x++) { DWORD g = src[x] & 0xff; dst[x] = (max(0xc8ul, g) << 24) | (g << 16) | (g << 8) | g; }
            }
            panel->UnlockRect(0);
        }
        SelectObject(dc, oldBmp); DeleteObject(bmp);
    }
    SelectObject(dc, oldFont); DeleteObject(font); DeleteDC(dc);
}
static void Show(Dev *d) {
    IDirect3DSurface9 *bb = nullptr, *old = nullptr; D3DSURFACE_DESC s;
    if (FAILED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb)) || FAILED(bb->GetDesc(&s))) { if (bb) bb->Release(); return; }
    RECT c{}; GetClientRect(g_wnd, &c);
    if (stale) Bake(d, c.right ? max(1.f, (float)s.Width / c.right) : 1);
    if (!panel || (!sb && FAILED(d->CreateStateBlock(D3DSBT_ALL, &sb)))) { bb->Release(); return; }
    sb->Capture(); d->GetRenderTarget(0, &old);
    o_SetRT(d, 0, bb);
    D3DVIEWPORT9 vp = {0, 0, s.Width, s.Height, 0, 1}; o_SetVP(d, &vp);
    const DWORD rs[][2] = {{D3DRS_ZENABLE, 0}, {D3DRS_ZWRITEENABLE, 0}, {D3DRS_STENCILENABLE, 0}, {D3DRS_ALPHATESTENABLE, 0}, {D3DRS_ALPHABLENDENABLE, 1},
                           {D3DRS_SRCBLEND, D3DBLEND_SRCALPHA}, {D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA}, {D3DRS_CULLMODE, D3DCULL_NONE}, {D3DRS_SEPARATEALPHABLENDENABLE, 0},
                           {D3DRS_COLORWRITEENABLE, 15}, {D3DRS_SCISSORTESTENABLE, 0}, {D3DRS_SRGBWRITEENABLE, 0}, {D3DRS_FOGENABLE, 0}, {D3DRS_LIGHTING, 0}};
    for (auto &p : rs) d->SetRenderState((D3DRENDERSTATETYPE)p[0], p[1]);
    d->SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1); d->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_TEXTURE);
    d->SetTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_SELECTARG1); d->SetTextureStageState(0, D3DTSS_ALPHAARG1, D3DTA_TEXTURE);
    d->SetTextureStageState(1, D3DTSS_COLOROP, D3DTOP_DISABLE);
    d->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_POINT); d->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_POINT); d->SetSamplerState(0, D3DSAMP_SRGBTEXTURE, 0);
    o_SetTex(d, 0, panel); o_SetPS(d, nullptr); d->SetVertexShader(nullptr); d->SetFVF(D3DFVF_XYZRHW | D3DFVF_TEX1);
    struct V { float x, y, z, w, u, v; };
    float x = s.Height * .02f - .5f, y = s.Height * .13f - .5f, w = (float)panelW, h = (float)panelH;
    V quad[4] = {{x, y, 0, 1, 0, 0}, {x + w, y, 0, 1, 1, 0}, {x, y + h, 0, 1, 0, 1}, {x + w, y + h, 0, 1, 1, 1}};
    o_DPUP ? o_DPUP(d, D3DPT_TRIANGLESTRIP, 2, quad, sizeof(V)) : d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, quad, sizeof(V));
    // A small frame around the picked point.
    o_SetTex(d, 0, nullptr); d->SetFVF(D3DFVF_XYZRHW | D3DFVF_DIFFUSE);
    d->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_DIFFUSE); d->SetTextureStageState(0, D3DTSS_ALPHAARG1, D3DTA_DIFFUSE);
    struct P { float x, y, z, w; DWORD c; };
    float px = fx * s.Width, py = fy * s.Height, k = max(4.f, s.Height / 110.f);
    P box[5] = {{px - k, py - k, 0, 1, 0xffff1ab3}, {px + k, py - k, 0, 1, 0xffff1ab3}, {px + k, py + k, 0, 1, 0xffff1ab3}, {px - k, py + k, 0, 1, 0xffff1ab3}, {px - k, py - k, 0, 1, 0xffff1ab3}};
    o_DPUP ? o_DPUP(d, D3DPT_LINESTRIP, 4, box, sizeof(P)) : d->DrawPrimitiveUP(D3DPT_LINESTRIP, 4, box, sizeof(P));
    o_SetRT(d, 0, old); g_inner = true; sb->Apply(); g_inner = false;
    if (old) old->Release();
    bb->Release();
}
static void Release() { if (sb) { sb->Release(); sb = nullptr; } }  // before a device Reset; the panel is a managed texture

static POINT fake = {LONG_MIN, 0};
static bool Cursor(POINT &p) {  // false when the mouse is outside the image: a controller picks the center
    RECT c; if (!GetClientRect(g_wnd, &c) || !c.right || !c.bottom) return false;
    if (fake.x != LONG_MIN) p = fake;  // "pick mouse <x> <y>": a test stands in for the mouse
    else if (!GetCursorPos(&p) || !ScreenToClient(g_wnd, &p)) return false;
    if (p.x < 0 || p.y < 0 || p.x >= c.right || p.y >= c.bottom) return false;
    fx = (p.x + .5f) / c.right; fy = (p.y + .5f) / c.bottom; return true;
}
static void Pick() { want = true; g_wantTrace = true; }
static void Key() {  // the key, pressed: picks under the mouse; again at the same place, paints the picked draw
    POINT p = {-2, -2}; bool inside = Cursor(p);
    if (!inside) { fx = fy = .5f; p = {-2, -2}; }
    if (mark.valid && abs(p.x - lastAt.x) < 3 && abs(p.y - lastAt.y) < 3) tinted = !tinted;
    else { tinted = false; Pick(); }
    lastAt = p;
}
static bool Command(const std::string &s) {
    float x, y; int px, py;
    if (s == "pick") { POINT p; if (!Cursor(p)) fx = fy = .5f; Pick(); }
    else if (sscanf(s.c_str(), "pick %f %f", &x, &y) == 2 && x >= 0 && x < 1 && y >= 0 && y < 1) { fx = x; fy = y; Pick(); }
    else if (sscanf(s.c_str(), "pick mouse %d %d", &px, &py) == 2) fake = {px, py};  // in pixels of the window; for tests
    else if (s == "pick mouse") fake = {LONG_MIN, 0};
    else if (s == "pick key") Key();
    else if (s == "pick tint") { tinted = !tinted; Log("pick tint=%d", tinted); }
    else if (s == "pick off") { tinted = false; mark.valid = false; text.clear(); stale = true; }
    else return false;
    return true;
}
static void Frame(Dev *d, bool traced, bool tracing) {  // from DevFrame: a traced frame just ended, or one is starting
    if (traced && armed) Resolve(d);
    if (tracing && want) { want = false; armed = true; }
    static bool down;
    DWORD pid = 0; GetWindowThreadProcessId(GetForegroundWindow(), &pid);
    bool k = key && pid == GetCurrentProcessId() && (GetAsyncKeyState(key) & 0x8000);
    if (k && !down) Key();
    down = k;
    if (!text.empty()) Show(d);
}
}  // namespace Inspect
#endif
