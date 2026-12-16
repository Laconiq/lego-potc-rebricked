// Ecrans larges : ratio reel de l'image dans tout le jeu, jusqu'a 32/9.
#pragma once
// Le jeu calcule tout avec un seul ratio. La camera recoit le vrai ; l'interface, reconnue a son "4/3 / ratio" juste apres l'appel,
// recoit au plus 16/9, puis est recentree au dessin. Adresses de LEGOPirates.exe, version Steam, charge a 0x400000.
static const float k169 = 16 / 9.f, k329 = 32 / 9.f;
static bool g_wideOk;
static float g_ratio = k169, g_hudK = 1;   // ratio de l'image ; largeur 16/9 rapportee a l'image
static BYTE *const kScreen = (BYTE *)0xf45f10;
static float g_hudRatio = k169;
static float HudRatio() { return g_hudK < 1 ? k169 : g_ratio; }
static float __fastcall H_Aspect(void *) {
    static const BYTE hud[] = {0xdc, 0x3d, 0xd8, 0x48, 0xa7, 0x00};  // fdivr qword ptr [4/3]
    auto at = (DWORD)_ReturnAddress();
    bool text = at > 0x498100 && at < 0x49e000;  // largeur des lettres
    if (at == 0x81f061) return g_ratio;          // halo du soleil et de la lune, dans la scene
    return text || !memcmp((void *)at, hud, 6) ? HudRatio() : g_ratio;
}
static bool Code(DWORD at, const char *want, const void *put, size_t n) {
    // L'adresse du jeu peut être absente dans un autre exécutable (test_ui).
    BYTE bytes[16]; SIZE_T got;
    if (n > sizeof bytes || !ReadProcessMemory(GetCurrentProcess(), (void *)at, bytes, n, &got) ||
        got != n || memcmp(bytes, want, n)) return false;
    DWORD o;
    if (!VirtualProtect((void *)at, n, PAGE_EXECUTE_READWRITE, &o)) return false;
    memcpy((void *)at, put, n); VirtualProtect((void *)at, n, o, &o);
    FlushInstructionCache(GetCurrentProcess(), (void *)at, n); return true;
}
// Cinematiques : champ vertical = pellicule * (hauteur / largeur) / focale. Au-dela de 16/9 le jeu rognait le haut et le bas ;
// on garde le champ vertical du 16/9, les cotes s'ouvrent.
static float g_filmInv = 9 / 16.f;
static int g_film;  // cinematique en cours (images restantes)
static DWORD g_filmBack = 0x92cde4;
static __declspec(naked) void T_Film() { __asm { fld g_filmInv
    fstp dword ptr [esp + 4]
    mov g_film, 3
    jmp g_filmBack } }
static void WideInit() {
    static bool done; if (done) return; done = true;
    // push esi / mov esi,ecx / cmp [esi+160],1 : remplaces par un saut
    BYTE head[8] = {0xe9, 0, 0, 0, 0, 0x90, 0x90, 0x90}; *(int *)(head + 1) = (int)H_Aspect - (0x416980 + 5);
    g_wideOk = Code(0x416980, "\x56\x8b\xf1\x83\xbe\x60\x01\x00", head, 8);
    if (g_wideOk) {
        BYTE load[6] = {0xd9, 0x05}, jump[7] = {0xe9, 0, 0, 0, 0, 0x90, 0x90};
        *(const float **)(load + 2) = &g_hudRatio;  // interface : deux lectures directes du ratio
        *(int *)(jump + 1) = (int)T_Film - (0x92cddd + 5);
        bool ok = Code(0x7cefca, "\xd9\x05\x40\x65\xf4\x00", load, 6);
        ok &= Code(0x897e9f, "\xd9\x05\x40\x65\xf4\x00", load, 6);
        ok &= Code(0x92cddd, "\xd9\x42\x48\xd9\x5c\x24\x04", jump, 7);
        if (!ok) Log("ratio : code inattendu");
    }
    Log("ratio large : %s", g_wideOk ? "ok" : "version du jeu inconnue, inactif");
}
static bool g_wantSaved;
static void WideSize(UINT w, UINT h) {  // a chaque creation ou reinitialisation de l'image
    if (!w || !h) return;
    if (g_windowed && g_wantSaved) { char v[24]; sprintf(v, "%ux%u", w, h); WritePrivateProfileStringA("remaster", "size", v, IniPath().c_str()); }
    g_wantSaved = true;  // la premiere image vient de pcconfig.txt, pas du joueur
    g_ratioW = w; g_ratioH = h; g_ratio = (float)w / h;
    g_hudK = g_wideOk && g_ratio > k169 * 1.01f ? k169 / g_ratio : 1;
    g_hudRatio = HudRatio(); g_filmInv = 1 / g_hudRatio;
    if (g_wideOk) *(DWORD *)0xdb7c70 = 3;  // AspectRatio : celui de l'image
    Log("image %ux%u ratio %.3f interface x%.3f", w, h, g_ratio, g_hudK);
}

