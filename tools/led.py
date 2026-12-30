"""Level editor files (.led): read their chunks, add scene resources, read and write the AI files by field.
led.py dump <file.led> | led.py objects <file.led> [class]

A .led is a tree of chunks: u32 size (the whole chunk), u32 length of the name with its zero, the name, then the
payload. `StreamInfo`, sometimes `FileInfo`, then `Editors` around everything else: type list, class list, then object lists (`OLST`: u16 0,
u16 count, then the objects) of objects (`MOBJ`: 5 bytes, a `PRM` chunk of parameters, an `OLST` of children).

A scene resource (class SceneResource) loads a .gsc into the level: hub_a_tech.led lists `Hub_A_TECH_scene`,
`HUB_A_TECH_TERR_NXG_scene` and `HUB_A_TECH_CAM_NXG_scene` under the `Hub_A_TECH` resource. Its `PRM` holds 2, the
name, the path, then 4 bytes of scene flags; strings are u32 length with the zero, then the text and the zero.
"""
import struct, sys


def chunk(name, payload):
    n = name.encode('latin1') + b'\0'
    return struct.pack('<II', 8 + len(n) + len(payload), len(n)) + n + payload


def string(s):
    s = s.encode('latin1') + b'\0'
    return struct.pack('<I', len(s)) + s


def scene(name, path, flags=0):
    """A SceneResource object with no child: loads path (a .gsc) when the level loads."""
    prm = chunk('PRM', b'\x02' + string(name) + string(path) + struct.pack('<I', flags))
    return chunk('MOBJ', b'\0' * 5 + prm + chunk('OLST', b'\0\0\0\0'))


def chunks(b):
    """(offset, size, name) of every chunk header found: a u32 size, a short name length, a printable name."""
    out = []
    for o in range(0, len(b) - 12):
        size, n = struct.unpack_from('<II', b, o)
        if not 2 <= n <= 32 or size < 8 + n or o + size > len(b): continue
        name = b[o + 8:o + 8 + n]
        if name[-1] != 0 or not all(32 <= c < 127 for c in name[:-1]): continue
        out.append((o, size, name[:-1].decode()))
    return out


def find(b, name, after=0):
    return next(o for o, s, n in chunks(b) if n == 'MOBJ' and o >= after and name.encode() + b'\0' in b[o:o + s][:200])


def insert(b, at, data, count_of=None):
    """Inserts data at offset at, growing every chunk around it; count_of: offset of an OLST whose count goes up by one."""
    b = bytearray(b)
    for o, size, n in chunks(bytes(b)):
        if o < at < o + size: struct.pack_into('<I', b, o, size + len(data))
    if count_of is not None:
        q = count_of + 8 + 5 + 2
        struct.pack_into('<H', b, q, struct.unpack_from('<H', b, q)[0] + 1)
    return bytes(b[:at] + data + b[at:])


def add_scenes(b, scenes, before='HUB_A_TECH_TERR_NXG_scene'):
    """Adds SceneResource objects to a level's .led, in front of the scene named before: scenes = [(name, path), ...].
    A level's tech .led lists its tech, ground and camera scenes; its own .led (hub_a.led, hub_a_freeplay.led) lists its
    main scene, the one that differs between the day and the night version of a level."""
    first = find(b, before) if before.encode() + b'\0' in b else None
    if first is None: raise ValueError(f'no scene {before} to add next to')
    olst = max(o for o, s, n in chunks(b) if n == 'OLST' and o < first < o + s)
    for name, path in scenes:
        b = insert(b, first, scene(name, path), count_of=olst)
    return b


# ---- objects by field: the AI files (hub_a_ai.led, hub_a_ai_graph.led) read and written whole ----

FORMATS = {'Char': 'b', 'Short': 'h', 'Int': 'i', 'Int64': 'q', 'Float': 'f', 'Half': 'h'}
FLOATS = ('Vec3', 'Vec4', 'Mtx', 'Colour3')


def header(b, o):
    """(size, name, offset of the payload) of the chunk at o."""
    size, n = struct.unpack_from('<II', b, o)
    return size, b[o + 8:o + 8 + n - 1].decode('latin1'), o + 8 + n


def inside(b, o, end):
    """(offset, size, name, payload offset) of the chunks that follow each other from o to end."""
    while o + 8 <= end:
        size, name, body = header(b, o)
        yield o, size, name, body
        o += size


def text(b, o):
    n = struct.unpack_from('<I', b, o)[0]
    return b[o + 4:o + 4 + n - 1].decode('latin1'), o + 4 + n


