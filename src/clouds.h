// World-space cloud layers. One phase for all passes and both players.
#pragma once
namespace Ambient { static const char *Level(); }
namespace Clouds {
enum Sky { None, Clear, Night, Storm, Sunset, Harbor };
#include "sky_scenes.h"
#ifndef RELEASE
static bool enabled = true;
#endif
static float params[2][4], brightness, dimming;
static Sky kind;
static void Update() {
    static unsigned frame = ~0u;
    if (frame == g_frame) return;
    frame = g_frame;
    params[1][0] = 0;
    kind = None;
#ifndef RELEASE
    if (!enabled) return;
#endif
    auto level = Ambient::Level();
    if (!level) return;
    for (const auto &row : scenes) {
        if (_stricmp(level, row.name)) continue;
        kind = row.sky;
        dimming = row.sheltered ? 0.f : .09f;
        break;
    }
    if (!kind) return;
    if (kind == Harbor && g_sunCol[2] > g_sunCol[0] * 1.24f) kind = Night;
    // Portrait studio: the sky's light stops drifting, the same for every portrait, and no cloud shades the character.
    if (Portrait::Shooting()) dimming = 0.f;
    double t = Portrait::Shooting() ? 0. : Ticks() * 0.001 * (kind == Storm ? 2.4 : 1);
    // Reduce each coordinate separately before conversion to float.
    // CirrusUV rotates the upper sheet. Apply the same transform to
    // the wind and let that sheet travel at a quarter of the apparent speed.
    const double x = .0031, z = .0013, upper = .25 * .19 / .21;
    const double velocity[] = {x, z, (x - z) * upper, (x + z) * upper};
    for (int i = 0; i < 4; ++i) params[0][i] = (float)fmod(t * velocity[i], 1.);
    params[1][0] = kind == Harbor ? .89f : kind == Sunset ? .36f : .63f;
    params[1][1] = kind == Storm ? 1.f : 0.f;
    params[1][2] = kind == Sunset ? .85f : 0.f;
    params[1][3] = kind == Night ? 0.f : kind == Storm ? .10f : kind == Sunset ? .58f : 1.f;
    brightness = 1.f + (float)(.028 * sin(t * .17) + .018 * sin(t * .29 + 1.7));
}
static void Prepare(Dev *d) {
    Update();
    if (!kind || g_rt[15].s) return;
    auto bake = PS(d, "cloud_noise");
    if (!bake || !Fx(d, "quad.vs", "vs_3_0")) return;
    auto &tile = RT(d, 15, 1024, 1024, D3DFMT_A8R8G8B8);
    if (!tile.s || FAILED(o_SetRT(d, 0, tile.s))) return;
    o_SetPS(d, bake); Quad(d, 1024, 1024);
}
static void Bind(Dev *d) {
    Update();
    static const float off[8]{};
    d->SetPixelShaderConstantF(212, g_rt[15].s ? params[0] : off, 2);
    Samp(d, 13, g_rt[15].t, D3DTEXF_LINEAR);
    d->SetSamplerState(13, D3DSAMP_ADDRESSU, D3DTADDRESS_WRAP);
    d->SetSamplerState(13, D3DSAMP_ADDRESSV, D3DTADDRESS_WRAP);
}
static void Sun(Dev *d, float view[][4]) {
    float data[4]{};
    if (kind && g_rt[15].s && dimming) {
        auto toward = [&](int i) {
            return -(view[i][0]*g_sunDir[0] + view[i][1]*g_sunDir[1] + view[i][2]*g_sunDir[2]);
        };
        float y = max(0.f, toward(1));
        float k = .21f / (sqrtf(y*y + .056f) + y);
        data[0] = k * toward(0) + params[0][0];
        data[1] = k * toward(2) + params[0][1];
        data[2] = dimming;
        Samp(d, 12, g_rt[15].t, D3DTEXF_LINEAR);
        d->SetSamplerState(12, D3DSAMP_ADDRESSU, D3DTADDRESS_WRAP);
        d->SetSamplerState(12, D3DSAMP_ADDRESSV, D3DTADDRESS_WRAP);
    }
    d->SetPixelShaderConstantF(207, data, 1);
}
static void Draw(Dev *d, IDirect3DBaseTexture9 *&input, IDirect3DBaseTexture9 *depth, Target target, UINT w, UINT h, bool linear) {
    Prepare(d);
    if (!kind || !g_rt[15].s || !input || !g_wet.camera[0][0] || (!depth && kind != Sunset)) return;
    auto ps = PS(d, "clouds");
    if (!ps || FAILED(o_SetRT(d, 0, target.s))) return;
    Samp(d, 0, input, D3DTEXF_POINT);
    Samp(d, 1, depth, D3DTEXF_POINT);
    Bind(d);
    float mode[] = {linear ? 1.f : 0.f, depth ? 1.f : 0.f, brightness, 0};
    d->SetPixelShaderConstantF(214, mode, 1);
    d->SetPixelShaderConstantF(217, g_wet.camera[0], 3);
    d->SetPixelShaderConstantF(220, g_wet.view[0], 1);
    d->SetPixelShaderConstantF(221, g_wet.view[2], 1);
    // Sea-only transitions have no deferred sun. Never reuse the previous shot's direction.
    const float settingSun[] = {0.2f, -0.13f, -0.97f, 0};
    d->SetPixelShaderConstantF(222, depth ? g_sunDir : settingSun, 1);
    o_SetPS(d, ps); Quad(d, w, h);
    input = target.t;
}
}