// --- interface recentree : tout ce qui est dessine directement dans l'image finale
static std::unordered_map<void *, int> g_vsKind;  // 1 : sommets deja a l'ecran, 2 : objet pose devant la camera
static int VsKind(IDirect3DVertexShader9 *v) {
    auto it = g_vsKind.find(v); if (it != g_vsKind.end()) return it->second;
    UINT n = 0; v->GetFunction(nullptr, &n); Blob c(n); v->GetFunction(c.data(), &n);
    v->AddRef();  // l'adresse reste a lui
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
// Ordre d'une image : composition, reperes du monde (a laisser en place), effacement de la profondeur, interface.
static int g_step, g_lastStep = 2;  // 0 : avant la composition, 1 : reperes, 2 : interface
static void HudClear(DWORD flags) { if (g_step == 1 && g_onBack && (flags & D3DCLEAR_ZBUFFER)) g_step = 2; }
static void HudComposed(Dev *d) {
    if (!g_onBack) return;
    g_step = 1;  // une fois par vue en ecran partage
    if (!CineBars() || !g_film || g_hudK == 1) return;
    LONG w = g_ratioW, h = g_ratioH, x = (LONG)(w * (1 - g_hudK) / 2 + .5f); D3DRECT r[2] = {{0, 0, x, h}, {w - x, 0, w, h}};
    o_Clear(d, 2, r, D3DCLEAR_TARGET, 0xff000000, 1, 0);
}
static std::vector<std::pair<float, float>> g_marks;  // reperes deja vus : le jeu les redessine avec l'interface
static int g_calm;  // images d'affilee avec une scene 3D : pas de chargement en cours
static void HudFrame() { g_calm = g_step ? g_calm + 1 : 0; g_lastStep = g_step; g_step = 0; if (g_film) g_film--; g_marks.clear(); }
// HUD et aides du remaster : plus petits et pousses vers les bords de la zone 16/9. Chaque coin est reduit d'un bloc, donc ses
// ecarts aussi. Le jeu dit s'il dessine les panneaux des joueurs (join.h) : sans eux, c'est un menu ou un chargement, intact.
static float g_hudSize = .80f, g_hudMargin = .04f;  // taille ; marge, en part de la hauteur de l'image
static bool g_hudEdges;  // ecran plus large que 16/9 : coins aux bords de l'image, et non de la zone 16/9
static bool HudShown(); static bool IsPaused() { return *(int *)0xdff1c8 > 0; }
// Selection de personnage, roue de la boussole : le jeu les dessine aussi pendant que les panneaux sont la, en partie au centre de
// l'ecran, ou le HUD ne va jamais. Tant qu'un tel ecran est ouvert, rien n'est pris pour l'aide en bas : sa grille ou sa roue y
// descend aussi, et ne doit pas se defaire.
static unsigned g_menuAt = ~0u;  // derniere image ou l'interface a dessine au centre
static bool HudZone(float x, float y, float &s, float &tx, float &ty, bool tight = true) {  // place d'origine, de -1 a 1 dans la zone 16/9
    static const float kX = .77f, kRing = .1014f, kTop = .842f, kBottom = .80f;  // centre et rayon du portrait ; bords d'origine
    if (!g_enabled || g_film || !HudShown()) return false;
    bool menu = g_frame - g_menuAt < 4;
    float z = g_hudSize, m = 2 * g_hudMargin;
    if (y > .3f && fabsf(x) > .44f) {
        float r = HudRatio(); s = z; tx = 1 - m / r - z * (kX + kRing / r) + (g_hudEdges ? 1 / g_hudK - 1 : 0); if (x < 0) tx = -tx;
        ty = 1 - m - z * kTop; return true;
    }
    if (y > .5f && !IsPaused()) { s = z; tx = 0; ty = 1 - m - z * kTop; return true; }  // objets de la boussole ; en pause, total des pieces
    if (y < -.4f && !IsPaused() && !menu) { s = z = min(z, 1.1f); tx = 0; ty = z * kBottom + m - 1; return true; }  // aide, qui toucherait les bords au-dela ; en pause, les objets trouves sont la
    if (tight && fabsf(x) < .44f && y > -.4f && y < .3f) g_menuAt = g_frame;
    return false;
}
// Texte : triangles deja a l'ecran, redessines a partir d'une copie deplacee.
static bool HudText(Dev *d, UINT first, UINT prims) {
    IDirect3DVertexBuffer9 *b = nullptr; UINT off = 0, st = 0, n = prims * 3; void *p; static Blob c;
    d->GetStreamSource(0, &b, &off, &st); if (!b) return false;
    bool ok = st >= 8 && SUCCEEDED(b->Lock(off + first * st, n * st, &p, D3DLOCK_READONLY | D3DLOCK_NOOVERWRITE));
    if (ok) { c.assign((char *)p, (char *)p + n * st); b->Unlock(); }
    float x0 = 9, x1 = -9, x, y0 = 9, y1 = -9, s, tx, ty;
    for (UINT i = 0; ok && i < n; i++) { auto v = (float *)&c[i * st]; x0 = min(x0, v[0]); x1 = max(x1, v[0]); y0 = min(y0, v[1]); y1 = max(y1, v[1]); }
    x = x1 < 0 ? x0 : x0 > 0 ? x1 : 0;  // bord exterieur : un long compteur de pieces s'etend vers le centre
    ok = ok && HudZone(x, (y0 + y1) / 2, s, tx, ty, x1 - x0 < 1 && y1 - y0 < 1);  // un fondu ou un cadre n'ouvre pas de menu
    if (ok) {
        for (UINT i = 0; i < n; i++) { auto v = (float *)&c[i * st]; v[0] = (v[0] * s + tx) * g_hudK; v[1] = v[1] * s + ty; }
        o_DPUP ? o_DPUP(d, D3DPT_TRIANGLELIST, prims, c.data(), st) : d->DrawPrimitiveUP(D3DPT_TRIANGLELIST, prims, c.data(), st);
        d->SetStreamSource(0, b, off, st);  // DrawPrimitiveUP l'a detache
    }
    b->Release();
    return ok;
}
template <class F> static bool HudDraw(Dev *d, UINT first, UINT prims, bool list, F draw) {
    if (g_inner || !g_onBack) return false;
    if (prims == 1 && !g_step) { draw(); HudComposed(d); return true; }  // composition : un grand triangle
    IDirect3DVertexShader9 *v = nullptr; d->GetVertexShader(&v); if (!v) return false;
    int kind = VsKind(v); v->Release();
    bool mark = g_step == 1 && g_lastStep == 2;
    if (mark && kind != 2) return false;
    if (kind == 2) {  // deplace l'objet sans le deformer
        float c[4][4], w[4], p[4][4]; d->GetVertexShaderConstantF(0, c[0], 4); d->GetVertexShaderConstantF(51, w, 1);
        float x = 0, y = 0, q = 0; for (int i = 0; i < 4; i++) x += w[i] * c[i][0], y += w[i] * c[i][1], q += w[i] * c[i][3];
        if (q <= 0) return false;
        x /= q; y /= q;
        if (mark) { g_marks.push_back({x, y}); return false; }
        for (auto &m : g_marks) if (fabsf(m.first - x) < .002f && fabsf(m.second - y) < .002f) return false;
        float s = 1, tx = 0, ty = 0;
        // Coeurs bonus : ils avancent vers le centre, chacun juste apres le precedent.
        static float lastX; float at = y > .3f && fabsf(x) > .33f && x * lastX > 0 && fabsf(x - lastX) < .08f ? (x < 0 ? -.77f : .77f) : x;
        bool hud = g_step == 2 && HudZone(at, y, s, tx, ty); lastX = hud ? x : 0;
        if (!hud && g_hudK == 1) return false;
        float dx = (s * x + tx) * g_hudK - s * x;
        memcpy(p, c, sizeof p); for (int i = 0; i < 4; i++) p[i][0] = s * c[i][0] + dx * c[i][3], p[i][1] = s * c[i][1] + ty * c[i][3];
        d->SetVertexShaderConstantF(0, p[0], 4); draw(); d->SetVertexShaderConstantF(0, c[0], 4);
        return true;
    }
    if (list && g_step == 2 && HudText(d, first, prims)) return true;
    if (g_hudK == 1 || (prims <= 2 && FullWidth(d, first, prims == 1 ? 3 : 4))) return false;  // composition, fondus, bandes noires
    D3DVIEWPORT9 a, b; o_GetVP(d, &a); b = a;
    b.Width = (DWORD)(a.Width * g_hudK + .5f); b.X = a.X + (a.Width - b.Width) / 2;
    o_SetVP(d, &b); draw(); o_SetVP(d, &a);
    return true;
}

// --- fenetre redimensionnee : le jeu change vraiment de resolution, avec sa propre fonction (celle du menu Options)
static UINT g_wantW, g_wantH;
static void WantSize(HWND w) {  // taille interieure de la fenetre, 720 lignes au moins
    RECT r; if (!g_wideOk || IsIconic(w) || !GetClientRect(w, &r) || r.right < 64 || r.bottom < 64) return;
    float k = max(1.f, 720.f / r.bottom);
    g_wantW = (UINT)(r.right * k + .5f) & ~1u; g_wantH = (UINT)(r.bottom * k + .5f) & ~1u;
}
// En pause, le jeu n'affiche plus la scene mais une copie de la derniere image, perdue quand la taille change. On le laisse
// redessiner quelques images, menu ouvert, on lui redemande sa copie (0xf7bd0c), puis on refige.
static int g_thaw;
static void Frozen(int on) { *(int *)(*(DWORD *)0xf67a14 + 0xf90) = on; *(BYTE *)0xe59280 = (BYTE)on; }
static bool IsFrozen() { DWORD o = *(DWORD *)0xf67a14; return o && *(int *)(o + 0xf90) && *(BYTE *)0xe59280; }
// Les verrous que la fonction du jeu va prendre. Pendant Present on tient deja celui du rendu : les attendre bloquerait
// tout si un fil de chargement en tient un et attend le rendu.
struct GameLocks {
    CRITICAL_SECTION *cs[3] = {(CRITICAL_SECTION *)0xe666a8, (CRITICAL_SECTION *)(*(DWORD *)0xd1b48c + 0x911d8), (CRITICAL_SECTION *)0xe68214}; int n = 0; bool ok;
    GameLocks() { while (n < 3 && TryEnterCriticalSection(cs[n])) n++; ok = n == 3; }
    ~GameLocks() { while (n) LeaveCriticalSection(cs[--n]); }
};
static void WideFrame() {  // apres Present, entre deux images
    HudFrame();
    if (g_thaw == 2) *(BYTE *)0xf7bd0c = 1;
    if (g_thaw && !--g_thaw && *(int *)0xdff1c8 > 0) Frozen(1);  // sauf si le joueur vient de fermer le menu
    if (!g_wantW || g_calm < 30 || GetWindowThreadProcessId(g_wnd, nullptr) != GetCurrentThreadId()) return;
    if ((g_wantW == g_ratioW && g_wantH == g_ratioH) || *(DWORD *)(kScreen + 0x160) != 1) { g_wantW = 0; return; }
    GameLocks locks; if (!locks.ok) return;  // un chargement les tient : on reessaie a l'image suivante
    UINT w = g_wantW, h = g_wantH; g_wantW = 0;
    // Le jeu cherche sa resolution dans la liste des modes de l'ecran : une taille libre y occupe une place d'emprunt.
    static UINT slot = ~0u; static D3DDISPLAYMODE lent;
    auto modes = *(D3DDISPLAYMODE **)(kScreen + 0x61c); UINT n = *(UINT *)(kScreen + 0x618), now = *(UINT *)(kScreen + 0x620), i = 0;
    if (!modes || now >= n) return;
    UINT hz = modes[now].RefreshRate;
    if (slot < n) modes[slot] = lent;
    while (i < n && (modes[i].Width != w || modes[i].Height != h || modes[i].RefreshRate != hz)) i++;
    if (i == n) { if (slot >= n) slot = now; lent = modes[i = slot]; modes[i].Width = w; modes[i].Height = h; modes[i].RefreshRate = hz; }
    ((void(__fastcall *)(void *))0x52fd60)(kScreen);  // reglages en attente = reglages actuels
    *(UINT *)(kScreen + 0x674) = i;
    bool frozen = IsFrozen();
    g_applying = true; ((void(__fastcall *)(void *))0x536740)(kScreen); g_applying = false;
    if (frozen) { Frozen(0); g_thaw = 4; }
}