class Class:
    """A class of the file: its fields [(type name, field name, is a list)], its components [(name, class name)], and
    whether its objects carry a PRM chunk (the class has a `Params` chunk)."""
    def __init__(self, name, raw, fields, parts, prm=False):
        self.name, self.raw, self.fields, self.parts, self.prm = name, raw, fields, parts, prm


class Led:
    """A file read by field. lists: [(class name, [object])]; an object is a dict of its fields in order, a field
    name seen twice gets a quote ("Radius'"), `_head` holds its 5 leading bytes and a component its list of objects."""

    def __init__(self, b):
        size, name, body = header(b, 0)
        while name != 'Editors':   # `StreamInfo`, and in 29 files `FileInfo`, come first
            self.stream = b[:size]
            more, name, body = header(b, size)
            size += more
        self.editors = b[body:body + 4]
        size, name, body = header(b, body + 4)
        end = body + size - (8 + len(name) + 1)
        if name != 'Class Editor' or end != len(b): raise ValueError('not a .led with one class editor')
        parts = inside(b, body, end)
        o, size, name, tb = next(parts)
        self.typelist = b[o:o + size]
        self.types = []
        for ko, ks, kn, kb in inside(b, tb + 4, o + size):
            s, q = text(b, kb)
            self.types.append((s, struct.unpack_from('<i', b, q)[0]))
        o, size, name, cb = next(parts)
        raw = []
        for ko, ks, kn, kb in inside(b, cb + 4, o + size):
            cname, q = text(b, kb)
            fields, comp, prm = [], [], False
            for xo, xs, xn, xb in inside(b, q, ko + ks):
                if xn == 'Params': prm = True
                if xn == 'Types':
                    p, n = xb + 4, struct.unpack_from('<I', b, xb)[0]
                    # a field: u32 type, its name, 3 u32 and a list marker; an older layout (one stray file) has no
                    # marker, which the size of the chunk tells
                    e, tail = p, 16
                    for i in range(n):
                        if e + 8 > xo + xs: break
                        e = text(b, e + 4)[1] + 16
                    if e != xo + xs: tail = 12
                    for i in range(n):
                        t = struct.unpack_from('<I', b, p)[0]
                        fname, p = text(b, p + 4)
                        flags = struct.unpack_from('<I', b, p + 8)[0]
                        # a base class or a member object, its fields inline: the type is then a class number
                        kind = ('Base', t) if flags & 0x80000000 else self.types[t][0]
                        fields.append((kind, fname, tail == 16 and struct.unpack_from('<i', b, p + 12)[0] >= 0))
                        p += tail
                    if p != xo + xs: raise ValueError('fields of %s' % cname)
                elif xn == 'Components':
                    for yo, ys, yn, yb in inside(b, xb + 4, xo + xs):
                        s, q2 = text(b, yb)
                        comp.append((s, struct.unpack_from('<I', b, q2)[0]))
            raw.append((cname, b[ko:ko + ks], fields, comp, prm))
        self.classes = [Class(n, r, f, [(s, raw[i][0]) for s, i in c], p) for n, r, f, c, p in raw]
        o += size
        count = struct.unpack_from('<I', b, o)[0]
        self.lists = []
        for lo, ls, ln, lb in inside(b, o + 4, end):
            self.lists.append(self.read_list(b, lo))
        if count != len(self.lists): raise ValueError('object lists: %d announced, %d read' % (count, len(self.lists)))

    def cls(self, name):
        return next(c for c in self.classes if c.name == name)

    def read_list(self, b, o):
        size, name, body = header(b, o)
        k, count = struct.unpack_from('<HH', b, body)
        c = self.classes[k]
        objs = [self.read_object(b, mb, mo + ms, c) for mo, ms, mn, mb in inside(b, body + 4, o + size)]
        if name != 'OLST' or count != len(objs): raise ValueError('object list of %s' % c.name)
        return c.name, objs

    def read_object(self, b, o, end, c):
        obj = {'_head': b[o:o + 5]}
        o += 5
        if c.prm:   # the object's parameters (a light's name...), kept as they are
            size = header(b, o)[0]
            obj['_prm'] = b[o:o + size]; o += size
        o = self.read_fields(b, o, c, obj)
        for pname, cname in c.parts:
            obj[pname] = self.read_list(b, o)[1]
            o += header(b, o)[0]
        if o != end: raise ValueError('%s: %d bytes left' % (c.name, end - o))
        return obj

    def read_fields(self, b, o, c, obj):
        sizes = dict(self.types)
        for tn, fname, many in c.fields:
            def one(o):
                if tn == 'String':
                    return text(b, o)
                if tn in FORMATS:
                    return struct.unpack_from('<' + FORMATS[tn], b, o)[0], o + sizes[tn]
                if tn in FLOATS:
                    return list(struct.unpack_from('<%df' % (sizes[tn] // 4), b, o)), o + sizes[tn]
                if isinstance(tn, tuple):
                    sub, c2 = {}, self.classes[tn[1]]
                    o = self.read_fields(b, o, c2, sub)
                    for pname, cname in c2.parts:   # its own components follow it (the keys of an animation track)
                        sub[pname] = self.read_list(b, o)[1]
                        o += header(b, o)[0]
                    return sub, o
                if tn == 'ClassObject':   # one byte when empty, the only case met
                    if b[o]: raise ValueError('a class object that is not empty')
                    return b[o:o + 1], o + 1
                raise ValueError('field type ' + tn)
            if many:
                v = []
                for i in range(struct.unpack_from('<H', b, o)[0]):
                    e, o2 = one(o + 2 if i == 0 else o)
                    v.append(e); o = o2
                if not v: o += 2
            else:
                v, o = one(o)
            while fname in obj: fname += "'"
            obj[fname] = v
        return o

    def write_fields(self, obj, c):
        out = []
        values = [v for k, v in obj.items() if k not in ('_head', '_prm')]
        for (tn, fname, many), v in zip(c.fields, values):
            def one(v):
                if tn == 'String': return string(v)
                if tn in FORMATS: return struct.pack('<' + FORMATS[tn], v)
                if tn in FLOATS: return struct.pack('<%df' % len(v), *v)
                if isinstance(tn, tuple):
                    c2 = self.classes[tn[1]]
                    fields, rest = self.write_fields(v, c2)
                    return fields + b''.join(self.write_list(cname, x) for (pname, cname), x in zip(c2.parts, rest))
                return v
            out.append(struct.pack('<H', len(v)) + b''.join(one(e) for e in v) if many else one(v))
        return b''.join(out), values[len(c.fields):]

    def write_object(self, obj, c):
        fields, rest = self.write_fields(obj, c)
        out = [obj['_head'], obj.get('_prm', b''), fields]
        for (pname, cname), v in zip(c.parts, rest):
            out.append(self.write_list(cname, v))
        return chunk('MOBJ', b''.join(out))

    def write_list(self, cname, objs):
        k = [c.name for c in self.classes].index(cname)
        return chunk('OLST', struct.pack('<HH', k, len(objs)) + b''.join(self.write_object(x, self.classes[k]) for x in objs))

    def write(self):
        """The file again. Component class numbers follow the class list, so classes can be added or reordered."""
        raws = []
        for c in self.classes:
            raw = c.raw
            for pname, cname in c.parts:   # the class number of a component is the last u32 of its chunk
                at = raw.index(string(pname), raw.index(b'Components\0')) + len(string(pname))   # SceneResource's is named
                # as its class
                raw = raw[:at] + struct.pack('<I', [k.name for k in self.classes].index(cname)) + raw[at + 4:]
            raws.append(raw)
        body = self.typelist + chunk('ClassList', struct.pack('<I', len(raws)) + b''.join(raws))
        body += struct.pack('<I', len(self.lists)) + b''.join(self.write_list(n, o) for n, o in self.lists)
        return self.stream + chunk('Editors', self.editors + chunk('Class Editor', body))

    def objects(self, cname):
        """The objects of a class, in a list the file keeps (made when missing, in the order of the class list)."""
        for n, objs in self.lists:
            if n == cname: return objs
        order = [c.name for c in self.classes]
        self.lists.append((cname, []))
        self.lists.sort(key=lambda l: order.index(l[0]))
        return self.objects(cname)


def prm_text(obj):
    """The strings of an object's PRM chunk, if any."""
    p = obj.get('_prm')
    if not p: return ''
    import re
    return [m.decode('latin1') for m in re.findall(rb'[\x20-\x7e]{3,}', p[12:])]


if __name__ == '__main__':
    import guard; guard.limit()
    b = open(sys.argv[2], 'rb').read()
    if sys.argv[1] == 'dump':
        for o, s, n in chunks(b): print(hex(o), hex(s), n)
    if sys.argv[1] == 'objects':   # led.py objects <file.led> [class]: every object by field
        sys.stdout.reconfigure(errors='replace')
        f = Led(b)
        print('same bytes written back:', f.write() == b)
        for name, objs in f.lists:
            print('%s: %d' % (name, len(objs)))
            if len(sys.argv) > 3 and sys.argv[3] == name:
                for i, x in enumerate(objs): print(' ', i, {k: v for k, v in x.items() if k not in ('_head', '_prm')}, prm_text(x))
