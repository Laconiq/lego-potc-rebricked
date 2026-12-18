// Test with the real D3D9 driver. Run through tools/test_ui.py.
#include <windows.h>
#include <d3d9.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "../src/guides.h"
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
using Dev = IDirect3DDevice9;
using Tex = IDirect3DTexture9;
struct Header { UINT w, h; D3DFORMAT fmt; UINT size, controller, scale, dds; };
struct Case : Header { const BYTE *approvedMip = nullptr; };

// HD textures are in D3DPOOL_DEFAULT, so LockRect cannot read them: draw them 1:1 into a render target surface
// (which the mod does not twin), the requested level acting as the most detailed one, then read that surface back.
// restore: original texture to bind afterwards, so the mod gets its state back (it tracks bound textures).
static std::vector<DWORD> pixels(Dev *device, IDirect3DBaseTexture9 *tex, UINT w, UINT h, DWORD level, Tex *restore) {
    IDirect3DStateBlock9 *saved = nullptr;
    IDirect3DSurface9 *rt = nullptr, *copy = nullptr, *old = nullptr;
    CHECK(SUCCEEDED(device->CreateStateBlock(D3DSBT_ALL, &saved)));
    CHECK(SUCCEEDED(device->CreateRenderTarget(w, h, D3DFMT_A8R8G8B8, D3DMULTISAMPLE_NONE, 0, FALSE, &rt, nullptr)));
    CHECK(SUCCEEDED(device->CreateOffscreenPlainSurface(w, h, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &copy, nullptr)));
    CHECK(SUCCEEDED(device->GetRenderTarget(0, &old)));
    CHECK(SUCCEEDED(device->SetRenderTarget(0, rt)));
    D3DVIEWPORT9 vp = {0, 0, w, h, 0, 1};
    device->SetViewport(&vp);
    device->SetDepthStencilSurface(nullptr);
    device->SetVertexShader(nullptr); device->SetPixelShader(nullptr);
    device->SetFVF(D3DFVF_XYZRHW | D3DFVF_TEX1);
    for (auto [k, v] : {std::pair{D3DRS_ZENABLE, 0ul}, {D3DRS_ALPHABLENDENABLE, 0ul}, {D3DRS_ALPHATESTENABLE, 0ul},
                        {D3DRS_CULLMODE, (DWORD)D3DCULL_NONE}, {D3DRS_LIGHTING, 0ul}, {D3DRS_FOGENABLE, 0ul}, {D3DRS_COLORWRITEENABLE, 15ul}})
        device->SetRenderState(k, v);
    device->SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1); device->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_TEXTURE);
    device->SetTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_SELECTARG1); device->SetTextureStageState(0, D3DTSS_ALPHAARG1, D3DTA_TEXTURE);
    device->SetTextureStageState(1, D3DTSS_COLOROP, D3DTOP_DISABLE);
    device->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_POINT); device->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_POINT);
    device->SetSamplerState(0, D3DSAMP_MIPFILTER, D3DTEXF_POINT); device->SetSamplerState(0, D3DSAMP_MAXMIPLEVEL, level);
    device->SetSamplerState(0, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP); device->SetSamplerState(0, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP);
    CHECK(SUCCEEDED(device->SetTexture(0, tex)));
    float x = -.5f, y = -.5f, X = w - .5f, Y = h - .5f;
    float quad[4][6] = {{x, y, 0, 1, 0, 0}, {X, y, 0, 1, 1, 0}, {x, Y, 0, 1, 0, 1}, {X, Y, 0, 1, 1, 1}};
    CHECK(SUCCEEDED(device->BeginScene()));
    CHECK(SUCCEEDED(device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, quad, sizeof quad[0])));
    CHECK(SUCCEEDED(device->EndScene()));
    CHECK(SUCCEEDED(device->GetRenderTargetData(rt, copy)));
    D3DLOCKED_RECT r;
    CHECK(SUCCEEDED(copy->LockRect(&r, nullptr, D3DLOCK_READONLY)));
    std::vector<DWORD> out(w * h);
    for (UINT j = 0; j < h; j++) memcpy(&out[j * w], (BYTE *)r.pBits + j * r.Pitch, w * 4);
    copy->UnlockRect();
    device->SetRenderTarget(0, old); old->Release();
    saved->Apply(); saved->Release(); copy->Release(); rt->Release();
    if (restore) CHECK(SUCCEEDED(device->SetTexture(0, restore)));
    return out;
}
// Compare the pixels actually bound, not the texture addresses.
static unsigned signature(Dev *device, Tex *src) {
    IDirect3DBaseTexture9 *tex = nullptr;
    CHECK(SUCCEEDED(device->GetTexture(0, &tex)) && tex);
    D3DSURFACE_DESC q;
    CHECK(SUCCEEDED(static_cast<Tex *>(tex)->GetLevelDesc(0, &q)) && q.Format == D3DFMT_A8R8G8B8);
    auto px = pixels(device, tex, q.Width, q.Height, 0, src);
    unsigned h = 2166136261u;
    for (UINT y=0; y<q.Height; y+=7)
        for (UINT x=0; x<q.Width; x+=7)
            h = (h ^ px[y*q.Width + x]) * 16777619u;
    tex->Release();
    return h;
}

