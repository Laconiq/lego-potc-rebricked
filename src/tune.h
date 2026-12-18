// Live tuning of our shader parameters, development build only. shaders\tune.hlsl declares them, TUNE(name, default,
// minimum, maximum, step); remaster\tune.ini holds "name=value" for those being tried. When that file changes, or on
// "tune <name> <value>" in cmd.txt, the default is replaced in the text of tune.hlsl as shaders include it and our
// shaders are compiled again. The release build has none of this: it compiles the defaults.
#pragma once
#ifndef RELEASE
namespace Tune {
struct Param { std::string name; float def, lo, hi, step; };
static std::vector<Param> params;                     // as declared, read each time tune.hlsl is included
static std::unordered_map<std::string, float> tried;  // name -> value from tune.ini
static std::set<std::string> readers;                // our shaders that include tune.hlsl: the only ones compiled again
static FILETIME stamp; static bool loaded;
static std::string Path() { return g_root + "tune.ini"; }
static std::string Num(float v) { char b[32]; sprintf(b, "%.6g", v); return strpbrk(b, ".e") ? b : std::string(b) + ".0"; }
static FILETIME Stamp() {
    WIN32_FILE_ATTRIBUTE_DATA a{};
    return GetFileAttributesExA(Path().c_str(), GetFileExInfoStandard, &a) ? a.ftLastWriteTime : FILETIME{};
}
static void Push() {  // the values the C++ reads
    for (auto &t : Tuned::all) { auto v = tried.find(t.name); *t.at = v == tried.end() ? t.def : min(t.hi, max(t.lo, v->second)); }
}
static void Load() {
    loaded = true; stamp = Stamp(); tried.clear();
    Blob b; if (!ReadAll(Path(), b)) return;
    std::istringstream in(std::string(b.begin(), b.end())); std::string line;
    while (std::getline(in, line)) {
        char name[64]; float v;
        if (sscanf(line.c_str(), " %63[A-Za-z0-9_] = %f", name, &v) == 2) tried[name] = v;
    }
}
static void Write() {
    std::string s;
    for (auto &p : params) { auto t = tried.find(p.name); if (t != tried.end()) s += p.name + "=" + Num(t->second) + "\r\n"; }
    if (s.empty()) DeleteFileA(Path().c_str()); else WriteAll(Path(), s.data(), s.size());
    stamp = Stamp();
}
// The text of tune.hlsl with the tried values in place of the defaults. Also reads the declarations.
static void Apply(const char *file, Blob &b) {
    if (_stricmp(file, "tune.hlsl")) return;
    if (compiling) readers.insert(compiling);
    if (!loaded) Load();
    std::istringstream in(std::string(b.begin(), b.end())); std::string line, out;
    params.clear();
    while (std::getline(in, line)) {
        char name[64], def[32]; float lo, hi, step; int rest = 0;
        if (sscanf(line.c_str(), "TUNE(%63[A-Za-z0-9_] , %31[-+.0-9eE] , %f , %f , %f )%n", name, def, &lo, &hi, &step, &rest) == 5 && rest) {
            params.push_back({name, (float)atof(def), lo, hi, step});
            auto t = tried.find(name);
            if (t != tried.end()) {
                float v = min(hi, max(lo, t->second));
                line = "TUNE(" + std::string(name) + ", " + Num(v) + ", " + Num(lo) + ", " + Num(hi) + ", " + Num(step) + ")" + line.substr(rest);
            }
        }
        out += line + "\n";
    }
    b.assign(out.begin(), out.end());
}
static void Declared() { Blob b; if (ReadAll(g_root + "shaders\\tune.hlsl", b)) Apply("tune.hlsl", b); }
static void Report() {
    Declared();
    for (auto &p : params) {
        auto t = tried.find(p.name);
        Log("tune %s = %s (default %s, %s to %s)%s", p.name.c_str(), Num(t != tried.end() ? min(p.hi, max(p.lo, t->second)) : p.def).c_str(), Num(p.def).c_str(),
            Num(p.lo).c_str(), Num(p.hi).c_str(), t != tried.end() ? " *" : "");
    }
}
static void Reload() {  // compiled again when next used, in this frame or the next
    unsigned n = 0;
    for (auto &name : readers) { auto fx = g_fx.find(name); if (fx != g_fx.end()) { if (fx->second) fx->second->Release(); g_fx.erase(fx); n++; } }
    Push();
    Rules::rebind = true;  // a replacement shader of effects.def may read a parameter too
    Log("tune: %u values tried, %u shaders to compile again", (unsigned)tried.size(), n);
}
static bool Command(const std::string &s) {
    char name[64]; float v;
    if (s == "tune") Report();
    else if (s == "tune reset") { tried.clear(); loaded = true; Declared(); Write(); Reload(); }
    else if (sscanf(s.c_str(), "tune %63[A-Za-z0-9_] %f", name, &v) == 2) {
        if (!loaded) Load();
        Declared();
        auto p = std::find_if(params.begin(), params.end(), [&](const Param &q) { return q.name == name; });
        if (p == params.end()) { Log("tune: no parameter %s in shaders\\tune.hlsl", name); return true; }
        v = min(p->hi, max(p->lo, v));
        if (v == p->def) tried.erase(name); else tried[name] = v;
        Write(); Log("tune %s = %s", name, Num(v).c_str()); Reload();
    }
    else return false;
    return true;
}
static void Frame() {  // six times a second at 60 frames per second: has tools/tune.py or an editor changed tune.ini?
    if (g_frame % 10) return;
    FILETIME now = Stamp();
    if (loaded && !CompareFileTime(&now, &stamp)) return;
    bool first = !loaded;
    Load();
    if (!first || !tried.empty()) Reload();
}
}  // namespace Tune
#endif
