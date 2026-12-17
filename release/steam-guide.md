# Steam guide

Category "Modding or Configuration". Model: https://steamcommunity.com/sharedfiles/filedetails/?id=3839257126.
Before publishing: check Steam's rules on external links (Steam's leaving-site warning, forbidden links).

## Title

LEGO POTC Rebricked: a graphics remaster of LEGO Pirates of the Caribbean (install and settings)

## Short description

Lighting, water, widescreen and HD textures, without modifying the game files. Installed in two minutes.

## Sections

### What the mod does
Image at a higher resolution and in HDR, rebuilt shadows and sunlight, rebuilt water, underwater views, widescreen up to
32:9, HD interface and textures, plants that part around characters. Before / after captures.

### Installing
1. Download the installer or the zip (links: Nexus Mods, GitHub).
2. Installer: it finds the game by itself; tick the HD texture pack or not.
3. Zip: right-click the game in the library, Manage, Browse local files, then extract the zip into that folder
   (`d3d9.dll` next to `LEGOPirates.exe`). The HD pack is extracted to the same place.

### Checking that it works
On the main menu, "Rebricked" and its version number show at the bottom. Settings are in Pause, Options, Effects settings.

### Updating
Run the new installer, or extract the new zip over the old one. Your settings are kept.

### Uninstalling
Windows Settings, Installed apps, "LEGO POTC Rebricked". With the zip: delete `d3d9.dll`, the `remaster` folder and
`Rebricked-README.txt`. Saves are never touched.

### ReShade and other mods
Only one `d3d9.dll` can be in the game folder. Move ReShade aside to use Rebricked.

### Steam Deck and Linux
Untested. Launch option: `WINEDLLOVERRIDES="d3d9=n,b" %command%`.
