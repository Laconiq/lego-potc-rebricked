// "Press F2" and grayed portrait of a free slot: a few seconds at the start of the level, then only when paused.
// The game draws the panels in a loop (0x946e50, ebx = slot). It reads each one's opacity there (0x7cc110), which we reduce,
// and skips a slot without a character: that is what we answer once the panel is invisible. Joining does not go through there.
#pragma once
namespace Join {
static const DWORD kShow = 8000, kFade = 500;  // ms
static float fade[8]; static bool human[8];
static int hidden;                          // panel currently invisible
static bool pending = true;                 // to restart on the next display
static bool active;                         // game addresses recognized and hooks installed
static DWORD until, last;                   // end of the invitation; last frame
static void Show() { pending = true; }
static unsigned seen;                         // last frame where the game drew a panel
// Automatic hiding: a player's panel comes back when their life, coins or character change, and when paused.
static const DWORD kHudShow = 5000;         // ms
struct Look {
    BYTE *who; short id, life; unsigned long long coins; DWORD until; float fade;
    void Check(BYTE *w) {
        auto purse = *(unsigned long long **)(w + 0x570); auto c = purse ? *purse : 0; short i = *(short *)(w + 0x906); short l = *(short *)(w + 0xe25);  // maximum life, then remaining
        if (w != who || i != id || l != life || c != coins) { who = w; id = i; life = l; coins = c; until = GetTickCount() + kHudShow; }
    }
};
static Look look[8];
static float once = 1;  // the game counts opacity twice for hearts and coins: inverse of the setting, to keep only one
static float __cdecl Alpha(BYTE *obj, int slot) {
    seen = g_frame;
    float a = obj[0x18] ? *(float *)(obj + 0x10) : 1;  // what the game's function returns
    hidden = 0; BYTE *who = slot >= 0 && slot < 8 ? ((BYTE **)0xf772f0)[slot] : nullptr;
    if (!who) return a;
    float o = g_enabled ? Opt(O_HUDALPHA) / 100.f : 1; a *= o; once = 1 / o;
    bool h = (*(DWORD *)(who + 0x50) & 0x400) != 0;  // controlled by a player
    if (human[slot] && !h) Show();                   // he has just left
    human[slot] = h;
    if (h) {
        fade[slot] = 1; look[slot].Check(who);
        if (!g_enabled || !Opt(O_HUDHIDE)) return a;
        hidden = look[slot].fade <= 0; return a * look[slot].fade;
    }
    if (Opt(O_JOIN)) { fade[slot] = 1; return a; }
    if (pending) { pending = false; until = GetTickCount() + kShow; }
    hidden = fade[slot] <= 0;
    return a * fade[slot];
}
static __declspec(naked) void T_Alpha() { __asm { push ebx
    push ecx
    call Alpha
    add esp, 8
    ret } }
static __declspec(naked) void T_Who() { __asm { xor edi, edi
    cmp hidden, 0
    jne none
    mov edi, dword ptr [ebx * 4 + 0xf772f0]
    none: ret } }
static __declspec(naked) void T_Hearts() { __asm { fmul dword ptr [esp + 0x94]
    fmul once
    ret } }
static __declspec(naked) void T_Coins() { __asm { fmul dword ptr [esp + 0x8c]
    fmul once
    ret } }
static void Init() {
    static bool done; if (done) return; done = true;
    if (!Menu::Same(0x7cc110, "\x80\x79\x18\x00\x75\x03\xd9\xe8\xc3\xd9\x41\x10\xc3", 13) || !Menu::Same(0x946e76, "\xe8\x95\x52\xe8\xff", 5) ||
        !Menu::Same(0x946e8d, "\x8b\x3c\x9d\xf0\x72\xf7\x00\x83\xc4\x04\x85\xff", 12)) { Log("invitation: unknown game version, nothing changed"); return; }
    BYTE a[5] = {0xe8}, w[7] = {0xe8, 0, 0, 0, 0, 0x90, 0x90};
    *(int *)(a + 1) = (int)T_Alpha - (0x946e76 + 5); *(int *)(w + 1) = (int)T_Who - (0x946e8d + 5);
    active = Code(0x946e8d, "\x8b\x3c\x9d\xf0\x72\xf7\x00", w, 7) && Code(0x946e76, "\xe8\x95\x52\xe8\xff", a, 5);
    Log("player 2 invitation: %s", active ? "ok" : "inactive");
    if (!active) return;
    *(int *)(w + 1) = (int)T_Hearts - (0x948415 + 5); bool ok = Code(0x948415, "\xd8\x8c\x24\x90\x00\x00\x00", w, 7);
    *(int *)(w + 1) = (int)T_Coins - (0x94865f + 5); ok &= Code(0x94865f, "\xd8\x8c\x24\x88\x00\x00\x00", w, 7);
    if (!ok) Log("HUD opacity: unexpected code");
}
static void Frame() {  // after Present
    if (!active) return;
    DWORD now = GetTickCount(), dt = min(now - last, 100ul); float step = dt / (float)kFade; last = now;
    if (!Menu::I(0xf772f0) && !Menu::I(0xf772f4)) { Show(); memset(human, 0, sizeof human); }  // no character left: a level is loading
    static long pads; long p = Pads::present; if (p & ~pads) Show(); pads = p;  // pad plugged in
    bool on = !pending && (LONG)(until - now) > 0 || Menu::I(0xdff1c8) > 0;  // or pause menu open
    for (auto &l : look) l.fade = (LONG)(l.until - now) > 0 || Menu::I(0xdff1c8) > 0 ? min(1.f, l.fade + dt / 150.f) : max(0.f, l.fade - step);
    for (auto &f : fade) f = on || pending ? min(1.f, f + step) : max(0.f, f - step);
}
}  // namespace Join
static bool HudShown() { return g_frame - Join::seen < 3; }
