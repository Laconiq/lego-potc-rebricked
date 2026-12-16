// Sauvegardes separees en developpement. Des qu'une option de [dev] est active, le jeu recoit un faux %APPDATA% :
// profile= ou, par defaut, remaster\profile. Si la separation echoue, il ne demarre pas. Sans [dev], rien n'est touche.
#pragma once
static std::string g_realSaves, g_profile;  // vrai dossier du jeu dans %APPDATA% ; dossier qui remplace %APPDATA%
static const char kGameDir[] = "\\DisneyInteractiveStudios\\LEGOPirates";

static void Refuse(const std::string &why) {  // ajout en fin de journal : l'autre copie du jeu y ecrit peut-etre
    if (FILE *f = fopen((g_root + "remaster.log").c_str(), "a")) { fprintf(f, "REFUS DE DEMARRER, sauvegardes non separees : %s\n", why.c_str()); fclose(f); }
    TerminateProcess(GetCurrentProcess(), 1);
}
template <class F> static bool HookImport(const char *name, F hook, F &orig) {  // par nom, dans la table d'imports de l'exe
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
static std::string FinalPath(const std::string &p) {  // chemin reel d'un dossier existant, jonctions suivies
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
// Le jeu refuse une seconde copie par un mutex nomme ; avec des dossiers separes, elles ne se genent plus.
static HANDLE(WINAPI *o_Mutex)(SECURITY_ATTRIBUTES *, BOOL, const char *);
static HANDLE WINAPI H_Mutex(SECURITY_ATTRIBUTES *s, BOOL own, const char *) { return o_Mutex(s, own, nullptr); }
// Filet : le vrai dossier reste en lecture seule, meme si le jeu retrouvait son chemin autrement.
static bool Real(const char *p) {
    char b[MAX_PATH * 2]; DWORD n = p ? GetFullPathNameA(p, sizeof b, b, nullptr) : 0;
    if (!n || n >= sizeof b || _strnicmp(b, g_realSaves.c_str(), g_realSaves.size())) return false;
    Log("ECRITURE BLOQUEE dans le vrai dossier : %s", b); SetLastError(ERROR_ACCESS_DENIED); return true;
}
static HANDLE(WINAPI *o_Create)(const char *, DWORD, DWORD, SECURITY_ATTRIBUTES *, DWORD, DWORD, HANDLE);
static HANDLE WINAPI H_Create(const char *p, DWORD a, DWORD s, SECURITY_ATTRIBUTES *q, DWORD c, DWORD f, HANDLE t) {
    bool write = (a & ~(GENERIC_READ | GENERIC_EXECUTE | FILE_GENERIC_READ | FILE_GENERIC_EXECUTE)) || c != OPEN_EXISTING || (f & FILE_FLAG_DELETE_ON_CLOSE);
    return write && Real(p) ? INVALID_HANDLE_VALUE : o_Create(p, a, s, q, c, f, t);
}
static BOOL(WINAPI *o_Delete)(const char *);
static BOOL WINAPI H_Delete(const char *p) { return Real(p) ? FALSE : o_Delete(p); }
static BOOL(WINAPI *o_Move)(const char *, const char *);
static BOOL WINAPI H_Move(const char *a, const char *b) { return Real(a) || Real(b) ? FALSE : o_Move(a, b); }

// Reglages lus et ecrits par le mod. tools/dev.sh donne son propre fichier par REMASTER_INI : le remaster.ini du joueur
// reste en mode normal, et un essai ne change jamais ses reglages.
static bool DevIni() { return GetEnvironmentVariableA("REMASTER_INI", nullptr, 0) > 1; }
static std::string IniPath() {
    char b[MAX_PATH]; DWORD n = GetEnvironmentVariableA("REMASTER_INI", b, MAX_PATH);
    return n && n < MAX_PATH ? std::string(b) : g_root + "remaster.ini";
}
static bool DevMode(const char *ini) {  // lance par les outils, ou une option de [dev] ni vide ni a 0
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
static void ProfileInit() {  // depuis DllMain : le jeu lit pcconfig.txt avant de creer Direct3D
    char b[MAX_PATH]; GetModuleFileNameA(nullptr, b, MAX_PATH);
    g_root = b; g_root = g_root.substr(0, g_root.rfind('\\') + 1) + "remaster\\";
    auto ini = IniPath();
    if (!DevMode(ini.c_str())) return;
    DWORD n = GetEnvironmentVariableA("APPDATA", b, MAX_PATH);
    if (!n || n >= MAX_PATH) return Refuse("%APPDATA% inconnu");
    g_realSaves = std::string(b) + kGameDir;
    GetPrivateProfileStringA("dev", "profile", (g_root + "profile").c_str(), b, MAX_PATH, ini.c_str());
    char full[MAX_PATH]; n = GetFullPathNameA(b, MAX_PATH, full, nullptr);
    if (!n || n > 150) return Refuse("chemin de profil invalide ou trop long : " + std::string(b));  // le jeu ajoute ses sous-dossiers dans un tampon MAX_PATH
    g_profile = full;
    auto game = g_profile + kGameDir;
    for (size_t i = 3; i != std::string::npos;) { i = game.find('\\', i + 1); CreateDirectoryA(game.substr(0, i).c_str(), nullptr); }
    auto mine = FinalPath(game), real = FinalPath(g_realSaves);  // real est vide si le jeu n'a jamais ete lance
    if (mine.empty()) return Refuse("dossier impossible a creer : " + game);
    if (!real.empty() && !_stricmp(mine.c_str(), real.c_str())) return Refuse("le profil est le vrai dossier du joueur : " + game);
    // Tenu ouvert jusqu'a la fin du processus, puis efface par Windows : une seule copie du jeu par profil.
    if (CreateFileA((g_profile + "\\.verrou").c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_FLAG_DELETE_ON_CLOSE, nullptr) == INVALID_HANDLE_VALUE)
        return Refuse("une autre copie du jeu utilise deja " + g_profile);
    for (auto f : {"\\pcconfig.txt", "\\Mappings.dat"}) CopyFileA((g_realSaves + f).c_str(), (game + f).c_str(), TRUE);  // premiers reglages : ceux du joueur
    if (!HookImport("SHGetFolderPathA", H_Folder, o_Folder) || !HookImport("CreateMutexA", H_Mutex, o_Mutex) || !HookImport("CreateFileA", H_Create, o_Create) ||
        !HookImport("DeleteFileA", H_Delete, o_Delete) || !HookImport("MoveFileA", H_Move, o_Move)) return Refuse("fonction du jeu introuvable");
}
