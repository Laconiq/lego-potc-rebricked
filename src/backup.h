// Dated copy of the save at every launch, before the game's first instruction. The save is never opened for writing.
// An error does not stop the game from starting: it is noted in the log. With [dev], the separate profile's save is the one copied.
#pragma once
#include <algorithm>
#include <filesystem>
#include <fstream>
namespace Backup {
namespace fs = std::filesystem;
static std::string report;  // written to the log as soon as it is open
static std::vector<fs::path> Files(const fs::path &dir) {  // relative paths; the Steam Cloud label changes without the game changing
    std::vector<fs::path> r;
    for (auto &e : fs::recursive_directory_iterator(dir)) if (!e.is_directory() && e.path().filename() != "steam_autocloud.vdf") r.push_back(e.path().lexically_relative(dir));
    std::sort(r.begin(), r.end()); return r;
}
static bool SameFile(const fs::path &a, const fs::path &b) {
    if (fs::file_size(a) != fs::file_size(b)) return false;
    std::ifstream f(a, std::ios::binary), g(b, std::ios::binary); std::vector<char> x(65536), y(65536);
    if (!f || !g) throw std::runtime_error("cannot read: " + a.string());
    do {
        f.read(x.data(), x.size()); g.read(y.data(), y.size());
        if (f.bad() || g.bad()) throw std::runtime_error("read interrupted: " + a.string());
        if (f.gcount() != g.gcount() || memcmp(x.data(), y.data(), (size_t)f.gcount())) return false;
    } while (f);
    return true;
}
static bool SameSave(const fs::path &a, const std::vector<fs::path> &files, const fs::path &b) {
    if (Files(b) != files) return false;
    for (auto &f : files) if (!SameFile(a / f, b / f)) return false;
    return true;
}
static bool Dated(const std::string &n) {  // our copies; a folder renamed by the player is never deleted
    const char *m = "0000-00-00_00-00-00"; if (n.size() != strlen(m)) return false;
    for (size_t i = 0; i < n.size(); i++) if (m[i] == '0' ? n[i] < '0' || n[i] > '9' : n[i] != m[i]) return false;
    return true;
}
static std::vector<fs::path> Copies(const fs::path &dir) {  // from oldest to newest
    std::vector<fs::path> r;
    for (auto &e : fs::directory_iterator(dir)) if (e.is_directory() && Dated(e.path().filename().string())) r.push_back(e.path());
    std::sort(r.begin(), r.end()); return r;
}
static void Run() {
    int keep = min(50, (int)GetPrivateProfileIntA("remaster", "backups", 10, IniPath().c_str()));
    if (keep <= 0) { report = "save copy: disabled"; return; }
    fs::path tmp; std::error_code ignore;
    try {
        char env[MAX_PATH]; DWORD n = GetEnvironmentVariableA("APPDATA", env, MAX_PATH);
        if (g_profile.empty() && (!n || n >= MAX_PATH)) throw std::runtime_error("%APPDATA% unknown");
        fs::path game = (g_profile.empty() ? std::string(env) : g_profile) + kGameDir, saves = game / "SavedGames", dir = game.string() + " Backups";
        if (!fs::exists(saves)) { report = "save copy: no save"; return; }
        auto files = Files(saves);
        if (files.empty()) { report = "save copy: no save"; return; }
        fs::create_directories(dir);
        auto old = Copies(dir);
        if (!old.empty() && SameSave(saves, files, old.back())) { report = "save copy: already done, " + old.back().string(); return; }
        tmp = dir / "copy-in-progress"; fs::remove_all(tmp);  // leftover from an interrupted launch
        unsigned long long size = 0; for (auto &f : files) size += fs::file_size(saves / f);
        if (fs::space(dir).available < size + (16 << 20)) throw std::runtime_error("disk full");  // before writing anything
        for (auto &f : files) { fs::create_directories((tmp / f).parent_path()); fs::copy_file(saves / f, tmp / f); }
        if (!SameSave(saves, files, tmp)) throw std::runtime_error("copy differs from the original");
        SYSTEMTIME t; GetLocalTime(&t); char name[32]; sprintf(name, "%04d-%02d-%02d_%02d-%02d-%02d", t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond);
        fs::rename(tmp, dir / name);  // the dated name only appears once the copy is complete
        report = "save copied: " + (dir / name).string();
        for (size_t i = 0; i + keep <= old.size(); i++) { fs::remove_all(old[i], ignore); if (ignore) report += " ; old copy not deleted: " + old[i].string(); }
    } catch (const std::exception &e) {
        report = std::string("FAILED to copy the save, the game continues: ") + e.what();
        if (!tmp.empty()) fs::remove_all(tmp, ignore);
    }
}
}  // namespace Backup
