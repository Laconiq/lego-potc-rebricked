// Development tools: single-frame trace and virtual gamepad. Inactive without a command or [dev] pad=1.
#pragma once
#include <algorithm>
#include <xinput.h>
static bool g_devpad;
static XINPUT_GAMEPAD g_pad; static int g_padFrames; static DWORD g_padPacket = 1;
static bool g_pad2on; static XINPUT_GAMEPAD g_pad2; static int g_pad2Frames;  // second gamepad: "pad2 <buttons> <frames>", "pad2 off"
static DWORD WINAPI H_PadState(DWORD i, XINPUT_STATE *s) {
    if (i > 1 || (i && !g_pad2on)) return ERROR_DEVICE_NOT_CONNECTED;
    memset(s, 0, sizeof *s); s->dwPacketNumber = g_padPacket; s->Gamepad = i ? g_pad2 : g_pad; return 0;
}
static DWORD WINAPI H_PadCaps(DWORD i, DWORD, XINPUT_CAPABILITIES *c) {
    if (i > 1 || (i && !g_pad2on)) return ERROR_DEVICE_NOT_CONNECTED;
    memset(c, 0, sizeof *c); c->Type = 1; c->SubType = 1; memset(&c->Gamepad, 0xff, sizeof c->Gamepad); return 0;
}

static unsigned long long g_skip;
static int g_lanterns = 2;
static int g_calmForce;  // "calm 1": every water is sea, "calm 2": every water is calm, "calm 0": the table (fx.h)
static int g_metal = 2;
static int g_mist = 2;
static bool Skip() { return g_skip && g_cur && g_hash[g_cur] == g_skip; }
static FILE *g_tr; static bool g_wantTrace; static int g_draw;
static std::string TexStr(IDirect3DBaseTexture9 *b) {
    if (!b) return "-";
    char r[96]; IDirect3DTexture9 *t = nullptr;
    if (SUCCEEDED(b->QueryInterface(__uuidof(IDirect3DTexture9), (void **)&t)) && t) {
        D3DSURFACE_DESC d; t->GetLevelDesc(0, &d); t->Release();
        sprintf(r, "%p:%ux%u/%u%s", (void *)b, d.Width, d.Height, (unsigned)d.Format, d.Usage & 3 ? "*" : "");
    } else sprintf(r, "%p:cube", (void *)b);
    return r;
}
static bool IsWater(unsigned long long);
static bool g_trCallers;  // "trace callers": each draw also lists the game functions it comes from
// "trace callers" also intercepts the game's "current world" getter (0x7c7850: mov eax, [0xf76554]; ret) for that frame,
// so the trace shows which game functions read the world, in order with the draws.
static void __cdecl TraceWorldRead(DWORD from) { if (g_tr && g_trCallers) fprintf(g_tr, "#%d WORLD %lx\n", g_draw++, from); }
static __declspec(naked) void H_WorldGetter() { __asm {
    pushad
    pushfd
    push dword ptr [esp + 0x24]
    call TraceWorldRead
    add esp, 4
    popfd
    popad
    mov eax, dword ptr ds:[0xf76554]
    ret } }
