// Portrait studio, development only (#164): one character alone in the frame, for the HUD and selection portraits.
// "portrait on x y z r" keeps only the draws whose middle stands within r of (x, y, z); "portrait off" draws everything
// again; "portrait why" writes the next frame's draws to remaster.log with where they stand. tools/portrait_shot.py
// stages the character, places the camera and takes the shots.
#pragma once
#ifndef RELEASE
namespace Portrait {
static bool on;
static float at[3], reach = .5f;
static int why;  // frames left to log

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
static bool Hidden(Dev *d, INT base, UINT first, UINT verts, UINT prims) {
    if (!on && !why) return false;
    float p[3]; bool read = false;
    bool known = Where(d, base, first, verts, p, read);
    float dx = p[0] - at[0], dy = p[1] - at[1], dz = p[2] - at[2];
    bool keep = known && dx * dx + dy * dy + dz * dz <= reach * reach;
    if (why) {
        auto h = g_hash.find(g_cur);
        IDirect3DSurface9 *rt = nullptr; D3DSURFACE_DESC q{};
        if (SUCCEEDED(d->GetRenderTarget(0, &rt)) && rt) { rt->GetDesc(&q); rt->Release(); }
        Log("portrait why %s at %.3f %.3f %.3f read=%d prims=%u verts=%u ps=%s rt=%ux%u", keep ? "keep" : "hide", p[0], p[1], p[2], read,
            prims, verts, h == g_hash.end() ? "?" : Hex(h->second).c_str(), q.Width, q.Height);
    }
    return on && !keep;
}
static void Frame() { if (why) why--; }
static bool Command(const std::string &s) {
    if (s == "portrait off") { on = false; Log("portrait off"); return true; }
    if (s == "portrait why") { why = 2; return true; }
    if (sscanf(s.c_str(), "portrait on %f %f %f %f", at, at + 1, at + 2, &reach) == 4) {
        on = true; Log("portrait on %.3f %.3f %.3f within %.3f", at[0], at[1], at[2], reach); return true;
    }
    return false;
}
}  // namespace Portrait
#endif
