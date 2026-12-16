// Gamepad search without freezes. At launch and at every device change in the PC (a controller, a USB key, a headset),
// the game runs Microsoft's IsXInputDevice sample: it asks WMI for every device of the PC (Win32_PNPEntity), only to
// read the ones whose ID contains "IG_" (Xbox pads). That question takes about 1.7 s, on the game's thread: the game
// froze for 2 s at each change, several copies together for longer. Here the game's CoCreateInstance(WbemLocator) gets
// a fake WMI that answers at once with a list read by a thread of our own: once at launch, then after each change.
//
// Adapted from "LEGO Games Freeze Fix" (https://github.com/pooka-v1/lego-games-freeze-fix), under the MIT license:
//
//   Copyright (c) 2026 pooka-v1
//   Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
//   documentation files (the "Software"), to deal in the Software without restriction, including without limitation
//   the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
//   to permit persons to whom the Software is furnished to do so, subject to the following conditions:
//   The above copyright notice and this permission notice shall be included in all copies or substantial portions of
//   the Software.
//   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
//   THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
//   AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF
//   CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS
//   IN THE SOFTWARE.
#pragma once
#include <wbemidl.h>
#include <setupapi.h>
#include <cfgmgr32.h>
#include <atomic>
#include <memory>
#include <thread>
#include <map>
#pragma comment(lib, "ole32.lib")
#pragma comment(lib, "oleaut32.lib")
#pragma comment(lib, "wbemuuid.lib")
#pragma comment(lib, "setupapi.lib")
#pragma comment(lib, "cfgmgr32.lib")

