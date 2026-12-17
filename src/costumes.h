// Extra prints from the HD pack. A pants color is
// never replaced globally: only the current primitive changes.
#pragma once
#include "costume_match.h"

namespace Costumes {
using Texture = IDirect3DBaseTexture9;
struct Style {
    std::string name, hip;
    IDirect3DTexture9 *pants = nullptr, *belt = nullptr;
    unsigned last = 0;
    bool missing = false;
    void release() {
        if (pants) { pants->Release(); pants = nullptr; }
        if (belt) { belt->Release(); belt = nullptr; }
    }
    bool ready(Dev *d) {
        last = g_frame;
        if (pants || missing) return pants != nullptr;
        auto get = [&](const char *part, UINT ratio, IDirect3DTexture9 **out) {
            std::string path = g_root + "ui\\costumes\\" + name + part;
            D3DSURFACE_DESC q{};
            return SUCCEEDED(Ui::load(d, path.c_str(), UINT(-3), UINT(-3), 0, 0,
                D3DFMT_A8R8G8B8, D3DPOOL_DEFAULT, 1, 5, 0, nullptr, nullptr, out)) && *out &&
                SUCCEEDED((*out)->GetLevelDesc(0, &q)) && (q.Width == 512 || q.Width == 1024) &&
                q.Height * ratio == q.Width;
        };
        if (!get("-leg.png", 1, &pants) || !get("-hips.png", 2, &belt)) {
            release();
            missing = true;
        }
        Log("Costume %s %s", name.c_str(), missing ? "unavailable" : "loaded");
        return !missing;
    }
};
static std::vector<Style> styles;
static Cast passes[2];
enum class Piece { Torso, Leg, Hip };
struct Part { Piece piece; int torso; std::string key; };
static std::unordered_map<Texture *, Part> parts;
static Wardrobe wardrobe;
static std::set<std::string> hips;

static void Init() {
    FILE *f = fopen((g_root + "ui\\costumes\\index.txt").c_str(), "r");
    if (!f) return;
    char line[320], body[64], color[64], sha[65], stem[80], extra;
    while (fgets(line, sizeof line, f)) {
        int fields = sscanf(line, "%63[a-z0-9_] %63[a-z0-9_] %64[0-9a-f] %79[a-z0-9_] %c",
                            body, color, sha, stem, &extra);
        if ((fields != 3 && fields != 4) || strlen(sha) != 64) continue;
        std::string front = fields == 4 ? stem : std::string(body) + "_front";
        if (!wardrobe.add("minifigs-body_" + front + ".png",
                          std::string("minifigs-leg_") + color + ".png", (int)styles.size())) continue;
        styles.push_back({body, sha});
        hips.insert(sha);
    }
    fclose(f);
    Log("Costumes HD: %u outfits", (unsigned)styles.size());
}
static void Identify(Texture *t, const std::string &name) {
    if (styles.empty()) return;
    if (name.find("minifigs-leg_") == 0) parts[t] = {Piece::Leg, -1, name};
    if (name.find("minifigs-body_") == 0) {
        int id = wardrobe.torso(name);
        if (id >= 0 || name.find("_front.png") != std::string::npos)
            parts[t] = {Piece::Torso, id, {}};
    }
}
static void EndFrame(bool reset = false) {
    for (auto &pass : passes) pass.actors.clear();
    for (auto &s : styles) {
        if (reset || g_frame - s.last > 300) s.release();
        if (reset) s.missing = false;
    }
}
static Texture *Select(Dev *d, DWORD stage, UINT n, const Part &part) {
    Cast &cast = passes[stage == 5];
    if (part.piece == Piece::Hip) {
        // The 8x8 flat textures are also used for hands, arms and hair.
        if (n != 412 && n != 136 && n != 100) return nullptr;  // hips of the full model, then of its two simpler variants
        float pos[4];
        if (FAILED(d->GetVertexShaderConstantF(51, pos, 1))) return nullptr;
        int id = cast.waist(pos);
        if (id < 0 || styles[id].hip != part.key) return nullptr;
        return styles[id].belt;
    }
    Pose pose;
    if (FAILED(d->GetVertexShaderConstantF(48, pose.m, 4))) return nullptr;
    if (part.piece == Piece::Torso) {
        cast.torso(pose, part.torso);
        return nullptr;
    }
    Actor *a = cast.leg(pose);
    if (!a) return nullptr;
    int id = wardrobe.match(a->torso, part.key);
    if (id < 0 || !styles[id].ready(d)) return nullptr;
    a->style = id;
    return styles[id].pants;
}
}

static HRESULT DrawFigure(Dev *d, D3DPRIMITIVETYPE t, INT b, UINT m, UINT v, UINT s, UINT n) {
    using namespace Costumes;
    auto draw = [&]() { return o_DIP(d, t, b, m, v, s, n); };
    if (styles.empty() || !g_enabled || !Ui::enabled || g_inner) return draw();
    auto shader = g_hash.find(g_cur);
    if (shader == g_hash.end()) return draw();
    DWORD stage;
    if (shader->second == 0x6e97599c92b2090eull) stage = 5;      // pre-pass
    else if (shader->second == 0x3a251c60fd75ea3aull) stage = 0; // color
    else return draw();
    auto part = parts.find(g_bound[stage]);
    if (part == parts.end()) return draw();
    auto replacement = Select(d, stage, n, part->second);
    Texture *prev = nullptr;
    if (!replacement || FAILED(d->GetTexture(stage, &prev))) return draw();
    bool changed = SUCCEEDED(o_SetTex(d, stage, replacement));
    HRESULT hr = draw();
    if (changed) o_SetTex(d, stage, prev);
    if (prev) prev->Release();
    return hr;
}
