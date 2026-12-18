// Wide screens: real image ratio throughout the game, up to 32/9.
#pragma once
// The game computes everything with a single ratio. The camera gets the real one; the interface, recognized by its "4/3 / ratio" right after the call,
// gets 16/9 at most, then is recentered when drawn. Addresses of LEGOPirates.exe, Steam version, loaded at 0x400000.
static const float k169 = 16 / 9.f, k329 = 32 / 9.f;
static bool g_wideOk;
static float g_ratio = k169, g_hudK = 1;   // image ratio; 16/9 width relative to the image
static BYTE *const kScreen = (BYTE *)0xf45f10;
static float g_hudRatio = k169;
static float HudRatio() { return g_hudK < 1 ? k169 : g_ratio; }
static float __fastcall H_Aspect(void *) {
    static const BYTE hud[] = {0xdc, 0x3d, 0xd8, 0x48, 0xa7, 0x00};  // fdivr qword ptr [4/3]
    auto at = (DWORD)_ReturnAddress();
    bool text = at > 0x498100 && at < 0x49e000;  // letter width
    if (at == 0x81f061) return g_ratio;          // sun and moon glow, in the scene
    return text || !memcmp((void *)at, hud, 6) ? HudRatio() : g_ratio;
}
static bool Code(DWORD at, const char *want, const void *put, size_t n) {
    // The game address may be absent in another executable (test_ui).
    BYTE bytes[16]; SIZE_T got;
    if (n > sizeof bytes || !ReadProcessMemory(GetCurrentProcess(), (void *)at, bytes, n, &got) ||
        got != n || memcmp(bytes, want, n)) return false;
    DWORD o;
    if (!VirtualProtect((void *)at, n, PAGE_EXECUTE_READWRITE, &o)) return false;
    memcpy((void *)at, put, n); VirtualProtect((void *)at, n, o, &o);
    FlushInstructionCache(GetCurrentProcess(), (void *)at, n); return true;
}
// Cutscenes: vertical field = film * (height / width) / focal length. Beyond 16/9 the game cropped the top and bottom;
// we keep the 16/9 vertical field, the sides open up.
static float g_filmInv = 9 / 16.f;
static int g_film;  // cutscene in progress (frames remaining)
static DWORD g_filmBack = 0x92cde4;
static __declspec(naked) void T_Film() { __asm { fld g_filmInv
    fstp dword ptr [esp + 4]
    mov g_film, 3
    jmp g_filmBack } }
static void WideInit() {
    static bool done; if (done) return; done = true;
    // push esi / mov esi,ecx / cmp [esi+160],1: replaced by a jump
    BYTE head[8] = {0xe9, 0, 0, 0, 0, 0x90, 0x90, 0x90}; *(int *)(head + 1) = (int)H_Aspect - (0x416980 + 5);
    g_wideOk = Code(0x416980, "\x56\x8b\xf1\x83\xbe\x60\x01\x00", head, 8);
    if (g_wideOk) {
        BYTE load[6] = {0xd9, 0x05}, jump[7] = {0xe9, 0, 0, 0, 0, 0x90, 0x90};
        *(const float **)(load + 2) = &g_hudRatio;  // interface: two direct reads of the ratio
        *(int *)(jump + 1) = (int)T_Film - (0x92cddd + 5);
        bool ok = Code(0x7cefca, "\xd9\x05\x40\x65\xf4\x00", load, 6);
        ok &= Code(0x897e9f, "\xd9\x05\x40\x65\xf4\x00", load, 6);
        ok &= Code(0x92cddd, "\xd9\x42\x48\xd9\x5c\x24\x04", jump, 7);
        if (!ok) Log("ratio: unexpected code");
    }
    Log("wide ratio: %s", g_wideOk ? "ok" : "unknown game version, inactive");
}
static bool g_wantSaved;
static void WideSize(UINT w, UINT h) {  // on each creation or reset of the image
    if (!w || !h) return;
    if (g_windowed && !g_borderless && g_wantSaved) { char v[24]; sprintf(v, "%ux%u", w, h); WritePrivateProfileStringA("remaster", "size", v, IniPath().c_str()); }
    g_wantSaved = true;  // the first image comes from pcconfig.txt, not the player
    g_ratioW = w; g_ratioH = h; g_ratio = (float)w / h;
    g_hudK = g_wideOk && g_ratio > k169 * 1.01f ? k169 / g_ratio : 1;
    g_hudRatio = HudRatio(); g_filmInv = 1 / g_hudRatio;
    if (g_wideOk) *(DWORD *)0xdb7c70 = 3;  // AspectRatio: the image's
    Log("image %ux%u ratio %.3f interface x%.3f", w, h, g_ratio, g_hudK);
}

