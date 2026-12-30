// Portrait studio, development only (#164): one character alone, in its bind pose, on a flat background, for the HUD and
// selection portraits. tools/portrait_shot.py stages the character, places the camera and takes the shots.
//   portrait on x y z r      only the draws whose middle stands within r of (x, y, z); "portrait off" draws everything
//   portrait why             the next frame's draws in remaster.log, with where they stand and their matrix
//   portrait key r g b z     everything farther than z from the camera in a flat colour (0-1); "portrait key off"
//   portrait pose on|off     the character in its bind pose (see Straight)
//   portrait pose save|load <file>, portrait pose live   that pose recorded, drawn again from a file, or live again
//   portrait shadows on|off  off: the character out of the sun's shadow map, so no hat brim darkens the face
#pragma once
#ifndef RELEASE
namespace Portrait {
static bool on;
static float at[3], reach = .5f;
static int why;  // frames left to log
static bool straight;  // "portrait pose on": the character in its bind pose, see Straight
static bool shadows = true;  // "portrait shadows off": the character casts no shadow, on itself either (hat brims on faces)
static float feet[2] = {1e9f, 1e9f};  // height of the lowest skinned draw kept, this frame and the last: the character's own matrix
static float key[4] = {0, 0, 0, 0};  // background colour, then the distance from the camera beyond which it replaces the scene (0: off)

// Where a draw stands in the world: the middle of its vertices through its world matrix (vertex constants 48-51), or the
// matrix's translation when the buffer cannot be read.
static bool Where(Dev *d, INT base, UINT first, UINT verts, float out[3], bool &read) {
    float w[4][4];
    if (FAILED(d->GetVertexShaderConstantF(48, w[0], 4))) return false;
    Seam::Center c = Seam::MeshCenter(d, base, first, verts);
    read = c.ok;
    for (int j = 0; j < 3; j++) out[j] = c.ok ? c.p[0] * w[0][j] + c.p[1] * w[1][j] + c.p[2] * w[2][j] + w[3][j] : w[3][j];
    return true;
}
static bool Skinned(Dev *d) {
    IDirect3DVertexDeclaration9 *decl = nullptr; D3DVERTEXELEMENT9 e[MAXD3DDECLLENGTH]; UINT n = 0;
    if (FAILED(d->GetVertexDeclaration(&decl)) || !decl) return false;
    decl->GetDeclaration(e, &n); decl->Release();
    for (UINT i = 0; i + 1 < n; i++) if (e[i].Usage == D3DDECLUSAGE_BLENDINDICES) return true;
    return false;
}
static bool Hidden(Dev *d, INT base, UINT first, UINT verts, UINT prims) {
    if (!on && !why) return false;
    float p[3]; bool read = false;
    bool known = Where(d, base, first, verts, p, read);
    float dx = p[0] - at[0], dy = p[1] - at[1], dz = p[2] - at[2];
    bool keep = known && dx * dx + dy * dy + dz * dz <= reach * reach;
    if (keep && Skinned(d)) { float w[4][4]; if (SUCCEEDED(d->GetVertexShaderConstantF(48, w[0], 4))) feet[0] = min(feet[0], w[3][1]); }
    if (why) {
        auto h = g_hash.find(g_cur);
        IDirect3DSurface9 *rt = nullptr; D3DSURFACE_DESC q{};
        if (SUCCEEDED(d->GetRenderTarget(0, &rt)) && rt) { rt->GetDesc(&q); rt->Release(); }
        float w[4][4]; d->GetVertexShaderConstantF(48, w[0], 4);
        Log("portrait why %s at %.3f %.3f %.3f read=%d prims=%u verts=%u ps=%s rt=%ux%u m=%.3f %.3f %.3f|%.3f %.3f %.3f|%.3f %.3f %.3f|%.3f %.3f %.3f",
            keep ? "keep" : "hide", p[0], p[1], p[2], read, prims, verts, h == g_hash.end() ? "?" : Hex(h->second).c_str(), q.Width, q.Height,
            w[0][0], w[0][1], w[0][2], w[1][0], w[1][1], w[1][2], w[2][0], w[2][1], w[2][2], w[3][0], w[3][1], w[3][2]);
        if (keep) Log("  skinned=%d", Skinned(d));  // read by tools/portrait_shot.py
        float tint[4]; if (keep && SUCCEEDED(d->GetVertexShaderConstantF(73, tint, 1))) Log("  tint=%.3f %.3f %.3f %.3f", tint[0], tint[1], tint[2], tint[3]);  // vs_kTint: what the game multiplies the vertex colour by
    }
    if (on && keep && !shadows) {  // the sun's shadow map: one tall atlas of cascades
        IDirect3DSurface9 *rt = nullptr; D3DSURFACE_DESC q{};
        if (SUCCEEDED(d->GetRenderTarget(0, &rt)) && rt) { rt->GetDesc(&q); rt->Release(); }
        if (q.Height >= 2 * q.Width) return true;
    }
    return on && !keep;
}
static bool Shooting() { return on && straight; }
static void PoseFrame();
static void Frame() { if (why) why--; feet[1] = feet[0]; feet[0] = 1e9f; PoseFrame(); }
// "portrait pose on": the character without its animation. The skinned body (blend indices in its vertices, drawn with
// the character's own matrix, the lowest of them) gets its two palettes, this frame's in 92-145 and the previous frame's
// in 146-199, as identity: its bind pose, arms down, facing ahead. Rigid parts carry the pose in their own matrix (head,
// hat, hair, torso: a lean of a few degrees): their rotation is dropped, scale and pivot kept, and the view-space copy in
// 52-55 follows, as in print_stage.h. The face is skinned too, on the head's matrix: it is set upright the same way and
// keeps its expression bones, which put the eyes and mouth on the head (as identity they sink into it). Held items turn
// far more than that and stay as they are.
// A pose as drawn: per draw of the character (its vertex and triangle counts), what its look depends on beyond the
// camera: world matrix (48-51), bone palettes (92-199), the constants after the world matrices (56-61: a second matrix,
// the parts' frames) and the pixel shader's (p0-63: its light, which the game eases toward where the character stands,
// and its clock in p47).
// "portrait pose save <file>" records the next frame's under remaster\, "portrait pose load <file>" draws that pose from
// then on, "portrait pose live" stops: the same file gives the same character, whatever its animation was doing.
struct Snap { float world[4][4], bones[108][4], extra[6][4], time[4], light[64][4]; bool skinned; };
static std::map<unsigned long long, Snap> snaps;
// Faces are also morphed by the game on the CPU: their positions come each frame in a dynamic buffer (stream 1). The
// pose keeps those bytes too, and draws them from a buffer of its own.
struct Moved { Blob bytes; IDirect3DVertexBuffer9 *vb = nullptr; UINT lead = 0; };
static std::map<unsigned long long, Moved> moved;
static void Forget() { for (auto &m : moved) if (m.second.vb) m.second.vb->Release(); moved.clear(); snaps.clear(); }
// The vertices a draw reads from a dynamic stream: which stream, and where they start in it.
static int Morphed(Dev *d, UINT verts, INT base, UINT first, IDirect3DVertexBuffer9 **vb, UINT &off, UINT &stride, UINT &from) {
    for (int k = 1; k < 4; k++) {
        IDirect3DVertexBuffer9 *b = nullptr; D3DVERTEXBUFFER_DESC q{};
        if (FAILED(d->GetStreamSource(k, &b, &off, &stride)) || !b) continue;
        b->GetDesc(&q);
        from = off + (UINT)(base + (INT)first) * stride;
        if ((q.Usage & D3DUSAGE_DYNAMIC) && stride && from + verts * stride <= q.Size) { *vb = b; return k; }
        b->Release();
    }
    return 0;
}
static bool replay; static int record;  // record: frames left (2: armed, 1: recording, then written)
static std::string recordTo;
static bool Upright(float w[4][4]) {  // rigid part: rotation dropped, scale and pivot kept; false for held items, which turn far more
    float s[3];
    for (int i = 0; i < 3; i++) s[i] = sqrtf(w[i][0] * w[i][0] + w[i][1] * w[i][1] + w[i][2] * w[i][2]);
    if (s[0] <= 0 || s[1] <= 0 || s[2] <= 0) return false;
    float cosine = (w[0][0] / s[0] + w[1][1] / s[1] + w[2][2] / s[2] - 1) / 2;  // cosine of the rotation angle, from the matrix trace
    if (cosine < cosf(35 * 0.0174533f)) return false;
    for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) w[i][j] = i == j ? s[i] : 0;
    return true;
}
Straight::Straight(Dev *d, INT base, UINT first, UINT verts, UINT prims) {
    if (!on || !straight) return;
    Snap now{};
    float view[4][4];
    if (FAILED(d->GetVertexShaderConstantF(48, saved[0], 8)) || FAILED(d->GetVertexShaderConstantF(4, view[0], 4))) return;
    now.skinned = Skinned(d);
    if (now.skinned && FAILED(d->GetVertexShaderConstantF(92, bones[0], 108))) return;
    if (FAILED(d->GetVertexShaderConstantF(56, extra[0], 6)) || FAILED(d->GetPixelShaderConstantF(47, time, 1)) ||
        FAILED(d->GetPixelShaderConstantF(0, light[0], 64))) return;
    // One record per draw and pass: the same part is drawn for the shadow map, the scene and its outline, each with its own
    // pixel shader constants.
    auto h = g_hash.find(g_cur);
    IDirect3DSurface9 *rt = nullptr; D3DSURFACE_DESC q{};
    if (SUCCEEDED(d->GetRenderTarget(0, &rt)) && rt) { rt->GetDesc(&q); rt->Release(); }
    unsigned long long id = ((unsigned long long)verts << 32 | prims) ^ (h == g_hash.end() ? 0 : h->second * 0x9e3779b97f4a7c15ull) ^ q.Height;
    auto got = replay ? snaps.find(id) : snaps.end();
    if (got != snaps.end()) now = got->second;
    else {
        memcpy(now.world, saved, sizeof now.world);
        memcpy(now.extra, extra, sizeof extra); memcpy(now.time, time, sizeof time); memcpy(now.light, light, sizeof light);
        if (now.skinned && fabsf(saved[3][1] - feet[1]) < .02f) {  // the body: bind pose
            memset(now.bones, 0, sizeof now.bones);
            for (int i = 0; i < 108; i += 3) now.bones[i][0] = now.bones[i + 1][1] = now.bones[i + 2][2] = 1;
        } else {
            if (now.skinned) memcpy(now.bones, bones, sizeof bones);  // the face keeps its expression
            if (!Upright(now.world) && !now.skinned) memcpy(now.world, saved, sizeof now.world);  // held items: as they are
        }
        if (record == 1 && !snaps.count(id)) {
            snaps[id] = now;
            IDirect3DVertexBuffer9 *vb = nullptr; UINT off, st, from; void *p;
            if (Morphed(d, verts, base, first, &vb, off, st, from)) {
                if (SUCCEEDED(vb->Lock(from, verts * st, &p, D3DLOCK_READONLY | D3DLOCK_NOOVERWRITE))) {
                    Blob &b = moved[id].bytes; b.resize(4 + verts * st);
                    memcpy(&b[0], &st, 4); memcpy(&b[4], p, verts * st); vb->Unlock();
                }
                vb->Release();
            }
        }
    }
    float world[8][4] = {};
    memcpy(world, now.world, sizeof now.world);
    for (int i = 0; i < 4; i++)
        for (int j = 0; j < 4; j++)
            for (int k = 0; k < 4; k++) world[i + 4][j] += world[i][k] * view[k][j];
    if (FAILED(d->SetVertexShaderConstantF(48, world[0], 8))) return;
    device = d;
    skin = now.skinned && SUCCEEDED(d->SetVertexShaderConstantF(92, now.bones[0], 108));
    d->SetVertexShaderConstantF(56, now.extra[0], 6); d->SetPixelShaderConstantF(0, now.light[0], 64); d->SetPixelShaderConstantF(47, now.time, 1);
    auto m = replay ? moved.find(id) : moved.end();
    if (m != moved.end() && m->second.bytes.size() > 4) {  // the recorded morph, from a buffer of ours read at offset 0
        UINT off, st, from; IDirect3DVertexBuffer9 *vb = nullptr;
        int k = Morphed(d, verts, base, first, &vb, off, st, from);
        UINT size = (UINT)m->second.bytes.size() - 4, kept, lead = (UINT)(base + (INT)first) * st; memcpy(&kept, &m->second.bytes[0], 4);
        if (k && st == kept && size == verts * st) {
            Moved &o = m->second; void *p;
            if (o.vb && o.lead != lead) { o.vb->Release(); o.vb = nullptr; }
            if (!o.vb && SUCCEEDED(d->CreateVertexBuffer(lead + size, D3DUSAGE_WRITEONLY, 0, D3DPOOL_MANAGED, &o.vb, nullptr))) {
                o.lead = lead;
                if (SUCCEEDED(o.vb->Lock(lead, size, &p, 0))) { memcpy(p, &o.bytes[4], size); o.vb->Unlock(); }
            }
            if (o.vb && SUCCEEDED(d->SetStreamSource(k, o.vb, 0, st))) { stream = k; streamVB = vb; streamOff = off; streamStride = st; vb = nullptr; }
        }
        if (vb) vb->Release();
    }
}
Straight::~Straight() {
    if (streamVB) { device->SetStreamSource(stream, streamVB, streamOff, streamStride); streamVB->Release(); }
    if (!device) return;
    device->SetVertexShaderConstantF(48, saved[0], 8); device->SetVertexShaderConstantF(56, extra[0], 6); device->SetPixelShaderConstantF(0, light[0], 64);
    if (skin) device->SetVertexShaderConstantF(92, bones[0], 108);
}
static void PoseFrame() {
    if (record == 2) { Forget(); replay = false; record = 1; return; }
    if (record != 1) return;
    record = 0;
    FILE *f = fopen((g_root + recordTo).c_str(), "wb");
    bool ok = f != nullptr;
    for (auto &e : snaps) {
        auto m = moved.find(e.first); UINT n = m == moved.end() ? 0 : (UINT)m->second.bytes.size();
        ok = ok && fwrite(&e.first, sizeof e.first, 1, f) == 1 && fwrite(&e.second, sizeof e.second, 1, f) == 1 &&
             fwrite(&n, 4, 1, f) == 1 && (!n || fwrite(m->second.bytes.data(), 1, n, f) == n);
    }
    if (f) fclose(f);
    Log("portrait pose save %s: %u draws, %u morphed%s", recordTo.c_str(), (unsigned)snaps.size(), (unsigned)moved.size(), ok ? "" : ", failed");
}
static bool PoseLoad(const std::string &file) {
    Blob b; Forget();
    const size_t one = sizeof(unsigned long long) + sizeof(Snap) + 4;
    bool ok = ReadAll(g_root + file, b) && !b.empty();
    for (size_t at = 0; ok && at < b.size();) {
        unsigned long long id; Snap s; UINT n;
        if (at + one > b.size()) { ok = false; break; }
        memcpy(&id, &b[at], sizeof id); memcpy(&s, &b[at + sizeof id], sizeof s); memcpy(&n, &b[at + one - 4], 4); at += one;
        if (at + n > b.size()) { ok = false; break; }
        snaps[id] = s;
        if (n) moved[id].bytes.assign(b.begin() + at, b.begin() + at + n);
        at += n;
    }
    if (!ok) { Forget(); Log("portrait pose load %s: unreadable", file.c_str()); return false; }
    replay = true; Log("portrait pose load %s: %u draws, %u morphed", file.c_str(), (unsigned)snaps.size(), (unsigned)moved.size());
    return true;
}
// Replaces everything beyond the key distance with the flat colour, before grading and anti-aliasing: the character's edge
// blends into that colour exactly as it would into the scenery, so a black and a white take give its coverage.
static bool Key(Dev *d, IDirect3DBaseTexture9 *&input, IDirect3DBaseTexture9 *depth, bool linear, UINT w, UINT h) {
    if (!key[3] || !input || !depth || !g_wet.camera[0][0]) return false;
    auto ps = PS(d, "portrait");
    Target &K = RT(d, 18, w, h, D3DFMT_A16B16G16R16F);
    if (!ps || !K.s || FAILED(o_SetRT(d, 0, K.s))) return false;
    Samp(d, 0, input, D3DTEXF_POINT);
    Samp(d, 1, depth, D3DTEXF_POINT);
    float mode[] = {linear ? 1.f : 0.f, 0, 0, 0};
    d->SetPixelShaderConstantF(214, key, 1);
    d->SetPixelShaderConstantF(215, mode, 1);
    d->SetPixelShaderConstantF(217, g_wet.camera[0], 3);
    o_SetPS(d, ps); Quad(d, w, h);
    input = K.t;
    return true;
}
static bool Command(const std::string &s) {
    if (s == "portrait off") { on = false; Log("portrait off"); return true; }
    if (s == "portrait why") { why = 2; return true; }
    if (s == "portrait pose on" || s == "portrait pose off") { straight = s == "portrait pose on"; Log("portrait pose=%d", straight); return true; }
    if (s.rfind("portrait pose save ", 0) == 0 && s.size() > 19 && straight) { recordTo = s.substr(19); record = 2; return true; }
    if (s.rfind("portrait pose load ", 0) == 0 && s.size() > 19) return PoseLoad(s.substr(19));
    if (s == "portrait pose live") { replay = false; Forget(); return true; }
    if (s == "portrait shadows on" || s == "portrait shadows off") { shadows = s == "portrait shadows on"; return true; }
    if (s == "portrait key off") { key[3] = 0; return true; }
    float k[4];
    if (sscanf(s.c_str(), "portrait key %f %f %f %f", k, k + 1, k + 2, k + 3) == 4 && k[3] > 0) {
        memcpy(key, k, sizeof key); Log("portrait key %.3f %.3f %.3f beyond %.3f", k[0], k[1], k[2], k[3]); return true;
    }
    if (sscanf(s.c_str(), "portrait on %f %f %f %f", at, at + 1, at + 2, &reach) == 4) {
        on = true; Log("portrait on %.3f %.3f %.3f within %.3f", at[0], at[1], at[2], reach); return true;
    }
    return false;
}
}  // namespace Portrait
#endif
