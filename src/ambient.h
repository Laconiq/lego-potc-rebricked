// Sparse world-space motes. One triangle list per view, before bloom and the HUD.
#pragma once
namespace Ambient {
enum Kind { Dust, Pollen, Insect, Leaf, Firefly, Ash };
static const char *Level();
#ifndef RELEASE
static bool enabled = true;
#endif
struct Vertex { float x, y, z, kind, u, v, alpha, phase; };

static float Random(unsigned &seed) {
    seed = seed * 1664525u + 1013904223u;
    return (seed >> 8) * (1.f / 16777216);
}

static void Draw(Dev *d, IDirect3DBaseTexture9 *&input, Target target, UINT w, UINT h) {
    if (!g_smokeSun.depth || !g_smokeSun.shadow || !target.s || !input) return;
    double seconds = GetTickCount64() * .001;
#ifndef RELEASE
    if (!enabled) return;
#endif
    const char *level = Level();
    if (!level) return;
    bool forge = !_stricmp(level, "1-1PortRoyal_A");
    bool jungle = !_stricmp(level, "4-5Fountain_B") || !_stricmp(level, "2-4IslaCruces_B");
    bool swamp = !_stricmp(level, "2-2Upriver_A") || !_stricmp(level, "2-2Upriver_B");
    bool attack = !_stricmp(level, "1-1PortRoyal_Midtro2B");
    bool water = g_wet.water && g_waterReady && g_rt[5].t && g_rt[6].t;
    if (!forge && !jungle && !swamp && !attack) return;
    auto &view = g_wet.view;
    auto &cam = g_wet.camera;
    if (!(cam[0][0] > 0 && cam[0][1] > 0 && cam[2][0] > 0)) return;
    float eye[3]{};
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 3; ++j) eye[i] -= view[3][j] * view[i][j];
        if (!(fabsf(eye[i]) < 10000)) return;
    }
    static std::vector<Vertex> batch;
    batch.clear();
    auto emit = [&](Kind kind, float x, float y, float z, float opacity, float phase) {
        float p[3];
        for (int j = 0; j < 3; ++j) p[j] = x*view[0][j] + y*view[1][j] + z*view[2][j] + view[3][j];
        float depth = p[2];
        if (depth < .4f || depth > 16) return;
        float u = ((p[0] - cam[2][2]) / depth - cam[0][2]) / cam[0][0];
        float v = (p[1] / depth - cam[0][3]) / cam[0][1];
        if (fabsf(u) > 1.1f || fabsf(v) > 1.1f) return;
        for (int corner : {0, 1, 2, 2, 1, 3})
            batch.push_back({u, v, depth, (float)kind, (corner & 1) ? 1.f : -1.f,
                             (corner & 2) ? 1.f : -1.f, opacity, phase});
    };

    // The nearest 27 cells always cover a sphere of radius 4. Fade inside it
    // so crossing a cell boundary never changes any visible seed.
    int cx = (int)floorf(eye[0] / 4), cy = (int)floorf(eye[1] / 4), cz = (int)floorf(eye[2] / 4);
    for (int i = cx-1; i <= cx+1; ++i) for (int j = cy-1; j <= cy+1; ++j) for (int k = cz-1; k <= cz+1; ++k) {
        unsigned seed = i*73856093u ^ j*19349663u ^ k*83492791u;
        int air = forge ? 100 : jungle ? 58 : swamp ? 34 : 0;
        for (int n = 0; n < air; ++n) {
            float x = 4*(i + Random(seed)), y = 4*(j + Random(seed)), z = 4*(k + Random(seed));
            float a = Random(seed), b = Random(seed);
            Kind kind = forge ? Dust : swamp ? Firefly : n < 4 ? Insect : n < 7 ? Leaf : Pollen;
            float dx = x-eye[0], dy = y-eye[1], dz = z-eye[2];
            if (dx*dx + dy*dy + dz*dz > 16) continue;
            float age = (float)fmod(seconds * (.055 + .035*b) + a, 1.);
            float t = 6.2831853f * age, phase = t + 6.28f*b;
            float speed = kind == Insect ? 5.f : kind == Firefly ? 2.f : 1.f;
            x += .23f*sinf(t*speed) + .08f*cosf(phase*3);
            z += .19f*cosf(phase*speed);
            y += .11f*sinf(phase*speed*2) + (kind == Leaf ? 1.7f : .22f)*(.5f-age);
            float fade = min(1.f, min(age, 1-age)*7) * min(1.f, (16-dx*dx-dy*dy-dz*dz)*.18f);
            if (kind == Firefly) {
                fade *= .08f + .92f*powf(.5f+.5f*sinf(phase*4), 3);
                if (y < .3f || y > 3.2f) continue;
            }
            emit(kind, x,y,z,fade,phase);
        }
    }

    // Medium fire locators in the Port Royal attack and around the Upriver huts.
    auto ash = [&](float x, float y, float z) {
        for (int i = 0; i < (attack ? 15 : 12); ++i) {
            if (!attack) {
                float age = (float)fmod(seconds * (.17 + .01*i) + i*.618, 1.);
                float a = age*7 + i*2.4f;
                emit(Ash, x+.24f*sinf(a)+age*.6f, y+.14f+age*1.5f, z+.26f*cosf(a*1.4f),
                     min(1.f, min(age,1-age)*5), a);
                continue;
            }
            float age = (float)fmod(seconds * (.21 + .013*(i%9)) + i*.618, 1.);
            float a = age*7 + i*2.4f + x;
            float spread = .09f + age*.42f;
            // Vary the lift and let the wind carry cooling flakes away from the flame.
            emit(Ash, x+spread*sinf(a)+age*.85f, y+.08f+age*(1.55f+.18f*(i%5)), z+spread*cosf(a*1.4f),
                 min(1.f, min(age*9,(1-age)*4)), age + (i%4)*2.f);
        }
    };
    if (attack) { ash(-29.806f,9.659f,-2.553f); ash(-38.514f,9.656f,-10.493f); }
    if (!_stricmp(level, "2-2Upriver_A")) {
        ash(-25.289f,1.264f,-22.077f); ash(-11.389f,1.623f,-6.744f); ash(2.757f,1.467f,-6.249f);
        ash(-20.651f,1.455f,-12.361f); ash(-27.318f,1.993f,-4.138f); ash(-20.59f,1.511f,2.309f);
    }
    if (batch.empty()) return;
    auto vs = (IDirect3DVertexShader9 *)Fx(d, "ambient.vs", "vs_3_0");
    auto ps = PS(d, "ambient");
    if (!vs || !ps) return;
    // Wet surfaces already use this scratch target. Otherwise preserve the game's scene.
    if (input != target.t) {
        IDirect3DSurface9 *source = nullptr;
        if (FAILED(static_cast<IDirect3DTexture9 *>(input)->GetSurfaceLevel(0, &source))) return;
        HRESULT hr = o_SR(d, source, nullptr, target.s, nullptr, D3DTEXF_NONE);
        source->Release();
        if (FAILED(hr) || FAILED(o_SetRT(d, 0, target.s))) return;
    }
    float params[] = {1.f/w, 1.f/h, cam[2][0], cam[2][1], water ? 1.f : 0.f, (float)h/w,
                      0, attack ? 1.f : 0.f};
    d->SetVertexShaderConstantF(0, params, 2);
    d->SetPixelShaderConstantF(204, g_smokeSun.data[0], 12);
    d->SetPixelShaderConstantF(216, params, 2);
    Samp(d, 12, g_smokeSun.shadow, D3DTEXF_POINT);
    Samp(d, 13, water ? g_rt[5].t : g_smokeSun.depth, D3DTEXF_POINT);
    Samp(d, 2, water ? g_rt[6].t : nullptr, D3DTEXF_POINT);
    d->SetRenderState(D3DRS_ALPHABLENDENABLE, 1);
    d->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
    d->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
    d->SetRenderState(D3DRS_COLORWRITEENABLE, 7);
    if (SUCCEEDED(d->SetFVF(D3DFVF_XYZW | D3DFVF_TEX1 | D3DFVF_TEXCOORDSIZE4(0))) &&
        SUCCEEDED(d->SetVertexShader(vs)) && SUCCEEDED(o_SetPS(d, ps)) &&
        SUCCEEDED(d->DrawPrimitiveUP(D3DPT_TRIANGLELIST, (UINT)batch.size()/3, batch.data(), sizeof(Vertex))))
        input = target.t;
    d->SetRenderState(D3DRS_ALPHABLENDENABLE, 0);
    d->SetRenderState(D3DRS_COLORWRITEENABLE, 15);
    for (int slot : {2, 12, 13}) o_SetTex(d, slot, nullptr);
    OptConstants(d);
    float pix[] = {1.f/w, 1.f/h, (float)w, (float)h};
    d->SetPixelShaderConstantF(216, pix, 1);
}
}
