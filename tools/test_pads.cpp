// Exécuter après tools/setup_pads.ps1. Aucun pilote virtuel installé.
#include <windows.h>
#include <string>
#include <cstdio>
#include <cassert>
#include <SDL3/SDL.h>
#define Log(...) do { printf(__VA_ARGS__); puts(""); } while(0)
#include "../src/pads.h"

static_assert(SDL_GAMEPAD_BUTTON_TOUCHPAD == 20 && SDL_GAMEPAD_BUTTON_DPAD_RIGHT == 14);
static_assert(SDL_GAMEPAD_AXIS_RIGHT_TRIGGER == 5 && SDL_GAMEPAD_TYPE_PS5 == 6);

static bool xbox;
static DWORD WINAPI nativeState(DWORD i, XINPUT_STATE *s) {
    if (i || !xbox) return ERROR_DEVICE_NOT_CONNECTED;
    *s = {1234, {XINPUT_GAMEPAD_Y}};
    return 0;
}
static DWORD WINAPI nativeCaps(DWORD i, DWORD, XINPUT_CAPABILITIES *c) {
    if (i || !xbox) return ERROR_DEVICE_NOT_CONNECTED;
    c->Flags = 1234;
    return 0;
}
static const unsigned kFreeLight = 1u << 24;
static unsigned lit; static int freed; // dernière couleur reçue par la DualSense virtuelle, nombre de lumières rendues
static bool SDLCALL onLed(void *, Uint8 r, Uint8 g, Uint8 b) { lit = r << 16 | g << 8 | b; return true; }
static bool SDLCALL onEffect(void *, const void *data, int size) { freed += size == 47 && ((const BYTE *)data)[1] == 8; lit = kFreeLight; return true; }
static SDL_JoystickID add(bool ps) {
    SDL_VirtualJoystickDesc d;
    SDL_INIT_INTERFACE(&d);
    d.type = SDL_JOYSTICK_TYPE_GAMEPAD;
    d.naxes = 6; d.nbuttons = 21;
    d.axis_mask = 63; d.button_mask = (1u << 21) - 1;
    d.name = ps ? "DualSense test" : "Standard test";
    d.vendor_id = ps ? 0x054c : 0x1234;
    d.product_id = ps ? 0x0ce6 : 0x5678;
    if (ps) { d.SetLED = onLed; d.SendEffect = onEffect; }
    auto id = SDL_AttachVirtualJoystick(&d);
    assert(id);
    return id;
}
static void scan() { Pads::scanned = false; Pads::Update(true); }
int main() {
    using namespace Pads;
    SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, "1");
    // Les vraies manettes branchées sont ignorées.
    for (auto h : {SDL_HINT_JOYSTICK_HIDAPI, SDL_HINT_JOYSTICK_RAWINPUT, SDL_HINT_JOYSTICK_WGI, SDL_HINT_JOYSTICK_DIRECTINPUT, SDL_HINT_XINPUT_ENABLED, SDL_HINT_JOYSTICK_GAMEINPUT})
        SDL_SetHintWithPriority(h, "0", SDL_HINT_OVERRIDE);
    Init({nativeState,nativeCaps}, 2, "SDL3.dll");
    assert(ready);
    modern = {};
    XINPUT_STATE s{};
    XINPUT_CAPABILITIES c{};
    auto a = add(true);
    auto j = SDL_OpenJoystick(a);
    assert(j);
    scan();
    assert(slots[0].id == a && sony);
    assert(lit == 0x0000ff);                                  // joueur 1
    tint[0] = 0xff0000; Update(true); assert(lit == 0xff0000); // dernier coeur
    light = false; Update(true); assert(freed == 1);
    light = true; tint[0] = 0x0000ff; scan(); assert(lit == 0x0000ff);
    assert(!Caps(0, 1, &c) && c.Type == XINPUT_DEVTYPE_GAMEPAD);
    const WORD bits[] = {4096,8192,16384,32768,32,0,16,64,128,256,512,1,2,4,8};
    for (int i = 0; i < 15; i++) {
        assert(SDL_SetJoystickVirtualButton(j, i, true));
        Update(true);
        assert(!State(0,&s) && s.Gamepad.wButtons == bits[i]);
        assert(SDL_SetJoystickVirtualButton(j, i, false));
    }
    int axes[] = {1267,-32768,-895,2800,32767,0};
    for (int i = 0; i < 6; ++i) assert(SDL_SetJoystickVirtualAxis(j,i,short(axes[i])));
    Update(true);
    assert(!State(0,&s));
    auto g = s.Gamepad;
    printf("axes %d %d %d %d %d %d\n",g.sThumbLX,g.sThumbLY,g.sThumbRX,g.sThumbRY,g.bLeftTrigger,g.bRightTrigger);
    assert(g.sThumbLX==1267 && g.sThumbLY==32767 && g.sThumbRX==-895 && g.sThumbRY==-2800);
    assert(g.bLeftTrigger==255 && g.bRightTrigger==127);
    DWORD packet = s.dwPacketNumber;
    Update(true);
    assert(!State(0,&s) && packet == s.dwPacketNumber);
    Update(false);
    assert(!State(0,&s) && !s.Gamepad.sThumbLX && packet != s.dwPacketNumber);
    auto b = add(false);
    scan();
    assert(!State(1,&s) && slots[1].id == b);
    SDL_CloseJoystick(j);
    assert(SDL_DetachVirtualJoystick(a));
    scan();
    assert(!sony && State(0,&s) == ERROR_DEVICE_NOT_CONNECTED && !State(1,&s));
    assert(Caps(0,0,&c) == ERROR_DEVICE_NOT_CONNECTED);
    xbox = true; mode = 1; scan();
    assert(!State(0,&s) && s.dwPacketNumber==1234 && State(1,&s)==ERROR_DEVICE_NOT_CONNECTED);
    assert(!Caps(0,0,&c) && c.Flags==1234);
    original = {}; modern = {nativeState,nativeCaps}; scan();
    assert(!State(0,&s) && s.dwPacketNumber==1234);
    // XInput voit déjà la DualSense : SDL ne l'ouvre que pour la lumière.
    auto dual = add(true); lit = 0; scan();
    assert(lamps[0].id == dual && lit == 0x0000ff && !slots[0].pad && sony);  // icônes PlayStation aussi
    assert(!State(0,&s) && s.dwPacketNumber==1234 && State(1,&s)==ERROR_DEVICE_NOT_CONNECTED);
    light = false; freed = 0; scan(); assert(freed == 1 && !lamps[0].pad && sony); light = true;
    auto other = add(true); lit = 0; scan(); assert(!lit && !lamps[0].pad && !sony);  // deux DualSense, une place : doute
    assert(SDL_DetachVirtualJoystick(other) && SDL_DetachVirtualJoystick(dual)); scan();
    xbox = false; scan();
    assert(!State(0,&s) && !sony && slots[0].id==b);
    assert(SDL_DetachVirtualJoystick(b));
    scan();
    assert(State(0,&s)==ERROR_DEVICE_NOT_CONNECTED);
    modern = {}; testPad = {nativeState,nativeCaps}; xbox = true;
    scan();
    assert(!State(0,&s) && s.dwPacketNumber==1234);
    auto real = add(true);
    scan();
    assert(!State(0,&s) && sony && s.dwPacketNumber!=1234);
    freed = 0; assert(lamps[0].pad && lit == 0x0000ff);
    assert(SDL_DetachVirtualJoystick(real));
    scan();
    assert(!State(0,&s) && s.dwPacketNumber==1234);
    auto p1 = add(true); scan(); assert(lit == 0x0000ff);
    auto p2 = add(true); scan(); assert(lit == 0x00ff00 && lamps[0].id == p1 && lamps[1].id == p2);  // joueur 2 en vert
    assert(SDL_DetachVirtualJoystick(p2)); scan(); assert(!lamps[1].pad);
    freed = 0; End();
    assert(freed == 1 && !slots[0].pad && !lamps[0].pad);
    Update(true); assert(!slots[0].pad);
    SDL_Quit();
    puts("OK SDL3 x86: boutons, axes, focus, coop, deconnexion, XInput, profils, lumiere");
}
