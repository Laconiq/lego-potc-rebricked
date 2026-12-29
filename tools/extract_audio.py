"""The game's sounds laid out in extracted/audio/, playable as they are, with the tables that name them.

    python -B tools/extract_audio.py [--out <folder>]

The archives hold them in the clear: 950 samples as WAV (PCM) under audio/samples, 161 tracks as Ogg Vorbis under
audio/tracks, and four text files that give each one its name, volume and use. Written here:

- sfx/<folder>/<file>.wav        the effects (every sample outside `vo`)
- voices/<character>/<file>.wav  the characters' shouts, laughs and grunts (`vo`)
- music/<file>.ogg               the music of levels and menus
- ambience/<file>.ogg            the ambient loops (tracks of class Ambience)
- cutscenes/<file>.ogg           the sound track of each cutscene, voices and music mixed
- samples.tsv, groups.tsv        audio/samples.cfg: a sample's name in the game, its file, volume, range; the groups
                                 the game picks one sample from at random
- tracks.tsv                     audio/tracks.cfg: per bank (a level, a menu) its tracks, their class and cue points
- events.tsv                     audio/sfxtypemap.cfg: the game's own events (menus, pickups) and the sample of each
- config/                        the four files as they are
"""
import guard; guard.limit(gb=20, space=20, minutes=60)  # noqa: E702
import argparse
import csv
import pathlib
import re
import struct

import dat

OUT = pathlib.Path(__file__).resolve().parent.parent / "extracted"


def write(file, data):
    file.parent.mkdir(parents=True, exist_ok=True)
    if not file.exists() or file.stat().st_size != len(data):
        file.write_bytes(data)


def table(file, head, rows):
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(head)
        w.writerows(rows)


def wav_seconds(d):
    """Length of a PCM WAV from its `fmt ` and `data` chunks."""
    o, rate, block, size = 12, 0, 0, 0
    while o + 8 <= len(d):
        tag, n = d[o:o + 4], struct.unpack_from("<I", d, o + 4)[0]
        if tag == b"fmt ":
            rate, block = struct.unpack_from("<I", d, o + 12)[0], struct.unpack_from("<H", d, o + 20)[0]
        elif tag == b"data":
            size = min(n, len(d) - o - 8)
        o += 8 + n + (n & 1)
    return size / (rate * block) if rate and block else 0.0


def ogg_seconds(d):
    """Length of an Ogg Vorbis file: the sample count of its last page over the rate of its first header."""
    at = d.find(b"\x01vorbis")
    last = d.rfind(b"OggS")
    if at < 0 or last < 0:
        return 0.0, 0, 0
    channels, rate = d[at + 11], struct.unpack_from("<I", d, at + 12)[0]
    return struct.unpack_from("<q", d, last + 6)[0] / rate if rate else 0.0, rate, channels


def words(line):
    """A line of a .cfg as its words, a quoted text being one word; a `;` starts a comment."""
    return re.findall(r'"[^"]*"|[^\s"]+', line.split(";")[0])


def samples(out):
    cfg = dat.load("audio/samples.cfg").decode("latin-1")
    files = {k[len("audio/samples/"):-4]: k for k in dat.A if k.startswith("audio/samples/") and k.endswith(".wav")}
    where = {}
    for short, path in files.items():
        kind = "voices" if short.startswith("vo/") else "sfx"
        rel = short[3:] if kind == "voices" else short
        where[short] = f"{kind}/{rel}.wav"
    lengths = {}
    for short, path in sorted(files.items()):
        d = dat.load(path)
        lengths[short] = wav_seconds(d)
        write(out / where[short], d)
    rows, groups, platform, used = [], [], "", set()
    for line in cfg.splitlines():
        w = words(line)
        if not w:
            continue
        head = w[0].lower()
        if head == "platform":
            platform = w[1] if len(w) > 1 else ""
        elif head == "endplatform":
            platform = ""
        elif head == "sample":
            name = file = ""
            values, flags, i = {}, [], 1
            while i < len(w):
                key = w[i].lower()
                if key in ("name", "filename") and i + 1 < len(w):
                    if key == "name":
                        name = w[i + 1].strip('"')
                    else:
                        file = w[i + 1].strip('"').replace("\\", "/").lower()
                    i += 2
                elif i + 1 < len(w) and re.fullmatch(r"-?[\d.]+", w[i + 1]):
                    values[key] = w[i + 1]
                    i += 2
                else:
                    flags.append(w[i])
                    i += 1
            used.add(file)
            rows.append((name, where.get(file, ""), f"{lengths.get(file, 0):.2f}", values.get("volume", ""),
                         values.get("randvol", ""), values.get("randpitch", ""), values.get("near", ""),
                         values.get("far", ""), " ".join(flags), platform))
        elif head == "group":
            names = [x.strip('"') for x in w[1:]]
            if len(names) > 2 and names[0].lower() == "name":
                groups.append((names[1], " ".join(n for n in names[2:] if n.lower() != "samples")))
    for short in sorted(set(files) - used):  # in the archives, named by no line of the table
        rows.append(("", where[short], f"{lengths[short]:.2f}", "", "", "", "", "", "not in samples.cfg", ""))
    table(out / "samples.tsv", ("name", "file", "seconds", "volume", "rand_vol", "rand_pitch", "near", "far", "flags",
                                "platform"), rows)
    table(out / "groups.tsv", ("group", "samples"), groups)
    kinds = [where[s].split("/")[0] for s in files]
    return {"sfx": kinds.count("sfx"), "voices": kinds.count("voices"), "names": len(rows), "groups": len(groups),
            "seconds": sum(lengths.values())}