// --- recentered interface: everything drawn directly into the final image
static std::unordered_map<void *, int> g_vsKind;  // 1: vertices already on screen, 2: object placed in front of the camera
static int VsKind(IDirect3DVertexShader9 *v) {
    auto it = g_vsKind.find(v); if (it != g_vsKind.end()) return it->second;
    UINT n = 0; v->GetFunction(nullptr, &n); Blob c(n); v->GetFunction(c.data(), &n);
    v->AddRef();  // the address stays his
    return g_vsKind[v] = Has(c.data(), n, "vs_world") && Has(c.data(), n, "vs_viewProj") ? 2 : 1;
}
static bool FullWidth(Dev *d, UINT first, UINT n) {
    IDirect3DVertexBuffer9 *b = nullptr; UINT off = 0, st = 0; d->GetStreamSource(0, &b, &off, &st); if (!b) return false;
    float lo = 9, hi = -9; void *p;
    if (st && SUCCEEDED(b->Lock(off + first * st, n * st, &p, D3DLOCK_READONLY | D3DLOCK_NOOVERWRITE))) {
        for (UINT i = 0; i < n; i++) { float x = *(float *)((char *)p + i * st); lo = min(lo, x); hi = max(hi, x); }
        b->Unlock();
    }
    b->Release();
    return lo < -0.98f && hi > 0.98f;
}
// Order of a frame: composition, world markers (to leave in place), depth clear, interface.
static int g_step, g_lastStep = 2;  // 0: before composition, 1: markers, 2: interface
static int g_panel;  // photo mode: markers of its panel seen in this frame (1: the panel is being drawn)
static void HudClear(DWORD flags) { if (g_step == 1 && g_onBack && (flags & D3DCLEAR_ZBUFFER)) g_step = 2; }
static void HudComposed(Dev *d) {
    if (!g_onBack) return;
    g_step = 1;  // once per view in split screen
    if (!CineBars() || !g_film || g_hudK == 1) return;
    LONG w = g_ratioW, h = g_ratioH, x = (LONG)(w * (1 - g_hudK) / 2 + .5f); D3DRECT r[2] = {{0, 0, x, h}, {w - x, 0, w, h}};
    o_Clear(d, 2, r, D3DCLEAR_TARGET, 0xff000000, 1, 0);
}
static std::vector<std::pair<float, float>> g_marks;  // markers already seen: the game redraws them with the interface
static int g_calm;  // consecutive frames with a 3D scene: no loading in progress
static void HudSpotsFrame();
static void HudFrame() { HudSpotsFrame(); g_panel = 0; g_calm = g_step ? g_calm + 1 : 0; g_lastStep = g_step; g_step = 0; if (g_film) g_film--; g_marks.clear(); }
// Remaster HUD and hints: smaller and pushed toward the edges of the 16/9 area. Each corner is shrunk as one block, so its
// gaps too. The game says whether it draws the player panels (join.h): without them, it is a menu or a loading screen, left intact.
static float g_hudSize = .80f, g_hudMargin = .04f;  // size; margin, as a fraction of the image height
static bool g_hudEdges;  // screen wider than 16/9: corners at the image edges, not the 16/9 area's
static bool HudShown(); static bool IsPaused() { return *(int *)0xdff1c8 > 0; }
// Hint at the bottom: its letters, then its icon, are drawn after everything else of the interface. Only they are moved
// there: the character selection grid and the compass wheel also go down there and must not come apart.
static unsigned g_hintAt = ~0u;  // frame whose hint letters were moved
static const unsigned long long kTextPs = 0xd1b2baffef3dfb78ull;  // font letters
static bool HudCorner(float x, float &s, float &tx, float &ty) {  // shrunk corner of the portrait on that side
    static const float kX = .77f, kRing = .1014f, kTop = .842f;  // center and radius of the portrait; original top edge
    float z = g_hudSize, m = 2 * g_hudMargin, r = HudRatio(); s = z;
    tx = 1 - m / r - z * (kX + kRing / r) + (g_hudEdges ? 1 / g_hudK - 1 : 0); if (x < 0) tx = -tx;
    ty = 1 - m - z * kTop; return true;
}
static bool HudZone(float x, float y, float &s, float &tx, float &ty, bool letters = false) {  // original place, from -1 to 1 in the 16/9 area
    static const float kTop = .842f, kBottom = .80f;  // original edges
    if (!g_enabled || g_film || !HudShown()) return false;
    float z = g_hudSize, m = 2 * g_hudMargin;
    if (y > .3f && fabsf(x) > .44f) return HudCorner(x, s, tx, ty);
    if (y > .5f && !IsPaused()) { s = z; tx = 0; ty = 1 - m - z * kTop; return true; }  // compass items; when paused, coin total
    if (y < -.4f && !IsPaused() && (letters || g_hintAt == g_frame)) {  // hint, which would touch the edges beyond; when paused, the found items are there
        s = z = min(z, 1.1f); tx = 0; ty = z * kBottom + m - 1;
        if (letters) g_hintAt = g_frame;
        return true;
    }
    return false;
}
// Character selection and compass wheel: dozens of pieces the HUD does not have. They fly in from the portrait or from below,
// through the HUD's zones: each frame, all of them get one move, that of the portrait while their middle is on it, fading
// to none as it leaves. The HUD's own pieces keep their place from frame to frame and are recognized by it.
static std::vector<std::pair<float, float>> g_spots, g_spotsNow;  // pieces of the last frame without such a screen, of this one
static int g_strange, g_strangeBefore;  // pieces at no known place, in this frame and in the previous one if it showed a screen
static float g_sumX, g_sumY, g_midX, g_midY;  // their middle, summed in this frame, of the previous one
static float g_runW = -1, g_runX;  // move of the screen's pieces in this frame (-1: not decided yet), side of its portrait
static bool HudSpot(float x, float y) {
    for (auto &p : g_spots) if (fabsf(p.first - x) < .003f && fabsf(p.second - y) < .003f) return true;
    return false;
}
static void HudSpotsFrame() {
    bool screen = g_strange >= 12 && g_spotsNow.size() >= 24;  // the HUD of two players is about 16 pieces, a screen adds 30 or more
    if (!screen) g_spots.swap(g_spotsNow);
    if (g_strange) g_midX = g_sumX / g_strange, g_midY = g_sumY / g_strange;
    g_spotsNow.clear(); g_strangeBefore = screen ? g_strange : 0; g_strange = 0; g_sumX = g_sumY = 0; g_runW = -1;
}
static bool HudScreenPiece(float x, float y, float &s, float &tx, float &ty) {  // false: an ordinary HUD piece
    if (!g_enabled || g_film || !HudShown()) return false;
    bool known = HudSpot(x, y);
    g_spotsNow.push_back({x, y});
    if (!known) g_strange++, g_sumX += x, g_sumY += y;
    if (known || g_strangeBefore < 12 || g_hintAt == g_frame) return false;
    auto weight = [](float x, float y, float &side) {  // 1 on the portrait, 0 once out of its corner
        side = x < 0 ? -1.f : 1.f;
        float t = 1 - min(1.f, max(0.f, (hypotf(x - .77f * side, y - .741f) - .1f) / .23f)); return t * t * (3 - 2 * t);
    };
    if (g_runW < 0) g_runW = weight(g_midX, g_midY, g_runX);  // their middle in the previous frame decides for all
    float w = g_runW, side = g_runX;
    if (hypotf(x - g_midX, y - g_midY) > .5f) w = weight(x, y, side);  // apart from them: a portrait flying to the grid
    HudCorner(side, s, tx, ty);
    s = 1 + (s - 1) * w; tx *= w; ty *= w;
    return true;
}
// Text: triangles already on screen, redrawn from a moved copy.
static bool HudText(Dev *d, UINT first, UINT prims) {
    IDirect3DVertexBuffer9 *b = nullptr; UINT off = 0, st = 0, n = prims * 3; void *p; static Blob c;
    d->GetStreamSource(0, &b, &off, &st); if (!b) return false;
    bool ok = st >= 8 && SUCCEEDED(b->Lock(off + first * st, n * st, &p, D3DLOCK_READONLY | D3DLOCK_NOOVERWRITE));
    if (ok) { c.assign((char *)p, (char *)p + n * st); b->Unlock(); }
    float x0 = 9, x1 = -9, x, y0 = 9, y1 = -9, s, tx, ty;
    for (UINT i = 0; ok && i < n; i++) { auto v = (float *)&c[i * st]; x0 = min(x0, v[0]); x1 = max(x1, v[0]); y0 = min(y0, v[1]); y1 = max(y1, v[1]); }
    x = x1 < 0 ? x0 : x0 > 0 ? x1 : 0;  // outer edge: a long coin counter extends toward the center
    auto h = g_cur ? g_hash.find(g_cur) : g_hash.end();
    ok = ok && HudZone(x, (y0 + y1) / 2, s, tx, ty, h != g_hash.end() && h->second == kTextPs);
    if (ok) {
        for (UINT i = 0; i < n; i++) { auto v = (float *)&c[i * st]; v[0] = (v[0] * s + tx) * g_hudK; v[1] = v[1] * s + ty; }
        o_DPUP ? o_DPUP(d, D3DPT_TRIANGLELIST, prims, c.data(), st) : d->DrawPrimitiveUP(D3DPT_TRIANGLELIST, prims, c.data(), st);
        d->SetStreamSource(0, b, off, st);  // DrawPrimitiveUP detached it
    }
    b->Release();
    return ok;
}
// Photo mode: the letter photo.h writes before and after its panel, alone in the top right corner of the 16/9 area.
static bool PanelMarker(Dev *d, UINT first, UINT prims) {
    auto h = g_cur ? g_hash.find(g_cur) : g_hash.end();
    if (prims != 2 || h == g_hash.end() || Rules::NameOf(h->second) != Rules::text) return false;
    IDirect3DVertexBuffer9 *b = nullptr; UINT off = 0, st = 0; void *p; bool all = false;
    d->GetStreamSource(0, &b, &off, &st); if (!b) return false;
    if (st >= 8 && SUCCEEDED(b->Lock(off + first * st, 6 * st, &p, D3DLOCK_READONLY | D3DLOCK_NOOVERWRITE))) {
        all = true;
        for (UINT i = 0; i < 6; i++) { auto v = (float *)((char *)p + i * st); all &= v[0] > .975f && v[1] > .93f; }
        b->Unlock();
    }
    b->Release();
    return all;
}
template <class F> static bool HudDraw(Dev *d, UINT first, UINT prims, bool list, F draw) {
    if (g_inner || !g_onBack) return false;
    if (prims == 1 && !g_step) { draw(); HudComposed(d); return true; }  // composition: one big triangle
    if (g_noHud && g_step == 2 && (!IsPaused() || g_photo)) {
        // Photo mode: the game draws the texts queued by photo.h first, between two markers; only they show.
        if (!Photo::Active()) return true;
        if (list && PanelMarker(d, first, prims)) { g_panel++; return true; }
        return g_panel != 1;
    }
    IDirect3DVertexShader9 *v = nullptr; d->GetVertexShader(&v); if (!v) return false;
    int kind = VsKind(v); v->Release();
    bool mark = g_step == 1 && g_lastStep == 2;
    if (mark && kind != 2) return false;
    if (kind == 2) {  // moves the object without distorting it
        float c[4][4], w[4], p[4][4]; d->GetVertexShaderConstantF(0, c[0], 4); d->GetVertexShaderConstantF(51, w, 1);
        float x = 0, y = 0, q = 0; for (int i = 0; i < 4; i++) x += w[i] * c[i][0], y += w[i] * c[i][1], q += w[i] * c[i][3];
        if (q <= 0) return false;
        x /= q; y /= q;
        if (mark) { g_marks.push_back({x, y}); return false; }
        for (auto &m : g_marks) if (fabsf(m.first - x) < .002f && fabsf(m.second - y) < .002f) return false;
        float s = 1, tx = 0, ty = 0;
        // Bonus hearts: they move toward the center, each right after the previous one.
        static float lastX; float at = y > .3f && fabsf(x) > .33f && x * lastX > 0 && fabsf(x - lastX) < .08f ? (x < 0 ? -.77f : .77f) : x;
        bool hud = g_step == 2 && (HudScreenPiece(x, y, s, tx, ty) || HudZone(at, y, s, tx, ty)); lastX = hud ? x : 0;
        // Menu page texts: the game builds their camera for the image ratio at launch and keeps it after a size change, so
        // a pixel no longer covers as much width as height. Their letters are brought back to square pixels around their
        // anchor: narrowed when stretched; when squeezed, the layout still spans the width, so they are made shorter instead.
        auto h = g_cur ? g_hash.find(g_cur) : g_hash.end();
        float f = 1, fy = 1;
        if (g_wideOk && list && h != g_hash.end() && Rules::NameOf(h->second) == Rules::text) {
            D3DVIEWPORT9 vp; o_GetVP(d, &vp);  // a split-screen view is half the image
            float vw = (float)vp.Width, vh = (float)vp.Height, sx = hypotf(c[0][0] * vw, c[1][0] * vh), sy = hypotf(c[0][1] * vw, c[1][1] * vh);
            if (sx > 0 && sy > 0 && fabsf(sy / sx - 1) > .01f) f = sy / sx;
        }
        if (f > 1) fy = 1 / f, f = 1;
        if (!hud && g_hudK == 1 && f == 1 && fy == 1) return false;
        float dx = (s * x + tx) * g_hudK - s * x, to = (1 - f) * (s * x + dx), toy = (1 - fy) * (s * y + ty);  // anchors stay put
        memcpy(p, c, sizeof p);
        for (int i = 0; i < 4; i++) p[i][0] = f * (s * c[i][0] + dx * c[i][3]) + to * c[i][3], p[i][1] = fy * (s * c[i][1] + ty * c[i][3]) + toy * c[i][3];
        d->SetVertexShaderConstantF(0, p[0], 4); draw(); d->SetVertexShaderConstantF(0, c[0], 4);
        return true;
    }
    if (list && g_step == 2 && HudText(d, first, prims)) return true;
    if (g_hudK == 1 || (prims <= 2 && FullWidth(d, first, prims == 1 ? 3 : 4))) return false;  // composition, fades, black bars
    D3DVIEWPORT9 a, b; o_GetVP(d, &a); b = a;
    b.Width = (DWORD)(a.Width * g_hudK + .5f); b.X = a.X + (a.Width - b.Width) / 2;
    o_SetVP(d, &b); draw(); o_SetVP(d, &a);
    return true;
}

