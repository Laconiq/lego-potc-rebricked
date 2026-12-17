// Time of the mod's own animations (sea, wind, dust, dives), in milliseconds. Real time, except while a development build films
// (film.h): each image is then exactly one frame later than the previous one, however long it takes to draw.
#pragma once
#ifdef RELEASE
static ULONGLONG Ticks() { return GetTickCount64(); }
#else
static double g_filmMs = -1;  // below 0: real time
static ULONGLONG Ticks() { return g_filmMs < 0 ? GetTickCount64() : (ULONGLONG)g_filmMs; }
#endif
