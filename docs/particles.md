# Particles (`.ptl`) and brick debris (`.par`)

21 `.ptl` and 60 `.par` files. `stuff/general.ptl` holds the 356 effect types of the game in 14 groups (Water 94,
Game_Mechanics 63, Blowup_Effects 52, ...); a level's `tech/<level>_tech.ptl` holds no type, only the emitters placed
in that level (201 in 15 levels), each naming a type. A `.par` holds debris types (which brick models fly off, with
which effect): 119 in `stuff/general.par`, 296 more in 57 levels, and 27 emitters.

    python tools/ptl.py list                      # every .ptl and .par: types, emitters
    python tools/ptl.py show Torch1               # one type of stuff/general.ptl, every field
    python tools/ptl.py table extracted/particles

`table` writes `effects.tsv` (one line per type: every field, the game events that play it and the number of animation
triggers that do), `curves.tsv` (the keys of its curves),
`emitters.tsv` (the emitters of the levels), `events.tsv` (`stuff/particleeffecttypes.txt`: which effect the game
plays for what; 30 of its 82 names are not types of `general.ptl`), `parts.tsv` and `part_emitters.tsv`.

How it was read: the game's own reader, run in the emulator of [nu20.md](nu20.md#the-emulator-the-games-own-reader-as-a-reference)
on every type (the file loader is `0x645330`, the reader of one type `0x62f150`, of one debris type `0x6379a0`).
Each read was logged with the place it went to in the game's structure. The names are the ones the game gives these
places in its level editor class (`ParticlesHolder`, registered from `0x599de0`): 108 named properties. The Python
reader ends where the game ends on all 81 files.

## `.ptl`

Little-endian. Version 58 (5 level files without any type or emitter are 52 or 54).

