# The game folder outside the archives

The Steam folder of the game holds 21 files of its own: the six `GAME*.DAT` archives every other page is about,
the exe, and 14 loose files. `python -B tools/gamefolder.py table extracted/misc` measures them and lays out what the exe
embeds. It reads the folder and the exe's file on disk only; the game is never run and nothing is written there.

| Table | Rows | What |
|---|---|---|
| `game_folder.tsv` | 23 | one row per file (the mod's `d3d9.dll` and `remaster/` have one each): bytes, kind, whether the game reads it, entropy, first bytes, how often the exe names it |
| `exe_resources.tsv` | 102 | one row per resource of the exe: type, name, language, bytes, what it holds |
| `exe_shaders.tsv` | 743 | the 12 shader sources the exe compiles while running and the 731 shaders it holds compiled |
| `exe_achievements.tsv` | 42 | the console achievements of the title data left in the exe's resources |

How a fact is known is said each time. **Read in the code**: disassembly of the memory image (`tools/re/exe.py`).
**Read in the file**: the bytes of the file itself. **Inferred**: from the outside only (size, first bytes, entropy,
strings, whether the exe's import table or text names the file).

## The files

| File | Bytes | What it is | Read by the game |
|---|---|---|---|
| `GAME.DAT`, `GAME0.DAT` to `GAME4.DAT` | 7.8 GB | the archives ([coverage.md](coverage.md)) | yes |
| `LEGOPirates.exe` | 15,563,280 | the game, built 2011-05-27, version 1.1.0.0 | - |
| `__DISC__` | 3 | a marker: a space and a line end | yes, read in the code |
| `installScript.vdf` | 1,695 | Steam's install script, text | no: Steam reads it at install; the game reads the registry value it sets |
| `rldata.dll` | 1,085,440 | a DLL of the copy protection of the boxed release | no, inferred |
| `DeltaC32Build.bin`, `GraphicsGRules.sgr`, `PH0NEME_EU.nfs`, `PkgAppInfo.hal`, `XTerrain00pys.bix`, `dfe`, `keyMenu4Pt_v2.cf`, `streaming_vo_vid32-00.fbrb`, `wln_TTx64.sub` | 1,785 to 81,834 | data of the copy protection, inferred | not by the game's own code, inferred |
| `Docs/Eula.rtf`, `Docs/Readme.pdf` | 11,433 and 563,951 | the licence (rich text) and the manual (PDF) | no |
| `d3d9.dll`, `remaster/` | | the mod, not the game | |

### `__DISC__`

**Read in the code.** At start, right before the archives are opened (`0x537d66`), the game asks its file system for
the size of `__DISC__` (`0x459790` answers 1 when the size is above zero) and, if the file is there, sets the byte
`0xe5927c`. Nine places use that byte. One of them (`0x941d36`) loads the pack `chars\ANIMPROJECTS.pac` only when it
is set; the eight others were not traced. **Inferred**: the mark of a released, packed data set, as opposed to the
studio's loose files. The lists of files the studio's runs opened start with the same name
([small-files.md](small-files.md)).

### `installScript.vdf`

**Read in the file** (plain text, Valve's key and value format). For each of 22 Steam languages it writes one
registry value, `LanguageVal`, under `HKEY_LOCAL_MACHINE\SOFTWARE\Disney Interactive Studios\LEGOPirates`, plus
`installpath`, and ends with a signature. 19 values are Windows language numbers (`1033` English, `1036` French...),
three are letters (`AR`, `ZH_HANS`, `ZH_HANT`). The game does not open this
file (its image holds no `.vdf` name); it reads the value: `RegQueryValueExA` of `LanguageVal` at `0x52e0d0`
(**read in the code**), the function the mod's `Guides::GameLanguage()` follows ([texts.md](texts.md)).

### The copy protection and the store: named, not opened

These are identified from the outside and left alone. Nothing here unpacks, decrypts or runs them.

- **The exe on disk is wrapped by the store.** Its code section has an entropy of 8.00 bits a byte on disk (6.62 in
  the memory image) and its entry point is in an added section named `.bind`; the import table, the data and the
  resources are readable as they are. This is why `tools/re/exe.py` works on an image taken in memory, and why
  `tools/gamefolder.py` only uses the readable parts. The exe's own debug path ends in
  `_UNPROTECTED\win32-master\TT\Pirates\pirates.master.pdb`.
- **`rldata.dll`** (built 2010-05-17, a year before the game; four exports; a 1 MB section named `.sll`) carries the
  marker `DADC`: **inferred**, a module of Sony DADC's disc copy protection, shipped with the boxed game and left
  in the Steam folder. The exe does not import it and its image does not hold the name, in 8-bit or 16-bit text.
- **The nine oddly named files** share four traits: no header of a known format (`PH0NEME_EU.nfs` starts with
  `vorb` and is not a sound), an entropy of 7.57 to 8.00 bits a byte, names that look like game data of other
  engines, and no trace of the name in the exe (`dfe` is found four times in 15 MB, which three letters do by
  chance). **Inferred**: data that came with the same copy protection. What opens them, if anything still does, is
  not known and was not looked for. They hold no game data a table could lay out.

### `Docs/`

`Eula.rtf` (11,433 bytes, the English licence) and `Readme.pdf` (563,951 bytes, the manual, PDF 1.5). The game does
not open them. The exe's Game Explorer data (below) offers "View Readme" on `Docs\Readme.txt`, a file that does not
exist: the manual shipped as a PDF.

## What the exe embeds

### Resources (`exe_resources.tsv`)

**Read in the file** (the resource section, 4.4 MB, is not encrypted). 102 resources, no dialog, menu, string table
or cursor:

| Type | Count | What |
|---|---|---|
| icon | 73 | the pictures of the groups below: 16, 24, 32, 48 and 256 pixels, 24 or 32 bits (3.5 MB) |
| group icon | 13 | group `101`, the game's icon in six sizes, stored once for each of 12 languages; group `201`, one 32-pixel icon |
| `DATA` / `__GDF_XML` | 12 | the Game Definition File of Windows Game Explorer, one per language: name, release date, age ratings, developer and publisher, the tasks "play", "website", "View Readme", "View EULA" |
| `RT_RCDATA` / `SPAFILE`, `ID_SPAFILE` | 2 | console title data (`XDBF`), 441,873 bytes, twice the same bytes |
| version | 1 | Disney Interactive Studios, file and product version 1.1.0.0, `LEGOPirates.exe`, Copyright (C) 2011 |
| manifest | 1 | runs as the invoking user, declares itself DPI aware |

The import table names two resource functions only, `LoadIconA` and `LoadCursorA`: the game loads its window icon
and nothing else. **Inferred** from that: Windows reads the version, the manifest and the Game Explorer data; no
code of the game reads the title data.

### Title data of another game (`exe_achievements.tsv`)

The `SPAFILE` resource is the title description a console and its PC service use: 59 entries, of which 11 tables
(`XACH` achievements, `XSRC` its source, `XITB` pictures, `XPRP` properties, `XTHD` header...), 43 pictures and 5
string tables (English, German, French, Spanish, Italian). **Read in the file**: its header gives the title number
`4C4107DB` and its 42 achievements are those of LEGO Star Wars: The Complete Saga ("Finish Episode I in story
mode" and so on), not of this game. A leftover of the studio's project template: the PC game has no achievements,
imports no such service, and (above) reads no resource but its icon.

`exe_achievements.tsv` lays the table out all the same: `id`, `points`, `type`, `shown` (whether it is listed before
being earned), `picture` (the id of its picture entry), then `name`, `how` and `earned` in English.

### Shaders (`exe_shaders.tsv`)

The exe holds its shaders in two forms.

**Twelve sources, as text** in the data section (`0xdb7d58` to `0xdf9470`, 268,023 bytes of text, CRLF line ends).
**Read in the code**: at start (`0x53e290` to `0x53e827`) each is registered under a file name with its address and
its length (`0x538a60`), so that an `#include` of that name finds it. The game then compiles the two entry files
with `D3DXCompileShader` (imported from `d3dx9_41.dll`), once per material variant: these are the "ubershaders" the
mod wraps ([sdk.md](sdk.md)).

| Source | Address | File offset | Bytes | Lines |
|---|---|---|---|---|
| `Lighting.hlsl` | `0xdb7d58` | `0x9b6558` | 23,813 | 690 |
| `Surface.hlsl` | `0xdbda60` | `0x9bc260` | 7,521 | 232 |
| `deferredFilterCommon.hlsl` | `0xdbf7c8` | `0x9bdfc8` | 18,391 | 535 |
| `deferredFilterShadows.hlsl` | `0xdc3fa0` | `0x9c27a0` | 41,526 | 1,158 |
| `deferredFilterLighting.hlsl` | `0xdce1d8` | `0x9cc9d8` | 9,503 | 293 |
| `fog.hlsl` | `0xdd06f8` | `0x9ceef8` | 3,308 | 86 |
| `hdr.hlsl` | `0xdd13e8` | `0x9cfbe8` | 2,651 | 93 |
| `ubershaderDeclarations.hlsl` | `0xdd1e48` | `0x9d0648` | 17,159 | 539 |
| `ubershaderCommon.hlsl` | `0xdd6150` | `0x9d4950` | 3,612 | 134 |
| `engineConstants.hlsl` | `0xdd6f70` | `0x9d5770` | 893 | 18 |
| `ubershaderVertexShader.hlsl` | `0xdd72f0` | `0x9d5af0` | 54,566 | 1,784 |
| `ubershaderPixelShader.hlsl` | `0xde4818` | `0x9e3018` | 85,080 | 2,361 |

Two more names are included and have no text in the exe: `ubershaderConfig.hlsl` and
`ubershaderInterpolants.hlsl`. Code names them at `0x539333` and `0x53930b`. **Inferred**: written by the game for
each variant (its list of `#define`, which the mod's `dump=1` saves as `<hash>.txt`); the function was not read.
`fog.hlsl` mentions a `debris.hlsl` that is not in the exe either.

**How `extracted/*.hlsl` relates.** `tools/extract_hlsl.py` cuts every run of 300 printable bytes or more that
looks like HLSL out of the exe's file, and names each by its file offset: its 12 files are exactly these 12
sources, and the table above gives the game's own name of each (`extracted/9e3018.hlsl` is
`ubershaderPixelShader.hlsl`). Two differences: the files have LF line ends, and `9b6557.hlsl` starts one byte
early, with a stray `A` that belongs to the data before `Lighting.hlsl`.

**731 compiled shaders** in the read-only data section, one after the other from `0xa9df38` to `0xba8030`
(1,088,320 bytes): 585 `ps_3_0`, 52 `vs_3_0`, 49 `vs_2_0`, 30 `ps_2_0`, 15 `ps_1_4`. **Read in the file**: each row
of the table gives the address, the bytes (the shader's tokens walked to its end token: the 731 leave no gap but
4-byte padding), the profile, the compiler version it records (716 by the HLSL compiler 9.26.952.2844, 15 by the
older D3DX9 compiler 9.15.779.0000) and the names of its constant table. They have no source in the exe: these are
the fixed shaders (post-processing, particles, the interface), as opposed to the materials above. 391 are distinct;
the others are the same bytes stored again.

The `hash` column is the 64-bit FNV-1a hash of the bytes, the name the mod gives a shader (`shaders/effects.def`,
`remaster/trace.txt`, `remaster/dump/<hash>.pso`): 7 of the hashes that file's rules name are in the table, the
game's bloom extraction among them, so a rule on a fixed shader can be found here without running the game. The
other rules name material variants, which only exist once compiled. Which code creates each compiled shader was
not traced.