namespace PadSearch {
using Ids = std::vector<std::wstring>;
using CoCreateFn = HRESULT(WINAPI *)(REFCLSID, IUnknown *, DWORD, REFIID, void **);
static CoCreateFn o_CoCreate;

// Fallback only, if the real WMI cannot be asked: the present devices whose ID contains "IG_". Same IDs as WMI's,
// except the virtual pad Steam Input adds to WMI from inside the game.
static std::shared_ptr<const Ids> FromSetupApi() {
    auto ids = std::make_shared<Ids>();
    HDEVINFO set = SetupDiGetClassDevsW(nullptr, nullptr, nullptr, DIGCF_ALLCLASSES | DIGCF_PRESENT);
    if (set == INVALID_HANDLE_VALUE) return ids;
    SP_DEVINFO_DATA info{}; info.cbSize = sizeof info;
    for (DWORD i = 0; SetupDiEnumDeviceInfo(set, i, &info); i++) {
        wchar_t id[MAX_DEVICE_ID_LEN] = {};
        if (SetupDiGetDeviceInstanceIdW(set, &info, id, MAX_DEVICE_ID_LEN, nullptr) && wcsstr(id, L"IG_")) ids->emplace_back(id);
    }
    SetupDiDestroyDeviceInfoList(set);
    return ids;
}

// The real question, asked the way the game asks it, on one of our threads. The real WMI is needed for Steam Input's pad.
static bool FromWmi(Ids &ids) {
    IWbemLocator *loc = nullptr; IWbemServices *svc = nullptr; IEnumWbemClassObject *e = nullptr;
    bool ok = false;
    BSTR ns = SysAllocString(L"\\\\.\\root\\cimv2"), cls = SysAllocString(L"Win32_PNPEntity");
    if (SUCCEEDED(o_CoCreate(__uuidof(WbemLocator), nullptr, CLSCTX_INPROC_SERVER, __uuidof(IWbemLocator), (void **)&loc)) &&
        SUCCEEDED(loc->ConnectServer(ns, nullptr, nullptr, nullptr, 0, nullptr, nullptr, &svc))) {
        CoSetProxyBlanket(svc, RPC_C_AUTHN_WINNT, RPC_C_AUTHZ_NONE, nullptr, RPC_C_AUTHN_LEVEL_CALL, RPC_C_IMP_LEVEL_IMPERSONATE, nullptr, EOAC_NONE);
        if (SUCCEEDED(svc->CreateInstanceEnum(cls, 0, nullptr, &e))) for (;;) {
            IWbemClassObject *batch[20] = {}; ULONG n = 0;
            HRESULT hr = e->Next(10000, 20, batch, &n);
            for (ULONG i = 0; i < n; i++) {
                VARIANT v; VariantInit(&v);
                if (SUCCEEDED(batch[i]->Get(L"DeviceID", 0, &v, nullptr, nullptr)) && v.vt == VT_BSTR && v.bstrVal && wcsstr(v.bstrVal, L"IG_")) ids.emplace_back(v.bstrVal);
                VariantClear(&v); batch[i]->Release();
            }
            if (hr == WBEM_S_FALSE) { ok = true; break; }  // fewer than asked: the list is complete
            if (hr != WBEM_S_NO_ERROR) break;              // error or timeout: incomplete list
        }
    }
    if (e) e->Release();
    if (svc) svc->Release();
    if (loc) loc->Release();
    SysFreeString(ns); SysFreeString(cls);
    return ok;
}

// The list the game gets. Read at launch and after each change by our thread; the game never waits for it, except
// for the very first one (during the loading screen), and then in COM's own modal loop, which keeps its window alive.
static std::mutex mx, readMx; static std::shared_ptr<const Ids> list; static HANDLE ready, wake; static std::atomic<bool> started;
static bool Read(const char *why) {  // true if the list changed
    std::lock_guard<std::mutex> one(readMx);  // one read at a time: an older read must not replace a newer list
    HRESULT com = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    Ids ids; DWORD t = GetTickCount();
    bool wmi = FromWmi(ids), changed;
    if (!wmi) ids = *FromSetupApi();
    Log("pads: list %s, %s, %u with IG_ in %lu ms", why, wmi ? "WMI" : "SetupAPI (WMI failed)", (unsigned)ids.size(), GetTickCount() - t);
    { std::lock_guard<std::mutex> l(mx); changed = !list || *list != ids; list = std::make_shared<const Ids>(std::move(ids)); }
    SetEvent(ready);
    if (SUCCEEDED(com)) CoUninitialize();
    return changed;
}

// DirectInput: before each WMI search, the game lists keyboards, mice and controllers again, about 260 ms each while
// DirectInput walks every HID device. The lists are kept per (type, flags) and refreshed by our thread with a DirectInput
// object of its own, through the original EnumDevices. A device is kept whole: each starts with its size (dwSize).
using EnumFn = HRESULT(STDMETHODCALLTYPE *)(void *, DWORD, BOOL(CALLBACK *)(const void *, void *), void *, DWORD);
using Devices = std::vector<std::vector<BYTE>>;
static EnumFn o_Enum; static void *refresher; static std::map<unsigned long long, Devices> lists;
static BOOL CALLBACK Collect(const void *d, void *out) {
    auto p = (const BYTE *)d; ((Devices *)out)->emplace_back(p, p + *(const DWORD *)d);
    return TRUE;  // DIENUM_CONTINUE
}
static HRESULT STDMETHODCALLTYPE H_Enum(void *di, DWORD type, BOOL(CALLBACK *cb)(const void *, void *), void *ref, DWORD flags) {
    if (!cb || !refresher) return o_Enum(di, type, cb, ref, flags);
    unsigned long long key = (unsigned long long)type << 32 | flags; Devices d;
    bool known;
    { std::lock_guard<std::mutex> l(mx); auto f = lists.find(key); known = f != lists.end(); if (known) d = f->second; }
    if (!known) {  // first time: really enumerate, once (at launch)
        HRESULT hr = o_Enum(di, type, Collect, &d, flags);
        if (FAILED(hr)) return hr;
        std::lock_guard<std::mutex> l(mx); lists.emplace(key, d);
    }
    for (auto &x : d) if (!cb(x.data(), ref)) break;  // DIENUM_STOP
    return S_OK;  // DI_OK
}
// The order matters: 1) DirectInput lists, kept aside; 2) the WMI list, which then has every pad of those lists;
// 3) both handed to the game. A pad must never reach the game before the WMI list has it, or an Xbox pad would be taken
// for a plain DirectInput one and count twice. A pad that appears after step 1 sends a notification of its own.
// Same devices: size, instance and product GUIDs, type. The names are not compared: past their end, the bytes are left as is.
static bool Same(const Devices &a, const Devices &b) {
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.size(); i++) if (a[i].size() < 40 || b[i].size() < 40 || memcmp(a[i].data(), b[i].data(), 40)) return false;
    return true;
}
static void Refresh() {
    std::vector<std::pair<unsigned long long, Devices>> fresh;
    if (refresher) {
        std::vector<unsigned long long> keys;
        { std::lock_guard<std::mutex> l(mx); for (auto &e : lists) keys.push_back(e.first); }
        for (auto k : keys) { Devices d; if (SUCCEEDED(o_Enum(refresher, DWORD(k >> 32), Collect, &d, DWORD(k)))) fresh.emplace_back(k, std::move(d)); }
    }
    bool changed = Read("after a change");
    {
        std::lock_guard<std::mutex> l(mx);
        for (auto &e : fresh) { auto &old = lists[e.first]; changed |= !Same(old, e.second); old = std::move(e.second); }
    }
    // The game searched when Windows told it, probably before this refresh: tell it again, it now gets the new lists at once.
    if (changed && g_wnd) PostMessageW(g_wnd, WM_DEVICECHANGE, 7, 0);  // DBT_DEVNODES_CHANGED
    Log("pads: device change, %u DirectInput list(s), %s", (unsigned)fresh.size(), changed ? "changed, game told" : "unchanged");
}
// Called by Input when the game creates its DirectInput object: EnumDevices hooked, our own object made for the refreshes.
static void Watch(void *di, HINSTANCE h, DWORD v, REFIID r, HRESULT(WINAPI *create)(HINSTANCE, DWORD, REFIID, void **, IUnknown *)) {
    Hook(di, 4, H_Enum, o_Enum);  // IDirectInput8::EnumDevices
    std::lock_guard<std::mutex> l(mx);
    if (!refresher && FAILED(create(h, v, r, &refresher, nullptr))) { refresher = nullptr; Log("pads: no DirectInput object of our own, lists not kept"); }
}