static void checkBound(Dev *device, Tex *src, Case q, bool hd) {
    IDirect3DBaseTexture9 *tex = nullptr;
    CHECK(SUCCEEDED(device->GetTexture(0, &tex)) && tex);
    if ((tex != src) != hd) fprintf(stderr, "Expected HD=%d, texture=%p, source=%p\n", hd, tex, src);
    CHECK((tex != src) == hd);
    D3DSURFACE_DESC desc;
    CHECK(SUCCEEDED(static_cast<Tex *>(tex)->GetLevelDesc(0, &desc)));
    CHECK(desc.Width == q.w*(hd ? q.scale : 1) && desc.Height == q.h*(hd ? q.scale : 1));
    CHECK(desc.Format == (hd && !q.dds ? D3DFMT_A8R8G8B8 : q.fmt));
    CHECK(!hd || desc.Pool == D3DPOOL_DEFAULT);  // outside the game's 2 GB
    if (hd && q.dds) {
        UINT levels = 0;
        for (UINT n = max(desc.Width, desc.Height); n; n >>= 1) ++levels;
        CHECK(tex->GetLevelCount() == levels);
        // Compare level 1 with the expected blocks through a dynamic copy, which the mod does not replace.
        Tex *plain = nullptr;
        D3DLOCKED_RECT a, b;
        CHECK(SUCCEEDED(device->CreateTexture(q.w, q.h, 1, D3DUSAGE_DYNAMIC, q.fmt, D3DPOOL_DEFAULT, &plain, nullptr)));
        CHECK(SUCCEEDED(src->LockRect(0, &a, nullptr, D3DLOCK_READONLY)));
        CHECK(SUCCEEDED(plain->LockRect(0, &b, nullptr, D3DLOCK_DISCARD)));
        UINT stride = q.size/(q.h/4);
        for (UINT y = 0; y < q.h/4; ++y)
            memcpy((BYTE *)b.pBits + b.Pitch*y, q.approvedMip ? q.approvedMip + stride*y : (BYTE *)a.pBits + a.Pitch*y, stride);
        plain->UnlockRect(0);
        src->UnlockRect(0);
        CHECK(pixels(device, tex, q.w, q.h, 1, src) == pixels(device, plain, q.w, q.h, 0, src));
        plain->Release();
    }
    tex->Release();
}
static void command(Dev *device, const char *s) {
    FILE *f = fopen("remaster\\cmd.txt", "w"); CHECK(f);
    fputs(s, f); fclose(f);
    for (int i = 0; i < 31; i++) CHECK(SUCCEEDED(device->Present(nullptr, nullptr, nullptr, nullptr)));
}
static Tex *make(Dev *d, Header q, const BYTE *data) {
    Tex *t = nullptr;
    CHECK(SUCCEEDED(d->CreateTexture(q.w, q.h, 1, 0, q.fmt, D3DPOOL_MANAGED, &t, nullptr)));
    D3DLOCKED_RECT r;
    CHECK(SUCCEEDED(t->LockRect(0, &r, nullptr, 0)));
    UINT stride = q.size / (q.h/4);
    for (UINT y = 0; y < q.h/4; y++) memcpy((BYTE *)r.pBits + r.Pitch*y, data + stride*y, stride);
    CHECK(SUCCEEDED(t->UnlockRect(0)));
    CHECK(SUCCEEDED(d->SetTexture(0, t)));
    return t;
}
static void checkGuides() {
    const std::string dir = "remaster\\ui\\";
    const char *xbox = "controls-controller_360_english.png";
    const char *ps = "controls-controller_ps3_english.png";
    CHECK(Guides::Lookup(dir, 0).empty());
    CHECK(Guides::Lookup(dir, 2057).empty()); // English by default
    CHECK(Guides::File(dir, "absent", xbox).empty());
    if (Guides::Lookup(dir, 1036).empty()) {
        CHECK(GetFileAttributesA((dir+"dual-controls-buttons_onlive.png").c_str()) == INVALID_FILE_ATTRIBUTES);
        return;
    }
    struct Locale { DWORD id; const char *tag; };
    const Locale cases[] = {{1036,"fr"}, {3084,"fr-ca"}, {1033,"en-us"}, {1031,"de"},
        {1034,"es"}, {2058,"es-la"}, {1040,"it"}, {1030,"da"}, {1049,"ru"}, {1029,"cs"},
        {1045,"pl"}, {1053,"sv"}, {1044,"nb"}, {1046,"pt-br"}, {1043,"nl"}};
    for (auto item : cases) {
        auto code = Guides::Lookup(dir, item.id);
        CHECK(code == item.tag);
        CHECK(Guides::File(dir, code, xbox) == "guide-xbox-"+code+".png");
        CHECK(Guides::File(dir, code, ps) == "guide-dual-"+code+".png");
        CHECK(Guides::File(dir, code, "controls-buttons_360.png").empty());
    }
    printf("Xbox and DualSense guides: 16 variants and English fallback OK, LanguageVal=%lu\n", Guides::GameLanguage());
}

