"""Reader of the game's videos (.fmv): TT Games' own codec, pictures coded like a JPEG in 16x16 blocks that a later
frame keeps, moves, paints in one colour or codes again, and 4-bit ADPCM sound. Format notes: docs/video.md.

    python tools/fmv.py list                  every video: size, frames, length, sound
    python tools/fmv.py table <folder>        <name>.mp4 (H.264 and AAC, through ffmpeg) and videos.tsv
    python tools/fmv.py frame <video> <n> <file.png>    one frame as a picture (n from 0)

Needs: numpy, ffmpeg on the PATH for `table`, Pillow for `frame`. numba is optional: without it the same code runs
interpreted, several times slower.
"""
import struct
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

import guard

try:
    from numba import njit
except ImportError:  # the same functions, interpreted
    def njit(f=None, **_):
        return f if f else (lambda g: g)

# Quantisation tables in reading order (not zigzag), luma then chroma: version 0x113, then 0x112 (the JPEG standard's).
QUANT = {
    0x113: ((16, 16, 16, 16, 17, 18, 21, 24, 16, 16, 16, 16, 17, 19, 22, 25, 16, 16, 17, 18, 20, 22, 25, 29,
             16, 16, 18, 21, 24, 27, 31, 36, 17, 17, 20, 24, 30, 35, 41, 47, 18, 19, 22, 27, 35, 44, 54, 65,
             21, 22, 25, 31, 41, 54, 70, 88, 24, 25, 29, 36, 47, 65, 88, 115),
            (17, 18, 24, 47, 99, 99, 99, 99, 18, 21, 26, 66, 99, 99, 99, 99, 24, 26, 56, 99, 99, 99, 99, 99,
             47, 66) + (99,) * 38),
    0x112: ((16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56,
             14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92,
             49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99),
            (17, 18, 24, 47, 99, 99, 99, 99, 18, 21, 26, 66, 99, 99, 99, 99, 24, 26, 56, 99, 99, 99, 99, 99,
             47, 66) + (99,) * 38),
}
ZIGZAG = np.array([0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20,
                   13, 6, 7, 14, 21, 28, 35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52,
                   45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63], np.int64)
# One row per output sample, one column per frequency: the inverse cosine transform of 8 values.
IDCT = np.array([[(0.5 if u else 0.5 / 2 ** 0.5) * np.cos((2 * x + 1) * u * np.pi / 16) for u in range(8)]
                 for x in range(8)])
STEPS = np.array([7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73,
                  80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494,
                  544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499,
                  2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487,
                  12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767], np.int64)
STEP_MOVES = np.array([-1, -1, -1, -1, 2, 4, 6, 8] * 2, np.int64)
KEEP, MOVE, FLAT, CODED = 0, 1, 2, 255  # what a frame does with a 16x16 block


