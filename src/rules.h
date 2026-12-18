// Simple effects as data. shaders\effects.def lists the game shaders that get a fixed treatment, one rule per line, each
// naming the shader by the hash of its bytecode. The file is compiled into the DLL: the release build reads nothing.
// A development build reads it again from remaster\shaders\ on "reload" (tools/dev.sh fx), counts what each rule
// catches ("rules" in cmd.txt) and logs, when a level ends, the rules that caught nothing in it. Guide: docs/sdk.md.
#pragma once
#include <sstream>
namespace Ambient { static const char *Level(); }
static IUnknown *Fx(Dev *, const char *, const char *);  // fx.h
namespace Rules {
enum Kind { kReplace, kThin, kWind, kName, kMist, kKinds };
// The names the code asks for, Rules::<name>: one per NAME rule of the file.
enum Name {
#define REPLACE(...)
#define THIN(...)
#define WIND(...)
#define MIST(...)
#define NAME(hash, name) name,
#include "../shaders/effects.def"
#undef NAME
    kNames
};
static const char *const kNameText[] = {
#define NAME(hash, name) #name,
#include "../shaders/effects.def"
#undef NAME
#undef REPLACE
#undef THIN
#undef WIND
#undef MIST
    ""};
// shader: file of shaders\ without ".hlsl" (REPLACE) or the name (NAME). a, b: UV channel and texture stage (WIND);
// a: the Name (NAME). v: sun colour of the level, height of the water, density (MIST).
struct Rule { Kind kind; unsigned long long hash; const char *shader; int a, b; float v[5]; };
static const Rule built[] = {
#define REPLACE(hash, shader) {kReplace, 0x##hash##ull, #shader, 0, 0, {}},
#define THIN(hash) {kThin, 0x##hash##ull, nullptr, 0, 0, {}},
#define WIND(hash, uv, stage) {kWind, 0x##hash##ull, nullptr, uv, stage, {}},
#define NAME(hash, name) {kName, 0x##hash##ull, #name, name, 0, {}},
#define MIST(hash, r, g, b, height, density) {kMist, 0x##hash##ull, nullptr, 0, 0, {(float)(r), (float)(g), (float)(b), (float)(height), (float)(density)}},
#include "../shaders/effects.def"
#undef REPLACE
#undef THIN
#undef WIND
#undef NAME
#undef MIST
};
static std::vector<Rule> rules(std::begin(built), std::end(built));
static std::unordered_map<unsigned long long, int> where[kKinds];  // hash -> row of rules
static void Index() {
    for (auto &w : where) w.clear();
    for (size_t i = 0; i < rules.size(); i++) where[rules[i].kind][rules[i].hash] = (int)i;
}
static const bool indexed = (Index(), true);
#ifdef RELEASE
static const Rule *Find(Kind kind, unsigned long long hash) {
    auto it = where[kind].find(hash);
    return it == where[kind].end() ? nullptr : &rules[it->second];
}
static void Hit(Kind, unsigned long long) {}
static int NameOf(unsigned long long hash) {  // the Name of a shader the code handles, or -1
    auto it = where[kName].find(hash);
    return it == where[kName].end() ? -1 : rules[it->second].a;
}
template <class F> static void Each(Kind kind, F f) { for (auto &r : rules) if (r.kind == kind && f(r)) break; }  // until f answers true
#else
static const char *const kKindText[kKinds] = {"replace", "thin", "wind", "name", "mist"};
struct Count { unsigned frame, last, level; };  // draws caught: in the frame being drawn, in the last one, in this level
static std::vector<Count> counts(rules.size());
static std::vector<std::string> names;  // shader names of the rules read from the file
static std::string level; static unsigned frames; static bool rebind;
// A copy: "reload" replaces the table while the game may be creating shaders on another thread.
static bool Get(Kind kind, unsigned long long hash, Rule &out) {
    std::lock_guard<std::recursive_mutex> l(g_mx);
    auto it = where[kind].find(hash);
    if (it == where[kind].end()) return false;
    out = rules[it->second]; return true;
}
static const Rule *Find(Kind kind, unsigned long long hash) {
    static thread_local Rule found;
    return Get(kind, hash, found) ? &found : nullptr;
}
static void Hit(Kind kind, unsigned long long hash) {
    std::lock_guard<std::recursive_mutex> l(g_mx);
    auto it = where[kind].find(hash);
    if (it != where[kind].end()) counts[it->second].frame++;
}
static int NameOf(unsigned long long hash) {
    std::lock_guard<std::recursive_mutex> l(g_mx);
    auto it = where[kName].find(hash);
    if (it == where[kName].end()) return -1;
    counts[it->second].frame++;
    return rules[it->second].a;
}
template <class F> static void Each(Kind kind, F f) {  // until f answers true: that rule caught the draw
    std::lock_guard<std::recursive_mutex> l(g_mx);
    for (size_t i = 0; i < rules.size(); i++) if (rules[i].kind == kind && f(rules[i])) { counts[i].frame++; break; }
}
static std::string Text(const Rule &r) {
    char b[160];
    if (r.kind == kReplace) sprintf(b, "replace %016llx %s", r.hash, r.shader);
    else if (r.kind == kWind) sprintf(b, "wind %016llx uv %d stage %d", r.hash, r.a, r.b);
    else if (r.kind == kName) sprintf(b, "name %016llx %s", r.hash, r.shader);
    else if (r.kind == kMist) sprintf(b, "mist %016llx sun %g %g %g height %g density %g", r.hash, r.v[0], r.v[1], r.v[2], r.v[3], r.v[4]);
    else sprintf(b, "%s %016llx", kKindText[r.kind], r.hash);
    return b;
}
// Reads remaster\shaders\effects.def. A line that cannot be read keeps the rules in use and names the line.
static void Load() {
    Blob file;
    if (!ReadAll(g_root + "shaders\\effects.def", file)) return;  // not installed: the rules compiled in
    std::vector<Rule> read; std::vector<std::string> shaders;
    std::istringstream in(std::string(file.begin(), file.end())); std::string line;
    for (int n = 1; std::getline(in, line); n++) {
        line = line.substr(0, line.find("//"));
        if (line.find_first_not_of(" \t\r") == std::string::npos) continue;
        char kind[16] = "", hash[32] = "", shader[64] = "", end = 0; int a = 0, b = 0, at = 0;
        Rule r{kKinds, 0, nullptr, 0, 0, {}}; float v[5];
        if (sscanf(line.c_str(), " %15[A-Z] ( %31[0-9a-fA-F] %n", kind, hash, &at) == 2 && strlen(hash) == 16) {
            const char *rest = line.c_str() + at;
            if (!strcmp(kind, "REPLACE") && sscanf(rest, ", %63[A-Za-z0-9_] %c", shader, &end) == 2 && end == ')') r.kind = kReplace;
            else if (!strcmp(kind, "THIN") && sscanf(rest, "%c", &end) == 1 && end == ')') r.kind = kThin;
            else if (!strcmp(kind, "WIND") && sscanf(rest, ", %d , %d %c", &a, &b, &end) == 3 && end == ')') r.kind = kWind;
            else if (!strcmp(kind, "MIST") && sscanf(rest, ", %f , %f , %f , %f , %f %c", v, v + 1, v + 2, v + 3, v + 4, &end) == 6 && end == ')') { r.kind = kMist; memcpy(r.v, v, sizeof v); }
            else if (!strcmp(kind, "NAME") && sscanf(rest, ", %63[A-Za-z0-9_] %c", shader, &end) == 2 && end == ')') {
                for (a = 0; a < kNames && strcmp(kNameText[a], shader); a++) {}
                if (a == kNames) { Log("effects.def ERROR line %d: the code knows no shader named %s: a new name needs a build (rules unchanged)", n, shader); return; }
                r.kind = kName;
            }
        }
        if (r.kind == kKinds) { Log("effects.def ERROR line %d: %s (rules unchanged)", n, line.c_str()); return; }
        r.hash = strtoull(hash, nullptr, 16); r.a = a; r.b = b;
        read.push_back(r); shaders.push_back(shader);
    }
    std::lock_guard<std::recursive_mutex> l(g_mx);
    names = std::move(shaders); rules = std::move(read);
    for (size_t i = 0; i < rules.size(); i++) if (rules[i].kind == kReplace || rules[i].kind == kName) rules[i].shader = names[i].c_str();
    counts.assign(rules.size(), {}); frames = 0;
    Index();
    Log("effects.def: %u rules", (unsigned)rules.size());
}
static void Reload() { Load(); rebind = true; }
// Gives the game's shaders already created their replacement again, after the rules or a shader file changed.
static void Rebind(Dev *d) {
    std::lock_guard<std::recursive_mutex> l(g_mx);
    for (auto &shader : g_hash) {
        Rule r;
        if (!Get(kReplace, shader.second, r)) continue;
        auto own = (IDirect3DPixelShader9 *)Fx(d, r.shader, "ps_2_0");
        if (!own) continue;
        own->AddRef();
        auto &slot = g_ps[(IDirect3DPixelShader9 *)shader.first];
        if (slot) slot->Release();
        slot = own;
    }
}
static void Report() {
    Log("rules: %u rules, %u frames in %s", (unsigned)rules.size(), frames, level.c_str());
    for (size_t i = 0; i < rules.size(); i++) Log("rules: %s x%u (%u in this level)", Text(rules[i]).c_str(), counts[i].last, counts[i].level);
}
static bool Command(const std::string &s) {
    if (s != "rules") return false;
    Report(); return true;
}
static void Frame(Dev *d) {  // once per image
    if (rebind) { rebind = false; Rebind(d); }
    const char *now = Ambient::Level();
    if (level != (now ? now : "none")) {
        if (frames > 600 && level != "none") {  // a level really played, not a loading screen
            std::string idle; unsigned n = 0;
            for (size_t i = 0; i < rules.size(); i++) if (!counts[i].level) { idle += "\n  " + Text(rules[i]); n++; }
            if (n) Log("rules: %u of %u caught nothing in %s (%u frames):%s", n, (unsigned)rules.size(), level.c_str(), frames, idle.c_str());
        }
        level = now ? now : "none"; frames = 0;
        for (auto &c : counts) c = {};
    }
    frames++;
    for (auto &c : counts) { c.last = c.frame; c.level += c.frame; c.frame = 0; }
}
#endif
}  // namespace Rules