// Windows tells us when a HID device comes or goes; plugging a pad sends several in a row, hence the short settle.
static DWORD CALLBACK OnHid(HCMNOTIFICATION, void *, CM_NOTIFY_ACTION a, PCM_NOTIFY_EVENT_DATA, DWORD) {
    if (a == CM_NOTIFY_ACTION_DEVICEINTERFACEARRIVAL || a == CM_NOTIFY_ACTION_DEVICEINTERFACEREMOVAL) SetEvent(wake);
    return ERROR_SUCCESS;
}
static void Start() {
    if (started.exchange(true)) return;
    ready = CreateEventW(nullptr, TRUE, FALSE, nullptr); wake = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    static const GUID hid = {0x4D1E55B2, 0xF16F, 0x11CF, {0x88, 0xCB, 0x00, 0x11, 0x11, 0x00, 0x00, 0x30}};
    CM_NOTIFY_FILTER f{}; f.cbSize = sizeof f; f.FilterType = CM_NOTIFY_FILTER_TYPE_DEVICEINTERFACE; f.u.DeviceInterface.ClassGuid = hid;
    HCMNOTIFICATION n;
    if (CM_Register_Notification(&f, nullptr, OnHid, &n) != CR_SUCCESS) Log("pads: device changes not watched");
    std::thread([] { Read("at launch"); for (;;) { WaitForSingleObject(wake, INFINITE); Sleep(500); Refresh(); } }).detach();
}
static std::shared_ptr<const Ids> Latest() {
    { std::lock_guard<std::mutex> l(mx); if (list) return list; }
    DWORD i; HRESULT hr = CoWaitForMultipleHandles(0, 15000, 1, &ready, &i);  // no lock held: the messages it runs may come back here
    if (FAILED(hr) && hr != RPC_S_CALLPENDING) WaitForSingleObject(ready, 15000);
    std::lock_guard<std::mutex> l(mx);
    return list ? list : FromSetupApi();
}