class Video:
    """The header of a .fmv and the place of each of its chunks."""

    def __init__(self, data):
        d = self.d = data
        magic, self.version, self.u6, self.width, self.height, self.frames, self.u16, rate, self.flags, self.u26 = \
            struct.unpack_from("<4s4H2IHII", d, 0)
        if magic != b"FMV!" or self.version not in QUANT:
            raise ValueError(f"not a video: {magic!r} version {self.version:#x}")
        self.fps = (rate >> 8) + (rate & 255) / 256
        at = 30
        self.tracks = []  # (id, rate, codec, channels, bits)
        if self.flags & 4:
            n = struct.unpack_from("<H", d, at)[0]
            at += 2
            for _ in range(n):
                hz, codec, ident, channels, bits = struct.unpack_from("<I4B", d, at)
                self.tracks.append((ident, hz, codec, channels, bits))
                at += 8
        self.pictures, self.sound, self.other = [], {}, []  # (tag, start, end) of each chunk's content
        while at + 8 <= len(d):
            tag, size = struct.unpack_from("<4sI", d, at)
            at += 8
            if tag[:3] == b"FMV" and tag[3:] in b"kdn":
                self.pictures.append((tag[3:], at, at + size))
            elif tag[:3] == b"FMA":
                self.sound.setdefault(tag[3], []).append((at, at + size))
            else:
                self.other.append((tag, at - 8))
                break
            at += size
        self.end = at

    def seconds(self):
        return len(self.pictures) / self.fps

    # -- sound

    def samples(self, track=0):
        """(rate, channels, int16 samples, interleaved) of a track, or None."""
        found = [t for t in self.tracks if t[0] == track]
        if not found or track not in self.sound:
            return None
        _, hz, codec, channels, bits = found[0]
        if codec != 1 or bits != 16:
            raise ValueError(f"sound codec {codec} with {bits} bits: not read (only the 4-bit ADPCM was seen)")
        d = np.frombuffer(self.d, np.uint8)
        state = np.zeros(2 * channels, np.int64)  # sample and step number of each channel
        out = np.zeros(sum(b - a for a, b in self.sound[track]) * 2, np.int16)
        n = 0
        for k, (a, b) in enumerate(self.sound[track]):
            if k == 0:  # the first chunk opens with each channel's sample and step number
                for c in range(channels):
                    state[2 * c], state[2 * c + 1] = struct.unpack_from("<hB", self.d, a + 4 * c)
                    state[2 * c + 1] &= 127
                a += 4 * channels
            n = _adpcm(d, a, b, channels, state, out, n, STEPS, STEP_MOVES)
        return hz, channels, out[:n]

    # -- pictures

    def decode(self):
        """Yields each frame as its three planes (Y, U, V: uint8 arrays, the colour ones half as wide and tall).
        The arrays are reused: copy one to keep it."""
        w, h = (self.width + 15) // 16 * 16, (self.height + 15) // 16 * 16
        mbw, mbh = w // 16, h // 16
        d = np.frombuffer(self.d, np.uint8)
        planes = [[np.zeros(h * w, np.uint8), np.zeros(h * w // 4, np.uint8), np.zeros(h * w // 4, np.uint8)]
                  for _ in range(2)]
        lengths, symbols = np.zeros((4, 65536), np.uint8), np.zeros((4, 65536), np.uint8)
        coef, where = np.zeros((mbw * mbh * 6, 64), np.int32), np.zeros((mbw * mbh * 6, 3), np.int64)
        quality, quant, now = None, None, 0
        for k, (kind, a, b) in enumerate(self.pictures):
            cur, old = planes[now], planes[now ^ 1]
            if kind == b"n":  # nothing changes
                for p, q in zip(cur, old):
                    p[:] = q
            else:
                n = struct.unpack_from("<H", self.d, a)[0]
                modes = unpack_modes(self.d[a + 2:a + 2 + n], mbw * mbh)
                at = a + 2 + n
                if self.d[at] != quality:
                    quality = self.d[at]
                    quant = quant_tables(self.version, quality)
                at += 1
                if k == 0:  # the four code tables, once: DC and AC for the luma, then for the colour
                    for t in range(4):
                        counts = self.d[at:at + 16]
                        huffman(counts, self.d[at + 16:at + 16 + sum(counts)], lengths[t], symbols[t])
                        at += 16 + sum(counts)
                n, at = _frame(d, at, b, modes, mbw, mbh, w, cur[0], cur[1], cur[2], old[0], old[1], old[2],
                               lengths, symbols, ZIGZAG, coef, where)
                if n < 0:
                    raise ValueError(f"frame {k}: " + {-1: "a block moved from outside the picture", -2: "a code "
                                     "that no table has", -3: "more than 64 values in a block"}[n])
                self.last_end = at, b
                # values back to pixels: each times its quantisation step, the inverse transform, +128
                px = IDCT @ (coef[:n].reshape(n, 8, 8) * quant[(where[:n, 0] > 0).astype(np.int64)]) @ IDCT.T
                px = np.clip(np.rint(px + 128), 0, 255).astype(np.uint8)
                for p in range(3):
                    sel = where[:n, 0] == p
                    wide, tall = (w // 8, h // 8) if p == 0 else (w // 16, h // 16)
                    cur[p].reshape(tall, 8, wide, 8).swapaxes(1, 2)[where[:n, 2][sel], where[:n, 1][sel]] = px[sel]
            yield (cur[0].reshape(h, w)[:self.height, :self.width],
                   cur[1].reshape(h // 2, w // 2)[:(self.height + 1) // 2, :(self.width + 1) // 2],
                   cur[2].reshape(h // 2, w // 2)[:(self.height + 1) // 2, :(self.width + 1) // 2])
            now ^= 1


def unpack_modes(data, count):
    """What the frame does with each block, row by row. The first byte is the marker of a run: marker, n (0 to 2)
    is n+1 markers; marker, n, value is n+1 values, n on two bytes when its top bit is set."""
    out, marker, at = bytearray(), data[0], 1
    while at < len(data):
        v = data[at]
        at += 1
        if v != marker:
            out.append(v)
            continue
        n = data[at]
        at += 1
        if n <= 2:
            out += bytes([marker]) * (n + 1)
            continue
        if n & 128:
            n = (n & 127) << 8 | data[at]
            at += 1
        out += bytes([data[at]]) * (n + 1)
        at += 1
    if len(out) != count:
        raise ValueError(f"{len(out)} blocks in the frame's map, {count} in the picture")
    return np.frombuffer(bytes(out), np.uint8)


def quant_tables(version, quality):
    """The two tables of steps for a quality (0 to 100), scaled as the JPEG library does."""
    scale = 5000 if quality <= 0 else 5000 // quality if quality < 50 else (100 - min(quality, 100)) * 2
    return np.array([[min(max((v * scale + 50) // 100, 1), 255) for v in t] for t in QUANT[version]],
                    np.float64).reshape(2, 8, 8)


def huffman(counts, values, lengths, symbols):
    """Fills the lookup of a JPEG code table: for the next 16 bits, the length of the code and its value."""
    lengths[:] = 0
    code = k = 0
    for bits in range(1, 17):
        for _ in range(counts[bits - 1]):
            lo = code << (16 - bits)
            lengths[lo:lo + (1 << (16 - bits))] = bits
            symbols[lo:lo + (1 << (16 - bits))] = values[k]
            code += 1
            k += 1
        code <<= 1


@njit
def _frame(d, at, end, modes, mbw, mbh, w, y, u, v, oy, ou, ov, lengths, symbols, zigzag, coef, where):
    """Does what `modes` says for each block: copies from the frame before, paints, or reads the 6 coded 8x8
    blocks (their values go to `coef`, their plane and place to `where`). Returns (coded blocks, end of reading)."""
    acc = nb = n = 0
    cw = w // 2
    dc = np.zeros(3, np.int64)
    for row in range(mbh):
        for col in range(mbw):
            m = int(modes[row * mbw + col])
            if m == KEEP or m == MOVE:
                dx = dy = 0
                if m == MOVE:  # two signed 5-bit numbers: how far right and down the block went
                    acc &= (1 << nb) - 1
                    while nb <= 48:
                        acc = (acc << 8) | (int(d[at]) if at < end else 0)
                        at += 1
                        nb += 8
                    dx, dy = (acc >> (nb - 5)) & 31, (acc >> (nb - 10)) & 31
                    nb -= 10
                    dx -= 32 * (dx > 15)
                    dy -= 32 * (dy > 15)
                to, src = row * 16 * w + col * 16, (row * 16 - dy) * w + col * 16 - dx
                if src < 0 or src + 15 * w + 16 > len(y):
                    return -1, at
                for j in range(16):
                    y[to + j * w:to + j * w + 16] = oy[src + j * w:src + j * w + 16]
                to, src = row * 8 * cw + col * 8, (row * 8 - (dy >> 1)) * cw + col * 8 - (dx >> 1)
                if src < 0 or src + 7 * cw + 8 > len(u):
                    return -1, at
                for j in range(8):
                    u[to + j * cw:to + j * cw + 8] = ou[src + j * cw:src + j * cw + 8]
                    v[to + j * cw:to + j * cw + 8] = ov[src + j * cw:src + j * cw + 8]
            elif m == FLAT:  # one colour: three bytes
                acc &= (1 << nb) - 1
                while nb <= 48:
                    acc = (acc << 8) | (int(d[at]) if at < end else 0)
                    at += 1
                    nb += 8
                nb -= 24
                to = row * 16 * w + col * 16
                for j in range(16):
                    y[to + j * w:to + j * w + 16] = (acc >> (nb + 16)) & 255
                to = row * 8 * cw + col * 8
                for j in range(8):
                    u[to + j * cw:to + j * cw + 8] = (acc >> (nb + 8)) & 255
                    v[to + j * cw:to + j * cw + 8] = (acc >> nb) & 255
            elif m == CODED:  # four luma blocks, then one of each colour, as in a JPEG without restart or stuffing
                for b in range(6):
                    p = max(b - 3, 0)
                    table = 2 * (p > 0)
                    coef[n, :] = 0
                    where[n, 0] = p
                    where[n, 1] = col * 2 + (b & 1) if p == 0 else col
                    where[n, 2] = row * 2 + (b >> 1) if p == 0 else row
                    k = 0
                    while k < 64:
                        acc &= (1 << nb) - 1
                        while nb <= 48:
                            acc = (acc << 8) | (int(d[at]) if at < end else 0)
                            at += 1
                            nb += 8
                        code = (acc >> (nb - 16)) & 0xFFFF
                        size = int(lengths[table + (k > 0), code])
                        if size == 0:
                            return -2, at
                        nb -= size
                        s = int(symbols[table + (k > 0), code])
                        bits = s & 15 if k else s
                        value = 0
                        if bits:
                            value = (acc >> (nb - bits)) & ((1 << bits) - 1)
                            nb -= bits
                            if value < (1 << (bits - 1)):
                                value -= (1 << bits) - 1
                        if k == 0:  # the first value is the difference with the block before of the same plane
                            dc[p] += value
                            coef[n, 0] = dc[p]
                            k = 1
                            continue
                        if bits == 0:
                            if s != 0xF0:
                                break
                            k += 16
                            continue
                        k += s >> 4
                        if k > 63:
                            return -3, at
                        coef[n, zigzag[k]] = value
                        k += 1
                    n += 1
    return n, at - nb // 8


@njit
def _adpcm(d, at, end, channels, state, out, n, steps, moves):
    """4 bits a sample, low half of each byte first, the channels in turn. Returns the samples written so far."""
    for k in range((end - at) * 2 // channels * channels):
        c = k % channels
        nibble = (int(d[at + (k >> 1)]) >> (4 * (k & 1))) & 15
        diff = ((2 * (nibble & 7) + 1) * int(steps[state[2 * c + 1]])) >> 3
        state[2 * c] = min(max(state[2 * c] + (-diff if nibble & 8 else diff), -32768), 32767)
        state[2 * c + 1] = min(max(state[2 * c + 1] + moves[nibble], 0), 88)
        out[n] = state[2 * c]
        n += 1
    return n


def paths():
    import dat
    return sorted(k for k in dat.A if k.endswith(".fmv"))


def name_of(path):
    return path.rsplit("/", 1)[-1].removesuffix(".fmv")


def convert(video, target):
    """Writes the video as an MP4. The planes are the JPEG's (full range, BT.601: a guess, see docs/video.md)."""
    target.parent.mkdir(parents=True, exist_ok=True)
    sound = video.samples()
    part, wav = target.with_name(target.stem + ".part.mp4"), target.with_name(target.stem + ".part.wav")
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuvj420p", "-color_range", "pc",
           "-colorspace", "bt470bg", "-s", f"{video.width}x{video.height}", "-r", f"{video.fps:g}", "-i", "-"]
    if sound:
        with wave.open(str(wav), "wb") as f:
            f.setnchannels(sound[1])
            f.setsampwidth(2)
            f.setframerate(sound[0])
            f.writeframes(sound[2].tobytes())
        cmd += ["-i", str(wav), "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-c:v", "libx264",
            "-preset", "slow", "-crf", "17", "-movflags", "+faststart", str(part)]
    try:
        ffmpeg = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for planes in video.decode():
            for p in planes:
                ffmpeg.stdin.write(p.tobytes())
        ffmpeg.stdin.close()
        if ffmpeg.wait():
            raise RuntimeError(f"ffmpeg failed on {target.name}")
        part.replace(target)
    finally:
        wav.unlink(missing_ok=True)
        part.unlink(missing_ok=True)


def table(out):
    import dat
    out = Path(out)
    rows = ["video\tfile\twidth\theight\tframes\tframes_per_second\tseconds\tkey_frames\tsound\tmp4"]
    for k in paths():
        v = Video(dat.load(k))
        target = out / f"{name_of(k)}.mp4"
        convert(v, target)
        sound = "; ".join(f"track {t[0]}: {t[1]} Hz, {t[3]} channels" for t in v.tracks) or "none"
        rows.append(f"{name_of(k)}\t{k}\t{v.width}\t{v.height}\t{len(v.pictures)}\t{v.fps:g}\t{v.seconds():.2f}\t"
                    f"{sum(p[0] == b'k' for p in v.pictures)}\t{sound}\t{target.name}")
        print(rows[-1], flush=True)
    (out / "videos.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return len(rows) - 1


if __name__ == "__main__":
    # The frames go to ffmpeg through a pipe, which the guard counts as written: 1.4 MB a frame, 5.3 GB for the
    # game's three videos. The limit on the disk's free space stays at 10 GB.
    guard.limit(gb=12, minutes=60)
    import dat
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for k in paths():
            v = Video(dat.load(k))
            kinds = {t: sum(p[0] == t for p in v.pictures) for t in (b"k", b"d", b"n")}
            print(f"{v.width}x{v.height} {len(v.pictures):5d} frames ({kinds[b'k']} key, {kinds[b'd']} changed, "
                  f"{kinds[b'n']} same) {v.fps:g}/s {v.seconds():6.2f} s  version {v.version:#x}  sound "
                  + (", ".join(f"{t[1]} Hz x{t[3]}" for t in v.tracks) or "none") + f"  {k}"
                  + ("" if v.end == len(v.d) and len(v.pictures) == v.frames else
                     f"  ({len(v.d) - v.end} bytes not read, {v.frames} frames in the header)"))
    elif cmd == "table":
        print("videos:", table(sys.argv[2]))
    elif cmd == "frame":
        from PIL import Image
        path = next(k for k in paths() if sys.argv[2] in (k, name_of(k)))
        for n, (y, u, v) in enumerate(Video(dat.load(path)).decode()):
            if n == int(sys.argv[3]):
                size = (y.shape[1], y.shape[0])
                planes = [Image.fromarray(y)] + [Image.fromarray(p).resize(size, Image.BILINEAR) for p in (u, v)]
                Image.merge("YCbCr", planes).convert("RGB").save(sys.argv[4])
                break