def tracks(out):
    cfg = dat.load("audio/tracks.cfg").decode("latin-1")
    files = {k[len("audio/tracks/"):-4]: k for k in dat.A if k.startswith("audio/tracks/") and k.endswith(".ogg")}
    ambience = set()
    listed, path, bank = [], "", ""
    for line in cfg.splitlines():
        w = words(line)
        if not w:
            continue
        head = w[0].lower()
        if head == "path":
            path = w[1].strip('"').replace("\\", "/").lower().removeprefix("audio/tracks/").strip("/")
        elif head == "bank":
            bank = w[1].strip('"')
        elif head == "track":
            klass = file = volume = ""
            cues, flags, i = [], [], 1
            while i < len(w):
                key = w[i].lower()
                if key in ("class", "filename", "volume", "cue", "downmix") and i + 1 < len(w):
                    v = w[i + 1].strip('"')
                    if key == "class":
                        klass = v
                    elif key == "filename":
                        file = f"{path}/{v.lower()}"
                    elif key == "volume":
                        volume = v
                    elif key == "cue":
                        cues.append(v)
                    else:
                        flags.append(f"downmix {v}")
                    i += 2
                else:
                    flags.append(w[i])
                    i += 1
            if klass.lower() == "ambience":
                ambience.add(file)
            listed.append((bank, klass, file, volume, " ".join(cues), " ".join(flags)))
    where, info = {}, {}
    for short, arc in sorted(files.items()):
        folder, _, name = short.rpartition("/")
        kind = "cutscenes" if folder == "cutscenes" else "ambience" if short in ambience else \
            "music" if folder == "music" else folder
        where[short] = f"{kind}/{name}.ogg"
        d = dat.load(arc)
        info[short] = ogg_seconds(d)
        write(out / where[short], d)
    rows = [(bank, klass, where.get(file, ""), f"{info[file][0]:.1f}" if file in info else "", volume, cues, flags)
            for bank, klass, file, volume, cues, flags in listed]
    used = {file for _, _, file, _, _, _ in listed}
    for short in sorted(set(files) - used):
        rows.append(("", "", where[short], f"{info[short][0]:.1f}", "", "", "not in tracks.cfg"))
    table(out / "tracks.tsv", ("bank", "class", "file", "seconds", "volume", "cues", "flags"), rows)
    kinds = [w.split("/")[0] for w in where.values()]
    return {k: kinds.count(k) for k in sorted(set(kinds))} | {
        "banks": len({r[0] for r in listed}), "seconds": sum(v[0] for v in info.values()),
        "missing": sorted(used - set(files))}


def events(out):
    rows = []
    for line in dat.load("audio/sfxtypemap.cfg").decode("latin-1").splitlines():
        w = words(line)
        if len(w) >= 2:
            rows.append((w[0], w[1].strip('"')))
    table(out / "events.tsv", ("event", "sample"), rows)
    for name in ("samples.cfg", "tracks.cfg", "sfxtypemap.cfg", "busses.cfg", "settings.cfg"):
        if f"audio/{name}" in dat.A:
            write(out / "config" / name, dat.load(f"audio/{name}"))
    return len(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    target = pathlib.Path(a.out) / "audio"
    print("samples:", samples(target))
    print("tracks:", tracks(target))
    print("events:", events(target))
    print("written", target)
