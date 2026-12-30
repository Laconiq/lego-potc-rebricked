# The game's texts (`stuff/text/text.csv`)

Every sentence the game shows comes from one file, `stuff/text/text.csv`: 1,056 texts under 1,020 labels, each in 16
language columns. `tools/texts.py` lays it out with where each label is used, and the two other kinds of file of the
folder with it: [the credits](#the-credits-stufftext_creditstxt) and
[the forbidden words](#the-forbidden-words-stufftextbadwordstxt).

    python -B tools/texts.py list                    # the counts below
    python -B tools/texts.py table extracted/texts   # the seven tables

| Table | Rows | What |
|---|---|---|
| `texts.tsv` | 1,056 | one row per row of the file: `row`, `label`, `platform`, `type`, `on_pc` (can the PC game return it), `used`, `uses`, the `tags` and printf `formats` of the English text, `empty_in`, `same_as_english_in`, `tags_differ_in`, `formats_differ_in` (lists of variants), then the text in the 16 variants |
| `text_uses.tsv` | 1,787 | one row per place that names a label: `kind`, `file`, `where`, the `type` the lookup is limited to, `status` (what the game's lookup gives) and the `row` returned |
| `text_languages.tsv` | 16 | one row per variant: column, `LanguageVal` ids, the exe's language number and font, cells empty or identical to English, characters needed and how many each text font lacks |
| `text_glyphs.tsv` | 128 | one row per character a variant needs and a text font lacks, with how many rows need it |
| `text_tags.tsv` | 24 | one row per `[[tag]]`: what the PC game makes of it and how many cells carry it |
| `credits.tsv` | 738 | one row per line of the two credits files: `file`, `opened` (does this game open the file), `order`, `condition`, `kind`, `what` the line does, `text`, `shown`, `colour`, `scale`, `entry` |
| `bad_words.tsv` | 611 | one row per line of `badwords.txt`: `language` of its section, `order`, the `word` the game keeps, the words `dropped`, how it is matched (`match`) |

`on_pc` is `yes` when the lookup below returns the row for its label, `by type` when it does only among the rows of
its type, else `no:` with the reason (another platform, another row of the label first). `used` is `yes` when at
least one use gets the row, else `no: nothing names the label` or `no: no use gets this row`.

The variants are named as in `tools/guides.json` (13 languages, 16 variants), in the order of the file's columns:
ENGLISH `en`, AMERICAN `en-us`, FRENCH `fr`, GERMAN `de`, SPANISH `es`, ITALIAN `it`, DANISH `da`, RUSSIAN `ru`,
CZECH `cs`, POLISH `pl`, FRENCH CANADIAN `fr-ca`, LA SPANISH `es-la`, SWEDISH `sv`, NORWEGIAN `nb`, BRAZILIAN `pt-br`,
DUTCH `nl`. A line break inside a text is written `\n` in the tables, which is also what the game holds (below).

The uses come from the archives, from the exe image (`build/exe_mem.bin`) and from three tables of other tools
(`characters/characters.tsv`, `gui/properties.tsv`, `levels/gizmo_records.tsv`): run those first. The counts of this
page are those of the Steam version with all of them present.

## The file

UTF-8 without a byte order mark, CRLF lines, 656,959 bytes. A header line, a blank line, 1,056 rows of 19 quoted
cells, two blank lines and a closing ` *** DONE *** `.

    "LABEL","PLATFORM","TYPE","ENGLISH","AMERICAN","FRENCH",...,"DUTCH"
    "HINT_USECHOOSER","X360","Hint","Use the left stick to select the dog.",...

- **LABEL**: 1,020 different ones; 25 have several rows (one per platform, or one per type).
- **PLATFORM**: `All` 739, `PC` 107, `X360` 68, `Wii` 48, `PS2` 34, `PS3` 30, `PSP` 28, `None` 2.
- **TYPE**: `LegoAPI` 352, `TRC` 195 (the console makers' required messages), `Char` 176, `Hint` 90, `Game` 83,
  `Framework` 71, `None` 48, `Level` 31, `Builder` 3, `Patch` 3, `Credit` 2, `Subtitle` 2.

`stuff/text/` also holds `english_credits.txt`, `american_credits.txt` and `badwords.txt`: the two sections before
"Not read".

## How the game reads it

All **read in the code** of the Steam exe unless marked; addresses are in `docs/memory/symbols.tsv`.

**Loader** (`text.load`, `0x484c90`). It reads the file with the engine's ordinary text reader, the one of every
`.txt` of the game:

- *Lines* (`0x458e90`). Outside quotes, a line break ends the line and a `;` starts a comment up to the end of the
  line. Inside quotes a `;` is kept and a line break (CR LF, or one of the two) becomes the **two characters `\n`**,
  a backslash and an `n`. Lines with nothing but blanks are skipped. A line is built in a buffer of 32,768 bytes
  that wraps around; the longest line of the file is 3,761 bytes.
- *Words* (`0x455ea0`). Outside quotes, a comma, a space or a tab ends a word. A `"` opens or closes the quoted
  state and is never kept: **nothing escapes a quote**, `""` inside a cell would only close and reopen it (the file
  has none). An empty pair of quotes gives a word of **one space**, so an empty cell is a blank text, not a missing
  one: the game does not fall back on English.
- *Header*. The loader reads lines until one has given it four columns by name, compared without case: `LABEL`, the
  name of the current language, `PLATFORM` and `TYPE`. The other columns are skipped: one language is in memory at a
  time.
- *Language column* (`0x471940`). A switch on the game's language number: 0 JAPANESE, 1 KOREAN, 2 ENGLISH,
  3 AMERICAN, 4 GERMAN, 5 FRENCH, 6 SPANISH, 7 ITALIAN, 8 DUTCH, 9 PORTUGUESE, 10 DANISH, 11 NORWEGIAN, 12 SWEDISH,
  13 FINNISH, 14 GREEK, 15 CZECH, 16 POLISH, 17 RUSSIAN, 18 BRAZILIAN, 19 CHINESE, 20 HUNGARIAN, 21 FRENCH CANADIAN,
  22 LA SPANISH, anything else ENGLISH. Seven of these names are not columns of the file (Japanese, Korean,
  Portuguese, Finnish, Greek, Chinese, Hungarian): with one of them the header is never complete and no text is
  loaded (**inferred** from the loop, not tried).
- *Rows*. Each row becomes a record of 20 bytes: label, platform, type, text, next record. The platform is kept only
  when it is neither `All` nor `none`. A row without a label or without a cell in the language's column is dropped
  (the closing ` *** DONE *** ` is). The record goes to the head of one of 100 lists, chosen by a hash of the label
  (`0x46b330`): the sum of its characters 1, 4, 7 and 10, modulo 100.
- *Tables*. Five tables of 0x5a8 bytes at `0xe55b50`. The start-up loads one file into table 0 (`0x662cdf`) and one
  into table 3 (`0x5a6db7`); the framework's settings name `stuff\text\patch.csv` and `stuff\text\text.csv`
  (`0x66237e`). The archives have no `patch.csv`. **Inferred**: the patch file is the one of table 0, searched
  first, so that a later patch can replace a text.
- With the flag at `0xc93c18` set (it is 1 in the image of the running game) the text is kept as 16-bit characters.
  The wide variants of the two readers (`0x458c80`, `0x455d40`) were not read; the rules above are those of the
  8-bit ones.

`tools/texts.py` carries the two readers as written above (`game_lines`, `game_words`) and checks on every run that
they give the same 1,056 rows as Python's `csv` reader.

**Lookup** (`text.find`, `0x4738f0`, 222 calls). It walks the five tables in order, and in each the list of the
label's hash, newest row first:

- the label is compared without case (`0x473770`), **but the hash is taken on the label as written**: a label asked
  in another case is found only if its characters 1, 4, 7 and 10 are the same. `levels/levels.txt` asks for
  `Loading` while the file has `LOADING`: not found (status `wrong_case` in `text_uses.tsv`);
- a row of another platform than the game's is skipped. The PC game sets the platform `PC` (`0x5a6dbc`);
- when a type is set (`text.type`), a row of another type is skipped. Only the reader of a character sheet's `name`
  sets one, `char`, and clears it afterwards (`0x801237`);
- a row of the platform is returned at once; otherwise the last row without a platform met, which is the **first of
  the file**. So: the last `PC` row of the file, else the first `All` (or `None`) row;
- nothing found: the text is one space (`0xc93c1c`). The sheet reader then takes text number 5, `***TEXT STRING
  ERROR*** No valid name entry in character text file`.

**Numbered texts**. The code asks for most of its texts by number (`text.by_number`, `0x81a650`): two tables of
{number, label} in the exe, 211 rows for the engine (`0xe177c0`) and 77 for the game (`0xc0e058`), numbers 1 to 288.
Numbers 1 to 6 are messages, not labels (`INVALID STRING ID`, the two `TEXT STRING ERROR`, a space). The tables are
read from the image; the code that fills the texts from them was not read.

## What a text can hold

| In the text | Count (cells) | What the game does | Source |
|---|---|---|---|
| `\n` | 70 line breaks | a line break. The reader writes the two characters; the interface's text code tests for a backslash followed by `n` at `0x5a8c32`, `0x5a8d96`, `0x5a8dc7`, `0x5aede1`, `0x5aeed7` | the tests are read in the code, what each does with it is inferred |
| `[[word]]` | 1,326 | a button or a key, see below | read in the code |
| `%s`, `%i`, `%d`, `%.1f`, `%%` | 353, 323, 92, 16, 16 | printf formats, filled by the code that shows the text | inferred from the form; the callers were not read |
| `¬` (U+00AC) | in 45 rows | written where a space must not break (`Game¬%i`, `Memory¬Card¬(8MB)`); neither text font has it | inferred from the texts; not looked for in the code |

**Tags** (`0x5a7760`, five callers: `0x5a7b83`, `0x5a8d33`, `0x5a8e50`, `0x5aecbf`, `0x94a7a5`). The function copies
a text and replaces each `[[word]]`: any run of `[`, the word up to `]`, any run of `]`. The result stops at 480
bytes. It also turns an ideographic space (U+3000) into a space and adds a space after `、`, `。`, `！` and `？`, for the
languages this version does not have. Whether every text on screen goes through it was not read.

A word goes through three steps (`hint.tag`, `0x5a76d0`):

1. the game's own words (`0x9554f0`, registered at `0x9421a5`): `tag` becomes `triangle`, `special` `circle`,
   `action` `square`, `jump` `cross`, `toggleleft` `l1`, `toggleright` `r1`;
2. `logo` becomes a fixed character (the string at `0xbc4874`);
3. the pad words (`keys.tag_name`, `0x534860`), compared without case: `padup` 8, `padright` 9, `paddown` 10,
   `padleft` 11, `triangle` 12, `circle` 13, `cross` 14, `square` 15, `l1` 16, `l2` 17, `r1` 18, `r2` 19, `l3` 20,
   `r3` 21, `select` 22, `start` 23, `back` 13, `accept` 14. The number is a pad button, shown as the key or button
   the player bound to it. **Any other word is written back followed by `<?>`.**

`text_tags.tsv` gives each tag of the file its fate. Six are unknown to the PC game: `[[a]]`, `[[b]]`, `[[+]]`,
`[[Wii]]` (rows of other platforms only), `[[ATTACK]]` (French and Canadian French `HINT_CONTEXT`) and
`[[ESPECIAL]]` (Brazilian `HINT_BUILD`). The last two are in rows the PC can return, but nothing names those two
labels.

## Languages and fonts

`text_languages.tsv` has one row per variant. The `LanguageVal` ids are those of `tools/guides.json`, the mapping
`Guides::GameLanguage()` follows in the mod; how the game itself turns `LanguageVal` into its language number
(`0x52e060`) was not read.

The exe has a table of languages (`0xbf7f94`, rows of 0x28 bytes: name, lower-case name, font, six floats, a
number) that names a font per language: `font` for most, `font_rus` for Russian, `font_cze` for Czech, `font_pol`
for Polish (and `font_jpn`, `font_kor`, `font_chi`, `font_hun`). The archives hold two text fonts only,
`gui/font/font_nxg.ft2` and `font_rus_nxg.ft2` ([fonts.md](fonts.md)); the interface projects declare the same four
names per language ([gui.md](gui.md)), and `splash.gix` gives `FONT_RUS` to every language outside the Wii.
**Which file the PC game draws Czech, Polish and the others with was not traced.** The tables therefore test every
variant against both fonts:

| Variant | Characters needed | Lacking in `font` | Lacking in `font_rus` |
|---|---|---|---|
| `en`, `en-us`, `fr`, `fr-ca`, `de`, `es`, `es-la`, `it`, `da`, `sv`, `nb` | 73 to 91 | 1: `¬` | 1: `¬` |
| `nl` | 77 | 2: `¬`, the no-break space | 2: the same |
| `pt-br` | 89 | 4: `¬`, `ã`, `õ`, `Ã` | 2: `¬`, `Ã` |
| `pl` | 83 | 13: `¬` and the Polish letters | 1: `¬` |
| `cs` | 91 | 15: the Czech letters, `ý`, `–` | 1: `–` |
| `ru` | 129 | 64: the Cyrillic letters, `—` | 2: `¬`, `—` |

`font_rus` is a superset of `font` ([fonts.md](fonts.md)) and holds the Czech, Polish and Brazilian letters too.
`ã` and `õ` are in 98 and 20 Brazilian rows that are used; if the PC game drew Brazilian with `font`, they would be
missing on screen. That it does not is **inferred** from `splash.gix` alone. Tags, the `\n` of a line break and
spaces are left out of the characters needed; the letters of the printf formats are counted.

**Untranslated.** A cell is *empty* when it holds nothing but blanks, and *identical to English* when it equals a
non-empty English cell. Counts over all rows, then over the rows a use returns on PC:

| Variant | Empty | Empty, used | Identical to English outside character names | The same, used |
|---|---|---|---|---|
| `en-us` | 0 | 0 | 831 | 545 |
| `fr` | 2 | 0 | 36 | 30 |
| `de` | 0 | 0 | 57 | 46 |
| `es` | 2 | 0 | 23 | 18 |
| `it` | 2 | 0 | 59 | 51 |
| `da` | 0 | 0 | 72 | 59 |
| `ru` | 2 | 0 | 4 | 0 |
| `cs` | 193 | 0 | 13 | 10 |
| `pl` | 107 | 0 | 18 | 12 |
| `fr-ca` | 2 | 0 | 38 | 31 |
| `es-la` | 2 | 0 | 21 | 16 |
| `sv` | 6 | 0 | 69 | 57 |
| `nb` | 6 | 0 | 54 | 46 |
| `pt-br` | 2 | 0 | 21 | 17 |
| `nl` | 2 | 0 | 51 | 39 |

The empty Czech and Polish cells are console rows (those two languages shipped on PC only, **inferred**). Identical
to English is a list to read, not a count of faults: `OK`, `%i/%i`, product names and key names are the same in
every language. The two rows empty in most languages, `OK_ACCEPTPROMPT` and `CANCEL_BACKPROMPT`, are named by
nothing.

## Uses

`text_uses.tsv`, 1,787 rows. `status` is what `Texts.find` gives, the lookup above written in Python: `found`,
`missing` (no row has the label), `other_platform` (rows exist, none for PC), `other_type`, `wrong_case`.

| Kind | Uses | Not found | Where the label is read | Source |
|---|---|---|---|---|
| `character_sheet` | 257 | 83 | the `name` word of a character sheet (`characters.tsv`, `name_label`), looked up among the `Char` rows | read in the code (`0x801210`) |
| `area`, `level`, `film` | 22, 11, 4 | 0, 2, 0 | the `name` lines of `levels/areas.txt`, `levels.txt`, `episodes.txt` | read in the code for levels ([levels.md](levels.md)), inferred for the two others |
| `cutscene_tag`, `cutscene_subtitle` | 92, 2 | 0 | `name_tag` and `subtitle text_char` of `cut/*/*.txt` | inferred from the labels (`1-1_CLIP1`, `4-1_SUBTITLE1`) |
| `script_hint` | 2 | 0 | `SetHint "name=..."`, `SetHintComplete` in a `.scp` | inferred |
| `hint_gizmo` | 8 | 0 | the two text fields of a `GizHint` record (`gizmo_records.tsv`) | inferred ([level-files.md](level-files.md)) |
| `builder_piece` | 646 | 646 | `name` and `Hint` of the `giz` lines of `levels/builder/*.txt` | inferred; these files are the level builder of another game and no label of theirs is in the file |
| `interface` | 75 | 15 | `Text` of a `text` and `String` of a `MenuEntry` in a page (`properties.tsv`): a label when one matches, else the text itself ([gui.md](gui.md)) | a value that matches no label is listed only when it is written like one (`FE_BLUR`) |
| `exe_find` | 189 | 17 | the string pushed last before a call of `text.find` (189 of the 222 calls) | read in the code |
| `exe_number` | 282 | 68 | a row of the two tables of numbered texts | read in the image |
| `exe_code`, `exe_data` | 138, 59 | 10, 0 | any other string of the exe that is a label, named by code or by a pointer in the data (the hint table at `0xc8ec1c` among them) | a string match, not a traced lookup |

What the tables mark:

- **Used** (`used` = `yes`): 710 rows are returned to at least one use.
- **Nothing names the label** (`used` = `no: nothing names the label`): 300 rows. 165 are rows of other platforms
  and one is shadowed; of the 134 the PC could return, 52 are hints, 25 of type `Game`, 13 `Char`, 12 `LegoAPI`,
  10 `Framework`, 10 `None`. A label built at run time (a name glued from parts) would not be seen: the list is
  "not named in the files or as a whole string in the exe", not "never shown".
- **Named, but no use gets the row** (`no: no use gets this row`): 46 rows. 43 belong to another platform, 2 are
  shadowed, and the hint `DONKEY` is asked for by three character sheets, which look among the `Char` rows only.
- **Shadowed** (`on_pc` = `no: another row of the label comes first`): 3 `All` rows never returned because a `PC`
  row of the same label wins (`CONTROLLER_INSERT`, `PRESS_START_TITLES`, `HINT_TARGETTHROW`).
- **Missing**: 481 labels are named and absent from the file, 332 of them by the builder files alone. The 149
  others: 67 names of character sheets (79 sheets: animals, vehicles, props, cut characters; `KINGFERDINARD` and
  `LEGO_CHICKEn` are misspelt), 68 of the 271 labels of the numbered texts (leftovers of the engine's other games: `HACKING`,
  `GROUND_BATTLE_UNLOCKED`), 7 strings pushed before `text.find`, 7 interface values and `LoadingNight` in
  `levels.txt`. Whether a missing one is ever asked for while playing was not checked.
- **Tags and formats that differ from English** (`tags_differ_in`, `formats_differ_in`): 30 rows, 4 of them used on
  PC (`HINT_STORYMODE` in German, `HINT_FREEPLAY` in Russian and Czech, `HINT_SUPERSTRENGTH` in Russian,
  `PC_ADJUST_SENSITIVE_JOYMOUSE_WITH_JOY` in Brazilian). German `DONKEY` has `[TAG]` with single brackets, which the
  tag code leaves as written; Dutch `%1` for `%i` and Norwegian `&s` for `%s` are in console rows.

## The credits (`stuff/text/*_credits.txt`)

Two files, UTF-8 with a byte order mark, CRLF lines, read with the same line and word readers as `text.csv` (the
reader tests for the three marks `FF FE`, `FE FF` and `EF BB BF` when it opens a file, `0x459209`; that it then
skips them is **inferred**, the first line is an ordinary one).

| File | Bytes | Lines | Entries | Opened by this game |
|---|---|---|---|---|
| `english_credits.txt` | 20,659 | 704 | 697 | yes, in every language |
| `american_credits.txt` | 799 | 34 | 27 | no |

    company colour 1.0 1.00 1.0
    name    colour 1.0 0.80 0.4
    duration 300.0
    company tagname "CREDITS_GAMETITLE"
    credit  ""
    heading "DEVELOPED BY"
    title   "COMPANY DIRECTOR"
    name    "Jon Burton"

**Which file** (`credits.load`, `0xa05700`, **read in the code**). The loader is the load function of the level
`credits` (set at `0x8ae528`). It tests the engine's game number (`0xf6d258`, an index into the names `lego`,
`CloneWars`, `LegoCity`, `Pirates`, `Harry2` at `0xe0d7c0`; 3 in the image): for 3 it opens
`stuff\text\english_credits.txt` whatever the language; for another game it would glue the lower-case name of the
language (`0x8230c0`) and `_credits.txt`. So **no language has a credits file of its own in this game**, and that
name function never gives `american` (American is `english` there): nothing opens `american_credits.txt`, in this
game or in another. The file is a shorter list (seven titles, a `duration` of 30 with a comment about "24 concept
art frames"); **inferred**: a leftover of an earlier game or of a test. The translated lines of the credits are the
labels of `text.csv` (below).

**A line** (**read in the code**). The first word decides, compared without case:

- a condition: `360_only`, `ps2_only`, `ps3_only` or `wii_only` drops the line; `pc_only` or `bink` is skipped and
  the line goes on; `english_only`, `american_only`, `french_only`, `german_only`, `italian_only`, `spanish_only`
  or `danish_only` keeps the line for that language (numbers 2, 3, 5, 4, 7, 6, 10 of `0xe00020`) and drops it for
  the others. Neither file uses one;
- `duration <number>`: the length of the credits (`0xe39600`, 120 before the file is read). It is taken only while
  the value is still 120 and when the number is above 0, so the first such line wins. The unit and what the scroll
  does with it were not read (**inferred**: seconds; 300 in the English file);
- one of six kinds, a table of the exe (`0xe39608`, six rows of 0x18 bytes, in this order, which is the number kept
  with each line): `heading`, `company`, `title`, `name`, `credit`, `thanks`. Any other first word drops the line,
  and so does a kind with nothing after it.

After the kind:

- `colour r g b [a]`: sets the colour of every later line of that kind. Each number is held between 0 and 1,
  multiplied by 255 (the fourth by 128) and cut to a whole number (`0xa052b0`); a number that is missing leaves the
  byte as it was. Every kind starts at white with an alpha of 128 (`ffffff80`). The files give three numbers:
  `company` white, `heading` and `title` `ffff7f`, `name`, `credit` and `thanks` `ffcc66`;
- `scale <number>`: the text size of the kind (its absolute value). Neither file uses it; the table's own sizes are
  0.4 for a heading, 0.6 for a company, 0.45 for a title, a name and a credit, 0.3 for thanks. Each row has a
  second number (1.65, 1.65, 0.825, 0.825, 1.65, 0.5) the loader does not use; what reads it was not looked for;
- `tagname <label>`: the text is the label looked up in `text.csv` among the rows of type `Credit`
  (`0x46b3b0`, then `text.find`). The two `Credit` rows of the file are the two labels used, `CREDITS_GAMETITLE`
  and `CREDITS_GAMESUBTITLE`: the title is the only part of the credits that changes with the language;
- anything else is the text itself, one word: the text must be quoted. `credit ""` is a blank line (an empty pair
  of quotes is one space), which is how the file spaces its blocks (29 of the 423 `credit` lines, 3 `thanks`).

Each text line becomes an entry of 0x18 bytes (text, x, y, size, colour, alignment, kind) in a block of 1,000
(`0xfa1930`, count at `0xfa192c`); lines past 1,000 are dropped. The loader places the entries as it reads them: a
running height grows by the size of the kind divided by the company's, and `thanks` lines go three to a row. The
placement was read in outline only; `credits.tsv` gives the order, not the positions.

`credits.tsv` holds every line of both files. `what` is `text`, `label` (a `tagname`; `text` is then the label and
`shown` the English text), `colour`, `scale`, `duration` or `dropped: <why>`; `colour` is the colour of the entry
(or the one a `colour` line sets) as `rrggbbaa`; `entry` numbers the lines the game keeps. English file: 118
headings, 8 companies (2 of them labels), 22 titles, 29 names, 423 credits, 97 thanks, 6 colour lines and the
duration. The loader was not run: the table is the code above written in Python (`credit_rows`).

## The forbidden words (`stuff/text/badwords.txt`)

5,416 bytes, UTF-8 with a byte order mark, CRLF lines: one word a line, in six sections that a comment names. The
words are not repeated here; `bad_words.tsv` has them.

| Section | Words | Matched as whole words only |
|---|---|---|
| `; English` | 146 | 13 |
| `; Italian` | 84 | 2 |
| `;French` | 78 | 3 |
| `;German` | 107 | 1 |
| `; Spanish` | 98 | 3 |
| `;Danish` | 98 | 9 |
| all | 611 | 31 |

510 different words: some are in several sections, and 35 are repeated in their own.

**Loader** (`0x485720`, called once at start-up with the file's name, `0x9421b9`; **read in the code**). Two passes
with the ordinary line and word readers: the first counts the lines that have a word, the second keeps **the first
word of each line** as 16-bit characters in a list of pointers (`0xe577a0`, count at `0xe577a4`). So:

- the section names are comments (`;`): the game has **one list for every language**. The `language` column of the
  table comes from those comments, not from the game;
- a space, a tab or a comma ends the word: on the 23 lines that hold several words the game keeps the first and
  drops the rest (`dropped` in the table). A hyphen is kept;
- a word of fewer than four characters gets a `!` in front (`0x48590e`), which the test below reads as "whole word
  only".

**Test** (`0x46b920`, through `0x46ba20`; **read in the code**, but for its one caller). For each word of the list,
`0x46b7c0` looks for it in the name:

- two characters are the same when equal or when a table of seven pairs says so (`0x46b5e0`; the table at
  `0xc93c20`, read in the image): `a` and `@`, `a` and `4`, `e` and `3`, `i` and `1`, `l` and `1`, `o` and `0`,
  `t` and `7`. Where upper and lower case are folded was not read (`0x46b640`, called first, was not read either);
- the separators are the characters ``!$%^&*()_+-={}[]@~#?<>,.`` and the space (`0xc93c40`). Separators between the
  letters of the name are skipped, so a word is found with dots or spaces put between its letters;
- a word marked `!` must start at the beginning of the name or after a separator and end at the end of the name or
  before a separator; any other word is found anywhere in the name;
- on a match the name is replaced by the text the caller gives (or emptied).

The one caller is `0x65e76c`, a loop over a list of names: which names (the issue of this table says a custom
character's) was **not traced**. In the memory image the list is empty (`0xe577a0` and its count are 0), although
the image was taken from a running game: whether the PC game frees it, or fails to load it, is **not known**.

## Not read

- The wide-character variants of the two readers, and how the text is converted from UTF-8.
- The code that fills the numbered texts, and what calls `text.find` at the 33 sites where no string is pushed right
  before the call (the label comes from a variable).
- Which font file each language is drawn with on PC.
- What the drawing code does with `¬` and with the printf formats.
- `patch.csv`: no copy exists to look at.
