# Cutscenes (`.cu2`)

228 files under `cut/`, one per take, named after the level and the moment (`1-1portroyal_introa1a_pc.cu2`).
`tools/cu2.py` reads who plays in each, where and for how long; the curves of their clips are not decoded yet.

    python tools/cu2.py list
    python tools/cu2.py show cut/1-theblackpearl/1-1portroyal/1-1portroyal_introa1a_pc.cu2
    python tools/cu2.py table <folder>      # cutscenes.tsv and cast.tsv

## Layout

A little-endian memory image: pointers are absolute, and the address the image was saved at is in the header.

| Offset | Content |
| --- | --- |
| 0x00 | version (`0x20e` in every file) |
| 0x04 | base address of the image (`0x11730000`) |
| 0x0c | pointer to the names, one after the other, each ended by a zero |
| 0x10 | pointer to the camera block (not read) |
| 0x14 | pointer to the props: pointer to the first entry, then their count |
| 0x18 | pointer to the actors: same |
| 0x1c | pointer to a last block (a matrix, then unknown) |
| 0x5c | 30.0, the frame rate |

A **prop** entry is 92 bytes, an **actor** entry 100:

| Offset | Prop | Actor |
| --- | --- | --- |
| 0 | 4x4 matrix (rows, translation in the last) | same |
| 64 | name: offset in the names, counted from one byte before the first | same |
| 68 | | pointer to the root clip (1 joint) |
| 72 | | pointer to the body clip (114 joints for a minifig) |
| 76 | pointer to its clip (1 joint) | pointer to the face animation, or 0 |
| 80 | pointer to something else, or 0 | |

Names are those of the cutscene's own cast: characters (`JackSparrow_Captain`, `RedCoat`), animals, ships,
ropes, and props made for the scene (`CUT_HatTricorner`). 510 of the 3,197 names are also the name of a
character definition or of a model file; the others (`CUT_*` mostly) are not matched to a file yet.

## Clips

Every pointer to a clip lands on the magic `8INA`: version 8 of the animation format of [an3.md](an3.md),
little-endian, not deflated, without the name. The header has the same fields four bytes earlier relative to the
magic (joints and keys at +4, block size at +8, channels per joint at +0x0c, flags at +0x13, last frame at +0x16),
then five offsets at +0x24. Channel counts are 6 (no scale) or 9 for skeletons and 5, 6, 7 or 10 for the
one-joint clips, so one-joint clips carry extra channels (a camera's field of view is a likely one).

What does not work yet: read with the version 9 rules (offsets relative to their own place, 3 codes per group,
sizes of the table at `0xa89e34`), the size of a block of keys does not match the sum of its animated channels
for most clips, whichever start is taken for the codes and the joint flags. The version 8 evaluator is therefore
not the one at `0x4dc3c0`; finding it in the executable is the next step (issue #204).

Measured on one clip of 114 joints and 792 keys (block of 204 bytes), between the five offsets: a table of 680
bytes (170 floats); 3,072 bytes of codes (128 x 12 words: the first 114 x 9 hold codes 6, 7, 14, 15 and above 16,
with 22 zeros, in rows like `a, b, 15, 15, 15, c, d, e, f`; the rest mostly zeros); 372 bytes of pairs; a stream
of 40,600 bytes, 199 blocks of 204, so one block for 4 keys; 114 bytes of joint flags (0, 1, 2, 3, 16, 18, 56,
73). No choice of sizes per code, of a shift of the rows or of a mask of the flags gives 204 bytes for more than
12 of the 188 clips tried.

## Checked

- All 228 files read; every name resolves; every clip pointer lands on `8INA`.
- Lengths go from under a second to 26 s at 30 frames per second.
- Not checked against the game: placements have not been drawn in a level.
