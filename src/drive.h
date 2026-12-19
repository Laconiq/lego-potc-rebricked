// Driving the game from outside (tools/game.py): each request gets an answer. Development build only, and only with separate saves.
// remaster\ask.txt holds "<number> <command>", remaster\answer.txt the result: "<number> ok <text>" or "<number> error <reason>".
// Present runs the commands that only touch the mod; those that call the game wait for its own thread, the one that reads the pads.
// Addresses in LEGOPirates.exe (Steam), checked by signature before the first use:
//   0xf772f0  characters on screen, by slot: +0x24 position, +0x50 flags (0x400: controlled by a player), +0x570 studs picked up in the level, +0x6ec its mount or rider (the mount takes the slot), +0x906 model
//   0xf76554  world being played (the game keeps two loaded), +0x14 its level; 0xf79178 level table, 0x98 per row, +0x48 name
//   0xe39f64  script variables ("AIMessage"): +0x48 global list, +0x58 first; each one: +8 next, +0x14 name, +0x38 value
//   0xf77680  studs owned; 0xf7db84 save being played. Its parts: 0xf6b224 one row of 0x14 per area (0xf6b1dc, 0x1458 each, +0x40 name, +0xc0 flags),
//             0xf7bdac and 0xf7bd9c Red Hats shown and bought, 0xf764e4 characters: a bit when for sale, a byte at +0x58 when owned,
//             0xf7767c completion points (word), gold bricks (byte at +2), both counted again by 0x6adc20 from the rest
//   0xc93a10  controller of each player; 0x472390(player, controller) changes it, -1 drops the player out
//   0xf442e4  controllers: +4 set when a level starts (0x535560), and then a new controller can no longer join
#pragma once
#ifndef RELEASE
#include <sstream>
namespace Drive {
static std::string number, ask;            // request being handled
static std::atomic<bool> forGame;          // it waits for the game's thread
static std::atomic<int> padLeft;           // frames before answering a "pad"
static std::string shot;                   // capture to wait for
static std::atomic<int> joinLeft;          // frames before giving up on a "join"

static void Answer(bool ok, const std::string &text) {
    auto tmp = g_root + "answer.tmp", out = g_root + "answer.txt"; auto s = number + (ok ? " ok " : " error ") + text + "\n";
    WriteAll(tmp, s.data(), s.size()); MoveFileExA(tmp.c_str(), out.c_str(), MOVEFILE_REPLACE_EXISTING);
    number.clear();
}
static bool Known() {
    static const bool ok = Menu::Same(0x706400, "\x55\x8b\xec\x83\xe4\xf0\x83\xec\x14\x53\x56\x8b\xf1", 13) && Menu::Same(0x7cf680, "\x6a\xff\x68\x48\x9c\xa1\x00", 7) &&
                           Menu::Same(0x821b80, "\x83\x7c\x24\x08\x00\x53\x8b\x5c\x24\x08", 10) &&
                           Menu::Same(0x6abf40, "\x8b\x44\x24\x04\x8b\x0d\x54\x9f\xe3\x00", 10) && Menu::Same(0x7d0510, "\x8b\x44\x24\x08\x8b\x4c\x24\x04\xc6\x44\x01\x58\x01", 13) &&
                           Menu::Same(0x6adc20, "\x8b\x0d\x84\xdb\xf7\x00\xe9", 7) && Menu::Same(0x42e6a0, "\x53\x56\x57\x32\xdb\x8b\xf9\xbe\x68\xf4\xc8\x00", 12) &&
                           Menu::Same(0x93c5e0, "\x8b\x44\x24\x04\x56\x50\x8b\xf1", 8) && Menu::Same(0x7cfdf0, "\x83\x3d\x24\xb2\xf6\x00\x00", 7) && Menu::Same(0x951769, "\x8b\x0d\x64\x9f\xe3\x00", 6);
    return ok;
}
static bool Coop() {
    static const bool ok = Menu::Same(0x52c5c0, "\xa1\xe4\x42\xf4\x00\x85\xc0\x74\x04\x8a\x40\x04", 12) &&
                           Menu::Same(0x472390, "\x56\x8b\x74\x24\x08\x80\x3c\xf5\x54\x85\xe5\x00", 12);
    return ok;
}
static short Pad2() { return ((short *)0xc93a10)[1]; }  // controller of player 2, -1 for none
static BYTE *Who(int slot) { return slot >= 0 && slot < 8 ? ((BYTE **)0xf772f0)[slot] : nullptr; }
static int Player() { for (int i = 0; i < 8; i++) if (auto w = Who(i)) if (*(DWORD *)(w + 0x50) & 0x400) return i; return -1; }
static const char *LevelName(DWORD row) { return row && Menu::I(row + 0x48) ? *(const char **)(row + 0x48) : "none"; }
static int LevelIndex(const std::string &n) {
    for (int i = 0; i < Menu::I(0xf79184); i++) if (!_stricmp(LevelName(Menu::I(0xf79178) + i * 0x98), n.c_str())) return i;
    return -1;
}
static std::string Level() { DWORD w = Menu::I(0xf76554); return w ? LevelName(Menu::I(w + 0x14)) : "none"; }
static BYTE *FirstVar() { DWORD m = Menu::I(0xe39f64), l = m ? Menu::I(m + 0x48) : 0; return l ? *(BYTE **)(l + 0x58) : nullptr; }
static float *Var(const std::string &n) {
    for (auto v = FirstVar(); v; v = *(BYTE **)(v + 8)) if (!_strnicmp((char *)v + 0x14, n.c_str(), 0x20)) return (float *)(v + 0x38);
    return nullptr;
}
static std::string Num(double v) { char b[40]; sprintf(b, "%g", v); return b; }
static std::string Screen() {  // menu on screen, by the name of its class (title.h); none in game
    DWORD menus = Menu::I(0xf67788); if (!menus) return "none";
    DWORD page = Menu::I(menus + 0x310 + 4 * Menu::I(menus + 0x418)); if (!page) return "none";
    auto n = (const char *)(Menu::I(page) + 0x10); std::string s;
    if (!IsBadReadPtr(n, 48)) while (s.size() < 47 && (isalnum((BYTE)*n) || *n == '_')) s += *n++;
    if (s.size() > 3) return s;
    char b[16]; sprintf(b, "0x%x", Menu::I(page)); return b;
}
static int Bricks() { DWORD c = Menu::I(0xf7767c); return c ? *(BYTE *)(c + 2) : 0; }
static std::string State() {
    std::string s = "level=" + Level() + " frame=" + std::to_string(g_frame) + " menu=" + Screen() + " paused=" + (Menu::I(0xdff1c8) > 0 ? "1" : "0") + " remaster=" + (g_enabled ? "1" : "0");
    int p = Player(); s += " player=" + std::to_string(p);
    if (p >= 0) {
        auto w = Who(p); auto at = (float *)(w + 0x24); char b[96]; sprintf(b, " x=%.3f y=%.3f z=%.3f", at[0], at[1], at[2]); s += b;
        if (auto purse = *(unsigned long long **)(w + 0x570)) s += " studs=" + std::to_string(*purse) + " bank=" + (Menu::I(0xf77680) ? std::to_string(**(unsigned long long **)0xf77680) : "0") + " bricks=" + std::to_string(Bricks());
        if (*(void **)(w + 0x6ec)) s += " riding=1";
    }
    return s;
}
static void Recount() { ((void(*)())0x6adc20)(); }
static BYTE *Area(int i) { return *(BYTE **)0xf6b224 + i * 0x14; }
static DWORD AreaDef(int i) { return Menu::I(0xf6b1dc) + i * 0x1458; }
// The bricks of an area, in the order given: true pirate, ship in a bottle, compass treasures, then the story, which also opens the next level.
static void Brick(BYTE *a, int kind) {
    if (kind == 0) a[4] = a[5] = 1; else if (kind == 1) a[9] |= 1; else if (kind == 2) a[14] = 0xff; else a[10] |= 0x30;
}
static void Give(std::istringstream &in) {
    std::string what, name; in >> what >> name;
    if (!Menu::I(0xf7db84) || !Menu::I(0xf6b224) || !Menu::I(0xf764e4) || !Menu::I(0xf7767c)) return Answer(false, "no game in progress");
    if (what == "bricks") {
        int n = atoi(name.c_str()), all = Menu::I(0xf776e4);
        if (n < 1 || n >= all) return Answer(false, "expected: give bricks <1 to " + std::to_string(all - 1) + ">");  // the last one triggers the achievement
        Recount();
        for (int kind = 0; kind < 4; kind++) for (int i = 0; i < Menu::I(0xf6b1e8) && Bricks() < n; i++) if (Menu::I(AreaDef(i) + 0xc0) & 0x10) { Brick(Area(i), kind); Recount(); }
        return Answer(Bricks() >= n, "bricks=" + std::to_string(Bricks()));
    }
    if (what == "level") {
        for (int i = 0; i < Menu::I(0xf6b1e8); i++) if (!_stricmp((char *)AreaDef(i) + 0x40, name.c_str()) && (Menu::I(AreaDef(i) + 0xc0) & 0x10)) {
            Brick(Area(i), 3); ((void(*)(int))0x7cfdf0)(i); Recount(); return Answer(true, name + " completed, bricks=" + std::to_string(Bricks()));
        }
        return Answer(false, "unknown level of the story: " + name);
    }
    if (what == "character") {
        int i = ((int(*)(const char *))0x6abf40)(name.c_str()); if (i < 0) return Answer(false, "unknown character: " + name);
        auto own = *(DWORD **)0xf764e4; own[i / 32] |= 1u << i % 32; ((void(*)(void *, int))0x7d0510)(own, i); Recount();
        return Answer(true, name + " owned");
    }
    if (what == "hat" || what == "nohat") {
        DWORD t = Menu::I(0xe1882c); std::string var = "cheat_" + name; float *v = Var(var);
        for (int i = 0; t && v && i < Menu::I(t + 4); i++) if (!_stricmp(*(char **)Menu::I(Menu::I(t) + i * 0x18), var.c_str())) {
            if (what == "hat") ((void(*)(int, int))0x821b80)(i, 1);
            else for (DWORD a : {0xf7bd9c, 0xf7bdac}) (*(DWORD **)a)[i / 32] &= ~(1u << i % 32);
            *v = what == "hat" ? 2.f : 0.f; Recount(); return Answer(true, var + "=" + Num(*v));
        }
        return Answer(false, "unknown Red Hat: " + name);
    }
    Answer(false, "expected: give bricks|level|character|hat|nohat <name>");
}
// Commands that call the game: on its thread, between two of its frames.
static void InGame() {
    std::istringstream in(ask); std::string c, name; in >> c;
    if (c == "goto") {
        in >> name; int i = LevelIndex(name);
        if (i < 0) return Answer(false, "unknown level: " + name);
        bool ok = ((bool(__thiscall *)(void *, int, int))0x7cf680)((void *)0xe13fb0, i, 0);
        return Answer(ok, ok ? "loading " + name : "the game is already in, or going to, " + name);
    }
    if (c == "give") return Give(in);
    if (c == "save") {  // as the game does when a script variable changes (0x43b690)
        DWORD game = Menu::I(0xf6ce1c), world = Menu::I(0xf76554); if (!game || !world || Player() < 0) return Answer(false, "no game in progress");
        ((bool(__thiscall *)(void *))0x42e6a0)((void *)(game + 0x20b8));
        ((void(__thiscall *)(void *, DWORD, int))0x93c5e0)((void *)0xf7f8c0, world, 1);
        return Answer(true, "asked");
    }
    if (c == "join") {  // player 2 on the second virtual controller: the level start blocks new controllers, Start then joins
        if (Player() < 0) return Answer(false, "no game in progress");
        if (Pad2() == 1) return Answer(true, "player 2 already plays");
        if (DWORD in = Menu::I(0xf442e4)) *(BYTE *)(in + 4) = 0;
        DevCommand("pad2 10 25"); joinLeft = 120; return;
    }
    if (c == "leave") {
        ((void(__cdecl *)(int, int))0x472390)(1, -1); g_pad2on = false;
        return Answer(Pad2() < 0, "player 2 left");
    }
    int p = Player();
    if (c == "tp") {
        float v[3]; if (!(in >> v[0] >> v[1] >> v[2])) return Answer(false, "expected: tp <x> <y> <z>");
        if (p < 0) return Answer(false, "no character controlled by a player");
        ((void(__thiscall *)(void *, float *))0x706400)(Who(p), v);
        return Answer(true, State());
    }
    Answer(false, "unknown command: " + ask);
}
static void OnGameThread() {
    static const DWORD window = GetWindowThreadProcessId(g_wnd, nullptr);
    if (forGame && g_wnd && GetCurrentThreadId() == window) { forGame = false; InGame(); }
}
static bool Pad(const std::string &s) {  // "pad ..." answers once the buttons are released
    unsigned b; int v[4], n; if (sscanf(s.c_str(), "pad %x %d %d %d %d %d", &b, v, v + 1, v + 2, v + 3, &n) != 6 || n < 1) return false;
    padLeft = n + 2; return true;
}
static void Run() {
    std::istringstream in(ask); std::string c, name; in >> c;
    if (c == "ping") return Answer(true, kVersion);
    if (c == "shot") { in >> shot; if (shot.empty()) return Answer(false, "expected: shot <name>"); DeleteFileA((g_root + "shots\\" + shot + ".png").c_str()); g_shot = shot; return; }
    if (c == "pad") {
        if (!g_devpad) return Answer(false, "no virtual controller: start the game with pad=1");
        if (Pads::frame.native.state != H_PadState) return Answer(false, "a real controller hides the virtual one: start the game with pads=0");
        if (!Pad(ask)) return Answer(false, "expected: pad <buttons> <lx> <ly> <rx> <ry> <frames>");
        DevCommand(ask); return;
    }
    if (c == "join" || c == "leave") {
        if (!g_devpad) return Answer(false, "no virtual controller: start the game with pad=1");
        if (Pads::frame.native.state != H_PadState) return Answer(false, "a real controller hides the virtual one: start the game with pads=0");
        if (!Known() || !Coop()) return Answer(false, "unknown game version");
        if (g_profile.empty()) return Answer(false, "the player's own save is in use");
        forGame = true; return;
    }
    if (c == "state" || c == "var" || c == "vars" || c == "studs" || c == "levels" || c == "goto" || c == "tp" || c == "give" || c == "save") {
        if (!Known()) return Answer(false, "unknown game version");
        if (g_profile.empty()) return Answer(false, "the player's own save is in use");
        if (c == "state") return Answer(true, State());
        if (c == "goto" || c == "tp" || c == "give" || c == "save") { forGame = true; return; }
        if (c == "levels") { std::string s; for (int i = 0; i < Menu::I(0xf79184); i++) s += std::string(i ? " " : "") + LevelName(Menu::I(0xf79178) + i * 0x98); return Answer(true, s); }
        if (c == "vars") { std::string s; for (auto v = FirstVar(); v; v = *(BYTE **)(v + 8)) s += std::string(s.empty() ? "" : " ") + ((char *)v + 0x14) + "=" + Num(*(float *)(v + 0x38)); return Answer(true, s); }
        if (c == "var") {
            in >> name; float *v = Var(name), x; if (!v) return Answer(false, "unknown variable: " + name);
            if (in >> x) *v = x;
            return Answer(true, name + "=" + Num(*v));
        }
        unsigned long long n; auto bank = *(unsigned long long **)0xf77680;  // what the shops take from, and what the save keeps
        if (!bank) return Answer(false, "no game in progress");
        if (in >> n) *bank = n;
        return Answer(true, "bank=" + std::to_string(*bank));
    }
    if (Command(ask)) return Answer(true, ask);
    Answer(false, "unknown command: " + ask);
}
static void Frame() {  // in Present, before the capture
    if (padLeft && !--padLeft) Answer(true, "released");
    if (joinLeft) { if (Pad2() == 1) { joinLeft = 0; Answer(true, "player 2 joined"); } else if (!--joinLeft) Answer(false, "player 2 did not join (pause, cutscene or menu?)"); }
    if (!shot.empty() && g_shot.empty()) { auto f = shot + ".png"; shot.clear(); Blob b; bool ok = ReadAll(g_root + "shots\\" + f, b); Answer(ok, ok ? f : "capture failed, see remaster.log"); }
    if (!number.empty()) return;
    auto p = g_root + "ask.txt"; Blob b;
    if (GetFileAttributesA(p.c_str()) == INVALID_FILE_ATTRIBUTES || !ReadAll(p, b)) return;
    DeleteFileA(p.c_str()); std::string s(b.begin(), b.end()); s.erase(s.find_last_not_of("\r\n ") + 1); auto k = s.find(' ');
    number = s.substr(0, k); ask = k == std::string::npos ? "" : s.substr(k + 1);
    Run();
}
}  // namespace Drive
#endif
