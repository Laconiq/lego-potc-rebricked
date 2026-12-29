"""The game's "Deflate_v1.0" blocks (animation clips): deflate with the block types numbered its own way.

A 0x24-byte head (the name, then the inflated size at 0x20, little-endian), then a deflate stream as the game reads it
(0x46e980): three bits per block as in RFC 1951, but type 2 is a stored block and type 0 a dynamic one, where zlib
has them the other way round, so zlib refuses the stream.
"""
import struct

LENGTH_BASE = (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195,
               227, 258)
LENGTH_EXTRA = (0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0)
DIST_BASE = (1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073,
             4097, 6145, 8193, 12289, 16385, 24577)
DIST_EXTRA = (0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13)
ORDER = (16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15)
STORED, FIXED = 2, 1


class _Bits:
    def __init__(self, data, pos):
        self.d, self.p, self.buf, self.n = data, pos, 0, 0

    def get(self, count):
        while self.n < count:
            self.buf |= (self.d[self.p] if self.p < len(self.d) else 0) << self.n
            self.p += 1
            self.n += 8
        v = self.buf & ((1 << count) - 1)
        self.buf >>= count
        self.n -= count
        return v


def _table(lengths):
    """Canonical Huffman codes of a list of code lengths: {(length, code): symbol}."""
    count = [0] * 16
    for n in lengths:
        count[n] += 1
    count[0] = 0
    code, start = 0, [0] * 16
    for n in range(1, 16):
        code = (code + count[n - 1]) << 1
        start[n] = code
    out = {}
    for symbol, n in enumerate(lengths):
        if n:
            out[(n, start[n])] = symbol
            start[n] += 1
    return out


def _symbol(bits, table):
    code = 0
    for n in range(1, 16):
        code = code << 1 | bits.get(1)
        s = table.get((n, code))
        if s is not None:
            return s
    raise ValueError("bad Huffman code")


def inflate(data):
    if data[:12] != b"Deflate_v1.0":
        raise ValueError(f"not a Deflate_v1.0 block: {data[:12]!r}")
    size = struct.unpack_from("<I", data, 0x20)[0]
    bits, out = _Bits(data, 0x24), bytearray()
    while True:
        last, kind = bits.get(1), bits.get(2)
        if kind == STORED:
            bits.get(bits.n & 7)
            n, inverse = bits.get(16), bits.get(16)
            if n ^ inverse != 0xFFFF:
                raise ValueError("bad stored block")
            for _ in range(n):
                out.append(bits.get(8))
        else:
            if kind == FIXED:
                literals = _table([8] * 144 + [9] * 112 + [7] * 24 + [8] * 8)
                distances = _table([5] * 32)
            else:
                hlit, hdist, hclen = bits.get(5) + 257, bits.get(5) + 1, bits.get(4) + 4
                sizes = [0] * 19
                for k in range(hclen):
                    sizes[ORDER[k]] = bits.get(3)
                meta, lengths = _table(sizes), []
                while len(lengths) < hlit + hdist:
                    s = _symbol(bits, meta)
                    if s < 16:
                        lengths.append(s)
                    elif s == 16:
                        lengths += [lengths[-1]] * (bits.get(2) + 3)
                    elif s == 17:
                        lengths += [0] * (bits.get(3) + 3)
                    else:
                        lengths += [0] * (bits.get(7) + 11)
                literals, distances = _table(lengths[:hlit]), _table(lengths[hlit:hlit + hdist])
            while True:
                s = _symbol(bits, literals)
                if s < 256:
                    out.append(s)
                elif s == 256:
                    break
                else:
                    n = LENGTH_BASE[s - 257] + bits.get(LENGTH_EXTRA[s - 257])
                    s = _symbol(bits, distances)
                    back = DIST_BASE[s] + bits.get(DIST_EXTRA[s])
                    if back > len(out):
                        raise ValueError("distance before the start")
                    for _ in range(n):
                        out.append(out[-back])
        if last:
            break
    if len(out) != size:
        raise ValueError(f"inflated {len(out)} bytes, the head says {size}")
    return bytes(out)
