// Test of src/profile.h: a fake game with the same imports, a fake %APPDATA%. Launched by test_saves.bat.
// test_saves expects: "player", "profile" or "holds" (keeps the profile for 3 s). A refusal ends the process before main, code 1.
#include <windows.h>
#include <d3d9.h>
#include <shlobj.h>
#include <cstdio>
#include <string>
static int Fail(const char *s) { printf("  FAILED: %s\n", s); return 2; }
int main(int n, char **a) {
    std::string want = n > 1 ? a[1] : "";
    // The import loads d3d9.dll before main, as in the game; the call opens the log, except for "holds": the test must be able to delete it.
    if (want != "holds") if (auto d = Direct3DCreate9(D3D_SDK_VERSION)) d->Release();
    char p[MAX_PATH], env[MAX_PATH]; GetEnvironmentVariableA("APPDATA", env, MAX_PATH);
    if (FAILED(SHGetFolderPathA(nullptr, CSIDL_APPDATA, nullptr, 0, p))) return Fail("SHGetFolderPathA");
    bool separate = GetFileAttributesA((std::string(p) + "\\.lock").c_str()) != INVALID_FILE_ATTRIBUTES;
    if (want == "player") return separate ? Fail("separate profile without [dev]") : 0;
    if (!separate) return Fail("saves not separated");
    std::string real = std::string(env) + "\\DisneyInteractiveStudios\\LEGOPirates", mine = std::string(p) + "\\DisneyInteractiveStudios\\LEGOPirates";
    auto open = [](const std::string &f, DWORD acc, DWORD how) { HANDLE h = CreateFileA(f.c_str(), acc, 0, nullptr, how, 0, nullptr); bool ok = h != INVALID_HANDLE_VALUE; if (ok) CloseHandle(h); return ok; };
    if (!open(mine + "\\pcconfig.txt", GENERIC_READ, OPEN_EXISTING)) return Fail("player settings not carried over");
    if (!open(mine + "\\SavedGames.tmp", GENERIC_WRITE, CREATE_ALWAYS)) return Fail("cannot write in the profile");
    if (!open(real + "\\pcconfig.txt", GENERIC_READ, OPEN_EXISTING)) return Fail("reading the real folder refused");
    if (open(real + "\\pcconfig.txt", GENERIC_WRITE, OPEN_EXISTING) || open(real + "\\x", GENERIC_READ, CREATE_ALWAYS) || DeleteFileA((real + "\\pcconfig.txt").c_str()) ||
        MoveFileA((mine + "\\SavedGames.tmp").c_str(), (real + "\\y").c_str())) return Fail("write accepted in the real folder");
    HANDLE m1 = CreateMutexA(nullptr, TRUE, "saves_test"), m2 = CreateMutexA(nullptr, TRUE, "saves_test");
    if (!m1 || !m2 || GetLastError() == ERROR_ALREADY_EXISTS) return Fail("mutex still shared");
    if (want == "holds") Sleep(3000);
    return 0;
}
