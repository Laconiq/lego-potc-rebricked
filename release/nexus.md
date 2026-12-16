# Nexus Mods page

Draft of the page on https://www.nexusmods.com/games/legopiratesofthecaribbean. The content follows `CHANGELOG.md`: check
it against the patch notes before every release.

## Summary (one line)

A graphics remaster of the PC game: rebuilt lighting and shadows, rebuilt water, widescreen up to 32:9, HD interface and textures.

## Description

**LEGO POTC Rebricked** refreshes LEGO Pirates of the Caribbean on PC without touching a single game file.

**What changes**
- Image rendered at a higher resolution and in HDR, new color grading, smoothed edges.
- Shadows 4 times sharper, ambient occlusion, rebuilt sunlight and glossy LEGO plastic.
- Water rebuilt in every chapter, open sea with waves and foam.
- Widescreen up to 32:9, resizable windowed mode.
- HD interface, minifigures, skies and scenery (optional texture pack).
- Xbox Series and DualSense controllers recognized, with their button icons.
- Settings inside the game menu: Pause, Options, Effects settings.

**Files**
- *Rebricked (installer)*: finds the game in Steam, HD pack as an option, uninstalls from Windows.
- *Rebricked (zip)*: the same mod, to extract into the game folder.
- *HD texture pack (zip)*: optional, to extract to the same place.

**Installing with the zip**: in Steam, right-click the game, Manage, Browse local files. Extract the zip into that
folder: `d3d9.dll` must sit next to `LEGOPirates.exe`. `Rebricked-README.txt` explains updating and uninstalling.

**Important: ReShade and other d3d9.dll mods.** Rebricked installs as `d3d9.dll`, like ReShade: only one of them can
take that place. Move the other one aside before installing. The installer refuses to overwrite a `d3d9.dll` that is
not its own.

**Steam Deck and Linux (untested)**: launch option `WINEDLLOVERRIDES="d3d9=n,b" %command%`.

**Saves**: never modified by the mod or by uninstalling it. A dated copy is made at every launch.

Steam version of the game only. Source code: https://github.com/Laconiq/lego-potc-rebricked
