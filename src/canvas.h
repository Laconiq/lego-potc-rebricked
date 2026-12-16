// The opaque shadow pass sees only position. Identify each static piece by
// its original vertex data, then draw the same displaced copy in every pass.
#pragma once
namespace Canvas {
using Buffer = IDirect3DVertexBuffer9;
enum Cut { Hanging, Strips, Belly, Jib, Broadside, Line };
struct Piece {
    UINT first, count, triangles, stride;
    unsigned long long hash;
    Cut cut;
    Blob rest;
    Buffer *moving = nullptr;
    unsigned frame = ~0u;
    bool ready = false;
};
static Piece pieces[] = {
    // Shipwreck Cove. The two vertical strips occupy different rows of the atlas.
    {329, 116, 167, 44, 0xcd8cc6ed180327b6ull, Hanging},
    {445, 190, 284, 44, 0xb3fbb88fbc076310ull, Strips},
    {635, 190, 284, 44, 0x6279eac0a70aa1ecull, Strips},
    {825, 116, 167, 44, 0x6f45782484105ccbull, Hanging},
    {941, 116, 167, 44, 0x317cb84d4f4fd1f7ull, Hanging},
    {1057, 190, 284, 44, 0xcaa64b49f1f14c4bull, Strips},
    // Maelstrom. The distant ship has two faces for the same pair of jibs.
    {0, 48, 40, 36, 0xe731836c8e1ef16aull, Line},
    {97928, 164, 160, 44, 0x71170e35e53f4450ull, Jib},
    {98092, 164, 160, 44, 0xbc3bec6814cdcacdull, Jib},
    {98256, 608, 768, 44, 0x2f4eee951f95a872ull, Broadside},
    {49604, 1182, 1945, 40, 0x5531f35fcaccfe61ull, Belly},
    // Dutchman Escape
    {38015, 1232, 2041, 44, 0x314c6b9b50a34f2dull, Belly}
};
static void Reset() {
    for (auto &p : pieces) {
        if (p.moving) p.moving->Release();
        p.moving = nullptr;
        p.frame = ~0u;
        p.ready = false;
    }
}
static bool Match(Buffer *src, Piece &p) {
    // Store the verdict on the actual resource. Addresses are reused between levels.
    GUID key = {p.first, 0x3943, 0x45d9, {0xaf,0xf5,0x2d,0x7d,0x68,0x61,0xaf,0x44}};
    bool match = false;
    DWORD size = sizeof match;
    if (SUCCEEDED(src->GetPrivateData(key, &match, &size))) return match;
    D3DVERTEXBUFFER_DESC desc{};
    UINT start = p.first * p.stride, bytes = p.count * p.stride;
    if (FAILED(src->GetDesc(&desc)) || desc.Pool != D3DPOOL_MANAGED || desc.Usage || start + bytes > desc.Size)
        return false;
    void *data;
    if (FAILED(src->Lock(start, bytes, &data, D3DLOCK_READONLY))) return false;
    match = Hash(data, bytes) == p.hash;
    if (match && p.rest.empty()) p.rest.assign((char *)data, (char *)data + bytes);
    src->Unlock();
    src->SetPrivateData(key, &match, sizeof match, 0);
    return match;
}
// Only positive half floats in [0,1] are needed from the original UVs.
static float UV(WORD h) {
    if (h < 0x400 || h & 0x8000) return 0;
    if (h >= 0x3c00) return 1;
    return float(1024 + (h & 1023)) / (1u << (25 - (h >> 10)));
}
static float Pin(float x) { return x > 0 && x < 1 ? 4.f * x * (1.f - x) : 0.f; }
static bool Update(Dev *d, Piece &p) {
    // On failure keep the original for all remaining passes of this frame.
    if (p.frame == g_frame) return p.ready;
    p.frame = g_frame;
    p.ready = false;
    const UINT bytes = p.count * p.stride;
    if (!p.moving && FAILED(d->CreateVertexBuffer(bytes, D3DUSAGE_DYNAMIC | D3DUSAGE_WRITEONLY,
            0, D3DPOOL_DEFAULT, &p.moving, nullptr))) return false;
    void *dst;
    if (FAILED(p.moving->Lock(0, bytes, &dst, D3DLOCK_DISCARD))) return false;
    memcpy(dst, p.rest.data(), bytes);
    for (UINT i = 0; i < bytes; i += p.stride) {
        // Never read from the driver's write-combined memory.
        const char *vertex = p.rest.data() + i;
        float xyz[3];
        WORD uv[2];
        memcpy(xyz, vertex, sizeof xyz);
        memcpy(uv, vertex + 24, sizeof uv);
        float u = UV(uv[0]), v = UV(uv[1]);
        float x = xyz[0], y = xyz[1], z = xyz[2];
        float w = 0;
        switch (p.cut) {
            case Hanging: w = (v - .028f) / .277f; break;
            case Strips: w = (v - .35f) / .65f; break;
            case Line:
                // Only the two dangling spans on the distant junk. The other
                // vertices in this batch belong to fittings at either end.
                if (i >= 4 * p.stride && i < 42 * p.stride)
                    w = .32f * Pin((x - 1.55f) / (i < 32 * p.stride ? 4.28f : 1.66f));
                break;
            case Jib: w = Pin((x - 3.74f) / 2.2f); break;
            case Broadside:
                // The three fans share a rotated UV atlas. Keep their upper
                // and lower spars still using height in the ship's own frame.
                w = 1.5f * Pin((y - 2.85f) / (x < -1.78f || x > 4.f ? 2.15f : 3.2f));
                break;
            case Belly: w = Pin(v) * Pin(u) * 1.6f; break;
        }
        if (w <= 0) continue;
        // Wave travels along the loose edge. Use local space so the original
        // rocking of the ship also carries the cloth and its attachments.
        float a = p.cut == Broadside ? .6f*x + 1.8f*y : 2.6f*x + 1.7f*z + 1.3f*y;
        float wave = sinf(6.2831853f * Wind::phase + a) + .27f * sinf(6.2831853f * Wind::gust + 1.9f*a);
        float sway = Wind::strength * 4.5f * w * wave;
        if (p.cut == Line) xyz[1] += sway;
        else {
            xyz[0] += sway;
            xyz[2] += sway * .55f;
        }
        memcpy((char *)dst + i, xyz, sizeof xyz);
    }
    p.ready = SUCCEEDED(p.moving->Unlock());
    return p.ready;
}
static bool Draw(Dev *d, D3DPRIMITIVETYPE t, INT b, UINT m, UINT v, UINT s, UINT n, HRESULT &hr) {
    if (!Wind::strength || !g_enabled || !Ui::enabled || !Ui::hasSails || g_inner || m || t != D3DPT_TRIANGLELIST)
        return false;
    if (v != 48 && v != 116 && v != 190 && v != 164 && v != 608 && v != 1182 && v != 1232) return false;
    for (auto &p : pieces) {
        if ((UINT)b != p.first || v != p.count || n != p.triangles) continue;
        Buffer *src = nullptr;
        UINT offset, stride;
        if (FAILED(d->GetStreamSource(0, &src, &offset, &stride)) || !src) return false;
        bool apply = !offset && stride == p.stride && Match(src, p) && Update(d, p)
                     && SUCCEEDED(d->SetStreamSource(0, p.moving, 0, stride));
        if (apply) {
            hr = o_DIP(d, t, 0, m, v, s, n);
            d->SetStreamSource(0, src, offset, stride);
        }
        src->Release();
        return apply;
    }
    return false;
}
}
