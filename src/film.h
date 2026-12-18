// Films the game at an exact rate ("film <name> <images per second> <images>"): every image drawn goes through the pipe
// \\.\pipe\rebricked-<name>, raw (BGRA, top to bottom), to the program that encodes it (tools/film.py and ffmpeg).
// Meanwhile the game's clock (clock.h) and the mod's (ticks.h) advance by one image per image: a slow machine takes longer, the
// film stays smooth. Development build only.
#pragma once
#ifndef RELEASE
namespace Film {
static std::string name; static int fps, total, done;
static HANDLE pipe = INVALID_HANDLE_VALUE; static OVERLAPPED io{}; static DWORD t0;
static IDirect3DSurface9 *copy; static UINT W, H; static double ms;

static void End(const char *why) {
    if (copy) { copy->Release(); copy = nullptr; }
    if (pipe != INVALID_HANDLE_VALUE) { CancelIo(pipe); if (done == total) FlushFileBuffers(pipe); DisconnectNamedPipe(pipe); CloseHandle(pipe); pipe = INVALID_HANDLE_VALUE; }
    if (io.hEvent) { CloseHandle(io.hEvent); io = {}; }
    if (g_filmMs >= 0) { TickTime::Now(); TickTime::at = g_filmMs; }  // the mod's animations resume from the last image
    Clock::Set(g_still ? 0 : 1); g_filmMs = -1;
    Log("film %s %s: %d of %d images", name.c_str(), why, done, total); name.clear();
}
static bool Command(const std::string &s) {
    char n[64]; int f, c;
    if (sscanf(s.c_str(), "film %63s %d %d", n, &f, &c) != 3 || !name.empty() || f < 1 || f > 240 || c < 1 || c > 240 * 120) return false;
    if (!Clock::Command("clock 1")) return false;
    io = {}; io.hEvent = CreateEventA(nullptr, TRUE, FALSE, nullptr);
    pipe = CreateNamedPipeA((std::string("\\\\.\\pipe\\rebricked-") + n).c_str(), PIPE_ACCESS_OUTBOUND | FILE_FLAG_OVERLAPPED | FILE_FLAG_FIRST_PIPE_INSTANCE,
                            PIPE_TYPE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS, 1, 1 << 24, 0, 0, nullptr);
    if (pipe == INVALID_HANDLE_VALUE) { Log("film: no pipe, error %lu", GetLastError()); CloseHandle(io.hEvent); io = {}; return false; }
    if (!ConnectNamedPipe(pipe, &io) && GetLastError() == ERROR_PIPE_CONNECTED) SetEvent(io.hEvent);
    name = n; fps = f; total = c; done = 0; t0 = GetTickCount(); Log("film %s ready", n); return true;
}
static bool Send(const void *p, DWORD size) {  // 20 s at most: the encoder may have stopped
    ResetEvent(io.hEvent); DWORD sent = 0;
    if (!WriteFile(pipe, p, size, nullptr, &io) && GetLastError() != ERROR_IO_PENDING) return false;
    if (WaitForSingleObject(io.hEvent, 20000) != WAIT_OBJECT_0) { CancelIo(pipe); GetOverlappedResult(pipe, &io, &sent, TRUE); return false; }
    return GetOverlappedResult(pipe, &io, &sent, FALSE) && sent == size;
}
static bool Image(Dev *d) {
    IDirect3DSurface9 *b = nullptr; D3DSURFACE_DESC q; if (FAILED(d->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &b))) return false;
    b->GetDesc(&q); bool ok = true;
    if (!copy) { W = q.Width; H = q.Height; ok = (q.Format == D3DFMT_X8R8G8B8 || q.Format == D3DFMT_A8R8G8B8) && SUCCEEDED(d->CreateOffscreenPlainSurface(W, H, q.Format, D3DPOOL_SYSTEMMEM, &copy, nullptr)); }
    ok = ok && q.Width == W && q.Height == H && SUCCEEDED(d->GetRenderTargetData(b, copy)); b->Release();
    D3DLOCKED_RECT r; if (!ok || FAILED(copy->LockRect(&r, nullptr, D3DLOCK_READONLY))) return false;
    if (r.Pitch == (INT)(W * 4)) ok = Send(r.pBits, W * 4 * H);
    else for (UINT y = 0; ok && y < H; y++) ok = Send((BYTE *)r.pBits + y * r.Pitch, W * 4);
    copy->UnlockRect(); return ok;
}
static void Frame(Dev *d) {  // just before Present
    if (name.empty()) return;
    if (g_filmMs < 0) {  // until the encoder listens
        if (WaitForSingleObject(io.hEvent, 0) != WAIT_OBJECT_0) { if (GetTickCount() - t0 > 20000) End("FAILED, nobody listens"); return; }
        Clock::Command("clock 0"); ms = TickTime::Now();
    } else if (!Image(d)) return End("FAILED");
    else if (++done == total) return End("ok");
    Clock::Advance(1. / fps); g_filmMs = ms += 1000. / fps;
}
}  // namespace Film
#endif