// Minimal COM objects: a reference count and one interface.
template <class I> struct Com : I {
    std::atomic<ULONG> refs{1};
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID r, void **o) override {
        if (!o) return E_POINTER;
        if (r == __uuidof(IUnknown) || r == __uuidof(I)) { AddRef(); *o = static_cast<I *>(this); return S_OK; }
        *o = nullptr; return E_NOINTERFACE;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return ++refs; }
    ULONG STDMETHODCALLTYPE Release() override { ULONG n = --refs; if (!n) delete this; return n; }
    virtual ~Com() = default;
};
#define NS(...) override { return WBEM_E_NOT_SUPPORTED; }

// One device: the game only reads DeviceID.
struct Device final : Com<IWbemClassObject> {
    std::wstring id; explicit Device(std::wstring s) : id(std::move(s)) {}
    HRESULT STDMETHODCALLTYPE Get(LPCWSTR name, long, VARIANT *v, CIMTYPE *t, long *fl) override {
        if (!name || _wcsicmp(name, L"DeviceID")) return WBEM_E_NOT_FOUND;
        if (v) { v->vt = VT_BSTR; v->bstrVal = SysAllocString(id.c_str()); }
        if (t) *t = CIM_STRING;
        if (fl) *fl = WBEM_FLAVOR_ORIGIN_LOCAL;
        return WBEM_S_NO_ERROR;
    }
    HRESULT STDMETHODCALLTYPE Clone(IWbemClassObject **c) override { if (!c) return WBEM_E_INVALID_PARAMETER; *c = new Device(id); return WBEM_S_NO_ERROR; }
    HRESULT STDMETHODCALLTYPE GetQualifierSet(IWbemQualifierSet **) NS()
    HRESULT STDMETHODCALLTYPE Put(LPCWSTR, long, VARIANT *, CIMTYPE) NS()
    HRESULT STDMETHODCALLTYPE Delete(LPCWSTR) NS()
    HRESULT STDMETHODCALLTYPE GetNames(LPCWSTR, long, VARIANT *, SAFEARRAY **) NS()
    HRESULT STDMETHODCALLTYPE BeginEnumeration(long) NS()
    HRESULT STDMETHODCALLTYPE Next(long, BSTR *, VARIANT *, CIMTYPE *, long *) NS()
    HRESULT STDMETHODCALLTYPE EndEnumeration() NS()
    HRESULT STDMETHODCALLTYPE GetPropertyQualifierSet(LPCWSTR, IWbemQualifierSet **) NS()
    HRESULT STDMETHODCALLTYPE GetObjectText(long, BSTR *) NS()
    HRESULT STDMETHODCALLTYPE SpawnDerivedClass(long, IWbemClassObject **) NS()
    HRESULT STDMETHODCALLTYPE SpawnInstance(long, IWbemClassObject **) NS()
    HRESULT STDMETHODCALLTYPE CompareTo(long, IWbemClassObject *) NS()
    HRESULT STDMETHODCALLTYPE GetPropertyOrigin(LPCWSTR, BSTR *) NS()
    HRESULT STDMETHODCALLTYPE InheritsFrom(LPCWSTR) NS()
    HRESULT STDMETHODCALLTYPE GetMethod(LPCWSTR, long, IWbemClassObject **, IWbemClassObject **) NS()
    HRESULT STDMETHODCALLTYPE PutMethod(LPCWSTR, long, IWbemClassObject *, IWbemClassObject *) NS()
    HRESULT STDMETHODCALLTYPE DeleteMethod(LPCWSTR) NS()
    HRESULT STDMETHODCALLTYPE BeginMethodEnumeration(long) NS()
    HRESULT STDMETHODCALLTYPE NextMethod(long, BSTR *, IWbemClassObject **, IWbemClassObject **) NS()
    HRESULT STDMETHODCALLTYPE EndMethodEnumeration() NS()
    HRESULT STDMETHODCALLTYPE GetMethodQualifierSet(LPCWSTR, IWbemQualifierSet **) NS()
    HRESULT STDMETHODCALLTYPE GetMethodOrigin(LPCWSTR, BSTR *) NS()
};

