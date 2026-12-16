// Cutscenes: every one can be skipped, even on first viewing, with the game's own two-step skip.
// The game already has that skip, reserved for cutscenes already seen. When a cutscene starts (0x7b2e54), it is skippable if
// AlwaysAllowSkip, a byte of the cutscene player (+0xa0, debug option compiled out), is set, or if it was already seen.
// Cutscenes the data marks as never skippable stay so. The level script rewrites the byte (allowcutskip): we set it every frame.
// The skip itself is unchanged (0x6daad0): a first press shows the prompt, a second one while it is shown skips.
#pragma once
namespace Cutscenes {
static void Frame() {
    static int state;  // 0 = to check, 1 = active, 2 = unknown version
    if (!state) {
        bool ok = Menu::Same(0x7b2e54, "\xa1\xb8\x9f\xe3\x00", 5) && Menu::Same(0x7b2e63, "\x8a\x88\xa0\x00\x00\x00", 6) &&
                  Menu::Same(0x6b69f0, "\x8a\x44\x24\x04\x88\x81\xa0\x00\x00\x00", 10) && Menu::Same(0x7655a3, "\xf6\x46\x20\x01", 4);
        state = ok ? 1 : 2;
        Log("cutscene skip: %s", ok ? "ok" : "unknown game version, nothing changed");
    }
    if (state != 1) return;
    if (DWORD player = Menu::I(0xe39fb8)) *(volatile BYTE *)(player + 0xa0) = 1;
}
}  // namespace Cutscenes
