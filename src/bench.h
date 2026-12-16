// Essais de developpement : choix du rendu au lancement ([dev] vulkan=1) et mesures (commande "bench <nom> <secondes>").
#pragma once
#include <algorithm>
#include <psapi.h>
#pragma comment(lib, "psapi")

// DXVK termine le jeu s'il ne trouve pas Vulkan : on le cherche donc nous-memes, avant de le charger. Il lui faut une carte en Vulkan 1.3.
static bool HasVulkan() {
    HMODULE m = LoadLibraryExA("vulkan-1.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32); if (!m) return false;
    auto create = (int(WINAPI *)(const void *, const void *, void **))GetProcAddress(m, "vkCreateInstance");
    auto destroy = (void(WINAPI *)(void *, const void *))GetProcAddress(m, "vkDestroyInstance");
    auto list = (int(WINAPI *)(void *, UINT *, void **))GetProcAddress(m, "vkEnumeratePhysicalDevices");
    auto props = (void(WINAPI *)(void *, UINT *))GetProcAddress(m, "vkGetPhysicalDeviceProperties");
    if (!create || !destroy || !list || !props) return false;
    struct { int type; const void *next; const char *app; UINT appV; const char *engine; UINT engineV, api; } app = {0, nullptr, nullptr, 0, nullptr, 0, 1u << 22 | 3u << 12};
    struct { int type; const void *next; UINT flags; const void *app; UINT layers; const void *l; UINT exts; const void *e; } info = {1, nullptr, 0, &app, 0, nullptr, 0, nullptr};
    void *vk = nullptr, *gpu[16]; UINT n = 16; bool ok = false;
    if (create(&info, nullptr, &vk) || !vk) return false;
    if (list(vk, &n, gpu) >= 0)
        for (UINT i = 0; i < n; i++) { static UINT p[1024]; props(gpu[i], p); ok |= p[0] >= app.api && p[4] != 4; }  // version de Vulkan ; 4 : rendu par le processeur
    destroy(vk, nullptr);
    return ok;
}
// DXVK (Direct3D 9 traduit en Vulkan) depuis remaster\dxvk. nullptr s'il manque ou ne trouve aucune carte : Direct3D 9 de Windows.
static HMODULE LoadVulkan() {
    if (!HasVulkan()) { Log("Vulkan : aucune carte en Vulkan 1.3, retour a Direct3D 9"); return nullptr; }
    auto dir = g_root + "dxvk\\";
    SetEnvironmentVariableA("DXVK_LOG_PATH", dir.c_str());
    SetEnvironmentVariableA("DXVK_CONFIG_FILE", (dir + "dxvk.conf").c_str());
    HMODULE m = LoadLibraryExA((dir + "d3d9.dll").c_str(), nullptr, LOAD_WITH_ALTERED_SEARCH_PATH);
    if (!m) { Log("Vulkan : remaster\\dxvk\\d3d9.dll illisible (erreur %lu), retour a Direct3D 9", GetLastError()); return nullptr; }
    auto f = (IDirect3D9 * (WINAPI *)(UINT)) GetProcAddress(m, "Direct3DCreate9");
    IDirect3D9 *o = f ? f(D3D_SDK_VERSION) : nullptr; D3DADAPTER_IDENTIFIER9 id{};
    bool ok = o && o->GetAdapterCount() && SUCCEEDED(o->GetAdapterIdentifier(0, 0, &id));
    if (o) o->Release();
    if (!ok) { Log("Vulkan : aucune carte compatible, retour a Direct3D 9"); return nullptr; }  // DLL laissee en memoire : ses fils d'execution tournent
    Log("rendu : Vulkan (DXVK), %s", id.Description);
    return m;
}

namespace Bench {
static std::string name; static double left; static std::vector<float> cpu, gpu; static double inPresent; static LONGLONG last, f;
static IDirect3DQuery9 *q[8][4]; static int at; static bool open;  // par image : disjoint, frequence, debut, fin
static LONGLONG Now() { LARGE_INTEGER t; QueryPerformanceCounter(&t); return t.QuadPart; }
static void Free() { for (auto &s : q) for (auto &x : s) if (x) { x->Release(); x = nullptr; } open = false; }
static void Start(const std::string &n, double s) { if (!f) { LARGE_INTEGER t; QueryPerformanceFrequency(&t); f = t.QuadPart; } name = n; left = s; cpu.clear(); gpu.clear(); inPresent = 0; last = 0; at = 0; }
static void Begin(Dev *d) {  // premiere action de l'image
    if (name.empty()) return;
    auto &s = q[at % 8];
    static const D3DQUERYTYPE k[] = {D3DQUERYTYPE_TIMESTAMPDISJOINT, D3DQUERYTYPE_TIMESTAMPFREQ, D3DQUERYTYPE_TIMESTAMP, D3DQUERYTYPE_TIMESTAMP};
    if (!s[0]) { for (int i = 0; i < 4; i++) if (FAILED(d->CreateQuery(k[i], &s[i]))) return; }
    else if (at >= 8) {  // image d'il y a 8 tours : deja finie par la carte
        BOOL bad = TRUE; UINT64 hz = 0, a = 0, b = 0;
        if (s[0]->GetData(&bad, sizeof bad, 0) == S_OK && !bad && s[1]->GetData(&hz, 8, 0) == S_OK && s[2]->GetData(&a, 8, 0) == S_OK && s[3]->GetData(&b, 8, 0) == S_OK && hz && b > a)
            gpu.push_back((float)(1000. * (b - a) / hz));
    }
    s[0]->Issue(D3DISSUE_BEGIN); s[2]->Issue(D3DISSUE_END); open = true;
}
static void End() { if (!open) return; auto &s = q[at++ % 8]; s[3]->Issue(D3DISSUE_END); s[1]->Issue(D3DISSUE_END); s[0]->Issue(D3DISSUE_END); open = false; }
static float Pct(std::vector<float> &v, double p) { return v.empty() ? 0 : v[min(v.size() - 1, (size_t)(p * v.size()))]; }
static void Report() {
    auto raw = cpu; double sum = 0; for (float x : cpu) sum += x;
    std::sort(cpu.begin(), cpu.end()); std::sort(gpu.begin(), gpu.end());
    float med = Pct(cpu, .5); int slow = 0; for (float x : cpu) slow += x > 2 * med && x > 25;
    PROCESS_MEMORY_COUNTERS_EX m{}; m.cb = sizeof m; GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS *)&m, sizeof m);
    MEMORYSTATUSEX g{}; g.dwLength = sizeof g; GlobalMemoryStatusEx(&g);
    SIZE_T hole = 0; MEMORY_BASIC_INFORMATION b; for (BYTE *p = nullptr; VirtualQuery(p, &b, sizeof b); p = (BYTE *)b.BaseAddress + b.RegionSize) if (b.State == MEM_FREE) hole = max(hole, b.RegionSize);
    Log("bench %s images=%u ips=%.1f mediane=%.2fms p99=%.2fms p99.9=%.2fms max=%.1fms saccades=%d present=%.2fms carte=%.2fms carte_p99=%.2fms prive=%uMo adresses=%uMo trou=%uMo",
        name.c_str(), (unsigned)cpu.size(), 1000 * cpu.size() / sum, med, Pct(cpu, .99), Pct(cpu, .999), cpu.empty() ? 0 : cpu.back(), slow, inPresent / cpu.size(),
        Pct(gpu, .5), Pct(gpu, .99), (unsigned)(m.PrivateUsage >> 20), (unsigned)((g.ullTotalVirtual - g.ullAvailVirtual) >> 20), (unsigned)(hole >> 20));
    if (FILE *o = fopen((g_root + "bench_" + name + ".csv").c_str(), "w")) { for (float x : raw) fprintf(o, "%.3f\n", x); fclose(o); }
    name.clear(); Free();
}
static void Presented(LONGLONG t0) {  // juste apres Present
    if (name.empty()) return;
    LONGLONG t = Now();
    if (last) { double ms = 1000. * (t - last) / f; cpu.push_back((float)ms); inPresent += 1000. * (t - t0) / f; left -= ms / 1000; }
    last = t;
    if (left <= 0) Report();
}
}