// The devices, handed out in batches as the game asks (Next(timeout, 20, ...) in a loop).
struct DeviceEnum final : Com<IEnumWbemClassObject> {
    std::shared_ptr<const Ids> ids; size_t at;
    DeviceEnum(std::shared_ptr<const Ids> i, size_t a) : ids(std::move(i)), at(a) {}
    HRESULT STDMETHODCALLTYPE Next(long, ULONG n, IWbemClassObject **o, ULONG *got) override {
        if (!o || !got) return WBEM_E_INVALID_PARAMETER;
        ULONG k = 0; while (k < n && at < ids->size()) o[k++] = new Device((*ids)[at++]);
        *got = k; return k == n ? WBEM_S_NO_ERROR : WBEM_S_FALSE;
    }
    HRESULT STDMETHODCALLTYPE Reset() override { at = 0; return WBEM_S_NO_ERROR; }
    HRESULT STDMETHODCALLTYPE Skip(long, ULONG n) override { at = min(at + n, ids->size()); return at < ids->size() ? WBEM_S_NO_ERROR : WBEM_S_FALSE; }
    HRESULT STDMETHODCALLTYPE Clone(IEnumWbemClassObject **c) override { if (!c) return WBEM_E_INVALID_PARAMETER; *c = new DeviceEnum(ids, at); return WBEM_S_NO_ERROR; }
    HRESULT STDMETHODCALLTYPE NextAsync(ULONG, IWbemObjectSink *) NS()
};

static std::atomic<int> asked;
static IEnumWbemClassObject *Answer() {
    DWORD t = GetTickCount(); auto ids = Latest();
    if (asked++ < 8) Log("pads: game search, %u with IG_, answered in %lu ms", (unsigned)ids->size(), GetTickCount() - t);
    return new DeviceEnum(std::move(ids), 0);
}

