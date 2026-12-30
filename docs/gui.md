# Interface pages (`.gix`, `.gil`, `.gip`)

`framework-data/gui/` and `gui/` hold part of the game's interface as text: 6 projects (`.gix`), 1 library (`.gil`),
40 pages (`.gip`) and 5 Lua scripts. `tools/gui.py` reads the 47 files to their last line (written back, each one is
identical to its file, indentation aside) and lays them out as tables.

    python tools/gui.py list
    python tools/gui.py table extracted/gui

| Table | Rows | Content |
| --- | --- | --- |
| `projects.tsv` | 8 | every `.gix` and `.gil`: version, languages, platforms, text table, library, the pages it includes; and the one project the exe names that the archives lack |
| `assets.tsv` | 20 | the bitmaps and fonts each project declares, and the archive files behind them |
| `pages.tsv` | 40 | every page: the projects that include it, layer, event function, input focus, texts, textures, where it goes |
| `widgets.tsv` | 384 | every object, menu entry and instance: name, kind, parent, place, size, colour, texture, text, event function |
| `keyframes.tsv` | 370 | the animation keys: object, channel, frame, value, transition |
| `timeevents.tsv` | 59 | the events on the timelines: labels, pauses, jumps, page changes |
| `functions.tsv` | 30 | the function names the pages call, and where |
| `scripts.tsv` | 9 | the functions of the `.lua` scripts, what they call, which pages name them |
| `properties.tsv` | 11387 | every property of every block of every file, as written |
| `survey.tsv` | 423 | every block kind and property with its count |

The columns `name_in_exe` say whether the exe file holds that exact text. It is a hint, weak for a common word
(`Message`, `ESRB`). The stronger check, used in the page list below, is `python tools/re/exe.py strings <regex>`,
which also says whether the exe's code refers to the text.

## Grammar

CRLF text (`library.gil` alone has bare LF and is indented), ASCII only, no comment, no blank line. Four kinds of line:

    begin <kind>              opens a block; blocks nest
    end                       closes the last open block
    <Key> <value> <value>...  a property of the open block
    #include "<path>"         in a project or a library only: a page file, relative to the including file

A value is a quoted string (no escape, never a quote inside) or a bare number. Integers have no dot, reals six decimals
(a few have eight: `0.30000001`). A vector is its numbers in a row: `Position 0.000000 -0.126501 0.000000`. The order
of the properties is fixed for a block kind, and every block of a kind has them all; the only optional one is
`WrapFrameTime` (40 of 138 clips and pages). A key can repeat: a `MenuEntry` has two `Bitmap` lines.

- A `.gix` starts with `FileVersion 44.000000`, then one `gui` block: `ProjectProperties`, `DefaultLight`, `Assets`
  (`Bitmaps`, `Fonts`, `Scenes`), `PageCollections` > `collection` > `Pages` with the `#include` lines.
- The `.gil` is `FileVersion`, then `gui` > `LibraryPages` with two `#include` lines.
- A `.gip` is one `page` block, without `FileVersion`.

Every object (`page`, `clip`, `group`, `panel`, `text`, `Menu`, `DrawInstance`, `Camera`, `3DModel`, `RenderCallback`)
holds four containers after its properties, in this order, present even when empty: `SingleKeyframes` (its animation),
`objects` (its children), `instances` (`MenuEntry` under a `Menu`, `Instance` under a `DrawInstance`), and, for `page`,
`clip` and `Menu` only, `timeevents`. A `MenuEntry` has `timeevents` alone.

## Blocks and properties

Counts over the 47 files. The ten object kinds share 14 properties, not repeated below: `Name`, `OnGUIEventFunc`,
`HorizontalAlign`, `VerticalAlign`, `Visible`, `HorizontalAnchor`, `Language`, `Platforms`, `MultiplyColByParent`,
`Position`, `Rotation`, `Scale`, `Colour`, `RenderOrder`. The seven timeline events share 10: `Name`, `GlobalEvent`,
`Frame`, `TriggerDirection`, `TriggerEvent`, `TriggerEventName`, `VisibleObjectsOnly`, `ParentObjectsOnly`, `ToMe`,
`NoSend`. A count in brackets is given when a property does not appear once per block.

