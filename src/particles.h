// Particules face a la camera. Les trainees et les sprites 2D utilisent
// d'autres sommets. En cas de doute, garder le dessin du jeu.
#pragma once
// La passe des particules peut suivre plusieurs autres eclairages. Conserver
// les cascades et la projection du soleil pour cette vue uniquement.
static struct SmokeSun {
    IDirect3DBaseTexture9 *shadow = nullptr, *depth = nullptr;
    float data[12][4]{};
    void Clear() {
        if (shadow) shadow->Release();
        if (depth) depth->Release();
        shadow = depth = nullptr;
    }
    void Capture(Dev *d) {
        Clear();
        d->GetTexture(4, &shadow);
        d->GetTexture(0, &depth);
        D3DSURFACE_DESC q{};
        float light[2][4]{};
        if (!shadow || !depth || shadow->GetType() != D3DRTYPE_TEXTURE ||
            FAILED(static_cast<IDirect3DTexture9 *>(shadow)->GetLevelDesc(0, &q)) ||
            q.Format != kINTZ || q.Width != 1024u * kShadowScale || q.Height != 4 * q.Width ||
            FAILED(d->GetPixelShaderConstantF(153, data[0], 9)) ||
            FAILED(d->GetVertexShaderConstantF(10, data[9], 1)) ||
            FAILED(d->GetPixelShaderConstantF(150, data[10], 1)) ||
            FAILED(d->GetPixelShaderConstantF(181, light[0], 2))) {
            Clear();
            return;
        }
        data[10][3] = 1.f / q.Width;
        for (int i = 0; i < 3; ++i) data[11][i] = light[0][i] * light[1][2];
        float offset[4]{};
        d->GetVertexShaderConstantF(12, offset, 1);
        data[11][3] = offset[0];
    }
} g_smokeSun;

