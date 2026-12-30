# Fonts (`.ft2`)

Seven files: the text font (`gui/font/font_nxg.ft2`), the same with Cyrillic (`font_rus_nxg.ft2`), and five fonts
of button pictures, one per controller (`framework-data/gui/font/buttons_{360,ps3,wii,pc,onlive}_nxg.ft2`).
`tools/ft2.py` reads them all to their last byte.

    python tools/ft2.py list
    python tools/ft2.py table extracted/fonts      # <font>.png, fonts.tsv, glyphs.tsv, kerning.tsv

## Layout

Big-endian, then a DDS (DXT5) to the end of the file.

| Offset | Content |
| --- | --- |
| 0 | u32 size of what follows, up to the picture |
| 4 | u32 version, 1 |
| 8 | `TNFN` |
| 12 | u32 2, then 8 zero bytes |
| 24 | u16 unknown (800 for 18 glyphs, 3040 for 183, 4672 for 286) |
| 26 | u32 glyphs, u32 characters |
| 34 | f32 line height in pixels (36, 48, 72), f32 ascent (24 to 55), f32 unknown (9, 12, 18: a quarter of the line) |
| 46 | 8 zero bytes |
| 54 | u32 glyphs again, then one glyph per 12 bytes: f32 left, f32 top, f32 width in the picture |
| then | u32 characters, then one per 4 bytes: u16 character, u16 glyph |
| then | u32 kerning pairs, then one per 8 bytes: u16 first character, u16 second, f32 pixels (negative: closer) |

A glyph is as tall as the line, and the rows of the picture are one line apart. Glyph 0 is empty. The character
table is sorted, padded with `0xffff` and ends with a zero entry; the button fonts list a space with a glyph they
do not have. The buttons are characters `0x531` to `0x540`, which the game's texts use for "press this button".
The text fonts have 148 kerning pairs, the button fonts none (their file ends after the characters).

`font_rus` is `font` with 103 more glyphs on a picture twice as tall: 181 of the first 183 glyphs have the same
box, every character of `font` has the same glyph number, and the kerning pairs are the same.

## Checked, and not

- The seven files read to the exact end of their table; the boxes of `font` and `buttons_pc`, drawn over their
  pictures, frame each glyph.
- `framework-data/gui/font/buttons_wii_pc.fnt` is not read: the same header in little-endian behind 24 more bytes,
  without a DDS. No other file has that form.
- Not found: where a glyph sits against the baseline (the ascent is one value per font), and how the game scales
  a font to a text size.
