// Essai de src/profile.h : un faux jeu avec les memes imports, un faux %APPDATA%. Lance par test_saves.bat.
// test_saves attendu : "joueur", "profil" ou "tient" (garde le profil 3 s). Un refus termine le processus avant main, code 1.
#include <windows.h>
#include <d3d9.h>
#include <shlobj.h>
#include <cstdio>
#include <string>
static int Fail(const char *s) { printf("  ECHEC : %s\n", s); return 2; }
int main(int n, char **a) {
    std::string want = n > 1 ? a[1] : "";
    // L'import charge d3d9.dll avant main, comme dans le jeu ; l'appel ouvre le journal, sauf pour "tient" : l'essai doit pouvoir l'effacer.
    if (want != "tient") if (auto d = Direct3DCreate9(D3D_SDK_VERSION)) d->Release();
    char p[MAX_PATH], env[MAX_PATH]; GetEnvironmentVariableA("APPDATA", env, MAX_PATH);
    if (FAILED(SHGetFolderPathA(nullptr, CSIDL_APPDATA, nullptr, 0, p))) return Fail("SHGetFolderPathA");
    bool separate = GetFileAttributesA((std::string(p) + "\\.verrou").c_str()) != INVALID_FILE_ATTRIBUTES;
    if (want == "joueur") return separate ? Fail("profil separe sans [dev]") : 0;
    if (!separate) return Fail("sauvegardes non separees");
    std::string real = std::string(env) + "\\DisneyInteractiveStudios\\LEGOPirates", mine = std::string(p) + "\\DisneyInteractiveStudios\\LEGOPirates";
    auto open = [](const std::string &f, DWORD acc, DWORD how) { HANDLE h = CreateFileA(f.c_str(), acc, 0, nullptr, how, 0, nullptr); bool ok = h != INVALID_HANDLE_VALUE; if (ok) CloseHandle(h); return ok; };
    if (!open(mine + "\\pcconfig.txt", GENERIC_READ, OPEN_EXISTING)) return Fail("reglages du joueur non repris");
    if (!open(mine + "\\SavedGames.tmp", GENERIC_WRITE, CREATE_ALWAYS)) return Fail("ecriture impossible dans le profil");
    if (!open(real + "\\pcconfig.txt", GENERIC_READ, OPEN_EXISTING)) return Fail("lecture du vrai dossier refusee");
    if (open(real + "\\pcconfig.txt", GENERIC_WRITE, OPEN_EXISTING) || open(real + "\\x", GENERIC_READ, CREATE_ALWAYS) || DeleteFileA((real + "\\pcconfig.txt").c_str()) ||
        MoveFileA((mine + "\\SavedGames.tmp").c_str(), (real + "\\y").c_str())) return Fail("ecriture acceptee dans le vrai dossier");
    HANDLE m1 = CreateMutexA(nullptr, TRUE, "essai_sauvegardes"), m2 = CreateMutexA(nullptr, TRUE, "essai_sauvegardes");
    if (!m1 || !m2 || GetLastError() == ERROR_ALREADY_EXISTS) return Fail("mutex encore partage");
    if (want == "tient") Sleep(3000);
    return 0;
}
