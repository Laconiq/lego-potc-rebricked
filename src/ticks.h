// Time of the mod's own animations (sea, wind, clouds, dust, dives), in milliseconds. It runs at the speed of the game's
// clock (clock.h): when photo mode or a before / after capture stops the game, the mod's animations stop on the same
// instant and resume from it, without a jump. While a development build films (film.h), each image is exactly one frame
// later than the previous one, however long it takes to draw.
#pragma once
namespace TickTime {
static double rate = 1, at = -1;  // speed relative to real time; the time shown at the real time "real"
static ULONGLONG real;
static double Now() {
    ULONGLONG r = GetTickCount64();
    if (at < 0) at = (double)r; else at += (double)(r - real) * rate;
    real = r; return at;
}
static void Rate(double want) { Now(); rate = want; }  // the time already run is kept, the new speed counts from now
}  // namespace TickTime
#ifdef RELEASE
static ULONGLONG Ticks() { return (ULONGLONG)TickTime::Now(); }
#else
static double g_filmMs = -1;  // below 0: the clock's time
static ULONGLONG Ticks() { return g_filmMs < 0 ? (ULONGLONG)TickTime::Now() : (ULONGLONG)g_filmMs; }
#endif
