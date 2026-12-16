// Ecran des logos au lancement : une touche le passe, et un reglage le saute. Le chargement du premier niveau attend sa fin.
// Le jeu a deja une fonction de saut (0x66df00), jamais activee ici : on ecrit les memes champs qu'elle.
// Sequence : +0x10 nombre d'ecrans, +0x44 ecran affiche, +0x64 demandes (1 = suivant, 2 = fin, 8 = terminee).
// Fondu : +0x2c etape (0 apparition, 1 affichage, 2 disparition, -1 rien), +0x50 duree de la disparition anticipee.
#pragma once
namespace Startup {
static std::atomic<bool> skip, done;
static bool Pressed() {
    DWORD pid = 0; GetWindowThreadProcessId(GetForegroundWindow(), &pid);
    bool k = false, focus = pid == GetCurrentProcessId();
    if (focus) for (int v : {VK_RETURN, VK_SPACE, VK_ESCAPE, VK_LBUTTON}) k |= (GetAsyncKeyState(v) & 0x8000) != 0;
    if (focus || g_devpad) for (DWORD i = 0; i < 4; i++) { XINPUT_STATE s{}; if (!Pads::State(i, &s)) k |= (s.Gamepad.wButtons & 0xf030) != 0; }  // A B X Y, Start, Back
    return k;
}
// Le chargement bloque l'image jusqu'a 2 s derriere les logos : lues a chaque image, les touches breves seraient perdues.
static DWORD WINAPI Watch(void *) {
    for (bool down = true; !done; Sleep(10)) { bool k = Pressed(); if (k && !down) skip = true; down = k; }
    return 0;
}
static void Frame() {
    static int state;  // 0 = a verifier, 1 = en attente ou en cours, 2 = fini
    static DWORD t0;
    if (state == 2) return;
    if (!state) {
        bool ok = Menu::Same(0x6614a0, "\x0f\xb6\x41\x64\xc1\xe8\x03\x83\xe0\x01\xc3", 11) && Menu::Same(0x6702cc, "\x8a\x4e\x64\x57\xf6\xc1\x01\x74\x60\x8b\x46\x44\x40\x3b\x46\x10", 16) &&
                  Menu::Same(0x94edd9, "\x8b\x0d\x68\x12\xf8\x00\x83\xc1\x0c", 9) &&
                  Menu::Same(0x66df00, "\x51\xd9\x41\x20\xd9\x1c\x24\xd9\xee", 9);
        state = ok ? 1 : 2; skip = !Opt(O_LOGOS);
        if (!ok) { Log("logos : version du jeu inconnue, rien de change"); return; }
    }
    DWORD game = Menu::I(0xf81268), seq = game ? game + 0xc : 0, fade = Menu::I(0xf67a84);
    if (!seq) return;
    auto flags = (volatile char *)(seq + 0x64);
    if (t0 && (*flags & 8)) { Log("logos : %lu ms%s", GetTickCount() - t0, skip ? ", passes" : ""); state = 2; done = true; return; }
    if ((DWORD)Menu::I(0xf67a88) != seq) return;
    if (!t0) { t0 = GetTickCount(); if (HANDLE h = CreateThread(nullptr, 0, Watch, nullptr, 0, nullptr)) CloseHandle(h); }
    if (!skip) return;
    Menu::I(seq + 0x44) = Menu::I(seq + 0x10) - 1;
    _InterlockedOr8(flags, 2);
    if (fade && (DWORD)Menu::I(fade + 0x2c) < 2) *(float *)(fade + 0x50) = 0.25f;  // remis a 0 par le jeu quand il s'en sert
}
}  // namespace Startup
