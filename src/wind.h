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

// Characters part the plants they walk through. Each leaves a short trail of spots that push the leaves away;
// a spot it has left springs back to rest, slightly past it. Positions in world units.
struct Spot { float at[3], size, speed; };
struct Walker { bool here; int head; Spot trail[4]; };
static Walker walkers[8];
static float pushed[8][4];       // spots sent to the shader: position, size
static bool pushing;
static float push = 1.3f, reach = .7f, press = .06f;  // normal amount, radius, flattening
static float amount;  // push, scaled by the player's setting
static bool Character(int slot, float (&at)[3], bool &player);  // defined after menu.h

static void Walk() {
    static ULONGLONG last;
    ULONGLONG now = GetTickCount64();
    float dt = min((now - last) * .001f, .05f);
    last = now;
    const float spacing = reach * .6f;
    struct Choice { float rank; float spot[4]; };
    std::vector<Choice> all;
    for (int i = 0; i < 8; i++) {
        auto &w = walkers[i];
        float at[3]; bool player = false;
        bool here = amount > 0 && Character(i, at, player);
        float away = 0;
        if (here) {
            auto &h = w.trail[w.head];
            float x = at[0] - h.at[0], y = at[1] - h.at[1], z = at[2] - h.at[2];
            away = sqrtf(x*x + y*y + z*z) / spacing;
            bool jumped = !w.here || away > 4;  // appeared or teleported: nothing to leave behind on the way
            if (jumped || away >= 1) {
                w.head = (w.head + 1) % 4;
                w.trail[w.head] = {{at[0], at[1], at[2]}, jumped ? 0.f : 1.f, 0};
                away = 0;
            }
        }
        w.here = here;
        auto add = [&](const float *p, float size) {
            if (fabsf(size) > .01f) all.push_back({fabsf(size) + (player ? 2.f : 0.f), {p[0], p[1], p[2], size}});
        };
        for (int k = 0; k < 4; k++) {
            auto &s = w.trail[k];
            float target = here && k == w.head ? 1 - away : 0;
            for (int step = 0; step < 4; step++) {
                s.speed += (100 * (target - s.size) - 7 * s.speed) * dt / 4;
                s.size += s.speed * dt / 4;
            }
            add(s.at, s.size);
        }
        if (here) add(at, away);  // takes over from the last spot as the character moves off it
    }
    std::sort(all.begin(), all.end(), [](const Choice &a, const Choice &b) { return a.rank > b.rank; });
    memset(pushed, 0, sizeof pushed);
    for (size_t i = 0; i < all.size() && i < 8; i++) memcpy(pushed[i], all[i].spot, sizeof pushed[i]);
    pushing = !all.empty();
}

static void Frame(int setting, int parting) {
    // All views and cascades must use exactly the same sample this frame.
    double time = GetTickCount64() * .001;
    phase = (float)fmod(time * .31, 1.);
    gust = (float)fmod(time * .73, 1.);
    strength = setting * .0028f;
    static const float level[] = {0, .6f, 1, 1.5f};
    amount = push * level[parting];
    if (Ui::hasFoliage) Walk();
}

static VS *Bend(Dev *device, const DWORD *code, size_t count, int uv) {
    // Only the audited programs below have world position in r0 at this
    // instruction, with r10/r11 and c240..255 free. Keep all other tokens.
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
        "add r11.xy, " + input + ", -c249\n"  // round leaves: squared distance to the stem
        "mul r11.xy, r11, r11\n"
        "add r11.x, r11.x, r11.y\n"
        "mad r10.x, r11.x, c249.z, r10.x\n"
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
        "mad r0.xyz, r11.x, c255.yxy, r0\n"
        "mov r10.yzw, c255.x\n";
    // Away from each spot: distance / radius d, falloff (1 - d^2)^2, so nothing moves at its centre or edge.
    for (int i = 0; i < 8; i++) {
        std::string spot = "c" + std::to_string(240 + i);
        source += "add r11.xyz, r0, -" + spot + "\n"
            "mul r11.xyz, r11, c248.xwxx\n"
            "dp3 r11.w, r11, r11\n"
            "add r11.w, c255.y, -r11.w\n"
            "max r11.w, r11.w, c255.x\n"
            "mul r11.w, r11.w, r11.w\n"
            "mul r11.w, r11.w, " + spot + ".w\n"
            "mov r11.y, c248.z\n"
            "mad r10.yzw, r11.xxyz, r11.w, r10\n";
    }
    source += "mul r10.yzw, r10, c248.y\n"
        "mad r0.xyz, r10.yzww, r10.x, r0\n";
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
        case 0xf8eb9727c50faf1cull:
        case 0x447b35cb28337313ull: uv = 3; break; // the last one blends two layers, like the next
        case 0xa2203c633434dfd2ull: // unfogged foliage, including the port shrubs
        case 0xaad494eb069b9926ull:
        case 0x8f2311105e39d40cull: uv = 2; break;
        default: return hr;
    }
    if (g_dump) WriteAll(g_root + "dump\\" + Hex(hash) + ".vso", code, size);
    auto vs = Bend(d, code, size / 4, uv);
    if (vs) variants[*out] = {vs, stage};
    Log("wind %s %s", Hex(hash).c_str(), vs ? "ready" : "unavailable");
    return hr;
}

template<class Draw> static HRESULT Apply(Dev *d, Draw draw) {
    if ((!strength && !pushing) || !g_enabled || g_inner || (!Ui::leaf[0] && !Ui::leaf[5])) return draw();
    VS *original = nullptr;
    if (FAILED(d->GetVertexShader(&original)) || !original) return draw();
    auto it = variants.find(original);
    auto edge = it == variants.end() ? Ui::Pending : Ui::leaf[it->second.stage];
    float saved[16][4];
    if (!edge || FAILED(d->GetVertexShaderConstantF(240, saved[0], 16))) {
        original->Release();
        return draw();
    }
    float power = edge == Ui::Bottom ? strength * .60f : strength;
    // UV weight, spatial frequencies, wave phases and amplitude, polynomial constants.
    float params[16][4] = {
        {}, {}, {}, {}, {}, {}, {}, {},
        {1 / reach, amount * reach, -press, .6f / reach}, {.43f, .37f, edge == Ui::Center ? 4.f : 0.f}, {}, {},  // sideways scale, amount, downward press, vertical scale
        {edge == Ui::Left ? 1.f : edge == Ui::Right ? -1.f : 0.f,
         edge == Ui::Bottom ? -1.f : edge == Ui::Top ? 1.f : 0.f, edge == Ui::Right || edge == Ui::Bottom ? 1.f : 0.f, 0},
        {.38f, 1.12f, .22f, -.57f},
        {phase, gust, .32f, power},
        {0, 1, 4, 2}
    };
    memcpy(params, pushed, sizeof pushed);
    bool changed = SUCCEEDED(d->SetVertexShaderConstantF(240, params[0], 16)) &&
                   SUCCEEDED(d->SetVertexShader(it->second.shader));
    HRESULT hr = draw();
    if (changed) d->SetVertexShader(original);
    d->SetVertexShaderConstantF(240, saved[0], 16);
    original->Release();
    return hr;
}
}
