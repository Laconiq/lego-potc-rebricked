// HD pack. The game's DXT textures stay intact and remain the owners of
// their HD version. Blocks are only read at the first SetTexture after creation.
#pragma once
#include <wincrypt.h>
#include "guides.h"
#pragma comment(lib, "crypt32.lib")

namespace Ui {
using Texture = IDirect3DBaseTexture9;
using LoadFn = HRESULT(WINAPI *)(Dev *, const char *, UINT, UINT, UINT, DWORD,
    D3DFORMAT, D3DPOOL, DWORD, DWORD, D3DCOLOR, void *, PALETTEENTRY *, IDirect3DTexture9 **);
static const GUID key = {0x91517569, 0x7523, 0x4786, {0xa8, 0x62, 0xb5, 0x74, 0x69, 0x10, 0x28, 0x07}};
static LoadFn load;
static std::string guideLanguage;
static bool enabled = true, hasFoliage, hasSails;
}
#include "costumes.h"
namespace Ui {
static unsigned checked, failed, loaded, swaps;
static std::unordered_map<DWORD, std::unordered_map<std::string, std::string>> files;
enum State { Pending, Shared, Controller, Sail, Blackbeard, DavyJones, Left, Right, Bottom, Top, Center };
static State leaf[16];
static bool sail5;
static std::unordered_map<Texture *, State> candidates;
static bool dualSense;
static void SetController(bool dual) {
    if (dualSense == dual) return;
    dualSense = dual;
    for (auto &entry : candidates)
        if (entry.second == Controller) entry.second = Pending;
    Log("UI gamepad %s", dual ? "DualSense" : "Xbox");
}
static Texture *bound[16]; // keep the original while its HD version is bound
// HD textures live in video memory only (D3DPOOL_DEFAULT): the pack takes nothing from the game's 2 GB (#76).
// We keep a reference on each, with the game texture that carries it: if ours is the only one left, that texture
// was destroyed. Before a device Reset all of them must be released; they reload when next drawn.
struct Live { IDirect3DTexture9 *hd; Texture *owner; };
static std::vector<Live> live;
static bool Alone(IDirect3DTexture9 *t) { t->AddRef(); return t->Release() == 1; }
static void Sweep() {  // releases HD textures whose game texture is gone
    size_t n = 0;
    for (auto &l : live) if (Alone(l.hd)) l.hd->Release(); else live[n++] = l;
    live.resize(n);
}

static DWORD Shape(UINT w, UINT h, D3DFORMAT fmt) {
    if (w > 2048 || h > 2048 || (fmt != D3DFMT_DXT1 && fmt != D3DFMT_DXT5)) return 0;
    return (w << 16) | (h << 1) | (fmt == D3DFMT_DXT5);
}
static unsigned ReadIndex(const char *path) {
    FILE *f = fopen((g_root + "ui\\" + path).c_str(), "r");
    if (!f) return 0;
    char line[384], sha[65], name[192], format[5];
    unsigned w, h, count = 0;
    while (fgets(line, sizeof line, f)) {
        if (sscanf(line, "%u %u %4s %64[0-9a-f] %191[a-z0-9_.-]", &w, &h, format, sha, name) != 5 ||
            strlen(sha) != 64 || !w || !h || (strcmp(format, "DXT1") && strcmp(format, "DXT5"))) continue;
        DWORD shape = Shape(w, h, format[3] == '1' ? D3DFMT_DXT1 : D3DFMT_DXT5);
        if (shape) { files[shape][sha] = name; count++; }
    }
    fclose(f);
    return count;
}
static void Init(const std::string &ini) {
    if (!GetPrivateProfileIntA("remaster", "ui", 1, ini.c_str())) return;
    load = (LoadFn)GetProcAddress(GetModuleHandleA("d3dx9_41.dll"), "D3DXCreateTextureFromFileExA");
    if (!load) { Log("UI HD unavailable"); return; }
    unsigned count = ReadIndex("index.txt");
    count += ReadIndex("scenery.txt");
    unsigned sails = ReadIndex("sails.txt");
    hasSails = sails != 0;
    count += sails;
    unsigned plants = ReadIndex("foliage.txt");
    hasFoliage = plants != 0;
    count += plants;
    if (!count) { Log("UI HD unavailable"); return; }
    Costumes::Init();
    Log("UI HD index=%u", count);
    DWORD language = Guides::GameLanguage();
    guideLanguage = Guides::Lookup(g_root + "ui\\", language);
    Log("UI guides LanguageVal=%lu pack=%s", language, guideLanguage.empty() ? "base" : guideLanguage.c_str());
}
static void Created(Texture *t, UINT w, UINT h, D3DFORMAT fmt, DWORD usage, D3DPOOL pool) {
    if (files.empty()) return;
    candidates.erase(t); // address reused
    Costumes::parts.erase(t);
    bool solid = !Costumes::styles.empty() && w == 8 && h == 8 && fmt == D3DFMT_DXT1;
    if (!usage && pool != D3DPOOL_SYSTEMMEM && pool != D3DPOOL_SCRATCH && (solid || files.count(Shape(w, h, fmt))))
        candidates.emplace(t, Pending);
}
static bool Fingerprint(IDirect3DTexture9 *src, const D3DSURFACE_DESC &q, char (&sha)[65]) {
    const UINT row = ((q.Width + 3) / 4) * (q.Format == D3DFMT_DXT1 ? 8 : 16);
    const UINT rows = (q.Height + 3) / 4;
    Blob blocks(row * rows);
    D3DLOCKED_RECT r{};
    HRESULT hr = src->LockRect(0, &r, nullptr, D3DLOCK_READONLY);
    if (FAILED(hr)) {
        if (++failed <= 3) Log("UI read %ux%u pool=%d hr=%08lx", q.Width, q.Height, q.Pool, hr);
        return false;
    }
    if (r.Pitch >= (int)row)
        for (UINT y = 0; y < rows; y++) memcpy(blocks.data() + row*y, (BYTE *)r.pBits + r.Pitch*y, row);
    src->UnlockRect(0);
    if (r.Pitch < (int)row) return false;
    BYTE digest[32]; DWORD n = sizeof digest;
    if (!CryptHashCertificate(0, CALG_SHA_256, 0, (BYTE *)blocks.data(), row*rows, digest, &n) || n != 32) return false;
    for (unsigned i = 0; i < n; i++) sprintf(sha + 2*i, "%02x", digest[i]);
    return true;
}
static bool Attach(Dev *d, IDirect3DTexture9 *src, State &state) {
    D3DSURFACE_DESC q{};
    if (FAILED(src->GetLevelDesc(0, &q))) return false;
    auto group = files.find(Shape(q.Width, q.Height, q.Format));
    checked++;
    char sha[65];
    if (!Fingerprint(src, q, sha)) return false;
    if (q.Width == 8 && q.Height == 8 && Costumes::hips.count(sha))
        Costumes::parts[src] = {Costumes::Piece::Hip, -1, sha};
    if (group == files.end()) return false;
    HRESULT hr;
    auto match = group->second.find(sha);
    if (match == group->second.end()) return false;
    const auto &file = match->second;
    // The PC sheet's UVs are the 360's, not the PS3's.
    std::string alt;
    if (file == "controls-buttons_360.png" || file == "controls-buttons_pc.png" ||
        file == "controls-buttons_onlive.png") alt = "dual-" + file;
    if (file == "controls-controller_360_english.png") alt = "controls-controller_ps3_english.png";
    state = alt.empty() ? Shared : Controller;
    // The two captains share the same hat mesh. Its diffuse texture identifies the print.
    if (file == "minifigs-hat_blackbeard-hat_blackbeard_512.png") state = Blackbeard;
    if (file == "minifigs-hat_daveyjones-hat_davyjones_512.png" ||
        file == "minifigs-davyjones_heart-hat_daveyjones_256.png") state = DavyJones;
    if (file.rfind("sail-", 0) == 0) state = Sail;
    if (file.rfind("foliage-left-", 0) == 0) state = Left;
    if (file.rfind("foliage-right-", 0) == 0) state = Right;
    if (file.rfind("foliage-bottom-", 0) == 0) state = Bottom;
    if (file.rfind("foliage-top-", 0) == 0) state = Top;
    if (file.rfind("foliage-center-", 0) == 0) state = Center;
    const char *name = file.c_str();
    if (dualSense && !alt.empty() && GetFileAttributesA((g_root + "ui\\" + alt).c_str()) != INVALID_FILE_ATTRIBUTES)
        name = alt.c_str();
    std::string translated;
    if (q.Width == 1024 && q.Height == 1024) {
        translated = Guides::File(g_root + "ui\\", guideLanguage, name);
        if (!translated.empty()) name = translated.c_str();
    }
    IDirect3DTexture9 *hd = nullptr;
    // Keep the DXT blocks and all provided levels for scenery.
    // For PNGs, generate the mipmaps with the box filter.
    const bool dds = file.size() > 4 && file.compare(file.size()-4, 4, ".dds") == 0;
    const UINT fromFile = UINT(-3);
    hr = load(d, (g_root + "ui\\" + name).c_str(), fromFile, fromFile, dds ? fromFile : 0, 0,
              dds ? q.Format : D3DFMT_A8R8G8B8, D3DPOOL_DEFAULT, 1, dds ? 1 : 5, 0, nullptr, nullptr, &hd);
    if (FAILED(hr) || !hd) { Log("UI original %s hr=%08lx", name, hr); return false; }
    D3DSURFACE_DESC desc{};
    hr = hd->GetLevelDesc(0, &desc);
    if (dds) {
        UINT levels = 0;
        for (UINT n = max(desc.Width, desc.Height); n; n >>= 1) ++levels;
        if (desc.Format != q.Format || hd->GetLevelCount() != levels) hr = E_INVALIDARG;
    }
    if ((desc.Width != 4*q.Width || desc.Height != 4*q.Height) &&
        (desc.Width != 2*q.Width || desc.Height != 2*q.Height)) hr = E_INVALIDARG;
    if (SUCCEEDED(hr)) hr = src->SetPrivateData(key, hd, sizeof(IUnknown *), D3DSPD_IUNKNOWN);
    if (FAILED(hr)) { hd->Release(); Log("UI original %s hr=%08lx", name, hr); return false; }
    live.push_back({hd, src});  // our reference
    loaded++;
    Costumes::Identify(src, file);
    Log("UI HD %s %ux%u -> %ux%u", name, q.Width, q.Height, desc.Width, desc.Height);
    return true;
}
static HRESULT Bind(Dev *d, DWORD stage, Texture *t) {
    auto it = candidates.find(t);
    if (t && enabled && g_enabled && it != candidates.end() && it->second == Pending) {
        // D3DX can call CreateTexture and invalidate the iterators.
        State state = Shared;
        if (Attach(d, static_cast<IDirect3DTexture9 *>(t), state)) candidates[t] = state;
        else if (d->TestCooperativeLevel() == D3D_OK) candidates.erase(t);  // device lost: try again later
        it = candidates.find(t);
    }
    IUnknown *hd = nullptr;
    DWORD size = sizeof hd;
    if (t && enabled && g_enabled && it != candidates.end() && it->second != Pending)
        t->GetPrivateData(key, &hd, &size);
    HRESULT hr = hd ? o_SetTex(d, stage, static_cast<Texture *>(hd)) : E_FAIL;
    if (hd) hd->Release();
    Texture *keep = nullptr;
    if (SUCCEEDED(hr)) {
        swaps++;
        keep = t;
        keep->AddRef();
    } else {
        auto twin = Twin(t);
        hr = o_SetTex(d, stage, twin ? twin : t);
    }
    if (SUCCEEDED(hr)) {
        if (bound[stage]) bound[stage]->Release();
        bound[stage] = keep;
        if (stage == 5) sail5 = keep && it->second == Sail;
        leaf[stage] = keep && it->second >= Left ? it->second : Pending;
        g_bound[stage] = t;
    }
    return hr;
}
static void Reset(Dev *d) {
    Costumes::EndFrame(true);
    for (DWORD i = 0; i < 16; i++) if (bound[i]) o_SetTex(d, i, nullptr);  // an HD texture still bound would block the Reset
    for (auto &t : bound) { if (t) t->Release(); t = nullptr; }
    memset(g_bound, 0, sizeof g_bound);
    sail5 = false;
    memset(leaf, 0, sizeof leaf);
    for (auto &l : live) {
        if (!Alone(l.hd)) {  // the game texture is alive: drop its HD version, reloaded when next drawn
            static_cast<IDirect3DResource9 *>(l.owner)->FreePrivateData(key);
            auto c = candidates.find(l.owner);
            if (c != candidates.end()) c->second = Pending;
        }
        l.hd->Release();
    }
    live.clear();
}
}
