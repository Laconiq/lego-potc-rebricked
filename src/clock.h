// The game's clock, slowed down or stopped: photo mode stops it (photo.h). In development, "clock 0" and "clock 1" to go
// back: both captures of a before / after pair show the same instant, and a film advances image by image. The mod's own
// animations follow it (ticks.h); its menus and fades keep the real time. The game reads its time in a single function
// (0x46fb10), through its import of QueryPerformanceCounter.
#pragma once
namespace Clock {
typedef BOOL(WINAPI *CounterFn)(LARGE_INTEGER *);
static CounterFn real; static CRITICAL_SECTION lock;
static LONGLONG from, shown; static double rate = 1;  // the game was told "shown" when the real clock said "from"
static LONGLONG At(LONGLONG now) { return shown + (LONGLONG)((now - from) * rate); }
static BOOL WINAPI H_Counter(LARGE_INTEGER *t) {
    BOOL ok = real(t); EnterCriticalSection(&lock);
    if (!rate) shown++;  // a tenth of a microsecond per reading: on sea levels, the game freezes when no time at all has passed
    t->QuadPart = At(t->QuadPart); LeaveCriticalSection(&lock); return ok;
}
static bool Set(double want) {
    auto slot = (CounterFn *)0xa321f4;
    if (!real) {
        DWORD o; if (!Menu::Same(0x46fb19, "\xff\x15\xf4\x21\xa3\x00", 6) || !VirtualProtect(slot, sizeof *slot, PAGE_READWRITE, &o)) { Log("clock: unknown game version"); return false; }
        InitializeCriticalSection(&lock); real = *slot; LARGE_INTEGER t; real(&t); from = shown = t.QuadPart;
        *slot = H_Counter; VirtualProtect(slot, sizeof *slot, o, &o);
    }
    LARGE_INTEGER t; real(&t);
    EnterCriticalSection(&lock); shown = At(t.QuadPart); from = t.QuadPart; rate = want; LeaveCriticalSection(&lock);
    TickTime::Rate(want);
    Log("clock: %g", want); return true;
}
// A still scene, for photo mode and before / after captures: the clock stopped, the mod's animations with it, and the
// game's motion blur off, since a stopped clock can leave moving objects smeared. The player's blur setting comes back
// when the scene moves again.
static int keptBlur;
static void Still(bool on) {
    if (on == g_still) return;
    if (on) { keptBlur = Menu::Game(Menu::G_BLUR); Menu::Game(Menu::G_BLUR) = 0; }
    else Menu::Game(Menu::G_BLUR) = keptBlur;
    g_still = on; Set(on ? 0 : 1);
}
// With the clock stopped: moves it on by that many seconds at once.
static void Advance(double seconds) {
    LARGE_INTEGER f; QueryPerformanceFrequency(&f); EnterCriticalSection(&lock); shown += (LONGLONG)(f.QuadPart * seconds); LeaveCriticalSection(&lock);
}
static bool Command(const std::string &s) {
    if (s == "still on" || s == "still off") { Still(s == "still on"); return true; }
    double want;
    // "clock step <seconds>", in a still scene: the next image shows that much later, the same way each time.
    if (sscanf(s.c_str(), "clock step %lf", &want) == 1) { if (!g_still || !(want > 0 && want <= 10)) return false; Advance(want); return true; }
    return sscanf(s.c_str(), "clock %lf", &want) == 1 && want >= 0 && want <= 10 && Set(want);
}
}  // namespace Clock
