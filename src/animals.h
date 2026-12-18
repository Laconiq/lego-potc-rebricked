// HD model prints. Project the ink in bind pose, before the game's material
// and lighting operations. Both the original skinning and the normals stay intact.
#pragma once
#include <sstream>
namespace Animals {
using VS = IDirect3DVertexShader9;
using PS = IDirect3DPixelShader9;
using Key = unsigned long long;
#ifndef RELEASE
static bool enabled = true;
#endif
struct Print {
    std::string name;
    IDirect3DTexture9 *ink = nullptr, *depth = nullptr;
    unsigned last = 0;
    bool failed = false, prop = false, accessory = false;
    void Clear() {
        if (ink) ink->Release();
        if (depth) depth->Release();
        ink = depth = nullptr;
    }
    bool Ready(Dev *d) {
        if (failed) return false;
        last = g_frame;
        if (ink) return true;
        auto get = [&](const char *suffix, UINT levels, IDirect3DTexture9 **out) {
            std::string path = g_root + (accessory ? "ui\\hats\\" : "ui\\animals\\") + name + suffix;
            return SUCCEEDED(Ui::load(d, path.c_str(), UINT(-3), UINT(-3), levels, 0,
                D3DFMT_A8R8G8B8, D3DPOOL_DEFAULT, 1, 5, 0, nullptr, nullptr, out));
        };
        failed = !get(".png", 0, &ink) || !get("-depth.png", 1, &depth);
        if (failed) Clear();
        Log("%s print %s: %s", accessory ? "hat" : "animal", name.c_str(), failed ? "unavailable" : "loaded");
        return !failed;
    }
};
struct Piece { Key hash; Print *art; float constants[8][4]; };
static std::unordered_map<std::string, Print> prints;
static std::unordered_map<Key, std::vector<Piece>> pieces;
static std::unordered_map<VS *, VS *> vertex, morphVertex;
static std::unordered_map<UINT, IDirect3DVertexBuffer9 *> morphUV;
static std::unordered_map<IDirect3DVertexDeclaration9 *, IDirect3DVertexDeclaration9 *> morphDecl;
static std::unordered_map<PS *, PS *> pixel, propPixel, diffuse;
static Key Id(UINT b, UINT v, UINT n) { return (Key(b) << 32) | (v << 16) | n; }
static void ReadIndex(bool accessory) {
    auto before = prints.size();
    FILE *f = fopen((g_root + (accessory ? "ui\\hats\\index.txt" : "ui\\animals\\index.txt")).c_str(), "rb");
    if (!f) return;
    char line[1024];
    unsigned count = 0;
    while (count < 8192 && fgets(line, sizeof line, f)) {
        std::istringstream row(line);
        UINT b, v, n;
        std::string name;
        Piece p{};
        if (!(row >> b >> v >> n >> std::hex >> p.hash >> name) || b > 65535 || !v || v > 65535 ||
            !n || n > 65535 || name.size() > 48 || name.find_first_not_of("abcdefghijklmnopqrstuvwxyz_0123456789") != std::string::npos) continue;
        for (int i = 0; i < 6; ++i) for (float &x : p.constants[i]) row >> x;
        if (!(row >> p.constants[6][0])) continue;
        p.constants[6][1] = .025f;
        p.constants[6][2] = 1.f;
        p.art = &prints[name];
        p.art->name = name;
        p.art->accessory = accessory;
        p.art->prop = name == "ridebarrel" || name == "turncannon" || name == "cutlass" ||
                      name == "flintlock" || name == "rum";
        pieces[Id(b, v, n)].push_back(p);
        ++count;
    }
    fclose(f);
    Log("%s: %u prints, %u parts", accessory ? "hats" : "animals", unsigned(prints.size() - before), count);
}
static void Init() {
    if (!Ui::load) return;
    ReadIndex(false);
    ReadIndex(true);
}
static void Sweep() {
    for (auto &a : prints) if (g_frame - a.second.last >= 300) a.second.Clear();
}
static void Reset() {
    for (auto &a : prints) { a.second.Clear(); a.second.failed = false; }
    for (auto &s : vertex) { s.first->Release(); if (s.second) s.second->Release(); }
    for (auto &s : morphVertex) { s.first->Release(); if (s.second) s.second->Release(); }
    for (auto &s : morphDecl) { s.first->Release(); if (s.second) s.second->Release(); }
    for (auto &s : morphUV) if (s.second) s.second->Release();
    morphVertex.clear(); morphDecl.clear(); morphUV.clear();
    for (auto &s : pixel) { s.first->Release(); if (s.second) s.second->Release(); }
    for (auto &s : propPixel) { s.first->Release(); if (s.second) s.second->Release(); }
    for (auto &s : diffuse) { s.first->Release(); if (s.second) s.second->Release(); }
    vertex.clear(); pixel.clear(); propPixel.clear(); diffuse.clear();
}

// Cache hits and misses on immutable streams, so level changes cannot leave
// stale pointer keys. Hash half4 position and BGRA, or XY and packed
// normal for handheld props. Rigid accessories use float3 and BGRA.
static Piece *Match(IDirect3DVertexBuffer9 *src, UINT b, UINT v, UINT n, UINT stride, std::vector<Piece> &group) {
    GUID id = {b, WORD(v), WORD(n), {0xad,0x04,0x27,0xd1,0x9b,0x43,0xf2,BYTE(stride)}};
    UINT index = 0;
    DWORD size = sizeof index;
    if (FAILED(src->GetPrivateData(id, &index, &size))) {
        D3DVERTEXBUFFER_DESC desc{};
        if (FAILED(src->GetDesc(&desc)) || desc.Pool != D3DPOOL_MANAGED || desc.Usage ||
            (b + v) * stride > desc.Size) return nullptr;
        void *data;
        if (FAILED(src->Lock(b * stride, v * stride, &data, D3DLOCK_READONLY))) return nullptr;
        Key hash = 14695981039346656037ull;
        auto p = (const unsigned char *)data;
        // The seagull morph mesh has a fixed stream of packed normal and BGRA.
        int prefix = group.front().art->accessory && (stride == 20 || stride == 24) ? 12 : 8;
        if (stride == 8) prefix = 4;
        int color = stride == 8 ? 4 : prefix + 4;
        for (UINT i = 0; i < v; ++i, p += stride) {
            for (int j = 0; j < prefix; ++j) hash = (hash ^ p[j]) * 1099511628211ull;
            for (int j = color; j < color + 4; ++j) hash = (hash ^ p[j]) * 1099511628211ull;
        }
        src->Unlock();
        for (UINT i = 0; i < group.size(); ++i) if (group[i].hash == hash) { index = i + 1; break; }
        src->SetPrivateData(id, &index, sizeof index, 0);
    }
    return index && index <= group.size() ? &group[index - 1] : nullptr;
}

// Rigid props with separate float3 positions and packed normal/BGRA.
static Piece *SplitMatch(Dev *d, IDirect3DVertexBuffer9 *src, UINT b, UINT v, UINT n, std::vector<Piece> &group) {
    if (!group.front().art->accessory) return nullptr;
    IDirect3DVertexBuffer9 *attr = nullptr;
    UINT offset, stride;
    if (FAILED(d->GetStreamSource(1, &attr, &offset, &stride)) || !attr) return nullptr;
    // Cache on the immutable buffers themselves. A different pairing invalidates the result.
    struct Link { Key serial; UINT index; };
    static Key next = 0;
    GUID id = {b, WORD(v), WORD(n), {0x13,0x71,0x31,0x88,0xb7,0x09,0x55,BYTE(stride)}};
    Link link{};
    Key serial = 0;
    DWORD size = sizeof link, other = sizeof serial;
    if (!offset && stride >= 8 && stride <= 64 && src != attr &&
        SUCCEEDED(src->GetPrivateData(id, &link, &size)) && size == sizeof link &&
        SUCCEEDED(attr->GetPrivateData(id, &serial, &other)) && other == sizeof serial && link.serial == serial) {
        attr->Release();
        return link.index && link.index <= group.size() ? &group[link.index - 1] : nullptr;
    }
    Piece *match = nullptr;
    D3DVERTEXBUFFER_DESC pos{}, aux{};
    if (src != attr && !offset && stride >= 8 && stride <= 64 && SUCCEEDED(src->GetDesc(&pos)) && SUCCEEDED(attr->GetDesc(&aux)) &&
        pos.Pool == D3DPOOL_MANAGED && aux.Pool == D3DPOOL_MANAGED && !pos.Usage && !aux.Usage &&
        (b+v)*12 <= pos.Size && (b+v)*stride <= aux.Size) {
        void *a, *c;
        if (SUCCEEDED(src->Lock(b*12, v*12, &a, D3DLOCK_READONLY))) {
            if (SUCCEEDED(attr->Lock(b*stride, v*stride, &c, D3DLOCK_READONLY))) {
                Key hash = 14695981039346656037ull;
                auto p = (const unsigned char *)a;
                auto q = (const unsigned char *)c;
                for (UINT i = 0; i < v; ++i, p += 12, q += stride) {
                    for (int j = 0; j < 12; ++j) hash = (hash ^ p[j]) * 1099511628211ull;
                    for (int j = 4; j < 8; ++j) hash = (hash ^ q[j]) * 1099511628211ull;
                }
                attr->Unlock();
                link = {++next, 0};
                for (UINT i = 0; i < group.size(); ++i) if (group[i].hash == hash) {
                    link.index = i + 1;
                    match = &group[i];
                    break;
                }
                src->SetPrivateData(id, &link, sizeof link, 0);
                attr->SetPrivateData(id, &link.serial, sizeof link.serial, 0);
            }
            src->Unlock();
        }
    }
    attr->Release();
    return match;
}

// Streams 0 and 1 interpolate two different half4 poses. Identify the fixed
// attributes in stream 2 and supply a separate UV pair for each vertex.
static Piece *MorphMatch(Dev *d, UINT v, UINT n, std::vector<Piece> &group) {
    IDirect3DVertexBuffer9 *attr = nullptr;
    UINT offset, stride;
    if (FAILED(d->GetStreamSource(2, &attr, &offset, &stride)) || !attr) return nullptr;
    Piece *p = !offset && stride == 8 ? Match(attr, 0, v, n, stride, group) : nullptr;
    attr->Release();
    return p && p->art->name == "seagull" ? p : nullptr;
}

struct MorphStream {
    IDirect3DVertexDeclaration9 *saved = nullptr;
    IDirect3DVertexBuffer9 *previous = nullptr;
    UINT offset = 0, stride = 0;
    Dev *device = nullptr;
    bool Bind(Dev *d, UINT v) {
        if (FAILED(d->GetVertexDeclaration(&saved)) || !saved) return false;
        auto decl = morphDecl.try_emplace(saved, nullptr);
        auto &extended = decl.first->second;
        if (decl.second) {
            saved->AddRef();
            D3DVERTEXELEMENT9 elements[MAXD3DDECLLENGTH + 1];
            UINT size = 0;
            if (FAILED(saved->GetDeclaration(elements, &size)) || !size || size > MAXD3DDECLLENGTH) return false;
            for (UINT i = 0; i + 1 < size; ++i)
                if (elements[i].Stream >= 3 || (elements[i].Usage == D3DDECLUSAGE_TEXCOORD && elements[i].UsageIndex == 7))
                    return false;
            elements[size] = elements[size - 1];
            elements[size - 1] = {3, 0, D3DDECLTYPE_FLOAT2, D3DDECLMETHOD_DEFAULT, D3DDECLUSAGE_TEXCOORD, 7};
            d->CreateVertexDeclaration(elements, &extended);
        }
        if (!extended) return false;
        auto buffer = morphUV.try_emplace(v, nullptr);
        auto &uv = buffer.first->second;
        if (buffer.second) {
            std::string path = g_root + "ui\\hats\\seagull-" + std::to_string(v) + ".uv";
            FILE *file = fopen(path.c_str(), "rb");
            if (!file) return false;
            std::vector<float> coords(v * 2);
            bool ok = fread(coords.data(), 8, v, file) == v && fgetc(file) == EOF;
            fclose(file);
            if (!ok || FAILED(d->CreateVertexBuffer(v*8, 0, 0, D3DPOOL_MANAGED, &uv, nullptr))) return false;
            void *data;
            if (FAILED(uv->Lock(0, v*8, &data, 0))) { uv->Release(); uv = nullptr; return false; }
            memcpy(data, coords.data(), v*8);
            uv->Unlock();
        }
        if (!uv || FAILED(d->GetStreamSource(3, &previous, &offset, &stride))) return false;
        device = d;
        return SUCCEEDED(d->SetStreamSource(3, uv, 0, 8)) && SUCCEEDED(d->SetVertexDeclaration(extended));
    }
    ~MorphStream() {
        if (device) {
            device->SetVertexDeclaration(saved);
            device->SetStreamSource(3, previous, offset, stride);
        }
        if (saved) saved->Release();
        if (previous) previous->Release();
    }
};

// Splice a short SM3 fragment into the live program. Reject other passes
// and any variant that already uses a register needed by the fragment.
static bool Patch(std::vector<DWORD> &code, bool vs, bool prop, bool textured, bool morph) {
    if (code.size() < 4 || code[0] != (vs ? D3DVS_VERSION(3,0) : D3DPS_VERSION(3,0))) return false;
    // The glass pass writes opacity separately. The blade takes its base
    // and highlight from material constants instead of vertex color.
    bool glass = prop && g_hash[g_cur] == 0x14e85f607f6ca818ULL;
    bool steel = prop && g_hash[g_cur] == 0xa9571699c4804f5bULL;
    bool shadowMap = !vs && textured && g_hash[g_cur] == 0xa598e648be799997ULL;
    size_t at = 0, afterTint = 0;
    int base = -1;
    int color = -1;
    bool alpha = false, position = false, output = false;
    for (size_t i = 1; i < code.size();) {
        DWORD op = code[i] & 0xffff;
        if (op == D3DSIO_END) break;
        size_t end = i + 1 + (op == D3DSIO_COMMENT ? (code[i] >> 16) & 0x7fff : (code[i] >> 24) & 15);
        if (end > code.size()) return false;
        if (!vs && op == D3DSIO_DEF && i + 1 < end && (code[i+1] & 2047) >= 216) return false;
        if (op != D3DSIO_COMMENT && op != D3DSIO_DEF && op != D3DSIO_DEFI && op != D3DSIO_DEFB) {
            if (op != D3DSIO_DCL && !at) at = i;
            for (size_t j = i + (op == D3DSIO_DCL ? 2 : 1); j < end; ++j) {
                DWORD &x = code[j];
                int reg = x & 2047, type = ((x >> 28) & 7) | ((x >> 8) & 24);
                if (vs && type == D3DSPR_OUTPUT && reg == 10) return false;
                if (morph && type == D3DSPR_INPUT && reg == 15) return false;
                if (!vs && ((type == D3DSPR_INPUT && reg == 9) ||
                    (type == D3DSPR_SAMPLER && reg >= 14 && !(shadowMap && reg == 15)) ||
                    (type == D3DSPR_TEMP && reg >= (prop ? 27 : 28)) || (type == D3DSPR_CONST && reg >= 216))) return false;
                if (op == D3DSIO_DCL) {
                    int usage = code[i+1] & 31, index = (code[i+1] >> 16) & 15;
                    if (usage == D3DDECLUSAGE_TEXCOORD && index == 7) return false;
                    if (type == D3DSPR_INPUT && usage == D3DDECLUSAGE_POSITION && !reg) position = true;
                    if (type == D3DSPR_INPUT && usage == D3DDECLUSAGE_COLOR && !index) { color = reg; alpha = (x & D3DSP_WRITEMASK_3) != 0; }
                } else if (!vs) {
                    if (type == D3DSPR_COLOROUT && reg == 2) output = true;
                    if (steel && type == D3DSPR_CONST && reg == 8)
                        x = (x & ~(D3DSP_REGTYPE_MASK | D3DSP_REGTYPE_MASK2 | D3DSP_REGNUM_MASK)) | 28;
                    if (glass && type == D3DSPR_COLOROUT && !reg && (x & D3DSP_WRITEMASK_3))
                        x = (x & ~(D3DSP_REGTYPE_MASK | D3DSP_REGTYPE_MASK2 | D3DSP_REGNUM_MASK)) | 27;
                    // On the textured hat pass, blend after the game multiplies the sampled
                    // albedo by the vertex tint. Applying the ink earlier would turn it black.
                    if (type == D3DSPR_INPUT && reg == color && textured && op == D3DSIO_MUL &&
                        (code[i+1] & (D3DSP_REGTYPE_MASK | D3DSP_REGTYPE_MASK2)) == 0) {
                        if (afterTint) return false;
                        afterTint = end;
                        base = code[i+1] & D3DSP_REGNUM_MASK;
                    }
                    if ((!textured && type == D3DSPR_INPUT && reg == color) || (steel && type == D3DSPR_CONST && reg == 4))
                        x = (x & ~(D3DSP_REGTYPE_MASK | D3DSP_REGTYPE_MASK2 | D3DSP_REGNUM_MASK)) | 30;
                }
            }
        }
        i = end;
    }
    if (!at || (vs && !position)) return false;
    if (!vs && !steel && (color < 0 || (!output && !glass))) return false;
    std::string source = "vs_3_0\ndcl_texcoord7 o10\nmov o10, v0\n";
    if (morph) source = "vs_3_0\ndcl_texcoord7 v15\ndcl_texcoord7 o10\nmov o10, v15\n";
    if (!vs) {
        // c216..218: piece -> model. c219..221: model -> ink UV and
        // depth. Fold side views at the middle plane, then reject hidden faces.
        std::string input = steel ? "c4" : "v" + std::to_string(color);
        source = "ps_3_0\ndcl_texcoord7 v9\ndcl_2d s14\n";
        if (!shadowMap) source += "dcl_2d s15\n";
        source +=
            "dp4 r28.x, v9, c216\ndp4 r28.y, v9, c217\ndp4 r28.z, v9, c218\n"
            "mov r28.w, c222.z\nmul r29.x, r28.x, c222.x\nmax r28.x, r28.x, r29.x\n"
            "dp4 r29.x, r28, c219\ndp4 r29.y, r28, c220\ndp4 r29.z, r28, c221\n";
        // Negative c223.w wraps the barrel print around the staves. A positive
        // value is the squared minimum radius for the outside of the cannon.
        if (prop) source +=
            "abs r27.z, r28.z\nadd r27.z, r27.z, -r28.x\n"
            "mad r27.y, r27.z, c220.z, c220.w\nmov r27.x, r29.x\n"
            "cmp r27.xy, c223.w, r29, r27\n"
            "mul r27.z, r28.x, r28.x\nmad r27.z, r28.z, r28.z, r27.z\nadd r27.z, r27.z, -c223.w\n"
            "texld r31, r27, s14\n";
        else source += "texld r31, r29, s14\n";
        // The apple uses s15 for shadows and has a constant accept mask.
        source += shadowMap ? "mov r28.x, r29.z\n" : "texld r28, r29, s15\n";
        source +=
            "add r29.z, r29.z, -r28.x\nabs r29.z, r29.z\nadd r29.z, c222.y, -r29.z\n"
            "add r28.xy, c222.z, -r29\nmin r28.xy, r28, r29\n"
            "min r28.x, r28.x, r28.y\nmin r29.z, r29.z, r28.x\n";
        if (prop) source += "min r29.z, r29.z, r27.z\n";
        source += "cmp r31.w, r29.z, r31.w, c222.w\nmul r31.xyz, r31, c223\n";
        if (textured) {
            if (!afterTint || alpha) return false;
            auto dst = "r" + std::to_string(base);
            source += "lrp r28.xyz, r31.w, r31, " + dst + "\nmov " + dst + ".xyz, r28\n";
        } else {
            source += "lrp r30.xyz, r31.w, r31, " + input + "\n";
            if (steel) source += "mov r30.w, c4.w\nadd r28.x, c222.z, -r31.w\nmul r28, r28.x, c8\n";
            if (alpha) source += "mov r30.w, " + input + ".w\n";
        }
    }
    using Assemble = HRESULT(WINAPI *)(const char *, UINT, const D3DXMACRO *, ID3DXInclude *, DWORD, ID3DXBuffer **, ID3DXBuffer **);
    auto assemble = (Assemble)GetProcAddress(GetModuleHandleA("d3dx9_41.dll"), "D3DXAssembleShader");
    if (!assemble) return false;
    ID3DXBuffer *part = nullptr, *error = nullptr;
    HRESULT hr = assemble(source.c_str(), (UINT)source.size(), nullptr, nullptr, 2, &part, &error);
    if (error) { Log("animals: %s", (const char *)error->GetBufferPointer()); error->Release(); }
    bool ok = SUCCEEDED(hr) && part && part->GetBufferSize() >= 12;
    if (ok) {
        auto first = (const DWORD *)part->GetBufferPointer();
        auto last = first + part->GetBufferSize()/4 - 1;
        if (textured) {
            // The final lrp and mov take five and three tokens respectively.
            if (last - first < 9 || (last[-8] & 0xffff) != D3DSIO_LRP || (last[-3] & 0xffff) != D3DSIO_MOV) {
                part->Release();
                return false;
            }
            code.insert(code.begin() + afterTint, last - 8, last);
            last -= 8;
        }
        code.insert(code.begin() + at, first + 1, last);
    }
    if (part) part->Release();
    if (ok && glass) {
        const char *tail = "ps_3_0\nlrp oC0.w, r31.w, c222.z, r27.w\n";
        part = nullptr;
        if (FAILED(assemble(tail, (UINT)strlen(tail), nullptr, nullptr, 2, &part, nullptr)) || !part) {
            if (part) part->Release();
            return false;
        }
        auto data = (const DWORD *)part->GetBufferPointer();
        code.insert(code.end() - 1, data + 1, data + part->GetBufferSize()/4 - 1);
        part->Release();
    }
    return ok;
}
template<class T> static T *Variant(Dev *d, T *original, std::unordered_map<T *, T *> &cache,
                                    bool vs, bool prop = false, bool textured = false, bool morph = false) {
    auto entry = cache.try_emplace(original, nullptr);
    T *&out = entry.first->second;
    if (entry.second) {
        original->AddRef();
        UINT bytes = 0;
        original->GetFunction(nullptr, &bytes);
        std::vector<DWORD> code(bytes/4);
        if (bytes && SUCCEEDED(original->GetFunction(code.data(), &bytes)) && Patch(code, vs, prop, textured, morph)) {
            if (vs) d->CreateVertexShader(code.data(), (VS **)&out);
            else o_CreatePS(d, code.data(), (PS **)&out);
        }
    }
    return out;
}
static Print *Resolve(Dev *d, Print *art, UINT vertices) {
    // The diffuse material distinguishes the two hats even when both captains are on screen.
    if (art->accessory) {
        if (art->name != "blackbeard" && art->name != "davyjones") return art;
        auto material = Ui::candidates.find(g_bound[5]);
        if (material == Ui::candidates.end()) return nullptr;
        auto state = material->second;
        if (state != Ui::Blackbeard && state != Ui::DavyJones) return nullptr;
        auto it = prints.find(state == Ui::Blackbeard ? "blackbeard" : "davyjones");
        return it == prints.end() ? nullptr : &it->second;
    }
    // The two spiders have identical shell vertices but different markings.
    // The body and shell use the same index buffer, even across material passes.
    // Tag it on the variant-specific draws, including the shadow pass.
    if (art->name != "tarantula" && art->name != "tarantulabad") return art;
    if (vertices == 16 || vertices == 168) return nullptr; // unprinted studs
    IDirect3DIndexBuffer9 *indices = nullptr;
    if (FAILED(d->GetIndices(&indices)) || !indices) return nullptr;
    static const GUID id = {0x11262710,0x7523,0x4acf,{0xa1,0xa0,0x50,0x44,0xd1,0x42,0xae,0x85}};
    DWORD size = sizeof(bool);
    bool purple = false;
    bool known = SUCCEEDED(indices->GetPrivateData(id, &purple, &size));
    if (vertices == 66) {
        auto it = prints.find(purple ? "tarantulabad" : "tarantula");
        art = known && it != prints.end() ? &it->second : nullptr;
    } else if (!known) {
        purple = art->name == "tarantulabad";
        indices->SetPrivateData(id, &purple, sizeof purple, 0);
    }
    indices->Release();
    return art;
}
#if defined(PRINT_STAGE) && !defined(RELEASE)
#include "print_stage.h"
#endif
static bool Draw(Dev *d, D3DPRIMITIVETYPE t, INT b, UINT m, UINT v, UINT s, UINT n, HRESULT &hr) {
#if defined(PRINT_STAGE) && !defined(RELEASE)
    if (!enabled && PrintStage::selected.empty()) return false;
#elif !defined(RELEASE)
    if (!enabled) return false;
#endif
    if (pieces.empty() || !g_enabled || !Ui::enabled || g_inner || !g_cur || t != D3DPT_TRIANGLELIST ||
        b < 0 || b > 65535 || m || v > 65535 || n > 65535) return false;
    auto it = pieces.find(Id(b, v, n));
    if (it == pieces.end()) return false;
    IDirect3DVertexBuffer9 *src = nullptr;
    UINT offset, stride;
    if (FAILED(d->GetStreamSource(0, &src, &offset, &stride)) || !src) return false;
    Piece *p = !offset && stride >= 16 && stride <= 64 ? Match(src, b, v, n, stride, it->second) : nullptr;
    if (!offset && stride == 12) p = SplitMatch(d, src, b, v, n, it->second);
    if (!offset && stride == 8 && !b && !s) p = MorphMatch(d, v, n, it->second);
    src->Release();
    Print *art = p ? Resolve(d, p->art, v) : nullptr;
    if (!art) return false;
    auto shader = g_hash.find(g_cur);
    bool prop = art->prop || (art->accessory && shader != g_hash.end() && shader->second == 0xa9571699c4804f5bULL);
#if defined(PRINT_STAGE) && !defined(RELEASE)
    static std::set<std::string> seen;
    if (shader != g_hash.end() && seen.insert(art->name + Hex(shader->second) + Hex(p->hash)).second)
        Log("proof %s ps=%s stride=%u index=%u key=%u %u %u %s", art->name.c_str(),
            Hex(shader->second).c_str(), stride, s, UINT(b), v, n, Hex(p->hash).c_str());
    PrintStage::Move moved(d, art->name);
    if (!enabled || (!PrintStage::selected.empty() && PrintStage::selected != art->name)) {
        hr = o_DIP(d, t, b, m, v, s, n);
        return true;
    }
#endif
    PS *ps = nullptr;
    d->GetPixelShader(&ps);
    if (!ps) return false;
    bool textured = art->accessory && shader != g_hash.end() && shader->second == 0x6e97599c92b2090eull;
    int samplers = 2;
    if (art->name == "apple" && shader != g_hash.end() && shader->second == 0xa598e648be799997ULL) {
        samplers = 1;
        textured = true;
    }
    auto &cache = textured ? diffuse : (prop ? propPixel : pixel);
    PS *ink = Variant(d, ps, cache, false, prop, textured);
    VS *vs = nullptr;
    if (ink) d->GetVertexShader(&vs);
    bool morph = stride == 8;
    VS *bind = vs ? Variant(d, vs, morph ? morphVertex : vertex, true, false, false, morph) : nullptr;
    MorphStream stream;
    bool drawn = false;
    if (bind && art->Ready(d) && (!morph || stream.Bind(d, v))) {
        const D3DSAMPLERSTATETYPE ss[] = {D3DSAMP_MINFILTER, D3DSAMP_MAGFILTER, D3DSAMP_MIPFILTER, D3DSAMP_ADDRESSU, D3DSAMP_ADDRESSV, D3DSAMP_SRGBTEXTURE};
        DWORD old[2][6];
        IDirect3DBaseTexture9 *ot[2] = {};
        for (int i = 0; i < samplers; ++i) {
            d->GetTexture(14 + i, &ot[i]);
            for (int j = 0; j < 6; ++j) d->GetSamplerState(14 + i, ss[j], &old[i][j]);
        }
        float prev[8][4];
        d->GetPixelShaderConstantF(216, prev[0], 8);
        // The game stores white as 127 and modulates it with the instance tint.
        d->GetVertexShaderConstantF(73, p->constants[7], 1);
        for (float &c : p->constants[7]) c *= art->accessory ? .82f : 127.f/255.f;
        if (prop) {
            if (art->name == "rum" || art->name == "cutlass")
                for (float &c : p->constants[7]) c = art->name == "rum" ? 1.65f : .58f;
            p->constants[7][3] = art->name == "ridebarrel" ? -1.f : (art->name == "turncannon" ? .042f * .042f : 0.f);
        }
        Samp(d, 14, art->ink, D3DTEXF_LINEAR);
        d->SetSamplerState(14, D3DSAMP_MIPFILTER, D3DTEXF_LINEAR);
        if (samplers == 2) Samp(d, 15, art->depth, D3DTEXF_POINT);
        if (SUCCEEDED(d->SetPixelShaderConstantF(216, p->constants[0], 8)) &&
            SUCCEEDED(d->SetVertexShader(bind)) && SUCCEEDED(o_SetPS(d, ink))) {
            hr = o_DIP(d, t, b, m, v, s, n);
            drawn = SUCCEEDED(hr);
#ifndef RELEASE
            if (drawn) Inspect::print = art->name;
#endif
        }
        o_SetPS(d, ps);
        d->SetVertexShader(vs);
        d->SetPixelShaderConstantF(216, prev[0], 8);
        for (int i = 0; i < samplers; ++i) {
            o_SetTex(d, 14 + i, ot[i]);
            if (ot[i]) ot[i]->Release();
            for (int j = 0; j < 6; ++j) d->SetSamplerState(14 + i, ss[j], old[i][j]);
        }
    }
    if (vs) vs->Release();
    ps->Release();
#if defined(PRINT_STAGE) && !defined(RELEASE)
    if (!drawn && moved.device) {
        hr = o_DIP(d, t, b, m, v, s, n);
        return true;
    }
#endif
    return drawn;
}
}