// The connection: only "every Win32_PNPEntity" gets an answer, asked either way; anything else is refused and logged.
struct Services final : Com<IWbemServices> {
    HRESULT STDMETHODCALLTYPE CreateInstanceEnum(const BSTR c, long, IWbemContext *, IEnumWbemClassObject **r) override {
        if (!r) return WBEM_E_INVALID_PARAMETER;
        *r = nullptr;
        if (!c || _wcsicmp(c, L"Win32_PNPEntity")) { Log("pads: unexpected WMI class %ls", c ? c : L"?"); return WBEM_E_NOT_SUPPORTED; }
        *r = Answer(); return WBEM_S_NO_ERROR;
    }
    HRESULT STDMETHODCALLTYPE ExecQuery(const BSTR lang, const BSTR q, long, IWbemContext *, IEnumWbemClassObject **r) override {
        if (!r) return WBEM_E_INVALID_PARAMETER;
        *r = nullptr;
        if (!lang || !q || _wcsicmp(lang, L"WQL") || _wcsicmp(q, L"SELECT DeviceID FROM Win32_PNPEntity")) { Log("pads: unexpected WMI query %ls", q ? q : L"?"); return WBEM_E_NOT_SUPPORTED; }
        *r = Answer(); return WBEM_S_NO_ERROR;
    }
    HRESULT STDMETHODCALLTYPE OpenNamespace(const BSTR, long, IWbemContext *, IWbemServices **, IWbemCallResult **) NS()
    HRESULT STDMETHODCALLTYPE CancelAsyncCall(IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE QueryObjectSink(long, IWbemObjectSink **) NS()
    HRESULT STDMETHODCALLTYPE GetObject(const BSTR, long, IWbemContext *, IWbemClassObject **, IWbemCallResult **) NS()
    HRESULT STDMETHODCALLTYPE GetObjectAsync(const BSTR, long, IWbemContext *, IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE PutClass(IWbemClassObject *, long, IWbemContext *, IWbemCallResult **) NS()
    HRESULT STDMETHODCALLTYPE PutClassAsync(IWbemClassObject *, long, IWbemContext *, IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE DeleteClass(const BSTR, long, IWbemContext *, IWbemCallResult **) NS()
    HRESULT STDMETHODCALLTYPE DeleteClassAsync(const BSTR, long, IWbemContext *, IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE CreateClassEnum(const BSTR, long, IWbemContext *, IEnumWbemClassObject **) NS()
    HRESULT STDMETHODCALLTYPE CreateClassEnumAsync(const BSTR, long, IWbemContext *, IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE PutInstance(IWbemClassObject *, long, IWbemContext *, IWbemCallResult **) NS()
    HRESULT STDMETHODCALLTYPE PutInstanceAsync(IWbemClassObject *, long, IWbemContext *, IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE DeleteInstance(const BSTR, long, IWbemContext *, IWbemCallResult **) NS()
    HRESULT STDMETHODCALLTYPE DeleteInstanceAsync(const BSTR, long, IWbemContext *, IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE CreateInstanceEnumAsync(const BSTR, long, IWbemContext *, IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE ExecQueryAsync(const BSTR, const BSTR, long, IWbemContext *, IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE ExecNotificationQuery(const BSTR, const BSTR, long, IWbemContext *, IEnumWbemClassObject **) NS()
    HRESULT STDMETHODCALLTYPE ExecNotificationQueryAsync(const BSTR, const BSTR, long, IWbemContext *, IWbemObjectSink *) NS()
    HRESULT STDMETHODCALLTYPE ExecMethod(const BSTR, const BSTR, long, IWbemContext *, IWbemClassObject *, IWbemClassObject **, IWbemCallResult **) NS()
    HRESULT STDMETHODCALLTYPE ExecMethodAsync(const BSTR, const BSTR, long, IWbemContext *, IWbemClassObject *, IWbemObjectSink *) NS()
};
struct Locator final : Com<IWbemLocator> {
    HRESULT STDMETHODCALLTYPE ConnectServer(const BSTR, const BSTR, const BSTR, const BSTR, long, const BSTR, IWbemContext *, IWbemServices **s) override {
        if (!s) return WBEM_E_INVALID_PARAMETER;
        *s = new Services(); return WBEM_S_NO_ERROR;
    }
};
#undef NS

static HRESULT WINAPI H_CoCreate(REFCLSID c, IUnknown *outer, DWORD ctx, REFIID r, void **o) {
    Start();  // the game's first COM object comes long before its first gamepad search
    if (c != __uuidof(WbemLocator)) return o_CoCreate(c, outer, ctx, r, o);
    if (!o) return E_POINTER;
    auto l = new Locator(); HRESULT hr = l->QueryInterface(r, o); l->Release();
    return hr;
}

static void Init() {  // from DllMain: the exe's import table is filled; nothing else is started here
    auto a = (void *)GetProcAddress(GetModuleHandleA("ole32.dll"), "CoCreateInstance");
    if (!a) { Log("pads: CoCreateInstance not found, original search kept"); return; }
    auto base = (BYTE *)GetModuleHandleA(nullptr);
    auto nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    auto imp = (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[1].VirtualAddress);
    for (; imp->Name; imp++)
        for (auto t = (void **)(base + imp->FirstThunk); *t; t++)
            if (*t == a) { DWORD p; VirtualProtect(t, 4, PAGE_READWRITE, &p); o_CoCreate = (CoCreateFn)a; *t = (void *)H_CoCreate; VirtualProtect(t, 4, p, &p); return; }
    Log("pads: CoCreateInstance not in the game's imports, original search kept");
}
}  // namespace PadSearch