static void HookWorldGetter() {
    static bool done; if (done) return; done = true;
    if (memcmp((void *)0x7c7850, "\xa1\x54\x65\xf7\x00\xc3", 6)) { Log("world getter: unknown game version"); return; }
    BYTE j[6] = {0xe9}; *(DWORD *)(j + 1) = (DWORD)H_WorldGetter - (0x7c7850 + 5); j[5] = 0xc3;
    DWORD o; VirtualProtect((void *)0x7c7850, 6, PAGE_EXECUTE_READWRITE, &o); memcpy((void *)0x7c7850, j, 6); VirtualProtect((void *)0x7c7850, 6, o, &o);
    Log("world getter intercepted");
}
static void TraceCallers() {  // return addresses found on the stack, each right after a call of the game's code
    static DWORD lo, hi;
    if (!hi) { auto b = (BYTE *)GetModuleHandleA(nullptr); auto nt = (IMAGE_NT_HEADERS *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
        lo = (DWORD)b + nt->OptionalHeader.BaseOfCode; hi = lo + nt->OptionalHeader.SizeOfCode; }
    auto sp = (DWORD *)_AddressOfReturnAddress(); auto top = (DWORD *)((NT_TIB *)NtCurrentTeb())->StackBase;
    int found = 0;
    for (DWORD *q = sp; q < top && q < sp + 0x1000 && found < 24; q++) {
        DWORD a = *q; if (a < lo + 6 || a >= hi) continue;
        auto c = (BYTE *)a;
        if (c[-5] == 0xe8 || (c[-6] == 0xff && (c[-5] & 0x38) == 0x10) || (c[-2] == 0xff && (c[-1] & 0xf8) == 0xd0) || (c[-3] == 0xff && (c[-2] & 0x38) == 0x10)) {
            fprintf(g_tr, " %lx", a); found++;
        }
    }
}
static void TraceDraw(Dev *d, const char *kind, UINT prims) {
    if (!g_tr) return;
    fprintf(g_tr, "#%d %s %u rt=", g_draw++, kind, prims);
    for (int i = 0; i < 4; i++) {
        IDirect3DSurface9 *s = nullptr;
        if (SUCCEEDED(d->GetRenderTarget(i, &s)) && s) {
            D3DSURFACE_DESC q; s->GetDesc(&q); IDirect3DTexture9 *t = nullptr; s->GetContainer(__uuidof(IDirect3DTexture9), (void **)&t);
            fprintf(g_tr, "[%p:%ux%u/%u]", (void *)(t ? (void *)t : (void *)s), q.Width, q.Height, (unsigned)q.Format); if (t) t->Release(); s->Release();
        }
    }
    IDirect3DSurface9 *z = nullptr;
    if (SUCCEEDED(d->GetDepthStencilSurface(&z)) && z) {
        D3DSURFACE_DESC q; z->GetDesc(&q); IDirect3DTexture9 *t = nullptr; z->GetContainer(__uuidof(IDirect3DTexture9), (void **)&t);
        fprintf(g_tr, " z=[%p:%ux%u/%u]", (void *)(t ? (void *)t : (void *)z), q.Width, q.Height, (unsigned)q.Format); if (t) t->Release(); z->Release();
    }
    D3DVIEWPORT9 v; d->GetViewport(&v); fprintf(g_tr, " vp=%lu,%lu,%lux%lu", v.X, v.Y, v.Width, v.Height);
    DWORD ab, sb, db, cw; d->GetRenderState(D3DRS_ALPHABLENDENABLE, &ab); d->GetRenderState(D3DRS_SRCBLEND, &sb); d->GetRenderState(D3DRS_DESTBLEND, &db); d->GetRenderState(D3DRS_COLORWRITEENABLE, &cw);
    if (ab) fprintf(g_tr, " blend=%lu,%lu", sb, db);
    fprintf(g_tr, " cw=%lx ps=%s tex=", cw, g_cur ? Hex(g_hash[g_cur]).c_str() : "0");
    for (int i = 0; i < 16; i++) { IDirect3DBaseTexture9 *t = nullptr; d->GetTexture(i, &t); if (t) { fprintf(g_tr, " s%d=%s", i, TexStr(t).c_str()); t->Release(); } }
    if (prims <= 64 || (g_cur && IsWater(g_hash[g_cur]))) {
        float c[220][4]; d->GetPixelShaderConstantF(0, c[0], 220);
        for (int i = 0; i < 212; i++) if ((i < 50 || (i >= 150 && i < 190)) && (c[i][0] || c[i][1] || c[i][2] || c[i][3])) fprintf(g_tr, " c%d=(%g,%g,%g,%g)", i, c[i][0], c[i][1], c[i][2], c[i][3]);
    }
    if (g_trCallers) { fputs(" from=", g_tr); TraceCallers(); }
    fputc('\n', g_tr);
}
static HRESULT(STDMETHODCALLTYPE *o_DP)(Dev *, D3DPRIMITIVETYPE, UINT, UINT);
static HRESULT(STDMETHODCALLTYPE *o_DIP)(Dev *, D3DPRIMITIVETYPE, INT, UINT, UINT, UINT, UINT);
static HRESULT(STDMETHODCALLTYPE *o_DPUP)(Dev *, D3DPRIMITIVETYPE, UINT, const void *, UINT);
static HRESULT(STDMETHODCALLTYPE *o_SR)(Dev *, IDirect3DSurface9 *, const RECT *, IDirect3DSurface9 *, const RECT *, D3DTEXTUREFILTERTYPE);
static HRESULT(STDMETHODCALLTYPE *o_Clear)(Dev *, DWORD, const D3DRECT *, DWORD, D3DCOLOR, float, DWORD);
template <class F> static bool HudDraw(Dev *, UINT, UINT, bool, F);
static bool g_noHud;  // "nohud" in cmd.txt: no interface over the scene, in both modes, for before / after captures
static bool g_photo;  // "photo on" with the pause menu open: the game draws the live scene, still, without the menu
static void WantSize(HWND);
static bool FromBack(Dev *, IDirect3DSurface9 *); static void NoteCopy(IDirect3DSurface9 *);
static void HudClear(DWORD); static void HudComposed(Dev *);
static bool g_pendingDown;
static void FinishView(Dev *);
template<class Draw> static bool MotionDraw(Dev *, Draw); static bool StillRedraw();
// Inspector (inspect.h): told about each draw of the game right after it, with a way to draw it again.
namespace Inspect {
#ifdef RELEASE
static void Start() {}
template <class F> static void Drawn(Dev *, const char *, UINT, INT, UINT, UINT, F) {}
template <class F> static void Rest(Dev *, const char *, UINT, INT, UINT, UINT, F) {}
#else
static bool seen;           // the current draw was reported with the state it was really drawn with
static std::string print;   // model print applied to the current draw (animals.h)
static void Start() { seen = false; print.clear(); }
template <class F> static void Drawn(Dev *, const char *, UINT, INT, UINT, UINT, F);
template <class F> static void Rest(Dev *d, const char *kind, UINT prims, INT base, UINT verts, UINT start, F again) { if (!seen) Drawn(d, kind, prims, base, verts, start, again); }
static void Frame(Dev *, bool, bool);
#endif
}
static HRESULT STDMETHODCALLTYPE H_DP(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {
    if (g_pendingDown) FinishView(d);
    TraceDraw(d, "DP", n);
    if (Skip()) return S_OK;
    if (FxDraw(d, t, s, n)) { if (!g_pendingDown) HudComposed(d); return S_OK; }
    Inspect::Start();
    auto again = [&] { o_DP(d, t, s, n); };
    if (HudDraw(d, s, n, t == D3DPT_TRIANGLELIST, [&] { o_DP(d, t, s, n); Inspect::Drawn(d, "DP", n, 0, 0, s, again); })) return S_OK;
    HRESULT hr = o_DP(d, t, s, n);
    Inspect::Rest(d, "DP", n, 0, 0, s, again);
    return hr;
}
namespace Animals { static bool Draw(Dev *, D3DPRIMITIVETYPE, INT, UINT, UINT, UINT, UINT, HRESULT &); }
namespace Canvas { static bool Draw(Dev *, D3DPRIMITIVETYPE, INT, UINT, UINT, UINT, UINT, HRESULT &); }
namespace Wind { template<class Draw> static HRESULT Apply(Dev *, Draw); }
static HRESULT DrawFigure(Dev *, D3DPRIMITIVETYPE, INT, UINT, UINT, UINT, UINT);
template<class F> static HRESULT ThinSurface(Dev *, F);
namespace Seam { static int ownNow; template <class F> static HRESULT DrawOwn(Dev *, F); static int Passes(Dev *, UINT, UINT, INT, UINT, UINT); static void Pass(Dev *, int); static void Rebind(Dev *); static void Done(Dev *); }
static HRESULT DrawIndexed(Dev *d, D3DPRIMITIVETYPE t, INT b, UINT m, UINT v, UINT s, UINT n);
#ifdef RELEASE
namespace Portrait {
static bool Hidden(Dev *, INT, UINT, UINT, UINT) { return false; }
static bool Shooting() { return false; }
struct Straight { Straight(Dev *, INT, UINT, UINT, UINT) {} };
static bool Key(Dev *, IDirect3DBaseTexture9 *&, IDirect3DBaseTexture9 *, bool, UINT, UINT) { return false; }
}
#else
namespace Portrait {  // portrait.h
static bool Hidden(Dev *, INT, UINT, UINT, UINT); static bool Command(const std::string &); static void Frame();
static bool Key(Dev *, IDirect3DBaseTexture9 *&, IDirect3DBaseTexture9 *, bool, UINT, UINT);
static bool Shooting();  // a portrait is being shot: one character in its bind pose
struct Straight {
    Dev *device = nullptr; float saved[8][4], bones[108][4], extra[6][4], time[4], light[64][4]; bool skin = false;
    IDirect3DVertexBuffer9 *streamVB = nullptr; int stream = 0; UINT streamOff = 0, streamStride = 0;  // the stream swapped for a recorded morph
    Straight(Dev *, INT, UINT, UINT, UINT); ~Straight();
};
}
#endif
static HRESULT STDMETHODCALLTYPE H_DIP(Dev *d, D3DPRIMITIVETYPE t, INT b, UINT m, UINT v, UINT s, UINT n) {
    int passes = Seam::Passes(d, s, n, b, m, v);  // seamless harbor: the scenery of each zone cut to its own ground
    if (passes < 0) return S_OK;  // not drawn: it stands in another zone's area
    if (!passes) return DrawIndexed(d, t, b, m, v, s, n);
    DWORD before; d->GetRenderState(D3DRS_CLIPPLANEENABLE, &before);
    HRESULT hr = S_OK;
    for (int i = 0; i < passes; i++) {
        Seam::Pass(d, i);
        auto ours = [&](UINT ov, UINT on) { return DrawIndexed(d, t, 0, 0, ov, 0, on); };
        hr = Seam::ownNow == 1 ? Seam::DrawOwn(d, ours) : DrawIndexed(d, t, b, m, v, s, n);
        if (Seam::ownNow == 2) Seam::DrawOwn(d, ours);  // our sea floor, after C's western piece
    }
    d->SetRenderState(D3DRS_CLIPPLANEENABLE, before); Seam::Done(d); Seam::Rebind(d);
    return hr;
}
static HRESULT DrawIndexed(Dev *d, D3DPRIMITIVETYPE t, INT b, UINT m, UINT v, UINT s, UINT n) {
    TraceDraw(d, "DIP", n);
    WaterCount(d, n);
    if (Skip() || Portrait::Hidden(d, b, m, v, n)) return S_OK;
    Portrait::Straight straight(d, b, m, v, n);  // portrait studio: the character in its bind pose
    Inspect::Start();
    auto again = [&] { o_DIP(d, t, b, m, v, s, n); };
    auto draw = [&] { o_DIP(d, t, b, m, v, s, n); Inspect::Drawn(d, "DIP", n, b, v, s, again); };
    if (StillRedraw()) return S_OK;
    if (g_pendingDown) {
        if (MotionDraw(d, draw)) return S_OK;
        FinishView(d);
    }
    if (WaterPass(d, draw)) { Inspect::Rest(d, "DIP", n, b, v, s, again); return S_OK; }  // water drawn by our own shader
    if (HudDraw(d, b + m, n, false, draw)) return S_OK;
    HRESULT result = ThinSurface(d, [&] {
        HRESULT hr;
        if (Animals::Draw(d, t, b, m, v, s, n, hr)) return hr;
        if (Canvas::Draw(d, t, b, m, v, s, n, hr)) return hr;
        return Wind::Apply(d, [&] { return DrawFigure(d, t, b, m, v, s, n); });
    });
    Inspect::Rest(d, "DIP", n, b, v, s, again);  // drawn with our own shaders or vertices: probed with the game's
    return result;
}
static HRESULT STDMETHODCALLTYPE H_DPUP(Dev *d, D3DPRIMITIVETYPE t, UINT n, const void *v, UINT s) {
    if (g_pendingDown) FinishView(d);
    TraceDraw(d, "DPUP", n);
    HRESULT hr = o_DPUP(d, t, n, v, s);
    Inspect::Start(); Inspect::Rest(d, "DPUP", n, 0, 0, 0, [&] { o_DPUP(d, t, n, v, s); });
    return hr;
}
static HRESULT STDMETHODCALLTYPE H_SR(Dev *d, IDirect3DSurface9 *a, const RECT *ar, IDirect3DSurface9 *b, const RECT *br, D3DTEXTUREFILTERTYPE f) {
    if (g_pendingDown) FinishView(d);
    if (g_tr) {
        D3DSURFACE_DESC p, q; a->GetDesc(&p); b->GetDesc(&q); void *x = a, *y = b; IDirect3DTexture9 *t = nullptr;
        if (SUCCEEDED(a->GetContainer(__uuidof(IDirect3DTexture9), (void **)&t))) { x = t; t->Release(); }
        if (SUCCEEDED(b->GetContainer(__uuidof(IDirect3DTexture9), (void **)&t))) { y = t; t->Release(); }
        fprintf(g_tr, "#%d COPY %p:%ux%u/%u -> %p:%ux%u/%u\n", g_draw++, x, p.Width, p.Height, (unsigned)p.Format, y, q.Width, q.Height, (unsigned)q.Format);
    }
    auto x = TwinSurf(a), y = TwinSurf(b); RECT ra, rb;
    if (y && FromBack(d, a)) { o_SR(d, a, ar, b, br, f); NoteCopy(b); }  // split screen: the first view, pasted next to the second
    HRESULT hr = o_SR(d, x ? x : a, ScRect(ar, x, ra), y ? y : b, ScRect(br, y, rb), f);
    if (x) x->Release(); if (y) y->Release();
    return hr;
}
static HRESULT STDMETHODCALLTYPE H_Clear(Dev *d, DWORD n, const D3DRECT *r, DWORD f, D3DCOLOR c, float z, DWORD s) {
    if (g_pendingDown) FinishView(d);
    if (g_tr) fprintf(g_tr, "#%d CLEAR flags=%lx color=%08lx\n", g_draw++, f, c);
    HudClear(f);
    return o_Clear(d, n, r, f, c, z, s);
}
#ifndef RELEASE
namespace Rules { static void Reload(); static void Frame(Dev *); }  // rules.h
#endif
static bool DevCommand(const std::string &s) {
    unsigned W, H; if (sscanf(s.c_str(), "size %u %u", &W, &H) == 2) { RECT r = {0, 0, (LONG)W, (LONG)H}; AdjustWindowRect(&r, GetWindowLongA(g_wnd, GWL_STYLE), FALSE);
        SetWindowPos(g_wnd, nullptr, 0, 0, r.right - r.left, r.bottom - r.top, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE); WantSize(g_wnd); return true; }
    unsigned b; int lx, ly, rx, ry, n;
    char nm[64]; float sec;
    if (s == "trace" || s == "trace callers") { g_wantTrace = true; g_trCallers = s == "trace callers"; if (g_trCallers) HookWorldGetter(); }
    else if (s == "nohud" || s == "hud on") { g_noHud = s == "nohud"; Log("interface hidden=%d", g_noHud); }
    else if (s == "photo on" || s == "photo off") { g_photo = g_noHud = s == "photo on"; Log("photo=%d", g_photo); }
    else if (s == "water") WaterReport();
    else if (sscanf(s.c_str(), "calm %d", &n) == 1 && n >= 0 && n <= 2) { g_calmForce = n; Log("calm=%d", n); }
    else if (sscanf(s.c_str(), "lanterns %d", &n) == 1 && n >= 0 && n <= 3) g_lanterns = n;
    else if (sscanf(s.c_str(), "metal %d", &n) == 1 && n >= 0 && n <= 3) g_metal = n;
    else if (sscanf(s.c_str(), "mist %d", &n) == 1 && n >= 0 && n <= 3) g_mist = n;
    else if (sscanf(s.c_str(), "bench %63s %f", nm, &sec) == 2) Bench::Start(nm, sec);
    else if (s.rfind("cache ", 0) == 0) { g_skip = _strtoui64(s.c_str() + 6, nullptr, 16); Log("shader cache: %s", Hex(g_skip).c_str()); }  // stop drawing this shader (0: all)
    else if (s == "reload") {
        FxRelease(true); Log("shaders reloaded");
#ifndef RELEASE
        Rules::Reload();
#endif
    }
    else if (s == "pad2 off") g_pad2on = false;
    else if (sscanf(s.c_str(), "pad2 %x %d", &b, &n) == 2) { g_pad2on = true; g_pad2 = {}; g_pad2.wButtons = (WORD)b; g_pad2Frames = n; g_padPacket++; }
    else if (sscanf(s.c_str(), "pad %x %d %d %d %d %d", &b, &lx, &ly, &rx, &ry, &n) == 6) {
        g_pad = {}; g_pad.wButtons = (WORD)b; g_pad.sThumbLX = (SHORT)lx; g_pad.sThumbLY = (SHORT)ly; g_pad.sThumbRX = (SHORT)rx; g_pad.sThumbRY = (SHORT)ry;
        g_padFrames = n; g_padPacket++;
    }
    else return false;
    return true;
}
static void JoinDirectStart();
static void DevFrame(Dev *d) {  // called right before Present
    JoinDirectStart();
    if (g_padFrames && !--g_padFrames) { g_pad = {}; g_padPacket++; }
    if (g_pad2Frames && !--g_pad2Frames) { g_pad2 = {}; g_padPacket++; }
    bool traced = g_tr != nullptr, tracing = g_wantTrace;
#ifndef RELEASE
    Rules::Frame(d);
#endif
    if (g_tr) { fclose(g_tr); g_tr = nullptr; Log("trace: %d events", g_draw); }
    if (g_wantTrace) {
        g_wantTrace = false; g_draw = 0;
        Hook(d, 81, H_DP, o_DP); Hook(d, 82, H_DIP, o_DIP); Hook(d, 83, H_DPUP, o_DPUP); Hook(d, 34, H_SR, o_SR); Hook(d, 43, H_Clear, o_Clear);
        g_tr = fopen((g_root + "trace.txt").c_str(), "w");
    }
#ifndef RELEASE
    Inspect::Frame(d, traced, tracing);
#endif
}

// --- direct access to a level: moves the "start_level" line in levels.txt when it is read (same size, nothing on disk)
static std::string g_level;
// The title screen marks player 1 as present (players.joined), which a direct start skips. Hints then ask for the key of no
// player and print "No key entered" in place of [[TAG]] or [[SPECIAL]]. The game copies the flag from the player's character
// at each level change: only the first level needs it.
static void JoinDirectStart() {
    static bool done;
    if (done || g_level.empty()) return;
    auto p = *(BYTE **)0xf772f0;
    if (!p || !(*(DWORD *)(p + 0x50) & 0x400)) return;
    if (!*(BYTE *)0xf7734d) { *(BYTE *)0xf7734d = 1; Log("direct start: player 1 present"); }
    done = true;
}
#ifndef RELEASE
// Jack's Island reads each of these uncompressed tables in a single request.
// Match the complete original bytes, never a partial read.
namespace Studio {
static Blob crew, compass, sets;
static void Init() {
    char enabled[4];
    if (g_level != "1-4JacksIsland_B" ||
        GetEnvironmentVariableA("REBRICKED_STUDIO", enabled, sizeof enabled) != 1 || enabled[0] != '1') return;
    if (!ReadAll(g_root + "studio-crew.txt", crew) || crew.size() != 1306 ||
        !ReadAll(g_root + "studio-compass.txt", compass) || compass.size() != 1065 ||
        !ReadAll(g_root + "studio-sets.txt", sets) || sets.size() != 216) {
        crew.clear(); compass.clear(); sets.clear(); Log("studio: missing or invalid tables");
    }
}
static void Replace(void *data, DWORD size) {
    if (crew.empty()) return;
    if (size == crew.size() && Hash(data, size) == 0x23a897dfc71d5999ULL) {
        memcpy(data, crew.data(), size); Log("studio: crew loaded");
    } else if (size == compass.size() && Hash(data, size) == 0x3ac69fa4750a91cfULL) {
        memcpy(data, compass.data(), size); Log("studio: compass loaded");
    } else if (size == sets.size() && Hash(data, size) == 0xcdb2a8c4f10b49c4ULL) {
        memcpy(data, sets.data(), size); Log("studio: sets loaded");
    }
}
}
#endif
static Blob g_levels; static const long long kLevelsAt = 28160;  // levels.txt, same position in GAME0..4.DAT
static BOOL(WINAPI *o_ReadFile)(HANDLE, void *, DWORD, DWORD *, OVERLAPPED *);
static char *Find(char *b, char *e, const std::string &s) { for (; b + s.size() <= e; b++) if (*b == s[0] && !memcmp(b, s.data(), s.size())) return b; return nullptr; }
static void PatchLevels(char *b, char *e) {
    char *to = Find(b, e, "file \"" + g_level + "\"");
    if (!to) return;
    char *from = Find(b, e, "\nstart_level");
    if (!from) { Log("level %s seen, but no start_level", g_level.c_str()); return; }
    while (to < e && *to != '\n') to++;
    if (to >= e) return;
    int n = from[12] == '\r' ? 13 : 12;  // "\nstart_level[\r]"
    std::string line(from, n);
    if (to < from) { memmove(to + n, to, from - to); memcpy(to, line.data(), n); }
    else { memmove(from, from + n, to - from - n); memcpy(to - n, line.data(), n); }
    Log("direct start on %s", g_level.c_str());
}
static BOOL WINAPI H_ReadFile(HANDLE h, void *b, DWORD n, DWORD *got, OVERLAPPED *o) {
    BOOL r = o_ReadFile(h, b, n, got, o);
#ifndef RELEASE
    if (r && b && got && !o) Studio::Replace(b, *got);
#endif
    if (r && b && n >= 4 && n % 4 == 0) {
        // Hash of LEVELS\\LEVELSTXT.PAK in the GAME4.DAT index: +1 keeps the table sorted and makes the package unfindable,
        // so the game reads levels.txt, uncompressed.
        static const DWORD pak = 0x739f894d;
        DWORD len = got ? *got : n;
        if (len < 20000)
            if (char *c = Find((char *)b, (char *)b + len, std::string((const char *)&pak, 4))) { c[0]++; Log("levelstxt.pak hidden"); }
    }
    if (r && b && n >= 16 && !g_levels.empty()) {  // read in 4 KB blocks: overwrite with the modified version
        LARGE_INTEGER z{}, pos{}, size{}; SetFilePointerEx(h, z, &pos, FILE_CURRENT);
        long long end = pos.QuadPart, a = end - (got ? *got : n), lo = max(a, kLevelsAt), hi = min(end, kLevelsAt + (long long)g_levels.size());
        if (lo < hi && GetFileSizeEx(h, &size) && size.QuadPart > 600000000) memcpy((char *)b + (lo - a), &g_levels[(size_t)(lo - kLevelsAt)], (size_t)(hi - lo));
    }
    return r;
}
static void HookRead() {
    if (g_level.empty() || o_ReadFile) return;
    g_levels.resize(56183);
    FILE *f = fopen((g_root + "..\\GAME0.DAT").c_str(), "rb");
    if (!f || fseek(f, (long)kLevelsAt, SEEK_SET) || fread(g_levels.data(), 1, g_levels.size(), f) != g_levels.size() || memcmp(g_levels.data(), "validate", 8)) { Log("levels.txt not found"); g_levels.clear(); }
    if (f) fclose(f);
    if (g_levels.empty()) return;
    PatchLevels(g_levels.data(), g_levels.data() + g_levels.size());
    auto base = (BYTE *)GetModuleHandleA(nullptr);
    auto nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    void *a = (void *)GetProcAddress(GetModuleHandleA("kernel32.dll"), "ReadFile");
    auto imp = (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[1].VirtualAddress);
    for (; imp->Name; imp++)
        for (auto t = (void **)(base + imp->FirstThunk); *t; t++)
            if (*t == a) { DWORD p; VirtualProtect(t, 4, PAGE_READWRITE, &p); o_ReadFile = (decltype(o_ReadFile))a; *t = (void *)H_ReadFile; VirtualProtect(t, 4, p, &p); Log("ReadFile intercepted"); return; }
}

// --- small background window, without taking focus; the game keeps its render resolution
static int g_winW; static UINT g_ratioW = 16, g_ratioH = 9; static WNDPROC o_Wnd; static HWND g_prevFg;
static bool g_applying, g_moving; static SIZE g_seen;  // last client size seen
static void Resized(HWND w) {
    RECT c; if (!GetClientRect(w, &c) || !c.right || (c.right == g_seen.cx && c.bottom == g_seen.cy)) return;
    g_seen = {c.right, c.bottom}; WantSize(w);
}
static LRESULT CALLBACK H_Wnd(HWND w, UINT m, WPARAM a, LPARAM b) {
    // The game sees neither the loss of focus (it keeps running) nor WM_SIZE: we are the ones who change its resolution, once the size is chosen.
    // Every change counts: edge dragged with the mouse (at the end of the gesture), Windows + arrow, or a tool like FancyZones, which places the window afterwards.
    if (m == WM_ENTERSIZEMOVE) g_moving = true;
    if (m == WM_EXITSIZEMOVE) { g_moving = false; Resized(w); }
    if (m == WM_SIZE) { if (a != SIZE_MINIMIZED && !g_moving && !g_applying) Resized(w); return 0; }
    if (m == WM_WINDOWPOSCHANGING && g_applying) { ((WINDOWPOS *)b)->flags |= SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE; return 0; }
    if (g_winW && (m == WM_KILLFOCUS || (m == WM_ACTIVATEAPP && !a) || (m == WM_ACTIVATE && !LOWORD(a)))) return 0;
#ifndef RELEASE
    // Images and films in 2560x1440 on a screen of that height: the frame goes past the edges, which Windows refuses by default.
    if (m == WM_GETMINMAXINFO && g_winW) { LRESULT r = DefWindowProcA(w, m, a, b); ((MINMAXINFO *)b)->ptMaxTrackSize = {16384, 16384}; return r; }
#endif
    if (m == WM_GETMINMAXINFO || m == WM_NCHITTEST || m == WM_WINDOWPOSCHANGING || (m == WM_SYSCOMMAND && (a & 0xfff0) != SC_CLOSE)) return DefWindowProcA(w, m, a, b);
    if (m == WM_SIZING) {  // free proportions between 4/3 and 32/9, or the setting's
        RECT *r = (RECT *)b, f = {0, 0, 0, 0}; AdjustWindowRect(&f, GetWindowLongA(w, GWL_STYLE), FALSE);
        int dx = f.right - f.left, dy = f.bottom - f.top, W = r->right - r->left - dx, H = max(200l, r->bottom - r->top - dy);
        float k = FormatRatio(), lo = k ? k : 4 / 3.f, hi = k ? k : 32 / 9.f;
        if (a == WMSZ_LEFT || a == WMSZ_RIGHT) H = min(max(H, (int)ceilf(W / hi)), (int)(W / lo)); else W = min(max(W, (int)ceilf(H * lo)), (int)(H * hi));
        if (a == WMSZ_LEFT || a == WMSZ_TOPLEFT || a == WMSZ_BOTTOMLEFT) r->left = r->right - W - dx; else r->right = r->left + W + dx;
        if (a == WMSZ_TOP || a == WMSZ_TOPLEFT || a == WMSZ_TOPRIGHT) r->top = r->bottom - H - dy; else r->bottom = r->top + H + dy;
        return TRUE;
    }
    return CallWindowProcA(o_Wnd, w, m, a, b);
}
static void SmallWindow(HWND w) {
    if (!w || !g_windowed) return;
    if (!o_Wnd) o_Wnd = (WNDPROC)SetWindowLongA(w, GWL_WNDPROC, (LONG)H_Wnd);
    SetWindowLongA(w, GWL_EXSTYLE, 0);
    if (g_borderless) {  // the screen the game opened on, whole, taskbar included
        MONITORINFO mi = {sizeof mi}; GetMonitorInfoA(MonitorFromWindow(w, MONITOR_DEFAULTTONEAREST), &mi); RECT m = mi.rcMonitor;
        SetWindowLongA(w, GWL_STYLE, WS_POPUP | WS_VISIBLE);
        g_moving = true; SetWindowPos(w, HWND_TOP, m.left, m.top, m.right - m.left, m.bottom - m.top, SWP_FRAMECHANGED); g_moving = false;
        RECT r; GetClientRect(w, &r); g_seen = {r.right, r.bottom}; WantSize(w);
        return;
    }
    SetWindowLongA(w, GWL_STYLE, WS_OVERLAPPEDWINDOW | WS_VISIBLE);
    char v[24]; UINT sw = 0, sh = 0; GetPrivateProfileStringA("remaster", "size", "", v, 24, IniPath().c_str());
    bool saved = sscanf(v, "%ux%u", &sw, &sh) == 2 && sw >= 320 && sh >= 200;  // last size chosen
    if (!saved) sw = g_winW ? g_ratioW : 1600, sh = g_winW ? g_ratioH : 900;
    RECT wa, r = {0, 0, (LONG)sw, (LONG)sh}; SystemParametersInfoA(SPI_GETWORKAREA, 0, &wa, 0);
    if (g_winW) r.right = g_winW, r.bottom = g_winW * sh / sw;
    else { float k = min(1.f, min((wa.right - wa.left) * .98f / sw, (wa.bottom - wa.top) * .94f / sh)); r.right = (LONG)(sw * k); r.bottom = (LONG)(sh * k); }
    AdjustWindowRect(&r, WS_OVERLAPPEDWINDOW, FALSE);
    int W = r.right - r.left, H = r.bottom - r.top;
    g_moving = true;  // initial placement: the image keeps its size
    if (g_winW) SetWindowPos(w, HWND_BOTTOM, wa.right - W, wa.bottom - H, W, H, SWP_NOACTIVATE | SWP_FRAMECHANGED);
    else SetWindowPos(w, HWND_TOP, (wa.left + wa.right - W) / 2, (wa.top + wa.bottom - H) / 2, W, H, SWP_FRAMECHANGED);
    g_moving = false; GetClientRect(w, &r); g_seen = {r.right, r.bottom};
    if (saved || !g_winW) WantSize(w);
    if (g_winW && g_prevFg && g_prevFg != w) SetForegroundWindow(g_prevFg);
}
static void WindowFormat() {  // "Window format" setting: same height, new width, without leaving the screen
    float k = FormatRatio(); RECT c, o, wa; if (!k || !g_windowed || g_borderless || !g_wnd || IsZoomed(g_wnd) || !GetClientRect(g_wnd, &c) || !GetWindowRect(g_wnd, &o)) return;
    SystemParametersInfoA(SPI_GETWORKAREA, 0, &wa, 0);
    int dx = o.right - o.left - c.right, dy = o.bottom - o.top - c.bottom, H = c.bottom, W = (int)(H * k + .5f);
    if (W + dx > wa.right - wa.left) W = wa.right - wa.left - dx, H = (int)(W / k + .5f);
    int x = max(wa.left, min(o.left, wa.right - W - dx)), y = max(wa.top, min(o.top, wa.bottom - H - dy));
    SetWindowPos(g_wnd, nullptr, x, y, W + dx, H + dy, SWP_NOZORDER | SWP_NOACTIVATE); WantSize(g_wnd);
}
