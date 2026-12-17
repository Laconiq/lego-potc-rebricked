# Nexus Mods page

Draft of the page on https://www.nexusmods.com/games/legopiratesofthecaribbean. The content follows `CHANGELOG.md`: check
it against the patch notes before every release. Nothing from "In progress" goes here.

- **Name**: LEGO POTC Rebricked - Graphics Remaster
- **Category**: Miscellaneous
- **Draft**: mod 10, https://www.nexusmods.com/games/legopiratesofthecaribbean/mods/10/edit/general (unpublished)
- **Version**: the one on `main` (`src/version.h`)
- **Tags**: AI-Generated Content, AI Media, Overhaul, Lighting, Visual Effects/Particles, Textures, User Interface, Quality of Life,
  Bug Fixes. Declaring the use of AI is mandatory (https://help.nexusmods.com/article/180-ai-policy-changes-2026).
- **Images**: one set for the README, the release notes and this page, in `media/`: one file per scene of
  `release/scenes.json`, made again at each release (`tools/media.py take`, then `publish`). The description shows them from
  the repository, at the commit that last changed them. The page's gallery holds a copy, to replace by hand: .jpg, .png or
  .gif, 8 MB at most, 1920x1080 recommended, banner 1300x372.
- **Description**: exhaustive, one line for every entry of `CHANGELOG.md` up to the version online. "Experimental" marks the
  controller support still listed under "In progress", announced at Bastien's request.

## Summary (350 characters at most)

A graphics remaster of the PC game: new lighting and shadows, clear water, wide screens up to 32:9 and an optional HD texture pack. Settings in the game's own menu, in its 13 languages. No game file modified.

## Description

**LEGO POTC Rebricked** is a graphics remaster of LEGO Pirates of the Caribbean on PC: new lighting, shadows and water, an
optional HD texture pack, wide screens up to 32:9, and a long list of comforts. No game file is modified, and every effect
has its setting in the game's own menu (Pause, Options, effects settings).

![Jack's Island: clear water, HD seabeds and vegetation](../media/water.jpg)

*Jack's Island: clear water, HD seabeds and vegetation.*


### HD minifigures and new printing (HD texture pack)
![Will's shirt now continues onto his hips and legs](../media/printing-will.jpg)

*Will's shirt now continues onto his hips and legs.*

![Gibbs' jacket and Will's shirt, in Upriver](../media/printing-crew.jpg)

*Gibbs' jacket and Will's shirt, in Upriver.*

![The soldiers' uniforms now continue onto their legs, in Dutchman Escape](../media/printing-navy.jpg)

*The soldiers' uniforms now continue onto their legs, in Dutchman Escape.*

![The dog of Port Royal now has a printed coat](../media/animals.jpg)

*The dog of Port Royal now has a printed coat.*

- **New printing on 83 outfits**: jackets, shirts and uniforms now continue onto the hips and legs, which used to be plain.
- **541 drawings redone in HD**: jacket embroidery, faces, beards, belts and hat patterns, in game and in cutscenes.
- **Hats and accessories**: crossed stitches on Jack's tricorn, a buckle on Barbossa's hat, brass trim and braid rings for
  Blackbeard, shells for Davy Jones and cockades on soldiers' hats.
- **Animals**: spots on pigs and goats, feathers on chickens and parrots, scales on crocodiles and bright eyes on both
  tarantulas.

### HD objects (HD texture pack)
- **Pirate equipment**: wood grain and hoops on the rideable barrel, brass rings and an anchor on the rotating cannon, a ship
  label on Gibbs's bottle, a brass guard on Jack's cutlass and a steel barrel on Pintell's pistol.
- **47 more objects** with painted details: a compass rose on the flask and cabin tables, brass bands on the spyglass, blue
  flowers on the tea set, a carved rosette on Teague's guitar and more.
- **Jack's compass** has finer markings and four icons that match the equipment.
- **The Dead Man's Chest** has sharper ornamentation and a redrawn double keyhole.

### HD scenery (HD texture pack)
![HD vegetation in the jungle near the Fountain of Youth](../media/vegetation.jpg)

*HD vegetation in the jungle near the Fountain of Youth.*

![Stone, ground and sunlight in Port Royal](../media/scenery.jpg)

*Stone, ground and sunlight in Port Royal.*

- **Scenery**: 76 surfaces at twice the resolution, relief included. Wood grain, stone joints and ground stay sharp up close.
- **Skies**: 61 skies with finer clouds and gradients, in panoramas up to 4,096 pixels wide. Sunlit clouds have cooler
  undersides, storm clouds darker bases, and the horizon glows warmer at sunset.
- **Vegetation**: 30 sharper textures for palm fronds, tropical leaves, shrubs and grass. A breeze bends their tips.
- **Large jungle leaves**, at the Fountain of Youth and on Isla Cruces: sharper, and they sway in the breeze too.
- **Plants part around characters**: grass and leaves bend away from anyone walking through them, then spring back. How far
  they bend is adjustable.
- **Seabeds**: fine grain and ripples in wet sand, sharper seaweed, pebbles and rocks through clear water.
- **Sails**: woven threads, stitched panels and frayed edges, with their original markings and tears.
- **Ship timbers**: finer grain on decks, hulls and masts, worn edges and faint salt marks.
- **Wind**: torn cloth and loose lines move in Shipwreck Cove, Dutchman Escape and the Maelstrom. Adjustable, down to zero.
- **Backlit leaves and sails**: warm sunlight passes through them, adjustable with the Translucency setting.

### Light and shadows
![The lantern of the forge warms the wall and the beam next to it](../media/lantern.jpg)

*The lantern of the forge warms the wall and the beam next to it.*

![Low mist and reworked water on the Singapore waterfront](../media/mist.jpg)

*Low mist and reworked water on the Singapore waterfront.*

- **Shadows 4 times finer**: 4096 pixels per side for each shadow area, against 1024 originally.
- **Natural shadow edges**: sharp near the object, softer further away.
- **Contact shadows** for the small details the game's shadows miss.
- **Ambient occlusion**: crevices and corners darken, objects sit better in the scenery.
- **Reworked sunlight**: more realistic reflections, skylight from above and warm bounce light from below.
- **Sun and moon rays** between trees and through gaps in the rigging, with a warm glow over the sea at dawn and dusk.
  Adjustable intensity.
- **Lantern light** that flickers around each flame and warms nearby walls, floors and characters.
- **Moving shadows by lantern light**: a minifigure passing in front of a flame casts a shadow that sways with it.
- **Life in the air**: dust in the light of the Port Royal forge, pollen, insects and falling leaves in the jungle, fireflies
  in the marsh, embers that fade to ash above the fires at Port Royal.
- **Glossy LEGO plastic**: characters reflect the sky like real minifigures.
- **Metal reflections**: shiny metal and spinning studs pick up the colors of their surroundings. Gold and silver studs keep
  their distinct colors at a distance.
- **Low mist** over the swamp in Upriver, the Singapore waterfront and the jungle near the Fountain of Youth.
- **Reworked bloom**: a soft halo around flames, glowing objects and sun reflections, without blurring nearby details.

### Water
![Transparency by depth and light patterns on Isla Cruces](../media/shore.jpg)

*Transparency by depth and light patterns on Isla Cruces.*

![Underwater in the harbor: the pier and its nets stay visible through the water](../media/underwater.jpg)

*Underwater in the harbor: the pier and its nets stay visible through the water.*

![Dark water and moonlight in Shipwreck Cove](../media/night-water.jpg)

*Dark water and moonlight in Shipwreck Cove.*

![Open sea: the path of sunlight on the waves, around the Black Pearl](../media/open-sea.jpg)

*Open sea: the path of sunlight on the waves, around the Black Pearl.*

- **Water reworked in every chapter**: reflections of the scenery and characters, transparency by depth, light patterns on
  the bottom, foam on the shore and around whatever breaks the surface, sun glitter.
- **Clear shallows**: fish and submerged studs are easy to spot as sunlight ripples across the seabed.
- **Waves on the beach** roll in, break into foam and draw back to reveal wet sand.
- **Underwater views**: when the camera dips below the surface, a ripple passes across the view and bubbles rise from the
  swimmer. Shafts of light and moving reflections play across the seabed, and distant scenery fades into the blue. Studs keep
  their color.
- **Open sea** around ships: more detailed waves, foam on the crests, a path of sunlight or moonlight. The waves light up
  toward the sun or the moon, and the sea keeps its look after several levels in a row.
- **The sea of the port from the bell tower** ripples and catches the light of the sky out to the horizon, by day and by
  moonlight.
- **Floating leaves** on the pond in Upriver and the canals of Singapore. The pond is a single dark water from bank to bank.
- **Water that matches each place**: turquoise in the sun, dark at night, in caves and in swamps.
- **Wet surfaces** darken and shine just above the waterline and on rain-soaked decks.

### Fire, smoke and splashes
- **HD flames, smoke and splashes** (HD texture pack): sharper flame outlines, detailed smoke wisps and water droplets.
- **Contact with the scenery**: smoke and flames fade out gradually where they meet surfaces.
- **Lit smoke**: it takes the sun's tint and darkens in the shade.
- **Explosions**: small orange embers break away from large bursts.

### Image
![New color grading in the harbor](../media/harbor.jpg)

*New color grading in the harbor.*

![The bay and the sky, from the harbor tower](../media/bay.jpg)

*The bay and the sky, from the harbor tower.*

- **Higher internal resolution**: 150% of the screen by default, from 100 to 200%, then scaled down. At 2560x1440, the game
  is rendered in 4K.
- **Detailed models at any distance**: characters, what they carry and some scenery objects keep their full model, with
  rounder hands, hats and hair. The original game switches to simpler models a few steps from the camera, even for your own
  character.
- **HDR rendering**: highlights keep their detail and hue instead of blowing out to white.
- **New color grading**: filmic contrast, more readable shadows, softened oversaturated colors. Moving
  characters and scenery keep the same colors as the rest of the shot, including during cutscenes.
- **Smoothed edges** and a slight sharpness boost.
- **Cleaner gradients**: less color banding in skies and dark scenes.
- **Sharp textures at an angle**: 16x anisotropic filtering, always on.

### Wide screens and windows
![The same view in 16:9 and in 21:9](../media/wide.jpg)

*The same view in 16:9 and in 21:9.*

- **Wide screens up to 32:9**: the image opens up on the sides instead of being stretched. The HUD and the menus keep their
  proportions and stay grouped in the center.
- **Full-width cutscenes**, without cropping the top and bottom. A setting puts them back in 16:9 with black bars.
- **Menu text keeps its shape** on every screen, from 4:3 to 32:9.
- **Windowed mode**: resize the window freely, even when paused. Its size is remembered, and a setting locks it to 16:9, 21:9
  or 32:9.
- **Borderless window**: the whole screen at full resolution, and other windows come to the front instantly.

### Interface
![The HUD: smaller, closer to the edges, redrawn in HD](../media/hud.jpg)

*The HUD: smaller, closer to the edges, redrawn in HD.*

- **HD interface** (HD texture pack): game logo, portraits, hearts, studs, compass, menus, buttons, fonts, loading artwork,
  chapter select and progress screens, at 4 times the definition.
- **Less intrusive HUD**: 20% smaller and closer to the edges. Size from 60 to 120%.
- **Fainter or hidden HUD, if you like**: opacity from 30 to 100%, or shown only when health, studs or the character change.
  On wide screens, it can move to the edges of the image.
- **Player 2's invitation stays discreet**: in single player, "Press F2" and the grayed-out portrait fade after 8 seconds.
  Joining is still possible at any time, and a setting keeps them on screen.
- **Version on the main menu** and a proper window title.

### Cutscenes and startup
- **Skip any cutscene, even the first time**: press a button, then confirm with the one shown on screen. The original game only
  allowed this for cutscenes already seen. Without a press, they play in full.
- **Skip the startup logos** with a key or button, or turn them off entirely.

### Controllers
- **DualSense light bar**: blue for player 1, green for player 2, like the portrait rings, and red when only one heart is
  left, over USB and Bluetooth. The controller gets its usual light back when you leave the game, and a setting turns the
  effect off.
- **DualSense, Xbox One and Xbox Series controllers** (experimental): the game reads them directly, even when plugged in
  during play.
- **PlayStation and Xbox button prompts** (experimental): HD icons and control guides for the controller in use, chosen
  automatically or by hand. Please report anything wrong with your controller.

### Settings
- **Everything in the game's menu**: shadows, water, colors, sharpness, wind, HUD and more, each on its own line. Most changes
  show at once, even behind the pause menu. The few that need a restart say so.
- **Graphics presets**: Performance, Balanced, Quality (default) and Ultra.
- **Every language of the game**: the settings page follows the game's 13 languages and their regional variants.
- **Frame rate limit and counter**: 60, 120 or 144 frames per second, without changing the speed of the game.
- **Simpler original menus**: the 2011 graphics options that the remaster replaces are gone and set to the right value. Video
  settings show the real refresh rate. Uninstalling brings the old settings back.

### Comfort and safety
- **A camera that stays still, if you like**: the original camera floats at all times, like a handheld camera, and starts
  looking around by itself after 10 seconds without playing. The Camera sway setting turns both off.
- **No more 2-second freezes** when a controller, a USB key or a headset is plugged in or unplugged: a bug of the original
  game, fixed.
- **The game no longer locks Windows**: the Windows key, Win + Shift + S and other shortcuts work in the middle of a game,
  and the mouse leaves the window freely.
- **Save copied at each launch** when it has changed. The last 10 copies are kept, adjustable from 0 to 50.
- **No game file modified**: uninstall from Windows' installed apps or, with the zip, by deleting `d3d9.dll` and the
  `remaster/` folder.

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
- In split screen at the harbor, a diagonal split can leave streaks behind moving objects and black areas in both views.
- The original game's random crashes are not fixed yet.
- Saves are never modified, by the mod or by uninstalling it.

### Use of AI
This mod is made with AI tools. Its code is written with AI assistants (Claude, ChatGPT), directed and tested in game by
the author. Most HD textures are the game's own, enlarged with Real-ESRGAN (realesrgan-x4plus and realesrgan-x4plus-anime
models), then reworked by scripts. The details painted on animals, hats and objects are new artwork made with AI tools.

### Credits
Includes code adapted from [LEGO Games Freeze Fix](https://www.nexusmods.com/legopiratesofthecaribbean/mods/9) by pooka-v1 (MIT).
Full list in `Rebricked-CREDITS.txt`. Unofficial fan mod, not endorsed by the LEGO Group, Disney or TT Games.

Source code: https://github.com/Laconiq/lego-potc-rebricked

## Updating with each release

Publishing the GitHub release sends the three files, their version and the changelog (`.github/workflows/nexus.yml`, through
the beta action https://github.com/Nexus-Mods/upload-action). The API covers neither the description nor the images nor the
video (YouTube link): update them here, then the `release` skill copies them to the page in Chrome.
