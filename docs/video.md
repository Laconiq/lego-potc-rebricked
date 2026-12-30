# Videos (`.fmv`)

Three files, all in `movies/nxg/30fps/`. ffmpeg does not read them: the format is TT Games' own (the game's classes
are `NuFmvStream` and `NuFmvStreamChroma`). `tools/fmv.py` decodes the pictures and the sound and hands them to
ffmpeg to write an MP4.

    python tools/fmv.py list
    python tools/fmv.py table extracted/video          # <name>.mp4 (H.264, AAC) and videos.tsv
    python tools/fmv.py frame ttident 400 frame.png    # one frame

| Video | Frames | Length | Sound | What it shows |
| --- | --- | --- | --- | --- |
| `ttident` | 799 (1 key, 773 changed, 25 same) | 26.6 s | 32,000 Hz stereo | the Traveller's Tales logo being built |
| `attract` | 1,802 (246 key, 1,553 changed, 3 same) | 60.1 s | 48,000 Hz stereo | a montage of scenes from the levels |
| `comingsoon` | 1,241 (10 key, 1,205 changed, 26 same) | 41.4 s | none | Jack on the mast of his sinking boat, coming into Port Royal |

All three are 1280 x 720 at 30 frames a second. The game names six videos in one list (`attract`, `comingsoon`,
`mainintro`, `?`, `mainoutro`, `ttident`, set up at `0x89bc90`) and builds the path `movies\%s\%dfps\%s.fmv`, or
`movies\%s\%dfps\%s_%s.fmv` with one more word; the archives hold only these three, and none with a suffix.
When each one plays was not looked up.

## File

Little-endian. A header, then chunks to the end of the file: a 4-byte tag, a u32 size, the content.

| Offset | Content |
| --- | --- |
| 0 | `FMV!` |
| 4 | u16 version: `0x112` (`ttident`) or `0x113`; the game refuses any other |
| 6 | u16 30 (unknown; the frame rate is read at 20) |
| 8 | u16 width, u16 height |
| 12 | u32 frames: after that many picture chunks the game starts the file again |
| 16 | u32 unknown (4,247,839, 2,027,984, 1,436,492: a little under the most bytes any one second takes) |
| 20 | u16 frames a second, as whole number * 256 + fraction (`0x1e00`: 30) |
| 22 | u32 flags: 4 when a list of sound tracks follows the header (bit 0 tested by the game: the picture is drawn in one buffer instead of two; never set here) |
| 26 | u32 size of the largest picture chunk |
| 30 | with flag 4: u16 tracks, then 8 bytes each: u32 samples a second, u8 codec (1: ADPCM, 0: PCM), u8 track number, u8 channels, u8 bits (16) |

| Tag | Content |
| --- | --- |
| `FMVk` | a picture that owes nothing to the one before (a place to start from) |
| `FMVd` | a picture, some blocks taken from the one before |
| `FMVn` | empty: the picture before, again |
| `FMA` + track number | the sound of one frame for that track (`FMA\0` here: one track, number 0) |

The sound chunks of a frame come before its picture, and the files open with four of them.

## Picture

Three planes as in a JPEG (Y, then U and V at half the width and height), cut in blocks of 16 x 16 pixels, 80 x 45
of them. The game keeps two pictures and draws in turn into one, reading the other. A `k` or `d` chunk holds:

1. u16 size of the map, then the map: one byte per block, row by row, packed in runs. Its first byte is the marker
   of a run. After it, any other byte is one block; `marker, n` with n from 0 to 2 is n + 1 blocks of the marker's
   own value; `marker, n, value` is n + 1 blocks of `value`, n on two bytes (`0x80 | high`, `low`) when its top bit
   is set.
2. u8 quality, 0 to 100 (40 to 100 seen, changing from one picture to the next). The two tables of quantisation
   steps are scaled by it as the JPEG library does (`5000 / q` under 50, `200 - 2q` from 50), from the standard JPEG tables in version `0x112` and
   from flatter ones in `0x113` (in `tools/fmv.py`).
3. In the first chunk of the file only: four Huffman tables as in a JPEG's DHT (16 counts, then the values), in
   the order luma DC, luma AC, colour DC, colour AC. The later `k` chunks have none.
4. One stream of bits, high bit first, with no stuffing after `0xff` and no restart, read block by block:

| Map byte | Bits read | What the block becomes |
| --- | --- | --- |
| 0 | none | the same block of the picture before |
| 1 | two signed 5-bit numbers, x then y (-16 to 15) | the 16 x 16 pixels found that far up and left in the picture before (the colour planes move by half, rounded down) |
| 2 | three bytes: Y, U, V | one colour |
| `0xff` | six 8 x 8 blocks coded as in a baseline JPEG: four of luma, one of U, one of V | new pixels |

No other value occurs in the three files (the game would leave such a block as it was two pictures earlier).

In a coded block the first value is the difference with the last coded block of the same plane, since the start
of the frame (the blocks that are copied or painted do not reset it). The values are then put back in order
(zigzag), multiplied by their steps and turned into pixels by the inverse cosine transform, plus 128. A copied
block is never corrected: a block is either copied or coded.

## Sound

One chunk per frame and track: 1,600 bytes at 48,000 Hz, 1,066 at 32,000 Hz, one byte for two samples. Codec 1 is
an IMA ADPCM of 4 bits a sample: low half of each byte first, the channels in turn. The first chunk of a track
opens with 4 bytes per channel (i16 first sample, u8 step number, one unused byte); the state then runs from chunk
to chunk until the film starts again. For a code `n`: the sample moves by `((2 * (n & 7) + 1) * step) >> 3`, down
when `n & 8`, and the step number by -1 for 0 to 3, then 2, 4, 6, 8 (the usual 89 steps).

## Checked, and not

- Every picture chunk of the three files is read to its exact last byte (3,788 coded pictures), and the frames
  look right from first to last: the strongest sign that the reading is the game's. The reader was written from
  the game's code (`0x528040` picture chunk, `0x527c80` blocks, `0x525670` one coded block, `0x525df0` steps,
  `0x524f80` ADPCM), not compared with the game's output pixel by pixel.
- Rounding: the game's inverse transform is a float one (AAN); `tools/fmv.py` uses an exact one and rounds to
  nearest, so a pixel can differ by one level.
- **Guess**: the colours. The planes are taken as a JPEG's (full range, BT.601): white is 253 and black 0 in Y,
  which rules out the 16 to 235 range, but the game's shader that turns the three planes into RGB was not found.
  The MP4 is converted to BT.709, limited range, which every player expects for 720p.
- The sound was not listened to: it has the length of the picture (60.07 s and 26.63 s), never clips, and its
  spectrum is that of music and effects.
- Not read: the fields at 6 and 16 of the header. Codec 0 (PCM) is in the game's code and in no file.
- Not looked up: when the game plays each video, and what the two missing ones (`mainintro`, `mainoutro`) were.
- The MP4 files are a new compression (x264 at quality 17): good for watching, not for cutting the game's own
  frames out. `fmv.py frame` and `Video.decode()` give the frames as decoded.