// --- resized window: the game really changes resolution, with its own function (the Options menu's)
static UINT g_wantW, g_wantH;
static void WantSize(HWND w) {  // inner size of the window, 720 lines at least
    RECT r; if (!g_wideOk || IsIconic(w) || !GetClientRect(w, &r) || r.right < 64 || r.bottom < 64) return;
    float k = max(1.f, 720.f / r.bottom);
    g_wantW = (UINT)(r.right * k + .5f) & ~1u; g_wantH = (UINT)(r.bottom * k + .5f) & ~1u;
}
// When paused, the game no longer shows the scene but a copy of the last frame, lost when the size changes. We let it
// redraw a few frames, menu open, ask it again for its copy (0xf7bd0c), then freeze it again.
static int g_thaw;
static void Frozen(int on) { *(int *)(*(DWORD *)0xf67a14 + 0xf90) = on; *(BYTE *)0xe59280 = (BYTE)on; }
static bool IsFrozen() { DWORD o = *(DWORD *)0xf67a14; return o && *(int *)(o + 0xf90) && *(BYTE *)0xe59280; }
// A setting changed in the pause menu: the scene is drawn again for a few frames, so the frozen copy shows it right away.
// Not with an exe we do not recognize (tools/test_ui.cpp is one): these addresses mean nothing there.
static void Thaw() { if (!g_wideOk) return; if (IsFrozen()) { Frozen(0); g_thaw = max(g_thaw, 8); } else if (g_thaw) g_thaw = max(g_thaw, 8); }
// The locks the game's function will take. During Present we already hold the render one: waiting for them would block
// everything if a loading thread holds one and waits for the render.
struct GameLocks {
    CRITICAL_SECTION *cs[3] = {(CRITICAL_SECTION *)0xe666a8, (CRITICAL_SECTION *)(*(DWORD *)0xd1b48c + 0x911d8), (CRITICAL_SECTION *)0xe68214}; int n = 0; bool ok;
    GameLocks() { while (n < 3 && TryEnterCriticalSection(cs[n])) n++; ok = n == 3; }
    ~GameLocks() { while (n) LeaveCriticalSection(cs[--n]); }
};
static void WideFrame() {  // after Present, between two frames
    HudFrame();
    static bool photo; if (photo && !g_photo && IsPaused()) g_thaw = 3;  // the menu takes a new copy of the scene, then freezes
    photo = g_photo; if (g_photo && IsPaused() && IsFrozen()) Frozen(0);
    if (g_thaw == 2) *(BYTE *)0xf7bd0c = 1;
    if (g_thaw && !--g_thaw && *(int *)0xdff1c8 > 0) Frozen(1);  // unless the player has just closed the menu
    if (!g_wantW || g_calm < 30 || GetWindowThreadProcessId(g_wnd, nullptr) != GetCurrentThreadId()) return;
    if ((g_wantW == g_ratioW && g_wantH == g_ratioH) || *(DWORD *)(kScreen + 0x160) != 1) { g_wantW = 0; return; }
    GameLocks locks; if (!locks.ok) return;  // a load holds them: we retry on the next frame
    UINT w = g_wantW, h = g_wantH; g_wantW = 0;
    // The game looks up its resolution in the display's mode list: a free size takes a borrowed slot there.
    static UINT slot = ~0u; static D3DDISPLAYMODE lent;
    auto modes = *(D3DDISPLAYMODE **)(kScreen + 0x61c); UINT n = *(UINT *)(kScreen + 0x618), now = *(UINT *)(kScreen + 0x620), i = 0;
    if (!modes || now >= n) return;
    UINT hz = modes[now].RefreshRate;
    if (slot < n) modes[slot] = lent;
    while (i < n && (modes[i].Width != w || modes[i].Height != h || modes[i].RefreshRate != hz)) i++;
    if (i == n) { if (slot >= n) slot = now; lent = modes[i = slot]; modes[i].Width = w; modes[i].Height = h; modes[i].RefreshRate = hz; }
    ((void(__fastcall *)(void *))0x52fd60)(kScreen);  // pending settings = current settings
    *(UINT *)(kScreen + 0x674) = i;
    bool frozen = IsFrozen();
    g_applying = true; ((void(__fastcall *)(void *))0x536740)(kScreen); g_applying = false;
    if (frozen) { Frozen(0); g_thaw = 4; }
}
