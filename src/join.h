// "Appuyer sur F2" et portrait grise d'une place libre : quelques secondes au debut du niveau, puis en pause seulement.
// Le jeu dessine les panneaux dans une boucle (0x946e50, ebx = place). Il y lit l'opacite de chacun (0x7cc110), que l'on reduit,
// et saute une place sans personnage : c'est ce qu'on lui repond une fois le panneau invisible. Rejoindre ne passe pas par la.
#pragma once
namespace Join {
static const DWORD kShow = 8000, kFade = 500;  // ms
static float fade[8]; static bool human[8];
static int hidden;                          // panneau en cours invisible
static bool pending = true;                 // a relancer au prochain affichage
static bool active;                         // adresses du jeu reconnues et crochets poses
static DWORD until, last;                   // fin de l'invitation ; derniere image
static void Show() { pending = true; }
static unsigned seen;                         // derniere image ou le jeu a dessine un panneau
static float __cdecl Alpha(BYTE *obj, int slot) {
    seen = g_frame;
    float a = obj[0x18] ? *(float *)(obj + 0x10) : 1;  // ce que rend la fonction du jeu
    hidden = 0; BYTE *who = slot >= 0 && slot < 8 ? ((BYTE **)0xf772f0)[slot] : nullptr;
    if (!who) return a;
    bool h = (*(DWORD *)(who + 0x50) & 0x400) != 0;  // dirige par un joueur
    if (human[slot] && !h) Show();                   // il vient de partir
    human[slot] = h;
    if (h || Opt(O_JOIN)) { fade[slot] = 1; return a; }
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
static void Init() {
    static bool done; if (done) return; done = true;
    if (!Menu::Same(0x7cc110, "\x80\x79\x18\x00\x75\x03\xd9\xe8\xc3\xd9\x41\x10\xc3", 13) || !Menu::Same(0x946e76, "\xe8\x95\x52\xe8\xff", 5) ||
        !Menu::Same(0x946e8d, "\x8b\x3c\x9d\xf0\x72\xf7\x00\x83\xc4\x04\x85\xff", 12)) { Log("invitation : version du jeu inconnue, rien de change"); return; }
    BYTE a[5] = {0xe8}, w[7] = {0xe8, 0, 0, 0, 0, 0x90, 0x90};
    *(int *)(a + 1) = (int)T_Alpha - (0x946e76 + 5); *(int *)(w + 1) = (int)T_Who - (0x946e8d + 5);
    active = Code(0x946e8d, "\x8b\x3c\x9d\xf0\x72\xf7\x00", w, 7) && Code(0x946e76, "\xe8\x95\x52\xe8\xff", a, 5);
    Log("invitation du joueur 2 : %s", active ? "ok" : "inactive");
}
static void Frame() {  // apres Present
    if (!active) return;
    DWORD now = GetTickCount(), dt = min(now - last, 100ul); float step = dt / (float)kFade; last = now;
    if (!Menu::I(0xf772f0) && !Menu::I(0xf772f4)) { Show(); memset(human, 0, sizeof human); }  // plus aucun personnage : un niveau se charge
    static long pads; long p = Pads::present; if (p & ~pads) Show(); pads = p;  // manette branchee
    bool on = !pending && (LONG)(until - now) > 0 || Menu::I(0xdff1c8) > 0;  // ou menu de pause ouvert
    for (auto &f : fade) f = on || pending ? min(1.f, f + step) : max(0.f, f - step);
}
}  // namespace Join
static bool HudShown() { return g_frame - Join::seen < 3; }
