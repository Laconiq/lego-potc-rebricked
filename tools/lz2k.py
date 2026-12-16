"""Décompression en mémoire des blocs LZ2K de GAME*.DAT."""
import struct


class Bits:
    def __init__(self, data):
        self.data = ''.join(f'{v:08b}' for v in data)
        self.pos = 0

    def take(self, n):
        self.pos += n
        if self.pos > len(self.data):
            raise ValueError('Flux LZ2K tronqué')
        return int(self.data[self.pos-n:self.pos], 2) if n else 0

    def table(self, width, *, special=False, lengths=None):
        """Table de Huffman canonique, avec ou sans codage des longueurs."""
        count = self.take(width)
        if not count:
            constant = self.take(width)
            return lambda: constant
        sizes = []
        while len(sizes) < count:
            if lengths:
                token = lengths()
                if token < 3:
                    zeros = (1, 3, 20)[token] + self.take((0, 4, 9)[token])
                    sizes.extend([0] * zeros)
                else:
                    sizes.append(token - 2)
            else:
                size = self.take(3)
                if size == 7:
                    while self.take(1):
                        size += 1
                sizes.append(size)
                if special and len(sizes) == 3:
                    sizes.extend([0] * self.take(2))

        codes = {}
        code = 0
        longest = max(sizes)
        if longest > 16:
            raise ValueError('Code LZ2K trop long')
        for size in range(1, longest + 1):
            code <<= 1
            for symbol, length in enumerate(sizes):
                if length == size:
                    codes[size, code] = symbol
                    code += 1
        if code != 1 << longest:
            raise ValueError('Table LZ2K invalide')

        def read():
            value = 0
            for size in range(1, longest + 1):
                value = (value << 1) | self.take(1)
                if (size, value) in codes:
                    return codes[size, value]
            raise ValueError('Symbole LZ2K invalide')
        return read


def block(data, size):
    bits = Bits(data)
    out = bytearray()
    while len(out) < size:
        count = bits.take(16)
        if not count:
            raise ValueError('Bloc LZ2K vide')
        symbol = bits.table(9, lengths=bits.table(5, special=True))
        offset = bits.table(4)
        for _ in range(count):
            value = symbol()
            if value < 256:
                out.append(value)
            else:
                n = offset()
                distance = 1 + ((1 << (n - 1)) + bits.take(n - 1) if n else 0)
                for _ in range(value - 253):
                    out.append(out[-distance] if distance <= len(out) else 0)
            if len(out) > size:
                raise ValueError('Débordement de bloc LZ2K')
    return out


def decompress(data, expected):
    pos = 0
    result = bytearray()
    while pos < len(data):
        tag, size, packed = struct.unpack_from('<4sII', data, pos)
        pos += 12
        if tag != b'LZ2K' or pos + packed > len(data) or size > expected - len(result):
            raise ValueError('En-tête LZ2K invalide')
        chunk = data[pos:pos+packed]
        result.extend(chunk if packed == size else block(chunk, size))
        pos += packed
    if len(result) != expected:
        raise ValueError('Taille décompressée incorrecte')
    return bytes(result)