| Block | Count | Files | Own properties |
| --- | --- | --- | --- |
| `gui` | 7 | 7 | - |
| `ProjectProperties` | 6 | 6 | `Japanese`, `Korean`, `English`, `American`, `German`, `French`, `Spanish`, `Italian`, `Dutch`, `Portugese`, `Danish`, `Norwegian`, `Swedish`, `Finnish`, `Greek`, `Czech`, `Polish`, `Russian`, `Brazilian`, `Chinese`, `Hungarian`, `X360`, `Ps3`, `Ps2`, `Wii`, `Psp`, `Pc`, `ExporterType`, `ParticleTexture`, `ParticleTypeFile`, `TranslationCSVFile`, `LibraryFile` |
| `DefaultLight` | 6 | 6 | `AmbientColour`, `DirectionalColour1`, `Direction1`, `DirectionalColour2`, `Direction2`, `DirectionalColour3`, `Direction3` |
| `Assets`, `Bitmaps`, `Fonts`, `Scenes` | 6 each | 6 | - (`Scenes` is always empty) |
| `bitmap` | 9 | 4 | `Name`, `EditorOnly`, `ForExport`, `AnimateMtlsWhenPaused`, `FullPath`, `Language`, `Platforms`, `NoZComp`, `DrawOnTop` |
| `font` | 11 | 6 | `Name`, `EditorOnly`, `ForExport`, `AnimateMtlsWhenPaused`, `FullPath`, `Language`, `Platforms`, `DefaultFont` |
| `PageCollections` | 6 | 6 | - |
| `collection` | 6 | 6 | `Name`, `OnGUIEventFunc` |
| `Pages` | 6 | 6 | `#include` (34) |
| `LibraryPages` | 1 | 1 | `#include` (2) |
| `page` | 40 | 40 | `FPS`, `InitialPlayState`, `InitialPlayMode`, `FinishFrame`, `NoPlayOnAppPause`, `PlayWhenGetsInputFocus`, `CacheVerts`, `Layer`, `DefaultLayerPage`, `UseBackgroundCol`, `InputFocus`, `NextScreen`, `RenderInGame`, `WrapFrameTime` (2) |
| `clip` | 98 | 22 | `FPS`, `InitialPlayState`, `InitialPlayMode`, `FinishFrame`, `NoPlayOnAppPause`, `PlayWhenGetsInputFocus`, `CacheVerts`, `WrapFrameTime` (38) |
| `group` | 15 | 10 | - |
| `panel` | 89 | 22 | `topLeftUV`, `bottomRightUV`, `IndividualCornerColours`, `TopLeftColour`, `TopRightColour`, `BottomLeftColour`, `BottomRightColour`, `Bitmap`, `UseRenderToTexture`, `RenderToTextureViewport`, `UseAlphaMask` |
| `text` | 74 | 21 | `Text`, `Font`, `SmartTextMaxLines`, `SmartTextMaxWidth` |
| `Menu` | 23 | 18 | `DefaultEntry`, `EntryOffset`, `NumEntriesPerLine`, `ScrollClip`, `PlayOnlyWithFocus`, `AllowMultiPlayerInput`, `ScrollAfterNumEntries`, `HorizWrapMenu`, `RadialMenu`, `RadialMenuRadius`, `DynamicMenu`, `DynamicMenuLiveUpdate`, `NumDynamicTestEntries`, `NumDynamicEntriesVisibleBeforeSelection`, `NumDynamicEntriesVisibleAfterSelection`, `GetDynamicEntryCountFunc`, `GetDynamicEntryFunc`, `ClipEnabled`, `ClipMinY`, `ClipMaxY`, `PlayBackSound` |
| `MenuEntry` | 70 | 18 | `Name`, `Clip`, `NextScreen`, `PlayMode`, `EntryOffset`, `LeftRightDataChange`, `UpDownDataChange`, `Disabled`, `Language`, `Platforms`, `String`, `Placeable`, `Bitmap` (140), `PlaySelectSound` |
| `DrawInstance` | 6 | 3 | `CopyInstance` |
| `Instance` | 6 | 3 | `Name`, `Clip` |
| `Camera` | 1 | 1 | `FOV`, `OrthoWidth`, `Aspect`, `UseGameApect`, `NearClip`, `FarClip`, `SetGameCamera`, `SetAsMainCamera`, `LookAtSpline` |
| `3DModel` | 1 | 1 | `Placeable`, `CameraUsePlaceable`, `InSceneAnimControlClip`, `SetGameCamera`, `SetAsMainCamera`, `MultipyPosByOldCam`, `Scene`, `UseRenderToTexture`, `RenderToTextureViewport` |
| `RenderCallback` | 1 | 1 | `RenderCallback` |
| `SingleKeyframes`, `objects`, `instances` | 354 each | 46 | - |
| `KeyframeList` | 172 | 18 | `Type` |
| `Keyframes` | 172 | 18 | - |
| `SingleKeyframe` | 370 | 18 | `Frame`, `FrameValue`, `TransitionType` |
| `timeevents` | 231 | 40 | - |
| `timelinelabel` | 24 | 8 | `LabelTarget` |
| `timelinepause` | 21 | 12 | `PauseDuration` |
| `timelineplayclip` | 5 | 2 | `FocusObject`, `PlayForward`, `PlayAll`, `Force`, `NoTimelineEventCheck`, `ToFrame`, `Delay` |
| `timelinegotopage` | 3 | 3 | `PageName`, `ResetPage` |
| `timelinejump` | 3 | 1 | `JumpLabel` |
| `timelinesetplaydir` | 2 | 2 | `Forward`, `SetAll` |
| `timelineresume` | 1 | 1 | `PlayForward` |