// Identifier une fois la planche d'origine, avec ou sans pack HD.
static int ParticleSheet(Dev *d) {
    static const GUID key = {0xef78b660, 0x502e, 0x4fe9, {0xa8, 0x0d, 0x4b, 0x29, 0x41, 0x14, 0x03, 0x20}};
    IDirect3DBaseTexture9 *base = Ui::bound[0];
    if (base) base->AddRef();
    else if (FAILED(d->GetTexture(0, &base)) || !base) return 0;
    int sheet = 0;
    DWORD size = sizeof sheet;
    if (FAILED(base->GetPrivateData(key, &sheet, &size)) && base->GetType() == D3DRTYPE_TEXTURE) {
        auto tex = static_cast<IDirect3DTexture9 *>(base);
        D3DSURFACE_DESC q{}; char sha[65];
        if (SUCCEEDED(tex->GetLevelDesc(0, &q)) && q.Format == D3DFMT_DXT5 && q.Width == q.Height &&
            (q.Width == 256 || q.Width == 512) && Ui::Fingerprint(tex, q, sha)) {
            if (!strcmp(sha, "f0a8a1843519c845d23b5b55a4738e6b45847aec798bd01af48f2deee45f3a95")) sheet = 1;
            if (!strcmp(sha, "3d2072cb96b66ab43425ad67afa93ee9adfa92d95e819116ac67e870bedf21fe")) sheet = 2;
        }
        base->SetPrivateData(key, &sheet, sizeof sheet, 0);
    }
    base->Release();
    return sheet;
}
static bool ParticlePass(Dev *d, D3DPRIMITIVETYPE t, UINT s, UINT n) {
    int sheet = ParticleSheet(d);
    if (!sheet) return false;
    DWORD write = 1, blend = 0, enabled = 0;
    d->GetRenderState(D3DRS_ZWRITEENABLE, &write);
    d->GetRenderState(D3DRS_ALPHABLENDENABLE, &enabled);
    d->GetRenderState(D3DRS_SRCBLEND, &blend);
    if (write || !enabled || blend != D3DBLEND_SRCALPHA) return false;
    IDirect3DVertexShader9 *vs = nullptr;
    if (FAILED(d->GetVertexShader(&vs)) || !vs) return false;
    DWORD code[88]; UINT bytes = 0;
    bool known = SUCCEEDED(vs->GetFunction(nullptr, &bytes)) && bytes == sizeof code &&
                 SUCCEEDED(vs->GetFunction(code, &bytes)) && Hash(code, bytes) == 0x704f1ce7a704a3a4ull;
    if (!known) { vs->Release(); return false; }

    IDirect3DSurface9 *ds = nullptr;
    IDirect3DTexture9 *depth = nullptr;
    D3DSURFACE_DESC q{};
    if (SUCCEEDED(d->GetDepthStencilSurface(&ds)) && ds) {
        ds->GetDesc(&q);
        if (q.Format == kINTZ && q.Width == Up(g_bbw) && q.Height == Up(g_bbh))
            ds->GetContainer(__uuidof(IDirect3DTexture9), (void **)&depth);
        ds->Release();
    }
    float camera[4]{};
    d->GetVertexShaderConstantF(9, camera, 1);
    if (!depth || !(camera[0] > 0 && camera[3] > 0 && camera[3] < 1)) {
        if (depth) depth->Release();
        vs->Release();
        return false;
    }
    auto vertex = (IDirect3DVertexShader9 *)Fx(d, "particles.vs", "vs_3_0");
    auto pixel = PS(d, "particles");
    bool drawn = false;
    if (vertex && pixel) {
        // INTZ accepte la lecture pendant le test de profondeur sans ecriture.
        // Restaurer uniquement les etats touches, y compris pour le dessin suivant.
        g_inner = true;
        bool lit = g_smokeSun.shadow && g_smokeSun.depth == depth;
        IDirect3DBaseTexture9 *old[2]{};
        const D3DSAMPLERSTATETYPE ss[] = {D3DSAMP_MINFILTER, D3DSAMP_MAGFILTER, D3DSAMP_MIPFILTER, D3DSAMP_SRGBTEXTURE};
        DWORD prev[2][4]{};
        const int slots = lit ? 2 : 1;
        for (int j = 0; j < slots; ++j) {
            d->GetTexture(13 - j, &old[j]);
            for (int i = 0; i < 4; ++i) d->GetSamplerState(13 - j, ss[i], &prev[j][i]);
        }
        float c[] = {1.f/q.Width, 1.f/q.Height, camera[0], camera[3], (float)sheet, 0, n * 0.5f, 0}, saved[14][4]{};
        const UINT first = lit ? 204 : 216, count = 218 - first;
        d->GetPixelShaderConstantF(first, saved[0], count);
        if (SUCCEEDED(o_SetTex(d, 13, depth)) && SUCCEEDED(d->SetVertexShader(vertex)) && SUCCEEDED(o_SetPS(d, pixel))) {
            for (int j = 0; j < slots; ++j)
                for (int i = 0; i < 4; ++i) o_SetSS(d, 13 - j, ss[i], i < 2 ? D3DTEXF_POINT : 0);
            if (lit && SUCCEEDED(o_SetTex(d, 12, g_smokeSun.shadow)) &&
                SUCCEEDED(d->SetPixelShaderConstantF(204, g_smokeSun.data[0], 12))) c[5] = 1;
            d->SetPixelShaderConstantF(216, c, 2);
            drawn = SUCCEEDED(o_DP(d, t, s, n));
            // Seulement les lots additifs de la premiere planche. La fumee
            // est deja dessinee et les petites gerbes gardent leur densite.
            if (drawn && sheet == 1 && t == D3DPT_TRIANGLELIST && n > 16) {
                DWORD dest = 0;
                d->GetRenderState(D3DRS_DESTBLEND, &dest);
                if (dest == D3DBLEND_ONE) {
                    auto sparks = (IDirect3DVertexShader9 *)Fx(d, "embers.vs", "vs_3_0");
                    auto hot = PS(d, "embers");
                    if (sparks && hot && SUCCEEDED(d->SetVertexShader(sparks)) && SUCCEEDED(o_SetPS(d, hot)))
                        o_DP(d, t, s, n);
                }
            }
        }
        d->SetPixelShaderConstantF(first, saved[0], count);
        for (int j = 0; j < slots; ++j) {
            for (int i = 0; i < 4; ++i) o_SetSS(d, 13 - j, ss[i], prev[j][i]);
            o_SetTex(d, 13 - j, old[j]);
            if (old[j]) old[j]->Release();
        }
        d->SetVertexShader(vs);
        o_SetPS(d, Pick(g_cur));
        g_inner = false;
    }
    depth->Release();
    vs->Release();
    return drawn;
}