int main(int argc, char **argv) {
    CHECK(argc == 2);
    checkGuides();
    auto proxy = LoadLibraryA(".\\d3d9.dll"); CHECK(proxy);
    CHECK(LoadLibraryA("d3dx9_41.dll"));
    auto create = (decltype(&Direct3DCreate9))GetProcAddress(proxy, "Direct3DCreate9"); CHECK(create);
    auto api = create(D3D_SDK_VERSION); CHECK(api);
    HWND wnd = CreateWindowA("STATIC", "UI test", WS_POPUP, 0, 0, 64, 64, nullptr, nullptr, nullptr, nullptr);
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed = TRUE; pp.SwapEffect = D3DSWAPEFFECT_DISCARD; pp.hDeviceWindow = wnd;
    pp.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
    Dev *d = nullptr;
    CHECK(SUCCEEDED(api->CreateDevice(0, D3DDEVTYPE_HAL, wnd, D3DCREATE_HARDWARE_VERTEXPROCESSING, &pp, &d)));
    FILE *cases = fopen("cases.bin", "rb"); CHECK(cases);
    Header header; int total = 0, controllers = 0;
    while (fread(&header, sizeof header, 1, cases)) {
        Case q{header};
        std::vector<BYTE> bytes(q.size);
        CHECK(fread(bytes.data(), 1, q.size, cases) == q.size);
        std::vector<BYTE> mip;
        if (q.dds == 2) {
            mip.resize(q.size);
            CHECK(fread(mip.data(), 1, q.size, cases) == q.size);
            q.approvedMip = mip.data();
        }
        auto t = make(d, q, bytes.data());
        checkBound(d, t, q, true);
        if (q.controller) {
            controllers++;
            command(d, "set dualsense 0");
            unsigned xbox = signature(d, t);
            command(d, "set dualsense 1");
            checkBound(d, t, q, true);
            CHECK(signature(d, t) != xbox);
            command(d, "off"); checkBound(d, t, q, false);
            command(d, "on"); checkBound(d, t, q, true);
            CHECK(signature(d, t) != xbox);
            command(d, "set dualsense 0");
            CHECK(signature(d, t) == xbox);
        }
        if (total == 0) {
            for (int n = 0; n < 4; n++) {
                command(d, "off"); checkBound(d, t, q, false);
                command(d, "on"); checkBound(d, t, q, true);
            }
            command(d, "ui off"); checkBound(d, t, q, false);
            command(d, "ui on"); checkBound(d, t, q, true);
            CHECK(SUCCEEDED(d->SetTexture(0, nullptr)));
            CHECK(SUCCEEDED(d->Reset(&pp)));
            puts("Reset ok, checking the managed texture");
            CHECK(SUCCEEDED(d->SetTexture(0, t)));
            checkBound(d, t, q, true);
            command(d, "off"); checkBound(d, t, q, false);
            command(d, "on"); checkBound(d, t, q, true);
            CHECK(MoveFileA("remaster\\ui", "remaster\\absent"));
            puts("Test without HD file");
            auto missing = make(d, q, bytes.data());
            CHECK(MoveFileA("remaster\\absent", "remaster\\ui"));
            checkBound(d, missing, q, false);
            missing->Release();
            bytes[0] ^= 1;
            auto other = make(d, q, bytes.data());
            checkBound(d, other, q, false);
            other->Release();
        }
        CHECK(SUCCEEDED(d->SetTexture(0, nullptr)));
        t->Release();
        total++;
    }
    fclose(cases);
    CHECK(total == atoi(argv[1]) && total > 0);
    printf("Xbox / DualSense / Xbox: %d textures verified\n", controllers);
    d->Release(); api->Release(); DestroyWindow(wnd);
    printf("OK: %d textures, toggles, Reset, missing file and unknown digest\n", total);
}
