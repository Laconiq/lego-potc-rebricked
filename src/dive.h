// Immersion is determined for each rendered view, independently of swimming.
#pragma once
namespace Dive {
#ifndef RELEASE
static bool enabled = true;
#endif
enum Water { Clear, Cave, Marsh };
struct Site { const char *level; float height; Water water; };
// Local sea cuts in the level descriptions, and the river plane used by CaptureMist.
static const Site sites[] = {
    {"Hub_A", -.1671f, Clear}, {"Hub_C", -.1671f, Clear},
    {"1-1PortRoyal_C", -.097f, Clear}, {"1-4JacksIsland_B", -.781f, Cave},
    {"1-5IslaDeMuerta_A", -.451f, Cave}, {"1-5IslaDeMuerta_B", -.1065f, Cave},
    {"1-3PearlvInter_B", -.0748f, Cave}, {"2-2Upriver_A", .211f, Marsh},
    {"2-4IslaCruces_A", -.4022f, Clear}, {"4-3Whitecap_A", 1.382f, Clear}
};

static const float *Player(int slot);
struct Burst {
    const Site *site;
    bool immersed;
    ULONGLONG last, start;
    float x,y,z;
};
static Burst bursts[8];

// Project a single short trail from the swimmer's entry point.
static int Bubbles(const Site *site, const float *eye, ULONGLONG now, float bubbles[8][4]) {
    const auto &v = g_wet.view;
    const auto &c = g_wet.camera;
    int slot = -1;
    float best = 100.f;
    float pos[3]{};
    for (int i = 0; i < 8; ++i) if (auto p = Player(i)) {
        float x = p[0]-eye[0], y = p[1]-eye[1], z = p[2]-eye[2];
        float f = x*v[0][2] + y*v[1][2] + z*v[2][2];
        if (f < .2f || p[1] > site->height-.3f) continue;
        float score = x*x+y*y+z*z - .9f*f*f;
        if (score < best) { best = score; slot = i; memcpy(pos, p, sizeof pos); }
    }
    if (slot < 0) return 0;
    auto &b = bursts[slot];
    if (b.site != site || now-b.last > 300) b = {site};
    b.last = now;
    if (eye[1] > site->height+.025f) b.immersed = false;
    if (!b.immersed && eye[1] < site->height-.04f) {
        b = {site, true, now, now, pos[0], min(site->height-.35f,pos[1]+.28f), pos[2]};
    }
    if (!b.immersed || now-b.start > 1900) return 0;
    int count = 0;
    for (int i = 0; i < 8; ++i) {
        float age = (now-b.start)*.001f - i*.085f;
        if (age <= 0 || age > 1.2f) continue;
        float a = i*2.4f + age*3;
        float x = b.x + .1f*sinf(a) + age*.1f;
        float y = b.y + age*(.72f+.08f*(i%3));
        float z = b.z + .1f*cosf(a);
        float radius = (.009f+.0045f*(i%4))*min(1.f,min(age*12,(site->height-y)*14));
        if (radius <= 0) continue;
        float p[3];
        for (int j=0; j<3; ++j) p[j] = x*v[0][j]+y*v[1][j]+z*v[2][j]+v[3][j];
        if (p[2] <= .15f) continue;
        float *out = bubbles[count++];
        out[0] = .5f + .5f*((p[0]-c[2][2])/p[2]-c[0][2])/c[0][0];
        out[1] = .5f - .5f*(p[1]/p[2]-c[0][3])/c[0][1];
        out[2] = p[2];
        out[3] = .5f*radius/(c[0][1]*p[2]);
    }
    return count;
}

static void Draw(Dev *d, IDirect3DBaseTexture9 *&input, UINT w, UINT h) {
#ifndef RELEASE
    if (!enabled) return;
#endif
    // The refraction copy is no longer needed. Its linear depth is still valid for this view.
    if (!g_waterReady || !g_rt[4].s || !g_rt[5].t || !input || !WaterOn()) return;
    const char *level = Ambient::Level();
    const Site *site = nullptr;
    if (level) for (auto &s : sites) if (!_stricmp(s.level, level)) { site = &s; break; }
    if (!site) return;
    const auto &v = g_wet.view;
    float eye[3]{};
    for (int i=0; i<3; ++i) for (int j=0; j<3; ++j) eye[i] -= v[3][j]*v[i][j];
    float depth = site->height-eye[1];
    if (!(depth > -.035f && depth < 12.f && g_wet.camera[0][1] > 0)) return;
    auto ps = PS(d, "dive");
    if (!ps || FAILED(o_SetRT(d, 0, g_rt[4].s))) return;
    ULONGLONG now = GetTickCount64();
    float bubbles[8][4]{};
    int count = Bubbles(site, eye, now, bubbles);
    float c[][4] = {{eye[0], depth, eye[2], (now%3600000)*.001f},
                    {v[0][0], v[0][1], v[0][2], (float)site->water},
                    {v[2][0], v[2][1], v[2][2], SunRays()}, {(float)count}};
    if (count) d->SetPixelShaderConstantF(190, bubbles[0], count);
    d->SetPixelShaderConstantF(212, c[0], 4);
    d->SetPixelShaderConstantF(217, g_wet.camera[0], 3);
    Samp(d, 0, input, D3DTEXF_LINEAR);
    Samp(d, 1, g_rt[5].t, D3DTEXF_POINT);
    o_SetPS(d, ps);
    Quad(d, w, h);
    input = g_rt[4].t;
}
}
