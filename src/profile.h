// Separate saves in development. As soon as a [dev] option is active, the game gets a fake %APPDATA%:
// profile= or, by default, remaster\profile. If the separation fails, it does not start. Without [dev], nothing is touched.
#pragma once
static std::string g_realSaves, g_profile;  // the game's real folder in %APPDATA%; the folder that replaces %APPDATA%
static const char kGameDir[] = "\\DisneyInteractiveStudios\\LEGOPirates";

static void Refuse(const std::string &why) {  // append to the end of the log: the other copy of the game may be writing to it
    if (FILE *f = fopen((g_root + "remaster.log").c_str(), "a")) { fprintf(f, "REFUSING TO START, saves not separated: %s\n", why.c_str()); fclose(f); }
    TerminateProcess(GetCurrentProcess(), 1);
}
template <class F> static bool HookImport(const char *name, F hook, F &orig) {  // by name, in the exe's import table
    auto base = (BYTE *)GetModuleHandleA(nullptr);
    auto nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    auto imp = (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[1].VirtualAddress);
    for (; imp->Name; imp++) {
        if (!imp->OriginalFirstThunk) continue;
        auto n = (IMAGE_THUNK_DATA *)(base + imp->OriginalFirstThunk); auto t = (void **)(base + imp->FirstThunk);
        for (; n->u1.AddressOfData; n++, t++) {
            if (IMAGE_SNAP_BY_ORDINAL(n->u1.Ordinal) || strcmp(((IMAGE_IMPORT_BY_NAME *)(base + n->u1.AddressOfData))->Name, name)) continue;
            DWORD o; if (!VirtualProtect(t, sizeof *t, PAGE_READWRITE, &o)) return false;
            orig = (F)*t; *t = (void *)hook; VirtualProtect(t, sizeof *t, o, &o);
            return true;
        }
    }
    return false;
}
static std::string FinalPath(const std::string &p) {  // real path of an existing folder, junctions followed
    HANDLE h = CreateFileA(p.c_str(), 0, 7, nullptr, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, nullptr);
    if (h == INVALID_HANDLE_VALUE) return "";
    char b[MAX_PATH * 2]; DWORD n = GetFinalPathNameByHandleA(h, b, sizeof b, 0); CloseHandle(h);
    return n && n < sizeof b ? b : "";
}

static HRESULT(WINAPI *o_Folder)(HWND, int, HANDLE, DWORD, char *);
static HRESULT WINAPI H_Folder(HWND w, int id, HANDLE t, DWORD f, char *p) {
    if ((id & 0xff) != 0x1a) return o_Folder(w, id, t, f, p);  // CSIDL_APPDATA
    strcpy(p, g_profile.c_str()); return S_OK;
}
// The game refuses a second copy through a named mutex; with separate folders, they no longer get in each other's way.
static HANDLE(WINAPI *o_Mutex)(SECURITY_ATTRIBUTES *, BOOL, const char *);
static HANDLE WINAPI H_Mutex(SECURITY_ATTRIBUTES *s, BOOL own, const char *) { return o_Mutex(s, own, nullptr); }
// Safety net: the real folder stays read-only, even if the game found its path some other way.
static bool Real(const char *p) {
    char b[MAX_PATH * 2]; DWORD n = p ? GetFullPathNameA(p, sizeof b, b, nullptr) : 0;
    if (!n || n >= sizeof b || _strnicmp(b, g_realSaves.c_str(), g_realSaves.size())) return false;
    Log("WRITE BLOCKED in the real folder: %s", b); SetLastError(ERROR_ACCESS_DENIED); return true;
}
static HANDLE(WINAPI *o_Create)(const char *, DWORD, DWORD, SECURITY_ATTRIBUTES *, DWORD, DWORD, HANDLE);
static HANDLE WINAPI H_Create(const char *p, DWORD a, DWORD s, SECURITY_ATTRIBUTES *q, DWORD c, DWORD f, HANDLE t) {
    bool write = (a & ~(GENERIC_READ | GENERIC_EXECUTE | FILE_GENERIC_READ | FILE_GENERIC_EXECUTE)) || c != OPEN_EXISTING || (f & FILE_FLAG_DELETE_ON_CLOSE);
#ifndef RELEASE
    static const bool files = GetPrivateProfileIntA("dev", "files", 0, (g_root + "dev.ini").c_str()) != 0;  // [dev] files=1: every file the game opens, in remaster.log
    if (files && p) Log("open %s", p);
#endif
    // The game's update archives, upd:\PATCH.DAT then PATCH0.DAT...: the mod's are in remaster\.
    if (p && !_strnicmp(p, "upd:\\", 5) && !write) return o_Create((g_root + (p + 5)).c_str(), a, s, q, c, f, t);
    return write && Real(p) ? INVALID_HANDLE_VALUE : o_Create(p, a, s, q, c, f, t);
}
static BOOL(WINAPI *o_Delete)(const char *);
static BOOL WINAPI H_Delete(const char *p) { return Real(p) ? FALSE : o_Delete(p); }
static BOOL(WINAPI *o_Move)(const char *, const char *);
static BOOL WINAPI H_Move(const char *a, const char *b) { return Real(a) || Real(b) ? FALSE : o_Move(a, b); }

