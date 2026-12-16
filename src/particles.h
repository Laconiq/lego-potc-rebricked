// Particules face a la camera. Les trainees et les sprites 2D utilisent
// d'autres sommets. En cas de doute, garder le dessin du jeu.
#pragma once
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
        IDirect3DBaseTexture9 *old = nullptr;
        d->GetTexture(13, &old);
        const D3DSAMPLERSTATETYPE ss[] = {D3DSAMP_MINFILTER, D3DSAMP_MAGFILTER, D3DSAMP_MIPFILTER, D3DSAMP_SRGBTEXTURE};
        DWORD prev[4]{};
        for (int i = 0; i < 4; ++i) d->GetSamplerState(13, ss[i], &prev[i]);
        float c[] = {1.f/q.Width, 1.f/q.Height, camera[0], camera[3], (float)sheet, 0, 0, 0}, saved[8]{};
        d->GetPixelShaderConstantF(216, saved, 2);
        if (SUCCEEDED(o_SetTex(d, 13, depth)) && SUCCEEDED(d->SetVertexShader(vertex)) && SUCCEEDED(o_SetPS(d, pixel))) {
            for (int i = 0; i < 4; ++i) o_SetSS(d, 13, ss[i], i < 2 ? D3DTEXF_POINT : 0);
            d->SetPixelShaderConstantF(216, c, 2);
            drawn = SUCCEEDED(o_DP(d, t, s, n));
        }
        d->SetPixelShaderConstantF(216, saved, 2);
        for (int i = 0; i < 4; ++i) o_SetSS(d, 13, ss[i], prev[i]);
        o_SetTex(d, 13, old);
        if (old) old->Release();
        d->SetVertexShader(vs);
        o_SetPS(d, Pick(g_cur));
        g_inner = false;
    }
    depth->Release();
    vs->Release();
    return drawn;
}
