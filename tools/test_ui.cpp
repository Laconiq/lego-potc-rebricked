// Test avec le vrai pilote D3D9. Executer via tools/test_ui.py.
#include <windows.h>
#include <d3d9.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "../src/guides.h"
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Ligne %d: %s\n", __LINE__, #x); exit(1); } } while (0)
using Dev = IDirect3DDevice9;
using Tex = IDirect3DTexture9;
struct Header { UINT w, h; D3DFORMAT fmt; UINT size, controller, scale, dds; };

// Comparer les pixels effectivement liés et non les adresses des textures.
static unsigned signature(Dev *device) {
    IDirect3DBaseTexture9 *tex = nullptr;
    CHECK(SUCCEEDED(device->GetTexture(0, &tex)) && tex);
    auto t = static_cast<Tex *>(tex);
    D3DSURFACE_DESC q;
    D3DLOCKED_RECT r;
    CHECK(SUCCEEDED(t->GetLevelDesc(0, &q)) && q.Format == D3DFMT_A8R8G8B8);
    CHECK(SUCCEEDED(t->LockRect(0, &r, nullptr, D3DLOCK_READONLY)));
    unsigned h = 2166136261u;
    for (UINT y=0; y<q.Height; y+=7)
        for (UINT x=0; x<q.Width; x+=7)
            h = (h ^ ((DWORD *)((BYTE *)r.pBits + y*r.Pitch))[x]) * 16777619u;
    t->UnlockRect(0);
    t->Release();
    return h;
}

static void checkBound(Dev *device, Tex *src, Header q, bool hd) {
    IDirect3DBaseTexture9 *tex = nullptr;
    CHECK(SUCCEEDED(device->GetTexture(0, &tex)) && tex);
    if ((tex != src) != hd) fprintf(stderr, "Attendu HD=%d, texture=%p, source=%p\n", hd, tex, src);
    CHECK((tex != src) == hd);
    D3DSURFACE_DESC desc;
    CHECK(SUCCEEDED(static_cast<Tex *>(tex)->GetLevelDesc(0, &desc)));
    CHECK(desc.Width == q.w*(hd ? q.scale : 1) && desc.Height == q.h*(hd ? q.scale : 1));
    CHECK(desc.Format == (hd && !q.dds ? D3DFMT_A8R8G8B8 : q.fmt));
    if (hd && q.dds) {
        UINT levels = 0;
        for (UINT n = max(desc.Width, desc.Height); n; n >>= 1) ++levels;
        CHECK(tex->GetLevelCount() == levels);
        D3DLOCKED_RECT a, b;
        auto t = static_cast<Tex *>(tex);
        CHECK(SUCCEEDED(src->LockRect(0, &a, nullptr, D3DLOCK_READONLY)));
        CHECK(SUCCEEDED(t->LockRect(1, &b, nullptr, D3DLOCK_READONLY)));
        for (UINT y = 0; y < q.h/4; ++y)
            CHECK(!memcmp((BYTE *)a.pBits + a.Pitch*y, (BYTE *)b.pBits + b.Pitch*y, q.size/(q.h/4)));
        t->UnlockRect(1);
        src->UnlockRect(0);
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
    const char *xbox = "commandes-controller_360_english.png";
    const char *ps = "commandes-controller_ps3_english.png";
    CHECK(Guides::Lookup(dir, 0).empty());
    CHECK(Guides::Lookup(dir, 2057).empty()); // anglais par défaut
    CHECK(Guides::File(dir, "absent", xbox).empty());
    if (Guides::Lookup(dir, 1036).empty()) {
        CHECK(GetFileAttributesA((dir+"dual-commandes-buttons_onlive.png").c_str()) == INVALID_FILE_ATTRIBUTES);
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
        CHECK(Guides::File(dir, code, "commandes-buttons_360.png").empty());
    }
    printf("Guides Xbox et DualSense : 16 variantes et repli anglais OK, LanguageVal=%lu\n", Guides::GameLanguage());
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
    Header q; int total = 0, controllers = 0;
    while (fread(&q, sizeof q, 1, cases)) {
        std::vector<BYTE> bytes(q.size);
        CHECK(fread(bytes.data(), 1, q.size, cases) == q.size);
        auto t = make(d, q, bytes.data());
        checkBound(d, t, q, true);
        if (q.controller) {
            controllers++;
            command(d, "set dualsense 0");
            unsigned xbox = signature(d);
            command(d, "set dualsense 1");
            checkBound(d, t, q, true);
            CHECK(signature(d) != xbox);
            command(d, "off"); checkBound(d, t, q, false);
            command(d, "on"); checkBound(d, t, q, true);
            CHECK(signature(d) != xbox);
            command(d, "set dualsense 0");
            CHECK(signature(d) == xbox);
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
            puts("Reset ok, verification de la texture geree");
            CHECK(SUCCEEDED(d->SetTexture(0, t)));
            checkBound(d, t, q, true);
            command(d, "off"); checkBound(d, t, q, false);
            command(d, "on"); checkBound(d, t, q, true);
            CHECK(MoveFileA("remaster\\ui", "remaster\\absent"));
            puts("Test sans fichier HD");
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
    printf("Xbox / DualSense / Xbox : %d textures verifiees\n", controllers);
    d->Release(); api->Release(); DestroyWindow(wnd);
    printf("OK: %d textures, bascules, Reset, fichier absent et empreinte inconnue\n", total);
}
