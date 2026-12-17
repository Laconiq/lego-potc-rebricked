# Nexus Mods page

Draft of the page on https://www.nexusmods.com/games/legopiratesofthecaribbean. The content follows `CHANGELOG.md`: check
it against the patch notes before every release. Nothing from "In progress" goes here.

- **Name**: LEGO POTC Rebricked - Graphics Remaster
- **Category**: Miscellaneous
- **Draft**: mod 10, https://www.nexusmods.com/games/legopiratesofthecaribbean/mods/10/edit/general (unpublished)
- **Version**: the one on `main` (`src/version.h`)
- **Tags**: AI-Generated Content, AI Media, Overhaul, Lighting, Visual Effects/Particles, Textures, User Interface, Quality of Life,
  Bug Fixes. Declaring the use of AI is mandatory (https://help.nexusmods.com/article/180-ai-policy-changes-2026).
- **Images**: .jpg, .png or .gif, 8 MB at most, 1920x1080 recommended, banner 1300x372. "Add comparison" makes an
  interactive before / after from two separate captures.

## Summary (350 characters at most)

A graphics remaster of the PC game: new lighting and shadows, clear water, wide screens up to 32:9 and an optional HD texture pack. Settings in the game's own menu, in its 13 languages. No game file modified.

## Description

**LEGO POTC Rebricked** refreshes LEGO Pirates of the Caribbean on PC without touching a single game file. Every effect
has its setting in the game: Pause, Options, effects settings.

### Image
- Rendered at 150% of the screen resolution by default, adjustable from 100 to 200%, then scaled down.
- HDR rendering, filmic colors, smoothed edges, less color banding, sharp textures at an angle.

### Light and shadows
- Shadows 4 times finer, sharp near the object and softer further away, with contact shadows for small details.
- Ambient occlusion, reworked sunlight, sun rays between trees and rigging.
- Lanterns that flicker and warm the walls, floors and characters around them.
- Glossy LEGO plastic, and metal that picks up the colors of its surroundings.
- Low mist in Upriver, on the Singapore waterfront and in the jungle near the Fountain of Youth.

### Water
- Reflections, transparency by depth, light patterns on the bottom and foam on the shore, in every chapter.
- Open sea with detailed waves, foam on the crests and a path of sunlight or moonlight.
- Surfaces that darken and shine just above the waterline and on rain-soaked decks.

### Fire and smoke
- Smoke takes the sun's tint, darkens in the shade and fades out where it meets the scenery.
- Small embers break away from large explosions.

### HD texture pack (optional)
- Minifigures, scenery, 61 skies, seabeds, sails, ship timbers, flames, smoke and the whole interface.
- New printing on 83 outfits: jackets, shirts and uniforms continue onto the hips and legs.
- Vegetation and loose sails that move in the wind, with adjustable strength, and sunlight through leaves and cloth.

### Wide screens and windows
- Up to 32:9, cutscenes included, without stretching the image or the HUD.
- Freely resizable window, or borderless window.

### Interface and comfort
- HUD 20% smaller and closer to the edges. Size from 60 to 120%, opacity from 30 to 100%, can hide itself.
- Skip any cutscene, even the first time, and the startup logos.
- Graphics presets: Performance, Balanced, Quality and Ultra. Frame rate limit and counter.
- A dated copy of the save at launch whenever it has changed.
- DualSense light bar in the player's color.
- No more 2-second freeze when a device is plugged in or unplugged.

### Files
- *Rebricked (installer)*: finds the game in Steam, HD pack as an option, uninstalls from Windows.
- *Rebricked (zip)*: the same mod, to extract into the game folder.
- *HD texture pack (zip)*: optional, to extract to the same place.

### Installing with the zip
In Steam, right-click the game, Manage, Browse local files. Extract the zip into that folder: `d3d9.dll` must sit next to
`LEGOPirates.exe`. `Rebricked-README.txt` explains updating and uninstalling.

### ReShade and other d3d9.dll mods
Rebricked installs as `d3d9.dll`, like ReShade: only one of them can take that place. Move the other one aside before
installing. The installer refuses to overwrite a `d3d9.dll` that is not its own.

### Good to know
- Steam version of the game only.
- Steam Deck and Linux are untested. Launch option: `WINEDLLOVERRIDES="d3d9=n,b" %command%`.
- The original game's random crashes are not fixed yet.
- Saves are never modified, by the mod or by uninstalling it.

### Use of AI
This mod is made with AI tools. Its code is written with AI assistants (Claude, ChatGPT), directed and tested in game by
the author. The HD textures are the game's own, enlarged with Real-ESRGAN (realesrgan-x4plus and realesrgan-x4plus-anime
models), then reworked by scripts.

### Credits
Includes code adapted from [LEGO Games Freeze Fix](https://www.nexusmods.com/legopiratesofthecaribbean/mods/9) by pooka-v1 (MIT).
Full list in `Rebricked-CREDITS.txt`. Unofficial fan mod, not endorsed by the LEGO Group, Disney or TT Games.

Source code: https://github.com/Laconiq/lego-potc-rebricked

## Updating with each release

Publishing the GitHub release sends the three files, their version and the changelog (`.github/workflows/nexus.yml`, through
the beta action https://github.com/Nexus-Mods/upload-action). The API covers neither the description nor the images nor the
video (YouTube link): update them here, then the `release` skill copies them to the page in Chrome.