static LSTATUS(WINAPI *o_RegQuery)(HKEY, const char *, DWORD *, DWORD *, BYTE *, DWORD *);
static LSTATUS WINAPI H_RegQuery(HKEY k, const char *name, DWORD *r, DWORD *type, BYTE *data, DWORD *size) {
    if (!name || _stricmp(name, "LanguageVal")) return o_RegQuery(k, name, r, type, data, size);
    if (type) *type = REG_DWORD;
    LSTATUS e = data && size && *size < sizeof(DWORD) ? ERROR_MORE_DATA : ERROR_SUCCESS;
    if (!e && data) memcpy(data, &Guides::devLanguage, sizeof(DWORD));
    if (size) *size = sizeof(DWORD);
    return e;
}

// Settings read and written by the mod. tools/dev.sh gives its own file through REMASTER_INI: the player's remaster.ini
// stays in normal mode, and a test never changes its settings.
static bool DevIni() { return GetEnvironmentVariableA("REMASTER_INI", nullptr, 0) > 1; }
static std::string IniPath() {
    char b[MAX_PATH]; DWORD n = GetEnvironmentVariableA("REMASTER_INI", b, MAX_PATH);
    return n && n < MAX_PATH ? std::string(b) : g_root + "remaster.ini";
}
static bool DevMode(const char *ini) {  // launched by the tools, or a [dev] option that is neither empty nor 0
    if (DevIni()) return true;
    static char b[32767]; GetPrivateProfileSectionA("dev", b, sizeof b, ini);
    for (char *s = b; *s; s += strlen(s) + 1) {
        char *v = strchr(s, '=');
        if (*s == ';' || !v) continue;
        v += 1 + strspn(v + 1, " \t");
        if (*v && strcmp(v, "0")) return true;
    }
    return false;
}
static void ProfileInit() {  // from DllMain: the game reads pcconfig.txt before creating Direct3D
    char b[MAX_PATH]; GetModuleFileNameA(nullptr, b, MAX_PATH);
    g_root = b; g_root = g_root.substr(0, g_root.rfind('\\') + 1) + "remaster\\";
    auto ini = IniPath();
    if (!DevMode(ini.c_str())) return;
    DWORD n = GetEnvironmentVariableA("APPDATA", b, MAX_PATH);
    if (!n || n >= MAX_PATH) return Refuse("%APPDATA% unknown");
    g_realSaves = std::string(b) + kGameDir;
    GetPrivateProfileStringA("dev", "profile", (g_root + "profile").c_str(), b, MAX_PATH, ini.c_str());
    char full[MAX_PATH]; n = GetFullPathNameA(b, MAX_PATH, full, nullptr);
    if (!n || n > 150) return Refuse("invalid or too long profile path: " + std::string(b));  // the game adds its subfolders in a MAX_PATH buffer
    g_profile = full;
    auto game = g_profile + kGameDir;
    for (size_t i = 3; i != std::string::npos;) { i = game.find('\\', i + 1); CreateDirectoryA(game.substr(0, i).c_str(), nullptr); }
    auto mine = FinalPath(game), real = FinalPath(g_realSaves);  // real is empty if the game has never been launched
    if (mine.empty()) return Refuse("folder cannot be created: " + game);
    if (!real.empty() && !_stricmp(mine.c_str(), real.c_str())) return Refuse("the profile is the player's real folder: " + game);
    // Held open until the process ends, then deleted by Windows: only one copy of the game per profile.
    if (CreateFileA((g_profile + "\\.lock").c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_FLAG_DELETE_ON_CLOSE, nullptr) == INVALID_HANDLE_VALUE)
        return Refuse("another copy of the game is already using " + g_profile);
    for (auto f : {"\\pcconfig.txt", "\\Mappings.dat"}) CopyFileA((g_realSaves + f).c_str(), (game + f).c_str(), TRUE);  // first settings: the player's
    if (!HookImport("SHGetFolderPathA", H_Folder, o_Folder) || !HookImport("CreateMutexA", H_Mutex, o_Mutex) || !HookImport("CreateFileA", H_Create, o_Create) ||
        !HookImport("DeleteFileA", H_Delete, o_Delete) || !HookImport("MoveFileA", H_Move, o_Move)) return Refuse("game function not found");
    Guides::devLanguage = GetPrivateProfileIntA("dev", "language", 0, ini.c_str());
    if (Guides::devLanguage && !HookImport("RegQueryValueExA", H_RegQuery, o_RegQuery)) Guides::devLanguage = 0;
}