| Content | Size |
| --- | --- |
| version | u32 |
| number of groups, then their names | u32, 16 bytes each (32 in `general.ptl`, 14 named) |
| number of types, then the types | u32, 905 bytes each plus 24 per sound |
| number of emitters, then the emitters (a level's file only) | u32, 81 bytes each |

### A type

In file order. The second column is the offset in the game's structure (0x2c0 bytes). A name in `code` is the tool's;
`u_..` and `flag_..` are read but not named.

| File | Structure | Type | Field |
| --- | --- | --- | --- |
| 0 | 0x00 | 16 bytes | Name |
| 16 | 0x2a | u8 | index of its group |
| 17 | 0x12 | u16 | Particles Per Second |
| 19, 21 | 0x10, 0x14 | u16, float | `u_10` (32 in a third of the types), `u_14` (always 0) |
| 25 | 0x18 | 4 floats | On Time, Random On Time, Off Time, Random Off Time |
| 41 | 0x28 | u8 | `u_28` (0, 6, 11, 7, 13, 9) |
| 42 | bits of 0x2bc and 0x1c4 | 3 u8 | `flag_a`, `flag_b`, `flag_c` |
| 45 | 0x29 | u8 | `u_29` (0, 2, 7, 12, 15, 16) |
| 46 | 0x2b | u8 | `sheet`, 0 to 3: assumed to pick one of the four sheets `stuff\particle`, `_02`, `_03`, `_04` |
| 47 | a bit of 0x2bc | u8 | `flag_d` |
| 48 | 0x2c | float | `u_2c` (always 40000) |
| 52 | 0x30 | 5 floats | CutOn Rad, CutOff Rad, DrawCutOff Rad, SoundCutOff Rad, CameraCutOff Rad |
| 72 | 0x44 | float | Emitter Vel |
| 76 | 0x48 | 3 x 3 floats | Emitter Variation, Random Start, Start Velocity |
| 112 | 0x6c | 2 floats | Gravity, Particle Life |
| 120 | 0x74 | 2 u8 | `u_74`, `u_75` |
| 122 | 0x80, 0x78, 0x7c | 3 floats | `u_80` (always 0), `u_78`, `u_7c` |
| 134 | 0x84 | 4 floats | Jibber X Freq, Jibber X Amp, Jibber Y Freq, Jibber Y Amp |
| 150 | 0x94 | 8 x (float, 4 u8) | Colour: time, then red, green, blue and a fourth byte |
| 214 | 0xd4 | 16 floats | Alpha: 8 keys (time, value from 0 to 255) |
| 278 | 0xf4 | 16 floats | `curve_f4` |
| 342 | 0x114 | 2 floats | `u_114`, `u_118` (0.125 in 354 types) |
| 350 | 0x11c | 2 floats | Min Size, Max Size |
| 358 | 0x124 | 2 x 16 floats | Width, Height |
| 486 | 0x164 | 2 floats | Min Rotation, Max Rotation |
| 494 | 0x16c | 16 floats | Rotation |
| 558 | 0x18c | 4 floats | `tile`: the corners of its picture in the sheet, on a grid of 256, each stored as 2^19 plus the value |
| 574 | 0x1a4 | 16 floats | `curve_1a4` |
| 638 | bits of 0x1c4, 0x1c5, 0x2bc | 4 u8 | `flag_e` to `flag_h` |
| 642 | 0x1e0, 0x1e4, 0x1e8, 0x1dc | 4 floats | `u_1e0`, `u_1e4`, `u_1e8`, `u_1dc` |
| 658 | a bit of 0x1c5 | u8 | `flag_i` |
| 659 | 0x1ec | 3 floats | `u_1ec`, `u_1f0`, `u_1f4` |
| 671 | 0x1f8 | 3 x 16 floats | `curve_1f8`, `curve_218`, `curve_238` (0 to 1 in almost every type) |
| 863 | | u32 | number of sounds (0 in 345 types, 1 in 10, 2 in one) |
| 867 | 0x278 | 24 bytes each | a sound: its name (16 bytes), an integer (always 4), a float |
| then | 0x1c6 | u8, float | Number of Ghosts, Ghost Seperation |
| | 0x1c7, 0x2b0, 0x2ac | u8, 2 floats | `u_1c7` (3 or 5), `u_2b0`, `u_2ac` |
| | a bit of 0x1c5 | u8 | `flag_j` |
| | 0x2b8 | float | Particle Drag |
| | bits of 0x1c4, 0x1c5 | 3 u8 | `flag_k`, `flag_l`, `flag_m` |
| | 0x1ca | 16 bytes | `u_1ca`: the name of another type (`BubblePop` in two types, empty elsewhere) |

A curve is 8 keys (time, value) on the life of a particle, time from 0 to 1. The game keeps them as half floats, so a
file value is already rounded to one. The tool cuts a curve at the first key whose time does not go forward: the keys
after it are leftovers. The values of the sizes are the file's (hundreds to thousands): their unit is not known.

### An emitter

| Offset | Type | Field |
| --- | --- | --- |
| 0 | 3 floats | position |
| 12 | 4 s16 | `angles` |
| 20 | s16, float | not named |
| 26 | 16 bytes | name of its type |
| 42 | 2 s32, float, 2 s16, 2 floats, 2 s16, 3 u8, 2 s16, float | not named (`rest`) |

Two emitters name a type `general.ptl` does not hold (`Bubble_fountain`, `TAG_BLUE149`).

## `.par`

Version 20: the version, the number of types, the types (513 bytes each), the number of emitters, the emitters
(38 bytes each: position, 16 bytes of type name, 3 s16 angles, 2 s16).

A debris type, by file offset: name (16 bytes); 8 bytes, one per model (`ff` when there is none); 8 model names of 16
bytes (a name of 16 letters has no ending zero); a u8; 29 floats; at 269 the name of the `.ptl` type played with it
(`EXPLO_ORAN_1D` in 50 of the 119 of `general.par`); at 341 a second one (2 types). The game names none of these
fields: the table gives the numbers as they are, in file order.

`2-1pelegosto_b_tech.par` counts 6 emitters and holds 40: the game reads 6.

## Not done

- No field of a debris type is named beyond its models and effects, and the unit of the sizes is not known.
- Which sheet a type draws from is assumed, and nothing here was compared with the running game.
- `stuff\char.ptl` and `stuff\general_wii.ptl`, which the loader also asks for, are not in the archives.
