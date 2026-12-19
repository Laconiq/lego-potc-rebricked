// Name and version of the mod on the main menu, bottom left, with the game's font ("Select" takes up the right).
// The game draws its interface every frame starting with 0x5a8bb0: we add ourselves right after. The menu manager
// (0xf67788) holds its pages at +0x310 and the number of the displayed one at +0x418; the main menu's page is
// recognized by its class, MainMenuScreen. In game, when paused and during a load, the page is empty.
#pragma once
namespace Title {
static void __cdecl Draw() {
    ((void(__cdecl *)())0x5a8bb0)();
    Photo::Overlay();
    Outfits::Overlay();
    DWORD menus = Menu::I(0xf67788), page = menus ? Menu::I(menus + 0x310 + 4 * Menu::I(menus + 0x418)) : 0;
    if (!g_enabled || !page || Menu::I(page) != 0xbd7314) return;
    // text, position (-1 to 1 in the 16/9 area), size, alignment (2: left), color and opacity
    ((void(__cdecl *)(const char *, float, float, float, float, float, float, int, int, int, int, int))0x5a8510)(
        kVersion, -.96f, -.93f, 1, .4f, .4f, .4f, 2, 0xb0, 0xb0, 0xb0, 0x80);
}
static void Init() {
    BYTE call[5] = {0xe8}; *(int *)(call + 1) = (int)&Draw - (0x9458c1 + 5);
    bool ok = Menu::Same(0x5a8510, "\x8b\x44\x24\x30\xd9\x44\x24\x1c", 8) && Menu::Same(0xbd7324, "MainMenuScreen", 15) && Code(0x9458c1, "\xe8\xea\x32\xc6\xff", call, 5);
    Log("version on the main menu: %s", ok ? "ok" : "unknown game version, absent");
}
}  // namespace Title
