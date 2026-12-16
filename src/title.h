// Nom et version du mod sur le menu principal, en bas a gauche, avec la police du jeu ("Choisir" occupe la droite).
// Le jeu dessine son interface a chaque image en commencant par 0x5a8bb0 : on s'ajoute juste apres. Le gestionnaire
// des menus (0xf67788) tient ses pages en +0x310 et le numero de celle affichee en +0x418 ; celle du menu principal se
// reconnait a sa classe, MainMenuScreen. En jeu, en pause et pendant un chargement, la page est vide.
#pragma once
namespace Title {
static void __cdecl Draw() {
    ((void(__cdecl *)())0x5a8bb0)();
    DWORD menus = Menu::I(0xf67788), page = menus ? Menu::I(menus + 0x310 + 4 * Menu::I(menus + 0x418)) : 0;
    if (!g_enabled || !page || Menu::I(page) != 0xbd7314) return;
    // texte, position (-1 a 1 dans la zone 16/9), taille, alignement (2 : a gauche), couleur et opacite
    ((void(__cdecl *)(const char *, float, float, float, float, float, float, int, int, int, int, int))0x5a8510)(
        kVersion, -.96f, -.93f, 1, .4f, .4f, .4f, 2, 0xb0, 0xb0, 0xb0, 0x80);
}
static void Init() {
    BYTE call[5] = {0xe8}; *(int *)(call + 1) = (int)&Draw - (0x9458c1 + 5);
    bool ok = Menu::Same(0x5a8510, "\x8b\x44\x24\x30\xd9\x44\x24\x1c", 8) && Menu::Same(0xbd7324, "MainMenuScreen", 15) && Code(0x9458c1, "\xe8\xea\x32\xc6\xff", call, 5);
    Log("version au menu principal : %s", ok ? "ok" : "version du jeu inconnue, absente");
}
}  // namespace Title