The exe holds every block and property name above except `Assets`, `Bitmaps`, `Fonts`, `Scenes`, `ExporterType`,
`Pc`, `PlayWhenGetsInputFocus`, `WrapFrameTime` and `NumDynamicTestEntries`. It also holds four event names no file
uses: `timelinecallfunction`, `timelineplaysound`, `timelinesetinputstate`, `timelinesetvisibility`.

## What the values mean

Read from the values themselves; nothing here was checked in the running game.

- **`Language`, `Platforms`**: masks, -1 for all. The bits follow the order of `ProjectProperties`: Japanese is
  bit 0 and Hungarian bit 20; X360, Ps3, Ps2, Wii, Psp, Pc are bits 0 to 5. Checked on the fonts: `FONT_RUS` has
  `Language 131072` (bit 17, Russian), `FONT_CZE` 32768, `FONT_POL` 65536, `FONT_HUN` 1048576, and the default `FONT`
  819199, all but those four. `Options` and `Quit to Desktop` of the main menu have `Platforms 32`, Pc.
- **`Position`, `Scale`**: in the parent's frame, origin at the centre. A `panel` has no size of its own: its `Scale`
  is its size. One unit is the same length across and down: the 16:9 splash panel is 0.698 x 0.393 and a fade panel
  that must cover the screen is 1 x 1 or 2 x 2. Inferred: the screen is about 0.7 wide, and y grows upwards (the "press
  start" line sits at y -0.127, the button prompts at y -0.155, x -0.22 and 0.22). A `MenuEntry` has no `Position`: it
  is placed by its rank and the menu's `EntryOffset`, plus its own `EntryOffset` (`widgets.tsv` shows the latter).
- **`Colour`**: four bytes, alpha first, then red, green, blue. Inferred: pages meant to be opaque black are
  `255 0 0 0`, and an object whose alpha channel is animated from 0 starts at `0 ...`.
- **`Bitmap`**: the `Name` of a `bitmap` of the project, not a path. The bitmap's `FullPath` is the artist's `.tga`;
  the archive holds `<same path>_nxg.tex`, or one `<same path>_<language>_nxg.tex` per language.
- **`Text`** (of a `text`) and **`String`** (of a `MenuEntry`): a label of `stuff/text/text.csv` when one matches,
  otherwise a placeholder the exe replaces or a leftover (`TEST STATIC`, `99% complete`, `NOT FOR RELEASE: ...`). 6
  menu entries have none; 63 of the other 138 are labels. `widgets.tsv` gives the English text and which row it took:
  the `PC` row of the label, else the `All` row, else the first. `[[cross]]`, `[[L1]]` are button pictures.
- **`Clip`** of a `MenuEntry` or an `Instance`: the name of a `clip` to draw in its place, looked for in the pages
  of the project and of the library. 61 of the 70 menu entries use a clip of the library's `MenuPage`
  (`MenuStaticExpander` 39, `MenuStaticValue` 17). `widgets.tsv`, column `clip_in`, names the pages that hold one;
  two entries of the hidden `MenuOptions_old` name clips no page holds (`MenuSlider`, `MenuSlider10`).
- **`KeyframeList` `Type`**: the animated channel. 0, 1, 2: position x, y, z. 3, 4, 5: scale x, y, z. 13, 14, 15,
  16: red, green, blue, alpha. Inferred from the values against the object's own `Position`, `Scale` and `Colour`.
  6 to 12 never appear (rotation and visibility, presumably: not known). `TransitionType` is `Interpolate` or `Sine`.
- **`OnGUIEventFunc`, `GetDynamicEntryCountFunc`, `GetDynamicEntryFunc`, `RenderCallback`**: names of functions of
  the exe. 30 different names; the exe holds 13 of them (`functions.tsv`), each referred to by its code.
  The 17 others (`OnGUIEventMainMenu`, `OnAPIMenuEvent`, `OnGUIEventOptionsMenu`, the network ones...) are in no
  exe text and no script: those pages are driven another way, by a handler class per page (`APIPage_MainMenuScreen`,
  `APIPage_Options`...), or not at all.
- **`Layer`**: 0 to 4. Fades and messages are on 0, menus on 1, the save icon on 2, the button prompts on 3, the
  two settings pages on 4. What the number orders is not known.
- **`ExporterType "harry_potter"`**, `POTTER_legal_english`, `INDY2TITLE`: the files come from earlier TT Games
  titles and were not all cleaned.

## Projects

| File | The exe's code names it | Pages | Text table | Notes |
| --- | --- | --- | --- | --- |
| `framework-data/gui/apimenu.gix` | yes (`0x673a63`) | 18 | `stuff\text\text.csv` | the front-end menus |
| `framework-data/gui/gameframework.gix` | yes (`0x673745`) | 10 | `stuff\text\text.csv` | fades, messages, settings |
| `framework-data/gui/languageselect.gix` | yes (`0x6626ac`) | 1 | `..\..\stuff\text\TRC.csv` | 11 of 21 languages on |
| `framework-data/gui/splash.gix` | yes (`0x664b2e`) | 1 | none | the start-up screens |
| `framework-data/gui/library.gil` | yes (`0x5ba3ca`) | 2 | - | the clips the other pages instance |
| `gui/frontend.gix` | no | 1 | `stuff\text\text.csv` | |
| `gui/legal.gix` | no | 3 | `stuff\text\TRC.csv` | |
| `gui\boot.gix` | yes (`0x66238f`) | - | - | not in the archives |

`TRC.csv` is not in the archives. Four page files are included by no project: `apimenupages/apimenupage_new.gip`,
`apimenupages/saveslotsclip_skinned.gip`, `apimenupages/saveslotspage_skinned.gip` and
`gameframeworkpages/saveslotspage.gip`. 20 assets are declared: 9 bitmaps and 11 fonts, every font under the name
`FONT` (`gameframework.gix` declares five, one per group of languages). Four are not in the archives: the bitmap
`POTTER_legal_english` and the fonts `FONT_CZE.QFN`, `FONT_HUN.UFN`, `FONT_POL.UFN`; the archives have two text fonts,
`font` and `font_rus` (`docs/fonts.md`). Three bitmaps used by `saveslotsclip_skinned.gip` (`selected`, `deselected`,
`save_photo`) are declared by no project but are in `framework-data/gui/textures/save/`. The extracted pictures are in
`extracted/textures/<archive path>.png`.

## Scripts

Five files in `framework-data/gui/script/`, 9 functions (`scripts.tsv`): a scrolling menu
(`frameworkglobal.lua`), a server list (`serverlist.lua`, `servermenu.lua`), an error message
(`errormessage.lua`) and test data for the editor (`editoronly.lua`, whose first line says "Temporary functions for
testing in GWiz - not loaded by the game"; GWiz is, from that line, the name of the page editor). No page names any of
the 9 functions, the exe holds none of their names and no `.lua` file name, and of the 24 functions they call without
defining them the exe holds one name (`ResetMe`). As far as the files tell, the game does not run them.

## Which screen each page drives

How each line was established:

- **looked up**: the exe's code refers to the page's name (address given), so the game asks for that page.
- **named**: the exe holds the name only next to a class, or not in code.
- **not named**: the name is nowhere in the exe.
- The screen is then read from the page's own texts, textures and object names. No page was watched in the running
  game for this document: a "looked up" page is one the game can show, not one a player is sure to reach.

### `apimenu.gix`: the front end

| Page | In the exe | What the file holds | Screen |
| --- | --- | --- | --- |
| `PressStartScreen` | looked up (`0x6678aa`), class `APIPage_PressStartScreen` | one flashing menu line, `PRESS_START_TITLES` ("Press any key / button to start" on PC) | the title screen's start prompt. Inferred from the text |
| `MainMenuScreen` | looked up (`0x672ea5`), class `APIPage_MainMenuScreen` | menu `MainMenu`, 9 lines: New Game, Free Play, Load Game, Select Level, Show Game Controls, network game, View Trailer, Options (Pc), Quit to Desktop (Pc) | the main menu. The mod finds a page of this class shown there and only there (`src/title.h`). Which of the 9 lines the exe leaves visible is not in the file |
| `StoryFreeplayPage` | looked up (`0x672fcd`), class `APIPage_StoryFreeplayScreen` | menu of two lines: Story, Free Play | a story / free play choice of the front end. When it is shown is not known |
| `LevelSelectPage` | looked up (`0x672faa`), class `APIPage_LevelSelect` | a menu filled by the exe (`GetLevelSelectEntryCount`, `GetLevelSelectEntries`, both in the exe) | a list of levels behind "Select Level". Whether a player can reach it is not known |
| `TrailerPage` | looked up (`0x672f87`), class `APIPage_Trailers` | two lines, `INDY2TITLE` and `UNIVERSE_TITLE`, labels the text table lacks | a trailers menu left from another game. Not known whether reachable |
| `OptionsMenu` | looked up (`0x660999`, `0x5ba1f7`), class `APIPage_Options` | menu `MenuOptions`: Music, Audio Volume, and on Pc Control Setup, Video Settings, Effects Settings; a hidden older menu `MenuOptions_old` | the Options menu of the front end. Inferred |
| `NetworkMenuScreen` | looked up (`0x672ee9`), class `APIPage_NetworkMenuScreen` | Quick Match, Custom Match, View Game Invitations, View Xbox LIVE Party, leaderboards | the consoles' online menu. Not known whether the PC game can show it |
| `LeaderboardPage` | looked up (`0x672f5e`), class `APILeaderboardPage` | a scrolling table: rank, gamertag, score; goes back to `NetworkMenuScreen` | an online leaderboard. Same doubt |
| `ServerList` | not named; its 3 functions are not in the exe | a scrolling list of online games | none, as far as the names tell |
| `SaveSlotsPage` | looked up (`0x672e65`, `0x65ff6b`), class `APISaveSlotsPage`, 3 functions in the exe | a title, a menu of slots filled by the exe (`OnSaveSlotsMenu...`), a second menu "Continue without Saving" | the save slot list (New Game, Load Game). Inferred |
| `SaveSlotsClip` | not named; `SlotTitleText`, `SlotProgressText`, `SlotDateText` are looked up | one slot line: title, "99% complete", date | not a screen: the line `SaveSlotsPage` repeats |
| `AnimatingSaveLogo` | looked up (`0x666349`), class `APIPage_AnimatingSaveLogo` | the picture `stuff/icons/autosave`, shaking and fading | the autosave icon. Inferred from the texture |
| `AutosaveWarning` | looked up (`0x673035`), class `APIPage_AutosaveWarning` | the same icon, a placeholder text, an OK line | the "this game saves automatically" warning. Inferred |
| `AutosaveWarning_Wii` | not named | the same page | none on PC, as far as the names tell |
| `APIMenuPage` | looked up (`0x672e2e`), class `APIMenuPage` | a full-screen text and three menus: `TriMenu` (three lines), `YesNoMenu`, `OKMenu` | the question box of the front end. Inferred: the exe has many classes with no page of their own (`APIPage_ConfirmSlot`, `_NoSaves`, `_RetrySave`, `_QuitToWindows`, `_NeedDevice`...), and this page fits them all. Not checked |
| `APIMenuFadePage` | looked up (`0x672f3b`), class `APIMenuFadePageHandler` | one panel, alpha 80 to 0 | the dimming behind the front-end menus. Inferred |
| `PromptsPage` | looked up (`0x672ff6`), class `APIMenuPromptsPageHandler` | four instances of the library's prompts: cancel, select, other, adjust | the button prompts at the bottom of the menus ("Back", "Select"). Inferred |
| `APIMenuComposite` | not named | a camera and an empty clip that fades | not known |
| `APIMenuPage_New` | not named, in no project | an empty page | none |
| `SaveSlotsPage_Skinned`, `SaveSlotsClip_Skinned` | not named, in no project | save slots as pictures (`selected`, `deselected`, `save_photo`) | none: an unused variant, as far as the names tell |

### `gameframework.gix`: during the game

| Page | In the exe | What the file holds | Screen |
| --- | --- | --- | --- |
| `Fades` | `FadeToBlack` looked up (`0x665302`), function `OnGUIEventFrameworkFade` in the exe | a black panel, and two gradient wipes (down, up) | the fades to black between screens. Inferred |
| `Message` | `PopupMessage`, `SubtitleMessage`, `PopupText` looked up (`0x673c01`, `0x673c11`, `0x66d5a8`) | a small framed box with the TT logo and a text; a wide text band named `SubtitleMessage` | a pop-up message and a text band. Which messages of the game go through it is not known |
| `BigMessage` | looked up (`0x66e3de`), function `OnGUIEventBigMessage` in the exe | a large framed box (`frame3`, `tt_logo`), a text, an OK and a Cancel prompt | a blocking message with an answer. Which ones is not known |
| `VideoSettings` | looked up (`0x660bcc`), functions `OnGUIEventVideoMenu` and `OnRenderCallbackVideoMenu` in the exe | 9 lines: Resolution, Refresh Rate, VSync, Widescreen, HiresTextures, EnhancedGraphics, Brightness, Restore Defaults, Accept; back goes to `OptionsMenu` | Video Settings. But the page a player gets from the pause menu is drawn by the exe's own line menu (see below): which of the two the front end shows is not known |
| `EffectsSettings` | looked up (`0x660ba8`), function `OnGUIEventEffectsMenu` in the exe | 7 lines: AA, Shadows, Bloom, DepthOfField, Motion Blur, Restore Defaults, Accept | Effects Settings. Same doubt |
| `ServerConnecting`, `ConnectionFailedPage`, `QuickPlayNoGames`, `QuickPlaySearching` | not named; their functions are not in the exe | one text and one prompt each ("Connecting", "Game session no longer available", "No Games Found") | none, as far as the names tell |
| `FrameworkSplashPage` | named (class `FrameworkSplashPage`) | a panel and a placeholder text | not known; `FrameworkSplashPage2` has the same objects and is the one looked up |
| `SaveSlotsPage` (`gameframeworkpages/`) | in no project | an older save slot page with "Choose Storage Device" | none: `apimenu.gix` includes the other `SaveSlotsPage` |

### The others

| Page | In the exe | What the file holds | Screen |
| --- | --- | --- | --- |
| `LanguageSelect` (`languageselect.gix`) | looked up (`0x662742`), menu `LSMenu` (`0x6626fe`), 2 of its 3 functions in the exe, class `FrameworkLanguageSelect` | a menu filled by the exe | a language choice. When the PC game shows it is not known |
| `FrameworkSplashPage2` (`splash.gix`) | looked up (`0x668a8a`); `SplashPanel`, `SplashText`, `SplashScaleGroup` looked up | a black background, a 16:9 panel without picture, a text | the start-up screens (legal text, logos). Inferred: the exe names `gui\legal\PIRATES_legal_<language>` itself and the page declares no picture |
| `MenuPage` (`library.gil`) | looked up (`0x65e8cd`) | 12 clips: a static line, a flashing one, a line with a value, a scrolling list, a slider, a line with a 3D model | not a screen: the lines the menus are made of |
| `PromptPage` (`library.gil`) | not named | 6 clips: "Back", "Select", both, "Adjust", a free text, "Continue" | not a screen: the button prompts |
| `SplashScreen` (`gui/frontend.gix`) | project not named; class `APIPage_DemoSplashScreen`, and the exe names `gui\Textures\DemoSplashStartup_%s.tga` | the picture `DemoSplashStartup` (one per language in the archives) and a "Continue" prompt | the start screen of the demo. Not known whether the full game shows it |
| `Legal`, `ESRB`, `Nunchuk` (`gui/legal.gix`) | project not named; `Legal` and `Nunchuk` not named, `ESRB` is in the exe but away from the interface code (`0x520edf`) | a legal picture of LEGO Harry Potter that the archives lack, a rating logo without picture, a "connect the Nunchuk" text | none, as far as the names tell |

## Screens with no page

No page was found for these. For the first group the mod's hooks show that the exe draws them itself, line by line,
through its own table of pages `{number, open, draw, input}` (`docs/memory/symbols.tsv`: `menu.video_page`,
`menu.pause_page`, `menu.add_line`). For the second group only the absence is established: no page, text or object
name of the 47 files matches them, and the exe has a class of that name.

- Drawn by the exe (hooked by the mod): the pause menu (`src/photo.h` adds a line to it), the Video Settings page
  opened from it (number 1000, `src/gameconfig.h` hides four of its rows), the Effects Settings page (number 1001,
  `src/menu.h` replaces its drawing and input), the players' panels of the HUD (`hud.draw`), the hints
  (`hint.alpha`), the texts of the 3D boards (`ui.text_frame`).
- No page found: the character grid and its wheel (`LegoMenuCharacterGrids`, `CharacterMenu`), the compass
  (`CompassMenu`), the character customiser (`CustomiserMenu`), the level and cutscene boards of the hub
  (`HubCPLevelMenuItem`, `HubCPCutsceneMenuItem`, `LevelSelectMap`), the status screen (it has scenes in
  `stuff/status_screen/`), the shop, the loading screen, the stud counter and the rest of the HUD.

## Checked, and not

- The 47 files parse with no line left over, and each one written back from the parsed blocks equals its file.
  `properties.tsv` holds every property; the block and property counts above come from `survey.tsv`.
- Exe references come from `python tools/re/exe.py strings`, on a memory image of the Steam version.
- Not checked in the running game: the units and the direction of y, the order of the colour bytes, the keyframe
  channels, what `Layer` orders, and every "Screen" cell above. Watching the page shown (`menus`, `0xf67788`) while
  walking through the menus would settle the front-end ones.
- Not known: what the exe does with the 17 function names it does not hold, how the pages reach the screen for
  languages whose font the projects do not declare, and where `boot.gix` and `TRC.csv` went.
- `framework-data/gui/gameframework.led` and `gameframework_anim.led` are binary files of another format (the level
  editor's), not read here. `framework-data/gui/test.txt` holds the three letters `asd`.
