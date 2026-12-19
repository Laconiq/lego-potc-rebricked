// Seamless harbor. The pier, the mansion and the fort are one level (remaster/PATCH.DAT, tools/seamless_patch.py): the
// three sceneries are loaded together, and here each one is cut to its own ground and the mansion's is lowered to the
// pier's height. Without that archive nothing is tagged and nothing here changes a draw.
// Development build only: the commands ("seam ..."), the free camera, and the first approach, where the neighboring
// zone that the game keeps loaded in its second world is drawn in place.
// Addresses in LEGOPirates.exe (Steam), docs/memory/symbols.tsv:
//   0xf766f0 the two worlds (0x580 each): +4 flags (3 loaded, 15 played), +8 level number, +0x560 its scene; 0xf76554 the one played
//   0xf76548 level being loaded, -1 when none
//   [0xf67a14]+0x10 the scenes drawn: 0x66cf90 adds one, 0x66ac70 removes one, 0x66ad00 tells if one is there
//   0x7c7fe0 frees a world
#pragma once
#include <mutex>
namespace Seam {
static bool cut = true;                    // merged harbor: each zone cut to its own ground ("seam off": drawn whole)
static bool on;                            // dev, "seam on": the neighboring zone of the second world drawn in place
static DWORD linked;                       // scene we added to the list, 0 when none
static int filmLeft, filmFrame;  // "seam film <frames>": one capture per frame, shots/film_000.png...
static int forced = -1;                    // zone of the scene the mod loads itself
static int counts[3];                      // merged harbor: buffers tagged per zone
static bool loadAsk;                       // "seam load": load B and C into the level played, on the game's thread
static DWORD extra[3];                     // scenes of B and C loaded by the mod
static bool merged;                        // Hub_A played with B and C loaded in it, and "seam on"
static int why;                            // "seam why": the next frame's cut draws in remaster.log
static int seaDump; static unsigned long long dumpShader;  // "seam seadump [shader]": the next frame's sea draws (or that shader's) to shots/sea_<level>_<n>.bin
static bool drawn[3];                      // harbor zones drawn this frame: A, B, C
static std::unordered_map<void *, int> owner;  // geometry buffer -> level loaded when it was created
static std::mutex lock;

static DWORD W(DWORD a) { return (DWORD)Menu::I(a); }
static DWORD List() { DWORD r = W(0xf67a14); return r ? r + 0x10 : 0; }
static int Zone(int level) { return level >= 2 && level <= 7 ? (level - 2) / 2 : -1; }  // 0 A, 1 B, 2 C, with their Freeplay versions
#ifndef RELEASE
static bool Known() {
    static const bool ok = Menu::Same(0x66cf90, "\x6a\xff\x68\x48\x9c\xa1\x00", 7) && Menu::Same(0x66ac70, "\x53\x56\x8b\x74\x24\x0c\x57\x8b\xf9", 9) &&
                           Menu::Same(0x66ad00, "\x8b\x41\x24\x85\xc0", 5) && Menu::Same(0x7c7fe0, "\x6a\xff\x68\x90\xf2\xa1\x00", 7);
    return ok;
}

static bool Listed(DWORD scene) { DWORD l = List(); return l && scene && ((bool(__thiscall *)(DWORD, DWORD))0x66ad00)(l, scene); }
// Adding a scene to the list (0x66cf90) sets +0x30 and +0x31 and, on each of its 256 parts (+0x44), clears +0x14 and
// +0x15; removing it (0x66ac70) does the opposite. The neighbor's scene stays drawn (+0x30, parts' +0x15 clear) but is
// kept out of the game's update (+0x31 clear, parts' +0x14 set): its level scripts are not the ones played.
static DWORD wanted;  // scene of the neighboring zone to draw
static void Quiet(DWORD s) {
    *(BYTE *)(s + 0x31) = 0;
    for (int i = 0; i < 256; i++) if (DWORD c = W(s + 0x44 + 4 * i)) *(BYTE *)(c + 0x14) = 1;
}
static void Unlink() {
    if (!linked) return;
    if (DWORD l = List()) ((void(__thiscall *)(DWORD, DWORD))0x66ac70)(l, linked);
    Log("seam: scene %lx no longer drawn", linked); linked = 0;
}
static void __cdecl OnFree(DWORD world) { DWORD s = W(world + 0x560); if (s == wanted) wanted = 0; if (s == linked) Unlink(); }  // a world about to be freed
static __declspec(naked) void H_Free() { __asm {
    pushad
    push dword ptr [esp + 0x24]
    call OnFree
    add esp, 4
    popad
    push -1
    push 0xa1f290
    push 0x7c7fe7
    ret } }
#endif
static void H_Find();
static void Patch(DWORD at, const BYTE *code, size_t n) {
    DWORD o; VirtualProtect((void *)at, n, PAGE_EXECUTE_READWRITE, &o); memcpy((void *)at, code, n); VirtualProtect((void *)at, n, o, &o);
    FlushInstructionCache(GetCurrentProcess(), (void *)at, n);
}

// The merged harbor is the level played when it is Hub_A or its night version and B's scenery was loaded with it.
// Checked once a frame, from the first draw.
// B's two rooms, far west of its plaza and outside its area: the extras bar and the film room, entered by B's doors
// (x0, x1, z0, z1, as B_ROOMS in tools/seamless_patch.py). While a player is inside, B is drawn whole and A and C not
// at all: the rooms look as in the original Hub_B, their windows included.
static const float rooms[4] = {-80, -41.5f, -8, 7};
static bool inRooms;
static void Refresh() {
    static unsigned frame = ~0u; if (frame == g_nSwap) return; frame = g_nSwap;
    DWORD cur = counts[1] > 0 ? W(0xf76554) : 0; int level = cur ? (int)W(cur + 8) : -1;  // buffers are only tagged on a known exe
    bool now = cut && (level == 2 || level == 3);
    if (now != merged) Log("seam: merged harbor %s, buffers A %d B %d C %d", now ? "on" : "off", counts[0], counts[1], counts[2]);
    merged = now;
    bool in = false;
    for (int slot = 0; merged && slot < 8; slot++) {  // the characters by slot, 0x400 at +0x50: controlled by a player
        BYTE *who = ((BYTE **)0xf772f0)[slot];
        if (!who || !(*(DWORD *)(who + 0x50) & 0x400)) continue;
        const float *p = (const float *)(who + 0x24);
        if (p[0] > rooms[0] && p[0] < rooms[1] && p[2] > rooms[2] && p[2] < rooms[3]) in = true;
    }
    if (in != inRooms) Log("seam: B's rooms %s", in ? "entered" : "left");
    inRooms = in;
}

#ifndef RELEASE
// Each frame, on the game's thread: the other world is drawn when it is a neighboring harbor zone, fully loaded.
static void Tick() {
    if (why) why--;
    if (seaDump) seaDump--;
    if (!Known()) return;
    static bool hooked;
    if (!hooked) {
        hooked = true;
        BYTE j[7] = {0xe9}; *(DWORD *)(j + 1) = (DWORD)H_Free - (0x7c7fe0 + 5); j[5] = j[6] = 0x90; Patch(0x7c7fe0, j, 7);
    }
    DWORD worlds = W(0xf766f0), cur = W(0xf76554);
    DWORD other = !worlds || !cur ? 0 : cur == worlds ? worlds + 0x580 : worlds;
    int a = cur ? Zone((int)W(cur + 8)) : -1, b = other ? Zone((int)W(other + 8)) : -1;
    if (loadAsk) {  // B and C into the level played: the game's loader of the _cam and _TEX scenes (0x493930)
        loadAsk = false;
        static const char *path[3] = {nullptr, "levels\\hub\\hub_b\\hub_b.gsc", "levels\\hub\\hub_c\\hub_c.gsc"};
        for (int z = 1; z <= 2; z++) {
            if (extra[z]) continue;
            forced = z; DWORD t0 = GetTickCount();
            extra[z] = ((DWORD(__cdecl *)(const char *))0x493930)(path[z]);
            forced = -1;
            Log("seam: loaded %s: scene %lx (vtable %lx) in %lu ms, %d buffers", path[z], extra[z], extra[z] ? W(extra[z]) : 0, GetTickCount() - t0, counts[z]);
        }
    }
    bool want = !merged && on && List() && a >= 0 && b >= 0 && a != b && (W(other + 4) & 3) == 3 && (int)W(0xf76548) == -1;
    DWORD scene = want ? W(other + 0x560) : 0;
    if (scene != wanted) Log("seam: %s scene %lx of level %d", scene ? "drawing" : "no longer drawing", scene ? scene : wanted, other ? (int)W(other + 8) : -1);
    wanted = scene;
    if (linked && cur && linked == W(cur + 0x560)) linked = 0;  // the zone we drew is now the one played: the game owns its scene
    if (linked && linked != wanted) Unlink();
    if (wanted && !linked) {
        if (!Listed(wanted)) ((void(__thiscall *)(DWORD, DWORD, int))0x66cf90)(List(), wanted, 1);
        linked = wanted;
    }
    if (linked) Quiet(linked);
    drawn[0] = drawn[1] = drawn[2] = false; if (want) drawn[a] = drawn[b] = true;
}
#endif

// Geometry buffers: which level they belong to.
static HRESULT(STDMETHODCALLTYPE *o_CreateVB)(Dev *, UINT, DWORD, DWORD, D3DPOOL, IDirect3DVertexBuffer9 **, HANDLE *);
static HRESULT(STDMETHODCALLTYPE *o_CreateIB)(Dev *, UINT, DWORD, D3DFORMAT, D3DPOOL, IDirect3DIndexBuffer9 **, HANDLE *);
static std::unordered_map<void *, DWORD> usage;  // creation flags of each tagged buffer, for "seam why"
// Middle of each mesh drawn from a buffer, in its own coordinates (key: first vertex and vertex count). A placed object
// is judged by where its middle stands, not by its translation: some are modelled away from their origin (the posts of
// the mansion's terrace have their translation on the pier).
struct Center { float p[3]; bool ok; };
static std::unordered_map<void *, std::unordered_map<unsigned long long, Center>> centers;
// Merged harbor: Hub_A's tech .led declares B's and C's scenes too (remaster/PATCH.DAT, tools/led.py). The buffers they
// create are tagged with the zone of the file read: the game looks a file up by the hash of its path (0x472400), which
// gets the path.
static volatile int reading = -1;  // zone of the scene file being read: 0 A, 1 B, 2 C, -1 another file
static int made;                    // buffers created since the last file lookup, for the log
static void __cdecl Looked(const char *path) {
    char u[MAX_PATH]; int i = 0; for (; path && path[i] && i < MAX_PATH - 1; i++) u[i] = (char)toupper((unsigned char)path[i]); u[i] = 0;
    int z = -1;
    if (strstr(u, "HUB\\HUB_B\\HUB_B_NXG.GSC") || strstr(u, "HUB\\HUB_B\\FREEPLAY\\HUB_B_FREEPLAY_NXG.GSC")) z = 1;  // day, night
    else if (strstr(u, "HUB\\HUB_C\\HUB_C_NXG.GSC") || strstr(u, "HUB\\HUB_C\\FREEPLAY\\HUB_C_FREEPLAY_NXG.GSC")) z = 2;
    else if (strstr(u, "HUB\\HUB_A\\") && strstr(u, ".GSC")) z = 0;
    else if (strstr(u, "HUB\\HUB_B\\TECH\\HUB_B_TECH_NXG.GSC")) z = 11;  // 10 + zone: tech objects, moved with their zone, not cut
    else if (strstr(u, "HUB\\HUB_C\\TECH\\HUB_C_TECH_NXG.GSC")) z = 12;
#ifndef RELEASE
    if (strstr(u, "LEVELS\\HUB\\") || made) Log("seam file %s (%d buffers made before, as %d)", path, made, reading);  // every harbor file the game looks up, in order
#endif
    made = 0;
    reading = z;
}
static __declspec(naked) void H_Find() { __asm {
    pushad
    push dword ptr [esp + 0x24]
    call Looked
    add esp, 4
    popad
    mov edx, dword ptr [esp + 4]
    mov al, byte ptr [edx]
    push 0x472406
    ret } }
static void Own(void *b, DWORD u = 0) {
    std::lock_guard<std::mutex> g(lock);
    int z = forced >= 0 ? forced : reading, loading = (int)W(0xf76548);
    // B's and C's sceneries are part of the merged harbor only when Hub_A (2) or its night (3) loads them: without the
    // archive they are the levels Hub_B and Hub_C, and nothing must be cut
    if (z > 0 && forced < 0 && loading != 2 && loading != 3) z = -1;
    if (z >= 10) owner[b] = 190 + z;  // 200 + zone
    else if (z >= 0) { owner[b] = 100 + z; counts[z]++; } else owner[b] = loading;  // 100 + zone: a scene of the merged harbor
    usage[b] = u; made++;
    centers.erase(b);  // a buffer at an address seen before: its meshes are new
}
static HRESULT STDMETHODCALLTYPE H_CreateVB(Dev *d, UINT n, DWORD u, DWORD f, D3DPOOL p, IDirect3DVertexBuffer9 **b, HANDLE *s) {
    HRESULT hr = o_CreateVB(d, n, u, f, p, b, s); if (SUCCEEDED(hr) && b && *b) Own(*b, u); return hr;
}
static HRESULT STDMETHODCALLTYPE H_CreateIB(Dev *d, UINT n, DWORD u, D3DFORMAT f, D3DPOOL p, IDirect3DIndexBuffer9 **b, HANDLE *s) {
    HRESULT hr = o_CreateIB(d, n, u, f, p, b, s); if (SUCCEEDED(hr) && b && *b) Own(*b, u); return hr;
}
#ifndef RELEASE
// A crash of the game while working on this: its address and the game functions on the stack, in remaster.log.
static LONG CALLBACK Crash(EXCEPTION_POINTERS *e) {
    if (e->ExceptionRecord->ExceptionCode != EXCEPTION_ACCESS_VIOLATION) return EXCEPTION_CONTINUE_SEARCH;
    static bool once; if (once) return EXCEPTION_CONTINUE_SEARCH; once = true;
    auto c = e->ContextRecord; char s[1024]; int n = sprintf(s, "seam crash at %lx eax=%lx ecx=%lx edx=%lx esi=%lx edi=%lx, from", c->Eip, c->Eax, c->Ecx, c->Edx, c->Esi, c->Edi);
    auto sp = (DWORD *)c->Esp; auto top = (DWORD *)((NT_TIB *)NtCurrentTeb())->StackBase;
    for (DWORD *q = sp; q < top && q < sp + 0x800 && n < 1000; q++) {
        DWORD a = *q; if (a < 0x401006 || a >= 0xa32000) continue;
        auto b = (BYTE *)a; if (b[-5] == 0xe8 || (b[-6] == 0xff && (b[-5] & 0x38) == 0x10) || (b[-2] == 0xff && (b[-1] & 0xf8) == 0xd0) || (b[-3] == 0xff && (b[-2] & 0x38) == 0x10)) n += sprintf(s + n, " %lx", a);
    }
    Log("%s", s); return EXCEPTION_CONTINUE_SEARCH;
}
#endif
// The scene of the merged harbor that the draw in progress belongs to, for the water (src/fx.h): 0 outside the merge.
static int WaterZone(Dev *d) {
    if (!merged) return 0;
    IDirect3DVertexBuffer9 *b = nullptr; UINT off, st; if (FAILED(d->GetStreamSource(0, &b, &off, &st)) || !b) return 0;
    int level; { std::lock_guard<std::mutex> g(lock); auto it = owner.find(b); level = it == owner.end() ? 0 : it->second; }
    b->Release(); return level;
}
static void Install(Dev *d) {
    static bool once, known;
    if (!once) {  // before any level is loaded; another exe than the one these addresses come from is left alone
        once = true;
        if ((known = Menu::Same(0x472400, "\x8b\x54\x24\x04\x8a\x02\x53\x55", 8))) {
            BYTE f[6] = {0xe9}; *(DWORD *)(f + 1) = (DWORD)H_Find - (0x472400 + 5); f[5] = 0x90; Patch(0x472400, f, 6);
        }
#ifndef RELEASE
        AddVectoredExceptionHandler(1, Crash);
#endif
    }
    if (!known) return;
    g_waterZoneOf = WaterZone; Hook(d, 26, H_CreateVB, o_CreateVB); Hook(d, 27, H_CreateIB, o_CreateIB);
}

// Inverse of a 4x4 matrix (rows), false if it has none.
static bool Inverse(const float m[4][4], float r[4][4]) {
    float a[4][8];
    for (int i = 0; i < 4; i++) for (int j = 0; j < 8; j++) a[i][j] = j < 4 ? m[i][j] : (j - 4 == i);
    for (int c = 0; c < 4; c++) {
        int p = c; for (int i = c + 1; i < 4; i++) if (fabsf(a[i][c]) > fabsf(a[p][c])) p = i;
        if (fabsf(a[p][c]) < 1e-12f) return false;
        if (p != c) for (int j = 0; j < 8; j++) std::swap(a[p][j], a[c][j]);
        float k = 1 / a[c][c]; for (int j = 0; j < 8; j++) a[c][j] *= k;
        for (int i = 0; i < 4; i++) if (i != c) { float f = a[i][c]; for (int j = 0; j < 8; j++) a[i][j] -= f * a[c][j]; }
    }
    for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) r[i][j] = a[i][j + 4];
    return true;
}
// The ground of a neighboring zone, where it replaces the stand-in that Hub_A draws of it: a convex area of the map seen
// from above, planes a x + c z + d >= 0. Outside it, Hub_A's stand-in stays, so that no ground is missing.
struct Area { int n; float p[4][3]; };
static Area areas[4] = {
    {},
    {2, {{-1, 0, -13.5f}, {8.5f, 27.5f, 8.5f * 13 + 27.5f * 7.8f}}},  // Hub_B, west: up to the gate of the pier, south edge of its shore
    // Hub_C, east: east of x 3.4, or of a line through its gate (3.4, -3.8) leaning west to (2.2, 4) (Hub_C's areas are
    // the union of their planes). The straight cut alone went through the rock north of the gate and left it hollow,
    // an arch with the sea showing through; the leaning one alone, south of the gate, brought Hub_A's rough copy of the
    // fort's bushes onto the bay's wall
    {2, {{1, 0, -3.4f}, {7.8f, 1.2f, -21.96f}}},
    // Hub_C's sea, from further west, through the gate to (-0.5, 10): Hub_A's sea gets lighter toward its rough copy of
    // the fort's rock and showed as a bright band along the cut. South of the gate both lines run into the void
    {1, {{13.8f, 3.9f, -32.1f}}},
};
// Height of each zone in the merged harbor: B was built 0.12-0.16 higher than A and C (docs/seamless-harbor.md, "Heights").
// Its ground and camera rails are lowered in the data (tools/seamless_patch.py, B_LIFT); its drawing here.
static float lift[3] = {0, -0.14f, 0};
static float world[4][4]; static bool lifted;  // the world matrix of the draw in progress, before the lift
static float overlap = 0.15f;  // how far each zone is drawn past a cut
static bool whole = true;       // "seam whole 0": placed objects cut by the planes like the ground
static int ainside = 0;         // "seam ainside <bits>": Hub_A's placed objects also drawn inside B's (2) and C's (4) areas
static int inside = 0;          // "seam inside <bits>": Hub_A's ground also drawn inside B's (2) and C's (4) areas
// Under C's sea, Hub_A's sea bed too (#159). C's bed is shallower than A's, and the step where they meet at the cut has
// no face: through the water the eye went under C's edge into the void, a bright line running out from the fort's gate.
// Inside C's area, A's meshes lying under the water (middle below y) are drawn too, below y; C's bed, higher, still
// covers them where it is, with its shallows and foam. "seam bed <mode> <y>": 1 that, 2 also C's ground only above y
// (one bed, A's: the line goes too, but so do C's shallows and the foam on its rock), 0 neither
static float bedY = -0.2f, bedZ = -1000; static int bedMode = 1;  // bedZ: "seam bedz <z>", A's bed only north of z
static int oneSea = -1;                      // "seam sea <zone>": the zone whose sea is drawn over the whole harbor (-1: each its own)
// One sea and one sea floor (#159). Each scene has its own sea sheet (shader b685478bfc86db6a for A and C, its own for
// B; stride 32, no world translation), with its own wave scale and tint, and its own floor: C a shelf of sand around the
// fort (779016e45dcd82d3, flat at y -0.76), A almost none under its harbor. The tint of the water is the floor seen
// through it, so the cut between the scenes showed as a line. Both are rebuilt here from the game's own buffers, once
// per load of the harbor (docs/seamless-harbor.md, "One sea, one sea floor"):
// - the sea: each sheet's triangles that touch its own zone, plus another sheet's where the zone's own sheet has a hole,
//   all with A's wave coordinates, tint and opacity; drawn at A's sheet draw with its state, B's and C's skipped;
// - the floor: a grid under the whole harbor in the vertex format and look of C's shelf, just under it (y -0.80), deeper
//   toward the southern beaches and out at sea; drawn right after the shelf's western piece, with its state. The
//   shelf is drawn whole. The scenes' deep floors (8e5aa83352357cb1) are left out, except A's south of z -6: it rises
//   to the southern beaches, and its drop draws their foam.
// "seam ownsea 0" / "seam ownbed 0" (development) bring back the scenes' own, cut, to compare.
static int ownSea = 1, ownBed = 1;  // ownNow (declared in dev.h): 1 the current draw is A's sheet, ours drawn instead; 2 C's shelf, ours after it
struct OwnMesh { UINT stride; IDirect3DVertexBuffer9 *vb; IDirect3DIndexBuffer9 *ib; UINT verts, tris; };
static OwnMesh own[2] = {{32}, {40}};
struct Source { void *vb; UINT start, count; INT base; std::vector<BYTE> v; std::vector<int> tri; };  // a game draw read back
static Source seaSrc[3], shelfSrc; static bool seaBuilt, floorBuilt;
static void OwnFree(OwnMesh &o) { if (o.vb) o.vb->Release(); if (o.ib) o.ib->Release(); o.vb = nullptr; o.ib = nullptr; o.verts = o.tris = 0; }
static bool Same(const Source &s, void *vb, UINT start, UINT count, INT base) { return s.vb == vb && s.start == start && s.count == count && s.base == base && !s.v.empty(); }
static bool ReadDraw(Dev *d, Source &s, UINT start, UINT count, INT base, UINT first, UINT verts) {  // vertices and 16-bit triangles
    IDirect3DVertexBuffer9 *b = nullptr; UINT off, st; IDirect3DIndexBuffer9 *ib = nullptr; void *p; bool ok = false;
    if (FAILED(d->GetStreamSource(0, &b, &off, &st)) || !b) return false;
    d->GetIndices(&ib); D3DINDEXBUFFER_DESC iq{}; if (ib) ib->GetDesc(&iq);
    s = {b, start, count, base};
    if (ib && iq.Format == D3DFMT_INDEX16 && SUCCEEDED(b->Lock(off + (UINT)(base + (INT)first) * st, verts * st, &p, D3DLOCK_READONLY))) {
        s.v.assign((BYTE *)p, (BYTE *)p + verts * st); b->Unlock();
        if (SUCCEEDED(ib->Lock(start * 2, count * 6, &p, D3DLOCK_READONLY))) {
            const WORD *w = (const WORD *)p; s.tri.resize(count * 3); ok = true;
            for (UINT i = 0; i < count * 3; i++) { int k = (int)w[i] - (int)first; s.tri[i] = k; ok &= k >= 0 && k < (int)verts; }
            ib->Unlock();
        }
    }
    b->Release(); if (ib) ib->Release();
    if (!ok) s.v.clear();
    return ok;
}
static bool OwnUpload(Dev *d, OwnMesh &o, const std::vector<BYTE> &v, const std::vector<WORD> &ix) {
    OwnFree(o); void *p;
    if (v.empty() || ix.empty() || FAILED(d->CreateVertexBuffer((UINT)v.size(), D3DUSAGE_WRITEONLY, 0, D3DPOOL_MANAGED, &o.vb, nullptr))) return false;
    if (FAILED(d->CreateIndexBuffer((UINT)ix.size() * 2, D3DUSAGE_WRITEONLY, D3DFMT_INDEX16, D3DPOOL_MANAGED, &o.ib, nullptr))) { OwnFree(o); return false; }
    if (SUCCEEDED(o.vb->Lock(0, 0, &p, 0))) { memcpy(p, v.data(), v.size()); o.vb->Unlock(); }
    if (SUCCEEDED(o.ib->Lock(0, 0, &p, 0))) { memcpy(p, ix.data(), ix.size() * 2); o.ib->Unlock(); }
    o.verts = (UINT)(v.size() / o.stride); o.tris = (UINT)(ix.size() / 3);
    return true;
}
static WORD Half(float f) {  // float to IEEE half (wave and sand coordinates: no infinity, tiny values to zero)
    DWORD x; memcpy(&x, &f, 4); DWORD sign = (x >> 16) & 0x8000; int e = (int)((x >> 23) & 255) - 127 + 15; DWORD m = x & 0x7fffff;
    if (e <= 0) return (WORD)sign;
    if (e >= 31) return (WORD)(sign | 0x7bff);
    DWORD h = sign | (e << 10) | (m >> 13); if (m & 0x1000) h++;  // rounded
    return (WORD)h;
}
static float HalfF(WORD h) { DWORD e = (h >> 10) & 31, m = h & 1023, x = (h & 0x8000u) << 16; if (e) x |= ((e - 15 + 127) << 23) | (m << 13); float f; memcpy(&f, &x, 4); return f; }
static const float *Pos(const Source &s, UINT st, int i) { return (const float *)&s.v[(size_t)i * st]; }
// Least squares a x + b z + c over points (x, z) -> value.
static void Fit(const std::vector<float> &x, const std::vector<float> &z, const std::vector<float> &v, float r[3]) {
    double A[3][4] = {};
    for (size_t i = 0; i < x.size(); i++) {
        double q[3] = {x[i], z[i], 1};
        for (int a = 0; a < 3; a++) { for (int b = 0; b < 3; b++) A[a][b] += q[a] * q[b]; A[a][3] += q[a] * v[i]; }
    }
    for (int c = 0; c < 3; c++) {  // Gauss-Jordan
        int p = c; for (int k = c + 1; k < 3; k++) if (fabs(A[k][c]) > fabs(A[p][c])) p = k;
        for (int k = 0; k < 4; k++) std::swap(A[c][k], A[p][k]);
        if (fabs(A[c][c]) < 1e-12) { r[0] = r[1] = 0; r[2] = 0; return; }
        for (int k = 0; k < 3; k++) if (k != c) { double f = A[k][c] / A[c][c]; for (int j = 0; j < 4; j++) A[k][j] -= f * A[c][j]; }
    }
    for (int c = 0; c < 3; c++) r[c] = (float)(A[c][3] / A[c][c]);
}
static int SeaZone(float x, float z) {  // 0 A, 1 B, 2 C: the cuts of the sea (areas[1] and areas[3])
    const Area &b = areas[1]; bool inB = true;
    for (int k = 0; k < b.n; k++) inB &= b.p[k][0] * x + b.p[k][1] * z + b.p[k][2] >= 0;
    if (inB) return 1;
    const Area &c = areas[3]; for (int k = 0; k < c.n; k++) if (c.p[k][0] * x + c.p[k][1] * z + c.p[k][2] >= 0) return 2;
    return 0;
}
static bool OnSheet(const Source &s, float x, float z) {  // the point lies on one of the sheet's triangles (seen from above)
    for (size_t t = 0; t + 2 < s.tri.size(); t += 3) {
        const float *a = Pos(s, 32, s.tri[t]), *b = Pos(s, 32, s.tri[t + 1]), *c = Pos(s, 32, s.tri[t + 2]);
        if (x < (std::min)(a[0], (std::min)(b[0], c[0])) - 1e-4f || x > (std::max)(a[0], (std::max)(b[0], c[0])) + 1e-4f) continue;
        if (z < (std::min)(a[2], (std::min)(b[2], c[2])) - 1e-4f || z > (std::max)(a[2], (std::max)(b[2], c[2])) + 1e-4f) continue;
        float dd = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2]); if (fabs(dd) < 1e-12f) continue;
        float l1 = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / dd, l2 = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / dd;
        if (l1 >= -1e-6f && l2 >= -1e-6f && 1 - l1 - l2 >= -1e-6f) return true;
    }
    return false;
}
static bool BuildSea(Dev *d) {
    const Source &A = seaSrc[0]; std::vector<float> x, z, u, w;
    for (size_t i = 0; i < A.v.size() / 32; i++) {
        const float *p = Pos(A, 32, (int)i); const WORD *h = (const WORD *)&A.v[i * 32 + 24];
        x.push_back(p[0]); z.push_back(p[2]); u.push_back(HalfF(h[0])); w.push_back(HalfF(h[1]));
    }
    float cu[3], cv[3]; Fit(x, z, u, cu); Fit(x, z, w, cv);
    std::vector<BYTE> vb; std::vector<WORD> ix; int kept = 0, filled = 0;
    for (int k = 0; k < 3; k++) {
        const Source &s = seaSrc[k]; size_t n = s.v.size() / 32, base = vb.size() / 32;
        if (base + n > 65535) return false;
        for (size_t i = 0; i < n; i++) {
            BYTE v[32]; memcpy(v, &s.v[i * 32], 32); const float *p = (const float *)v;
            WORD h[4] = {Half(cu[0] * p[0] + cu[1] * p[2] + cu[2]), Half(cv[0] * p[0] + cv[1] * p[2] + cv[2])}; h[2] = h[0]; h[3] = h[1];
            memcpy(v + 24, h, 8);
            if (k) { if (v[19] == 127) v[19] = 95; if (v[15] == 254) v[15] = 190; }  // A's opacity and normal w (B has them already)
            vb.insert(vb.end(), v, v + 32);
        }
        for (size_t t = 0; t + 2 < s.tri.size(); t += 3) {
            float pt[4][2]; bool own = false, fill = false;
            for (int c = 0; c < 3; c++) { const float *p = Pos(s, 32, s.tri[t + c]); pt[c][0] = p[0]; pt[c][1] = p[2]; }
            pt[3][0] = (pt[0][0] + pt[1][0] + pt[2][0]) / 3; pt[3][1] = (pt[0][1] + pt[1][1] + pt[2][1]) / 3;
            for (auto &q : pt) { int zn = SeaZone(q[0], q[1]); if (zn == k) own = true; else if (!fill) fill = !OnSheet(seaSrc[zn], q[0], q[1]); }
            if (!own && !fill) continue;
            own ? kept++ : filled++;
            for (int c = 0; c < 3; c++) ix.push_back((WORD)(base + s.tri[t + c]));
        }
    }
    bool ok = OwnUpload(d, own[0], vb, ix);
    Log("seam sea: one sheet of %u vertices, %d triangles in their zone, %d filling holes%s", (UINT)(vb.size() / 32), kept, filled, ok ? "" : " (failed)");
    return ok;
}
static bool BuildFloor(Dev *d) {
    const Source &s = shelfSrc; size_t n = s.v.size() / 40; std::vector<size_t> flat;
    for (size_t i = 0; i < n; i++) if (fabs(Pos(s, 40, (int)i)[1] + 0.76f) < 0.03f) flat.push_back(i);
    if (flat.size() < 8) return false;
    std::vector<float> x, z, u, w, l2, l3;
    for (size_t i : flat) {
        const float *p = Pos(s, 40, (int)i); const WORD *h = (const WORD *)&s.v[i * 40 + 24];
        x.push_back(p[0]); z.push_back(p[2]); u.push_back(HalfF(h[0])); w.push_back(HalfF(h[1])); l2.push_back(HalfF(h[2])); l3.push_back(HalfF(h[3]));
    }
    float cu[3], cv[3]; Fit(x, z, u, cu); Fit(x, z, w, cv);
    auto median = [](std::vector<float> a) { std::nth_element(a.begin(), a.begin() + a.size() / 2, a.end()); return a[a.size() / 2]; };
    BYTE tmpl[40] = {}; float lm2 = median(l2), lm3 = median(l3);
    for (int b : {16, 17, 18, 19, 32, 33, 34, 35, 36, 37, 38, 39}) {  // colours and the last attribute: the shelf's median
        std::vector<float> a; for (size_t i : flat) a.push_back(s.v[i * 40 + b]); tmpl[b] = (BYTE)median(a);
    }
    const BYTE up[4] = {127, 254, 127, 254}, tan[4] = {253, 127, 127, 255}; memcpy(tmpl + 12, up, 4); memcpy(tmpl + 20, tan, 4);
    const int W = 141, H = 87;  // x -70..70, z -16..70, 1 apart
    std::vector<BYTE> vb((size_t)W * H * 40); std::vector<WORD> ix;
    for (int i = 0; i < W; i++) for (int j = 0; j < H; j++) {
        float px = -70.f + i, pz = -16.f + j, out = (std::max)((std::max)(fabsf(px) - 45, pz - 45), 0.f);
        // y -0.80, just under the shelf; to -1.25 between z -5 and -8 (A's southern beaches: the drop draws their foam);
        // and down to -3 beyond 45 units, into the open sea
        float south = (std::min)((std::max)((pz + 5) / 3, -1.f), 0.f), py = -0.80f + south * 0.45f - (std::min)(out / 25, 1.f) * 2.2f;
        BYTE *v = &vb[((size_t)i * H + j) * 40]; memcpy(v, tmpl, 40);
        float p[3] = {px, py, pz}; memcpy(v, p, 12);
        WORD h[4] = {Half(cu[0] * px + cu[1] * pz + cu[2]), Half(cv[0] * px + cv[1] * pz + cv[2]), Half(lm2), Half(lm3)}; memcpy(v + 24, h, 8);
    }
    for (int i = 0; i + 1 < W; i++) for (int j = 0; j + 1 < H; j++) {
        WORD a = (WORD)(i * H + j), b = (WORD)((i + 1) * H + j), c = (WORD)((i + 1) * H + j + 1), e = (WORD)(i * H + j + 1);
        WORD q[6] = {a, e, b, b, e, c}; ix.insert(ix.end(), q, q + 6);
    }
    bool ok = OwnUpload(d, own[1], vb, ix);
    Log("seam floor: %d x %d grid under the harbor%s", W, H, ok ? "" : " (failed)");
    return ok;
}
static int hide = -1000;        // "seam hide <tag>": the draws of that buffer tag skipped (100-102 scenes, 201-202 tech scenes, 2-7 level numbers)
static bool noclip[3];          // "seam noclip <zone> 1": that zone drawn whole, to see what its cut removes
static float passes[6][4][4], passInv[4][4], passLift[6]; static int passPlanes[6], passCount;  // the draw in progress: clip planes of each pass
// The middle of the vertices a draw uses (box of their positions), read once per mesh from the buffer of stream 0.
static Center MeshCenter(Dev *d, INT base, UINT first, UINT verts) {
    Center c{};
    IDirect3DVertexBuffer9 *b = nullptr; UINT off, st;
    if (FAILED(d->GetStreamSource(0, &b, &off, &st)) || !b) return c;
    std::lock_guard<std::mutex> g(lock);  // buffers are made on the loading thread
    auto &mine = centers[b];
    unsigned long long key = (unsigned long long)(unsigned)(base + (INT)first) << 32 | verts;
    if (auto it = mine.find(key); it != mine.end()) { b->Release(); return it->second; }
    int pos = -1; IDirect3DVertexDeclaration9 *vd = nullptr; D3DVERTEXELEMENT9 e[65]; UINT ne = 0;
    if (SUCCEEDED(d->GetVertexDeclaration(&vd)) && vd) { vd->GetDeclaration(e, &ne); vd->Release(); }
    for (UINT i = 0; i + 1 < ne; i++) if (e[i].Stream == 0 && e[i].Usage == D3DDECLUSAGE_POSITION && e[i].UsageIndex == 0 && e[i].Type == D3DDECLTYPE_FLOAT3) pos = e[i].Offset;
    D3DVERTEXBUFFER_DESC q{}; b->GetDesc(&q);
    UINT from = off + (UINT)(base + (INT)first) * st;
    void *p = nullptr;
    if (pos >= 0 && verts && st && !(q.Usage & D3DUSAGE_WRITEONLY) && from + (verts - 1) * st + pos + 12 <= q.Size && SUCCEEDED(b->Lock(from, verts * st, &p, D3DLOCK_READONLY))) {
        float lo[3] = {1e30f, 1e30f, 1e30f}, hi[3] = {-1e30f, -1e30f, -1e30f};
        for (UINT i = 0; i < verts; i++) {
            const float *v = (const float *)((const BYTE *)p + i * st + pos);
            for (int j = 0; j < 3; j++) lo[j] = (std::min)(lo[j], v[j]), hi[j] = (std::max)(hi[j], v[j]);
        }
        b->Unlock();
        for (int j = 0; j < 3; j++) c.p[j] = (lo[j] + hi[j]) / 2;
        c.ok = true;
    }
    mine[key] = c; b->Release(); return c;
}
// A draw of a harbor zone's scenery while two zones are drawn: how many passes it takes, each cut by Pass. 0: as it is.
// The neighbor is drawn inside its area; Hub_A outside it, in convex pieces: outside plane i, inside planes 0..i-1.
#ifndef RELEASE
static void DumpSea(Dev *d, int level, UINT start, UINT count, INT base, UINT first, UINT verts) {
    static int n; char name[MAX_PATH]; sprintf(name, "%sshots\\sea_%d_%d.bin", g_root.c_str(), level, n++);
    IDirect3DVertexBuffer9 *b = nullptr; UINT off, st; IDirect3DIndexBuffer9 *ib = nullptr;
    if (FAILED(d->GetStreamSource(0, &b, &off, &st)) || !b) return;
    d->GetIndices(&ib);
    IDirect3DVertexDeclaration9 *vd = nullptr; D3DVERTEXELEMENT9 e[65]; UINT ne = 0; char el[512] = ""; int k = 0;
    if (SUCCEEDED(d->GetVertexDeclaration(&vd)) && vd) { vd->GetDeclaration(e, &ne); vd->Release(); }
    for (UINT i = 0; i + 1 < ne && k < 480; i++) k += sprintf(el + k, "s%d o%d t%d u%d.%d ", e[i].Stream, e[i].Offset, e[i].Type, e[i].Usage, e[i].UsageIndex);
    D3DVERTEXBUFFER_DESC q{}; b->GetDesc(&q); D3DINDEXBUFFER_DESC iq{}; if (ib) ib->GetDesc(&iq);
    DWORD prim = 0; float w[4][4]; d->GetVertexShaderConstantF(48, w[0], 4);
    Log("seam seadump %s level=%d stride=%u base=%d first=%u verts=%u start=%u prims=%u vbusage=%lx ibfmt=%d decl=%s world=%.2f %.2f %.2f", name, level, st, base, first, verts, start, count, q.Usage, iq.Format, el, w[3][0], w[3][1], w[3][2]);
    FILE *f = fopen(name, "wb"); if (!f) { b->Release(); if (ib) ib->Release(); return; }
    void *p = nullptr; UINT from = off + (UINT)(base + (INT)first) * st;
    if (SUCCEEDED(b->Lock(from, verts * st, &p, D3DLOCK_READONLY))) { fwrite(&verts, 4, 1, f); fwrite(&st, 4, 1, f); fwrite(p, st, verts, f); b->Unlock(); }
    UINT isz = iq.Format == D3DFMT_INDEX32 ? 4 : 2; UINT ni = count * 3;
    if (ib && SUCCEEDED(ib->Lock(start * isz, ni * isz, &p, D3DLOCK_READONLY))) { fwrite(&ni, 4, 1, f); fwrite(&isz, 4, 1, f); fwrite(p, isz, ni, f); ib->Unlock(); }
    fclose(f); b->Release(); if (ib) ib->Release(); (void)prim;
}
#endif
static int Passes(Dev *d, UINT start, UINT count, INT base, UINT first, UINT verts) {
    passCount = 0;
    Refresh();
    if (!linked && !merged && !why) return 0;
    IDirect3DVertexBuffer9 *b = nullptr; UINT off, st; if (FAILED(d->GetStreamSource(0, &b, &off, &st)) || !b) return 0;
    int level; { std::lock_guard<std::mutex> g(lock); auto it = owner.find(b); level = it == owner.end() ? -1 : it->second; }
    if (level == hide) { b->Release(); return -1; }
    int z = level >= 100 ? level - 100 : Zone(level); if (z < 0) { b->Release(); return 0; }
#ifndef RELEASE
    if (why) {
        float w[4][4]; d->GetVertexShaderConstantF(48, w[0], 4);
        IDirect3DVertexDeclaration9 *vd = nullptr; D3DVERTEXELEMENT9 e[65]; UINT ne = 0; char el[256] = ""; int k = 0;
        if (SUCCEEDED(d->GetVertexDeclaration(&vd)) && vd) { vd->GetDeclaration(e, &ne); vd->Release(); }
        for (UINT i = 0; i + 1 < ne && k < 240; i++) k += sprintf(el + k, "%d.%d ", e[i].Usage, e[i].UsageIndex);
        auto h = g_hash.find(g_cur);
        Center c = MeshCenter(d, base, first, verts); float at[3];
        for (int j = 0; j < 3; j++) at[j] = c.p[0] * w[0][j] + c.p[1] * w[1][j] + c.p[2] * w[2][j] + w[3][j];
        Log("seam why vb=%p level=%d usage=%lx stride=%u at %.2f %.2f %.2f draw=%u+%u shader=%s decl=%s middle=%d %.2f %.2f %.2f verts=%d+%u", (void *)b, level, usage[b], st, w[3][0], w[3][1], w[3][2], start, count, h == g_hash.end() ? "?" : Hex(h->second).c_str(), el, c.ok, at[0], at[1], at[2], base + (INT)first, verts);
    }
#endif
    b->Release();
    if (!linked && !merged) return 0;
    float vp[4][4]; d->GetVertexShaderConstantF(0, vp[0], 4);  // read before the first pass: drawing may change it
    auto set = [](float *q, const float *p, float s) { q[0] = s * p[0]; q[1] = 0; q[2] = s * p[1]; q[3] = s * p[2]; };
    // The two grounds never meet exactly at a cut: each zone is drawn a little past it (overlap, world units), so the
    // higher surface hides the gap instead of a line of sky showing through. Partitions of A between themselves stay exact.
    // The sea is the exception: three sheets of the same water at the same height meet exactly, and drawn twice in the
    // overlap or lowered with B they show as a lighter band along every cut.
    bool sea = false;
    auto wide = [&](float *q) { if (!sea) q[3] += overlap * sqrtf(q[0] * q[0] + q[2] * q[2]); };
    if (level >= 100) {  // merged harbor: B and C inside their areas, A outside both (C's area is one plane)
        if (!merged || !Inverse(vp, passInv)) return 0;
        int m = level >= 200 ? level - 200 : level - 100;
        d->GetVertexShaderConstantF(48, world[0], 4);  // world matrix rows: the translation is the last one
        if (level < 200) { auto h = g_hash.find(g_cur); sea = h != g_hash.end() && IsWater(h->second); }
#ifndef RELEASE
        if (seaDump > 0 && level < 200) {  // "seam seadump [shader]": the water draws, or those of one shader
            auto h = g_hash.find(g_cur);
            if (dumpShader ? h != g_hash.end() && h->second == dumpShader : sea) DumpSea(d, level, start, count, base, first, verts);
        }
#endif
        for (int i = 0; i < 6; i++) passLift[i] = sea ? 0 : lift[m];
        if (inRooms) { if (m != 1) return -1; passPlanes[0] = 0; return passCount = 1; }
        if (level >= 200 || (m && noclip[m])) { passPlanes[0] = 0; return passCount = 1; }
        if (ownBed && !sea && level < 200 && !world[3][0] && !world[3][1] && !world[3][2]) {  // one sea floor
            auto h = g_hash.find(g_cur); unsigned long long sh = h == g_hash.end() ? 0 : h->second;
            if (sh == 0x8e5aa83352357cb1ull && floorBuilt) {  // the scenes' deep floors: A's south of z -6 only
                if (m != 0) return -1;
                float *q = passes[0][0]; q[0] = 0; q[1] = 0; q[2] = -1; q[3] = -6;
                passPlanes[0] = 1; return passCount = 1;
            }
            if (sh == 0x779016e45dcd82d3ull && m == 2 && st == 40) {  // C's shelf around the fort, whole; ours after its western piece
                if (verts == 377) {
                    IDirect3DVertexBuffer9 *vb = nullptr; UINT o2, s2; d->GetStreamSource(0, &vb, &o2, &s2); if (vb) vb->Release();
                    if (!Same(shelfSrc, vb, start, count, base)) floorBuilt = ReadDraw(d, shelfSrc, start, count, base, first, verts) && BuildFloor(d);
                    if (floorBuilt) ownNow = 2;
                }
                if (floorBuilt) { passPlanes[0] = 0; return passCount = 1; }
            }
        }
        if (sea && ownSea && st == 32 && !world[3][0] && !world[3][1] && !world[3][2]) {  // the scenes' big sea sheets
            IDirect3DVertexBuffer9 *vb = nullptr; UINT o2, s2; d->GetStreamSource(0, &vb, &o2, &s2); if (vb) vb->Release();
            if (!Same(seaSrc[m], vb, start, count, base)) { seaBuilt = false; ReadDraw(d, seaSrc[m], start, count, base, first, verts); }
            if (m == 0 && !seaBuilt && !seaSrc[1].v.empty() && !seaSrc[2].v.empty() && !seaSrc[0].v.empty()) seaBuilt = BuildSea(d);
            if (seaBuilt) {  // B's and C's come before A's in the frame: until A's has come once, each is drawn as before
                if (m != 0) return -1;
                ownNow = 1; passPlanes[0] = 0; return passCount = 1;
            }
        }
        if (sea && oneSea >= 0) { if (m != oneSea) return -1; passPlanes[0] = 0; return passCount = 1; }  // "seam sea <zone>"
        if (!m && noclip[0]) return 0;
        // A placed object (a tree, a bush, a crate: its own world matrix) is drawn whole or not at all, by where it
        // stands: cut by a plane, a tree leaves its crown floating on the other side. Only what is modelled in place
        // (the ground, the buildings: no translation) is cut along the planes.
        if (whole && (world[3][0] != 0 || world[3][1] != 0 || world[3][2] != 0)) {
            float at[3] = {world[3][0], world[3][1], world[3][2]};
            Center c = MeshCenter(d, base, first, verts);
            if (c.ok) for (int j = 0; j < 3; j++) at[j] = c.p[0] * world[0][j] + c.p[1] * world[1][j] + c.p[2] * world[2][j] + world[3][j];
            auto in = [&](int z) {  // B's area: inside every plane; C's: inside one
                const Area &o = areas[z]; int got = 0;
                for (int k = 0; k < o.n; k++) got += o.p[k][0] * at[0] + o.p[k][1] * at[2] + o.p[k][2] >= 0;
                return z == 1 ? got == o.n : got > 0;
            };
            if (m) { if (!in(m)) return -1; passPlanes[0] = 0; return passCount = 1; }
            for (int z = 1; z <= 2; z++) if (in(z)) {  // inside a neighbor: drawn only as that zone's background, at its height
                if (!(ainside >> z & 1)) return -1;
                passPlanes[0] = 0; passLift[0] = lift[z]; return passCount = 1;
            }
            return 0;
        }
        if (m == 1) { const Area &a = areas[1]; for (int i = 0; i < a.n; i++) set(passes[0][i], a.p[i], 1), wide(passes[0][i]); passPlanes[0] = a.n; return passCount = 1; }
        if (m == 2) {  // a union: pass i inside plane i, outside the planes before it
            const Area &a = areas[sea ? 3 : 2];
            for (int i = 0; i < a.n; i++) {
                for (int k = 0; k < i; k++) set(passes[i][k], a.p[k], -1);
                set(passes[i][i], a.p[i], 1); wide(passes[i][i]); passPlanes[i] = i + 1; passCount++;
                if (!sea && (bedMode & 2)) { float *q = passes[i][passPlanes[i]++]; q[0] = 0; q[1] = 1; q[2] = 0; q[3] = -bedY; }
            }
            return passCount;
        }
        const Area &a = areas[1], &c = areas[sea ? 3 : 2];
        for (int i = 0; i < a.n; i++) {
            for (int k = 0; k < i; k++) set(passes[i][k], a.p[k], 1);
            set(passes[i][i], a.p[i], -1); wide(passes[i][i]);
            for (int k = 0; k < c.n; k++) set(passes[i][i + 1 + k], c.p[k], -1), wide(passes[i][i + 1 + k]);
            passPlanes[i] = i + 1 + c.n; passCount++;
        }
        // "seam inside 1" also draws A inside B's and C's areas, lowered with B. Off: there A only has its rough copy of
        // the neighbor (a hill, a path, trees and crates), which the original Hub_B and Hub_C never show at that place and
        // which hid the real plaza and the real islet (captures t3s_*, docs/seamless-harbor.md).
        bool deep = false;
        if (!sea && (bedMode & 1)) { Center k = MeshCenter(d, base, first, verts); deep = k.ok && k.p[1] * world[1][1] + world[3][1] < bedY; }
        if (deep) for (int i = 0; i < c.n; i++) {  // A's sea bed inside C's area too, below y
            float (*q)[4] = passes[passCount]; int n = 0;
            for (int k = 0; k < i; k++) set(q[n++], c.p[k], -1);
            set(q[n++], c.p[i], 1);
            q[n][0] = 0; q[n][1] = -1; q[n][2] = 0; q[n][3] = bedY; n++;
            q[n][0] = 0; q[n][1] = 0; q[n][2] = 1; q[n][3] = -bedZ; n++;
            passPlanes[passCount] = n; passLift[passCount++] = 0;
        }
        for (int z = 1; z <= 2; z++) {
            if (!(inside >> z & 1)) continue;
            const Area &o = areas[z];
            for (int k = 0; k < o.n; k++) set(passes[passCount][k], o.p[k], 1);
            passPlanes[passCount] = o.n; passLift[passCount++] = lift[z];
        }
        return passCount;
    }
    if (!linked) return 0;
    int n = drawn[1] && drawn[0] ? 1 : drawn[2] && drawn[0] ? 2 : 0;  // the neighbor of Hub_A drawn
    if (!n || (z != 0 && z != n)) return 0;
    const Area &a = areas[n];
    if (!Inverse(vp, passInv)) return 0;
    if (z == n) { for (int i = 0; i < a.n; i++) set(passes[0][i], a.p[i], 1); passPlanes[0] = a.n; passCount = 1; }
    else for (int i = 0; i < a.n; i++) {
        for (int k = 0; k < i; k++) set(passes[i][k], a.p[k], 1);
        set(passes[i][i], a.p[i], -1); passPlanes[i] = i + 1; passCount++;
    }
    return passCount;
}
// The driver takes new clip planes only when a vertex shader is bound: bind the current one again.
static void Done(Dev *d) { if (lifted) d->SetVertexShaderConstantF(48, world[0], 4), lifted = false; }
static void Lift(Dev *d, float dy) {  // the draw's world matrix moved up by dy, or put back
    if (dy == 0 && !lifted) return;
    float w[4][4]; memcpy(w, world, sizeof w); w[3][1] += dy;
    d->SetVertexShaderConstantF(48, w[0], 4); lifted = dy != 0 || lifted;
}
static void Rebind(Dev *d) {
    IDirect3DVertexShader9 *vs = nullptr; d->GetVertexShader(&vs);
    d->SetVertexShader(nullptr); d->SetVertexShader(vs);
    if (vs) vs->Release();
}
// The game clips with its own planes while it draws the water's reflection: ours take the next ones and leave them alone.
static DWORD clipGame; static int clipFirst;
static void Pass(Dev *d, int i) {
    if (i == 0) { d->GetRenderState(D3DRS_CLIPPLANEENABLE, &clipGame); clipFirst = 0; while (clipFirst < 2 && (clipGame >> clipFirst & 1)) clipFirst++; }
    if (merged) Lift(d, passLift[i]);
    const auto &inv = passInv;
    for (int k = 0; k < passPlanes[i]; k++) {  // clip = world * VP (rows): a plane p of the world is inv * p in clip space
        const float *p = passes[i][k]; float c[4];
        for (int r = 0; r < 4; r++) c[r] = inv[r][0] * p[0] + inv[r][1] * p[1] + inv[r][2] * p[2] + inv[r][3] * p[3];
        d->SetClipPlane(clipFirst + k, c);
    }
    d->SetRenderState(D3DRS_CLIPPLANEENABLE, clipGame | (((1u << passPlanes[i]) - 1) << clipFirst));
    Rebind(d);
}
template <class F> static HRESULT DrawOwn(Dev *d, F draw) {  // one of our meshes, with the state of the game's draw
    OwnMesh &o = own[ownNow - 1]; ownNow = 0;
    if (!o.vb) return S_OK;
    IDirect3DVertexBuffer9 *vb = nullptr; UINT off = 0, st = 0; IDirect3DIndexBuffer9 *ib = nullptr;
    d->GetStreamSource(0, &vb, &off, &st); d->GetIndices(&ib);
    d->SetStreamSource(0, o.vb, 0, o.stride); d->SetIndices(o.ib);
    HRESULT hr = draw(o.verts, o.tris);
    d->SetStreamSource(0, vb, off, st); d->SetIndices(ib);
    if (vb) vb->Release(); if (ib) ib->Release();
    return hr;
}
#ifndef RELEASE
static void Film() {
    if (filmLeft <= 0 || !g_shot.empty()) return;
    char n[32]; sprintf(n, "film_%03d", filmFrame++); g_shot = n; filmLeft--;
    DWORD w = W(0xf76554); Log("seam film %s level=%d", n, w ? (int)W(w + 8) : -1);
}
static void GameTick() {
    Film();
    Drive::OnGameThread();
    static const DWORD window = GetWindowThreadProcessId(g_wnd, nullptr);
    if (g_wnd && GetCurrentThreadId() == window) Tick();
}
// Free camera for development, "seam cam x y z yaw pitch" (degrees, yaw 0 looks toward +z, 90 toward +x), "seam cam off".
static bool camOn; static float camAt[3], camYaw, camPitch;
static void __cdecl FreeCamera(void *, BYTE *cam) {
    if (!camOn || !cam) return;
    float y = camYaw * 0.0174533f, p = camPitch * 0.0174533f, *m = (float *)(cam + 0xc0);
    float f[3] = {cosf(p) * sinf(y), -sinf(p), cosf(p) * cosf(y)}, r[3] = {cosf(y), 0, -sinf(y)};
    float u[3] = {f[1] * r[2] - f[2] * r[1], f[2] * r[0] - f[0] * r[2], f[0] * r[1] - f[1] * r[0]};
    float rows[16] = {r[0], r[1], r[2], 0, u[0], u[1], u[2], 0, f[0], f[1], f[2], 0, camAt[0], camAt[1], camAt[2], 1};
    memcpy(m, rows, sizeof rows);
}
static bool Command(const std::string &s) {
    if (s == "seam cam off") { camOn = false; Menu::I(0xf7f630) = 0; return true; }
    if (sscanf(s.c_str(), "seam cam %f %f %f %f %f", camAt, camAt + 1, camAt + 2, &camYaw, &camPitch) == 5) {
        camOn = true; Menu::I(0xf7f630) = (int)(DWORD)FreeCamera; return true;
    }
    if (s == "seam load") { loadAsk = true; return true; }
    if (s == "seam why") { why = 2; return true; }
    if (sscanf(s.c_str(), "seam hide %d", &hide) == 1) return true;
    if (sscanf(s.c_str(), "seam sea %d", &oneSea) == 1) return true;
    if (sscanf(s.c_str(), "seam ownbed %d", &ownBed) == 1) return true;
    if (sscanf(s.c_str(), "seam ownsea %d", &ownSea) == 1) return true;
    if (sscanf(s.c_str(), "seam bed %d %f", &bedMode, &bedY) == 2) return true;
    if (sscanf(s.c_str(), "seam bedz %f", &bedZ) == 1) return true;
    if (s.rfind("seam seadump", 0) == 0) { dumpShader = s.size() > 13 ? _strtoui64(s.c_str() + 13, nullptr, 16) : 0; seaDump = 2; return true; }
    { int v; if (sscanf(s.c_str(), "seam whole %d", &v) == 1) { whole = v != 0; return true; } }
    if (sscanf(s.c_str(), "seam inside %d", &inside) == 1) return true;
    if (sscanf(s.c_str(), "seam ainside %d", &ainside) == 1) return true;
    if (sscanf(s.c_str(), "seam overlap %f", &overlap) == 1) return true;
    { int z, v; if (sscanf(s.c_str(), "seam noclip %d %d", &z, &v) == 2 && z >= 0 && z < 3) { noclip[z] = v != 0; return true; } }
    { int z; float y; if (sscanf(s.c_str(), "seam lift %d %f", &z, &y) == 2 && z >= 0 && z <= 2) { lift[z] = y; return true; } }  // drawing only
    if (sscanf(s.c_str(), "seam film %d", &filmLeft) == 1) { filmFrame = 0; return true; }
    if (s == "seam on" || s == "seam off") { cut = on = s == "seam on"; Log("seam=%d", on); return true; }
    {   // "seam area <1 B|2 C|3 C's sea> a c d [a c d...]": the area of a neighboring zone, planes a x + c z + d >= 0 (B: all, C: any)
        int z, used; float v[12]; int n = sscanf(s.c_str(), "seam area %d %f %f %f %f %f %f %f %f %f %f %f %f%n", &z, v, v + 1, v + 2, v + 3, v + 4, v + 5, v + 6, v + 7, v + 8, v + 9, v + 10, v + 11, &used);
        if (n >= 4 && z >= 1 && z <= 3) { areas[z].n = (n - 1) / 3; memcpy(areas[z].p, v, sizeof v); return true; }
    }
    return false;
}
#endif
}  // namespace Seam
