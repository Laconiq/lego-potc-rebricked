// Cutouts only. The game already rotates some palm crowns. Bend the tips
// in world space, before projection, including the alpha-tested shadow pass.
#pragma once
namespace Wind {
using VS = IDirect3DVertexShader9;
using Create = HRESULT(STDMETHODCALLTYPE *)(Dev *, const DWORD *, VS **);
static Create create;
struct Variant { VS *shader; unsigned stage; };
static std::unordered_map<VS *, Variant> variants;
static float strength, phase, gust;

static void Frame(int setting) {
    // All views and cascades must use exactly the same sample this frame.
    double time = GetTickCount64() * .001;
    phase = (float)fmod(time * .31, 1.);
    gust = (float)fmod(time * .73, 1.);
    strength = setting * .0028f;
}

static VS *Bend(Dev *device, const DWORD *code, size_t count, int uv) {
    // Only the audited programs below have world position in r0 at this
    // instruction, with r10/r11 and c252..255 free. Keep all other tokens.
    const DWORD world[] = {0x03000002, 0x800f0000, 0x80e40000, 0xa0e40033}; // add r0, r0, c51
    size_t i = 1;
    while (i + 4 < count && memcmp(code + i, world, sizeof world)) {
        DWORD op = code[i];
        i += 1 + ((op & 0xffff) == D3DSIO_COMMENT ? (op >> 16) & 0x7fff : (op >> 24) & 15);
    }
    if (i + 4 >= count) return nullptr;
    i += 4;

    // Root weight from UV, then two travelling waves with rounded peaks.
    // The vs_2_0 fragment uses instructions common to both shader models.
    std::string input = "v" + std::to_string(uv);
    std::string source = "vs_2_0\n"
        "mul r10.x, " + input + ".x, c252.x\n"
        "mad r10.x, " + input + ".y, c252.y, r10.x\n"
        "add r10.x, r10.x, c252.z\n"
        "max r10.x, r10.x, c255.x\n"
        "min r10.x, r10.x, c255.y\n"
        "mul r10.x, r10.x, r10.x\n"
        "mul r11.xy, r0.x, c253.xy\n"
        "mad r11.xy, r0.z, c253.zw, r11.xy\n"
        "add r11.xy, r11.xy, c254.xy\n"
        "frc r11.xy, r11.xy\n"
        "mad r11.xy, r11.xy, c255.z, -c255.w\n"
        "abs r11.xy, r11.xy\n"
        "add r11.xy, r11.xy, -c255.y\n"
        "abs r10.yz, r11.xxy\n"
        "add r10.yz, c255.w, -r10.yz\n"
        "mul r11.xy, r11.xy, r10.yz\n"
        "mul r11.y, r11.y, c254.z\n"
        "add r11.x, r11.x, r11.y\n"
        "mul r11.x, r11.x, r10.x\n"
        "mul r11.x, r11.x, c254.w\n"
        "mad r0.xyz, r11.x, c255.yxy, r0\n";
    using Assemble = HRESULT(WINAPI *)(const char *, UINT, const D3DXMACRO *, ID3DXInclude *, DWORD, ID3DXBuffer **, ID3DXBuffer **);
    auto assemble = (Assemble)GetProcAddress(GetModuleHandleA("d3dx9_41.dll"), "D3DXAssembleShader");
    if (!assemble) return nullptr;
    ID3DXBuffer *part = nullptr, *error = nullptr;
    // Skip validation of the fragment alone. CreateVertexShader validates the complete program.
    HRESULT hr = assemble(source.c_str(), (UINT)source.size(), nullptr, nullptr, 2, &part, &error);
    if (error) { Log("wind: %s", (const char *)error->GetBufferPointer()); error->Release(); }
    if (FAILED(hr) || !part || part->GetBufferSize() < 3 * sizeof(DWORD)) {
        if (part) part->Release();
        return nullptr;
    }
    auto first = (const DWORD *)part->GetBufferPointer();
    std::vector<DWORD> patched(code, code + i);
    patched.insert(patched.end(), first + 1, first + part->GetBufferSize()/4 - 1);
    part->Release();
    patched.insert(patched.end(), code + i, code + count);
    VS *result = nullptr;
    create(device, patched.data(), &result);
    return result;
}

static HRESULT STDMETHODCALLTYPE Created(Dev *d, const DWORD *code, VS **out) {
    HRESULT hr = create(d, code, out);
    if (FAILED(hr) || !out || !*out) return hr;
    auto old = variants.find(*out);
    if (old != variants.end()) { old->second.shader->Release(); variants.erase(old); }
    size_t size = CodeSize(code);
    auto hash = Hash(code, size);
    int uv;
    unsigned stage = 5;
    switch (hash) {
        case 0x0ca2abffa9124820ull: uv = 1; stage = 0; break; // depth and shadows
        case 0x4868d660a259817full: uv = 2; stage = 0; break; // motion vectors
        case 0xf6dacb6c4c91295aull:
        case 0xf8eb9727c50faf1cull: uv = 3; break;
        case 0xa2203c633434dfd2ull: // unfogged foliage, including the port shrubs
        case 0xaad494eb069b9926ull: uv = 2; break;
        default: return hr;
    }
    auto vs = Bend(d, code, size / 4, uv);
    if (vs) variants[*out] = {vs, stage};
    Log("wind %s %s", Hex(hash).c_str(), vs ? "ready" : "unavailable");
    return hr;
}

template<class Draw> static HRESULT Apply(Dev *d, Draw draw) {
    if (!strength || !g_enabled || g_inner || (!Ui::leaf[0] && !Ui::leaf[5])) return draw();
    VS *original = nullptr;
    if (FAILED(d->GetVertexShader(&original)) || !original) return draw();
    auto it = variants.find(original);
    auto edge = it == variants.end() ? Ui::Pending : Ui::leaf[it->second.stage];
    float saved[4][4];
    if (!edge || FAILED(d->GetVertexShaderConstantF(252, saved[0], 4))) {
        original->Release();
        return draw();
    }
    float power = edge == Ui::Bottom ? strength * .60f : strength;
    // UV weight, spatial frequencies, wave phases and amplitude, polynomial constants.
    float params[4][4] = {
        {edge == Ui::Left ? 1.f : edge == Ui::Right ? -1.f : 0.f,
         edge == Ui::Bottom ? -1.f : 0.f, edge == Ui::Left ? 0.f : 1.f, 0},
        {.38f, 1.12f, .22f, -.57f},
        {phase, gust, .32f, power},
        {0, 1, 4, 2}
    };
    bool changed = SUCCEEDED(d->SetVertexShaderConstantF(252, params[0], 4)) &&
                   SUCCEEDED(d->SetVertexShader(it->second.shader));
    HRESULT hr = draw();
    if (changed) d->SetVertexShader(original);
    d->SetVertexShaderConstantF(252, saved[0], 4);
    original->Release();
    return hr;
}
}
