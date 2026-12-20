# LEGO POTC Rebricked

A graphics remaster for LEGO Pirates of the Caribbean on PC: new lighting and shadows, clear water, HD textures and
wide screens. Left of the white line, the original game; right, the same moment with Rebricked.

![Jack's Island: original game on the left, Rebricked on the right](media/water.jpg)

![Port Royal: original game on the left, Rebricked on the right](media/scenery.jpg)

![Jungle near the Fountain of Youth: original game on the left, Rebricked on the right](media/vegetation.jpg)

<details>
<summary><b>More before / after images</b></summary>

![Will's shirt now continues onto his hips and legs](media/printing-will.jpg)

*Will's shirt now continues onto his hips and legs.*

![Gibbs' jacket and Will's shirt, in Upriver](media/printing-crew.jpg)

*Gibbs' jacket and Will's shirt, in Upriver.*

![The soldiers' uniforms now continue onto their legs, in Dutchman Escape](media/printing-navy.jpg)

*The soldiers' uniforms now continue onto their legs, in Dutchman Escape.*

![The dog of Port Royal now has a printed coat](media/animals.jpg)

*The dog of Port Royal now has a printed coat.*

![The lantern of the forge warms the wall and the beam next to it](media/lantern.jpg)

*The lantern of the forge warms the wall and the beam next to it.*

![Low mist and reworked water on the Singapore waterfront](media/mist.jpg)

*Low mist and reworked water on the Singapore waterfront.*

![Transparency by depth and light patterns on Isla Cruces](media/shore.jpg)

*Transparency by depth and light patterns on Isla Cruces.*

![Underwater in the harbor: the pier and its nets stay visible through the water](media/underwater.jpg)

*Underwater in the harbor: the pier and its nets stay visible through the water.*

![Dark water and moonlight in Shipwreck Cove](media/night-water.jpg)

*Dark water and moonlight in Shipwreck Cove.*

![Open sea: the path of sunlight on the waves, around the Black Pearl](media/open-sea.jpg)

*Open sea: the path of sunlight on the waves, around the Black Pearl.*

![New color grading in the harbor](media/harbor.jpg)

*New color grading in the harbor.*

![The bay and the sky, from the harbor tower](media/bay.jpg)

*The bay and the sky, from the harbor tower.*

![The same view in 16:9 and in 21:9](media/wide.jpg)

*The same view in 16:9 and in 21:9.*

![The HUD: smaller, closer to the edges, redrawn in HD](media/hud.jpg)

*The HUD: smaller, closer to the edges, redrawn in HD.*

</details>

## Features

- **Sharper, richer image**: rendered at up to 200% of the screen resolution, in HDR, with filmic colors and smoothed edges.
- **Detailed models at any distance**: characters no longer switch to simpler models away from the camera.
- **Light and shadows**: shadows 4 times finer with soft edges, ambient occlusion, sun and moon rays, moving shadows in
  flickering lantern light and glossy LEGO plastic.
- **Living skies** with billowing clouds, slower wisps high above them and shifting reflections at sea.
- **Atmosphere**: dust catches the light in the forge, leaves drift through the jungle and fireflies glow in the marsh.
- **Clear water** reveals fish and submerged studs. Ripples bend the view of the seabed and focus sunlight into
  shifting lines on the sand. Waves break along the shore, rivers and ponds stay calm, and sunlight glitters
  farther out.
  Below the surface, moving light plays across the seabed and swimmers, and distant colors fade.
- The **optional HD texture pack** adds detail to minifigures, hats, animals, pirate equipment, the Dead Man's Chest,
  furniture, instruments, scenery, skies and clouds, flames and smoke, sails, ship timbers and the interface.
  Character portraits show the new hat and beard details. Plants sway and part around characters.
- **New printing on 83 outfits**, with the HD pack: jackets, shirts and uniforms continue onto the hips and legs, plain in the
  original game.
- **Wide screens up to 32:9** and a freely resizable window, cutscenes included, without stretching the image or the HUD.
- **A lighter HUD**: smaller and closer to the edges, with adjustable size and opacity, and it can hide itself while playing.
- **Photo mode** from the pause menu: frozen world down to the sea and clouds, no HUD, free camera, color filters, background blur and
  full-resolution pictures.
- **One slot per character** in the selection grid, with LB / RB to pick the outfit.
- **23 new characters** to buy in the port, among them the cursed crew, the prologue's children and Captain Teague
  with his feathered tricorne, tied grey beard and embroidered coat.
- **Comfort**: skip any cutscene, even the first time; skip the startup logos; a camera that can stay still; a copy of the
  save at each launch; DualSense light bar in the player's color.
- **Settings in the game's own menu**, in its 13 languages.
- **No game file modified**: installer or zip, and uninstalling removes everything.

## How it works

A graphics remaster of LEGO Pirates of the Caribbean (PC), built as a proxy `d3d9.dll` (32-bit). The game compiles its HLSL
ubershaders at startup with `D3DXCompileShader`: the DLL intercepts the call, compiles a second version wrapped by
`shaders/<entry>.post.hlsl`, and picks one or the other in `SetPixelShader`.

- **F9**: original / remaster (`key` in `remaster.ini`), for development only: absent from the released build. F2 is taken by the game (player 2).
- `build.bat` builds; copy `build/d3d9.dll` and `shaders/` (to `remaster/shaders/`) into the game folder.
- Name and version shown on the main menu: `src/version.h`. `VERSION` is changed there by hand, at each release; the build
  number is the commit count (0 without git). `build.bat release` builds a version displayed without that number.
- After a shader change: empty `remaster/cache` **and** `%APPDATA%/DisneyInteractiveStudios/LEGOPirates/CachedShaders/*.shader`,
  otherwise the game reloads its cache and recompiles nothing. With a `[dev]` option active, that second cache lives in
  `remaster/profile/`; `tools/dev.sh clean` empties both.
- Dev: write `on`, `off` or `shot <name>` to `remaster/cmd.txt`; screenshots go to `remaster/shots`.
- Uninstall: delete `d3d9.dll` and `remaster/`.

## The game's own graphics settings (`src/gameconfig.h`)

- The 2011 settings the remaster replaces have no row any more and are forced in memory, from the moment the game reads
  `pcconfig.txt` and at every frame: FSAA, edge AA, SSAO, shadow switches and method, texture quality, enhanced graphics,
  aspect ratio, brightness, and the effects that have no row (exposure, speed blur, colour processing, water distortion, ring
  effect, lens filter, at the game's defaults). The Video Settings page keeps resolution, refresh rate and vertical sync.
- `pcconfig.txt` is still written with the player's own values: without the mod, the game finds its configuration intact.
- In development, `game <key> <value>` in `remaster/cmd.txt` changes a forced value (`game EdgeAAEnabled 1`).
- Mod settings without a row: `aniso` is always 1. Frame rate category: `fpslimit` (0 off, 1 60, 2 120, 3 144 frames per
  second; the game moves by elapsed time) and `fpscounter`. The graphics preset (General) is not saved: it sets `scale`,
  `shadowres`, `ao`, `reflections`, `caustics` and `sunrays`, and shows "Custom" when they match no preset.
- `extracted/`, `captures/` and `backup/` hold game content: never committed.

## Wide screens and windowed mode (`src/wide.h`)

- The game computes everything with a single aspect ratio. The camera gets the image's real ratio; the interface gets at
  most 16:9, then is re-centered when drawn. The game's functions are patched in memory, after their code is checked.
- Settings: the "Screen" category of the menu, i.e. `window` (0 fullscreen, 1 windowed, 2 borderless window: the whole screen
  the game opened on), `format` and `cinematics` in `[remaster]`. `size` there keeps the last window size.
- If the window is shorter than 720 lines, the image is rendered at 720 lines, then scaled down.
- In development, `size <width> <height>` in `remaster/cmd.txt` changes the window size.
- HUD and hint messages: shrunk and pushed towards the edges when drawn, in remaster mode only. In development,
  `hud <size> <margin>` tries other values, in % (`hud 80 4`: 80% of the original size, margin of 4% of the height).
  The player sets the size in the "HUD" category (`hudsize` in `[remaster]`, 80 by default). Hint messages stop at 110% so
  they never touch the edges.
- Same category: `hudopacity` (30 to 100), `hudhide` (1: panel hidden 5 s after the last change of health, studs or
  character) and `hudedges` (1: panels at the edges of the image beyond 16:9). Opacity and hiding go through the game's
  function that gives each panel's opacity (`src/join.h`). Compass items and hint messages do not depend on it.
- Same category: `hints` (0: hint messages, the sentences at the bottom with a skull, are not drawn). The game's function
  that gives the current hint's opacity answers 0 (`src/menu.h`); the hint still runs, so scripts waiting for it go on,
  and the saving messages, dialogs and menus are other systems. Original mode always shows them.

## Lantern shadows

Each lantern tests two paths from the visible surface to the flickering flame against the current view's depth
texture. A blocker only cuts the light from that flame. Parts of a figure hidden behind scenery or outside the
view can be missing from the shadow. The effect fades near the screen edge.

## Particle fading, lighting and density

In `1-3PearlvInter_A`, enabling `SoftParticles` in the test profile did not change the particle shaders. The remaster
handles the smoke and fire of the first two sheets directly, independently of the HD pack. It leaves spray and foam alone.

`src/particles.h` recognizes the game's two shaders and the original sheet. The fade uses the scene depth, read-only, and
the particles' distance to the camera. Without an INTZ depth texture of the right size, the game keeps its own rendering.

Smoke takes the color of the sun and receives the scenery's shadows at its own distance from the camera. The shadow map
is only used for the view that produced it. Without it, the fade stays active. Flames keep their original glow.

On the first sheet, a second additive pass draws a small ember next to each glowing spark, recognised by its texture
coordinates. It starts beyond eight sprites per batch and reaches full intensity at twenty. It reuses the game's vertices
without reading their content back on the CPU or changing the emitters.

Dust, pollen, insects, leaves, fireflies and ash use the same sun and shadow data as smoke.
`src/ambient.h` places them in world space and draws them once per view before bloom.
Ash uses fixed fire positions at Port Royal and in Upriver. The fort's embers cool as they rise.
In a development build, `ambient off` and `ambient on` isolate the effect while keeping the rest of the remaster active.

The underwater pass compares each view's eye position with the level's water plane in `src/dive.h`. It reuses the
transparent water pass's linear depth and scene target before bloom. It needs a recognized water draw in that view.
The existing water, caustics and sun ray settings apply. In development, `dive off` and `dive on` isolate this pass.
To compare a dive, hold the special action in the port under the map boards or in the cave on Jack's Island.
At the tested Isla Cruces beach and Upriver dock the camera stays above the water even when the swimmer goes down.

## HD texture pack in game

**F9** also toggles the pack's textures. To keep only the remaster's effects, set `ui=0` in the `[remaster]` section of
`remaster.ini` and restart. In development, send `ui off` or `ui on` to `remaster/cmd.txt` to turn the pack on or off
without changing the shaders.

1. Generate the PNGs as described below. To include scenery, also run `python -B tools/scenery.py` from the root.
   For animated plants, run `python -B tools/foliage.py`. For sails, run `python -B tools/sails.py`.
   After generating the batch, run `node tools/prop_art.cjs` and then `python -B tools/animals.py`.
2. Run `tools\test_ui.bat` from the root. The script builds the proxy, prepares `build/ui/` and runs the Direct3D 9 test
   in `build/ui-test/`. It checks every texture, the toggles, a device reset, a missing PNG and an unknown hash. To prepare
   the pack alone, use `python -B tools/ui_pack.py`, optionally with the same `--model` as for generation.
3. With the game closed, copy `build/d3d9.dll` next to `LEGOPirates.exe` and the content of `build/ui/` into `remaster/ui/`
   with its `index.txt` file and, for scenery, `scenery.txt`, `scenery-*.dds` and `scenery-*.png`.

The proxy compares the size, the DXT format and the SHA-256 of the texture's first mip level on first display. It only
loads the matching PNG or DDS files. Identical textures share an entry and empty textures are skipped. Without a pack, or
if loading fails, the game keeps the originals. The log `remaster/remaster.log` lists the replacements made.

### Animal, prop and minifigure prints

On the build machine, install Node.js, Edge and Playwright (`npm install --prefix build --no-save playwright`).
For Captain Teague's model, native icon and HD pack, install
`npm install --prefix build/teague --no-save @napi-rs/canvas@1.2.1` before the roster or pack checks.
The native texture encoder uses Pillow, NumPy and OpenCV. The HD portrait build also uses Real-ESRGAN.
For portrait prints, install `npm install --prefix build/portraits --no-save pngjs@7.0.0`.
The prop renderer also applies the [approved portrait layouts](.claude/skills/portrait-sync/SKILL.md)
to the HD batch. The pack checks the source plates and output hashes. Keep local proposals in `captures/portraits/`.
Refresh an existing batch with `python -B tools/ui_hd.py --missing`. The prop renderer uses the SVGs in
`assets/props/`, the original compass face and four HD icons to prepare the prints in `extracted/ui/<model>/prints/`.
For a custom batch, pass the model name to `node tools/prop_art.cjs <model>` and `--model <model>` to both pack scripts.

`tools/animals.py` projects 32 animal designs and five prop prints onto full-detail PC models. It also runs
`tools/hats.py` for the eight designs in `assets/hats/`, Teague’s tricorne and the [47 object prints and seagull print](docs/print-lab.md)
in `assets/print-lab/approved/`. Use NumPy, Pillow and the original archives available to `tools/dat.py`.
Ship both `build/ui/animals/` and `build/ui/hats/` with their indexes, depth maps and the three seagull
`.uv` files. These keep the print aligned as the game interpolates between poses at each detail level.

The indexes match parts by draw range and a hash of vertex data. Blackbeard and Davy Jones share the same hat mesh.
The diffuse texture selects their respective designs. Depth maps keep ink off hidden surfaces, while the sword
carries the same engraving on both sides.
The proxy passes the unanimated position to the material shader, blends the print into the plastic color and leaves
lighting and skinning to the game. It loads the textures on first use and evicts unused pairs after 300 frames.
The main body of the Kraken keeps its original finish.

### Minifigure hips and legs

The local set `extracted/ui/costumes/` is optional. `tools/ui_pack.py` validates it and copies it to `build/ui/costumes/`.
Keep this subfolder when installing the pack. The two PNGs of each outfit ship with the pack, with no generation on the
player's machine.

Each line of its `index.txt` holds three required fields and an optional fourth, separated by spaces.

1. Unique outfit identifier.
2. Trouser color in `minifigs-leg_<color>.png`.
3. SHA-256 hash of the first DXT1 level of the 8 × 8 hips swatch, without the DDS header.
4. Torso name in `minifigs-body_<name>.png`. By default, the DLL uses `<identifier>_front`.

The same torso can serve several outfits if the trouser color changes. The pack refuses duplicate identifiers or
duplicate torso and color pairs.

The prints `<identifier>-leg.png` and `<identifier>-hips.png` are RGBA, 512 or 1,024 pixels wide, square and 2:1
respectively. To touch up an outfit, change only its pair in the local set. Keep the three shapes of the trouser hem. The
hips color can differ from the legs.

The DLL pairs the legs with the torso drawn with the same matrix in the same pass. The hips have their own pivot. When an
overlap is ambiguous, they keep their swatch. Two minifigures sharing the same three pieces wear the same print. Extra
textures are released after 300 frames unused. The test `tools/test_costumes.cpp` checks the pairings independently of
the game.

### HD foliage and wind

Run `python -B tools/foliage.py` to add the foliage supplement to `build/ui/`. Ship `foliage.txt` and the
`foliage-*.png` files together. Four of the 35 cutouts use approved artwork from `assets/foliage/` for the
coconut fronds, amber leaves, lobed leaves and red-veined leaves. The photo model refines the remaining
cutouts at 4× per side (2× for those 1024 pixels wide).
Color is extended under transparent pixels before processing. The alpha mask is handled separately to keep the
gaps between blades and leaflets.

**Wind and plants → Wind (HD pack)** controls the extra motion (`wind=0..10`, default 5). Zero keeps the HD textures
and the original animation. The pack identifies the fixed edge of each leaf or tuft by its filename (`center`
for a round leaf held by its middle). Only matching
textures and known vertex shaders get the extra bend. The shader uses the same world-space waves for color, depth
and shadows. Without the supplement or with the HD pack disabled, the game keeps its own motion.

**Wind and plants → Plants move aside (HD)** (`parting=0..3`, default 2): characters on screen push these plants away
(`Walk` in `src/wind.h`), whatever the wind setting. Each leaves up to
four spots behind that spring back to rest, and the shader takes the eight strongest, players first. In development,
`push <amount> <radius> <flattening>` in `remaster/cmd.txt` tries other values (`push 1.3 0.7 0.06`), and `push 0` stops it.

### HD sails

Ship `sails.txt` and the `sail-*.dds` files together in the optional pack. The generator reads 22 diffuse maps from
ship models and scenery. The Black Pearl and Flying Dutchman share two animated sail textures. The game's rocking motion
continues at every wind setting.

The wind setting also affects loose cloth in Shipwreck Cove, some sails in Dutchman Escape and the Maelstrom,
and two lines on a distant ship. The opaque shadow pass has no sail texture. To keep it in sync, `src/canvas.h`
checks the original vertex data of each known piece and draws one displaced copy per frame across all passes.
Unknown pieces, climbable rigging and masts keep their original geometry.

A new level at twice the width and height adds woven threads, stitching and wear along existing tears. The crowned
emblem stays clear of seams. The pack retains the original compressed levels for distance. The texture test checks
the silhouette at half opacity after DXT compression and compares the first reduced level on the GPU.

### Backlit leaves and sails

**Lighting → Translucency (HD)** controls how much sunlight passes through leaves and canvas
(`transmission=0..3`, default 2). The wind setting is independent. The lighting pass recognizes only the
HD foliage and sail textures drawn by known material shaders. The extra light follows the sun direction,
fades under cool moonlight and respects cast shadows. Opacity, silhouettes and depth stay unchanged.

### HD pack scenery

`tools/scenery.py` selects 82 surface pairs and the seabed textures below. Scenes that use the same texture blocks
benefit automatically. Generation for scenery and sails uses the same dependencies as the PNGs, with a DXT1 and
DXT5 DDS encoder (tested with Pillow 12.1.1).

For most DDS files, only the most detailed level is added, at double resolution. The following levels reuse the game's compressed blocks
unchanged. The photo model refines colors with a 16-pixel margin taken from the opposite edges. Normal maps are
interpolated separately. The Direct3D test also checks the format, the level count and the expected pixels of the first
reduced level.

Selected surfaces use approved color textures from `assets/scenery/` at every mip level. These include the harbor
piers and dirt paths, the walls of Port Royal's forge, Tortuga's plaster and tavern floor, the cobblestones,
the rocks at Whitecap Bay, the Interceptor's deck and mast, and the Black Pearl's hull. This keeps flaking paint,
stone chips, iron nails and wood grain visible at gameplay distance. The pack check verifies each complete DDS
by SHA-256.

#### Ship timbers

On selected ship timbers, the generator follows the grain to pick out fibers and worn edges. It uses the same detail
to adjust the normal map at its own resolution. Salt lightens the edges of exposed planks. The Pearl's hold shares a
normal map with the hull, so that map gets only the grain. Rain and waterline reflections still come from `wet.hlsl`.

#### Seabed materials

`tools/seabed.py` supplies 15 double-resolution PNGs and five DDS normal maps through the same scenery index.
The PNGs keep detail through the mip levels generated at load time. The ripple shading and grain are baked into the
sand color in texture space. The existing water pass handles light patterns and attenuation with depth.

| Surface | PC scenes and materials | Shared use |
|---|---|---|
| Wet sand | Jack's Island A/C and Isla Cruces A/C use the 512 px `lw_plainlightbeachsandwet_diff` | Also in Hub C and on exposed wet shoreline. Dry sand and the shared `lw_portbeachsmooth2_1k_norm` stay original. |
| Sandy and stony beds | Isla Cruces A and Port Royal C use `lw_seabedgrassy_1k_diff` and `lw_seabedstony_1k_diff`. Pelegosto C and Hub A have larger variants. | Ridges fade over darker patches of the grassy bed. The stony bed gets no ridges. |
| Seaweed | `lw_seaweedscreendoor_diff` at Jack's Island and Isla Cruces, `ga_seaweed_diff` and `ga_seaweed_02_diff` at Whitecap, `lw_rockseaweed_diff` at Port Royal C | Also found in Tortuga and Isla de Muerta. Color extends into transparent pixels. The original opacity is scaled separately, without wind. |
| Rocks | `sh_rock_piece_01_diff` and `sh_rock_piece_02_nm` at Jack's Island A/C and Port Royal C, `lw_sandyfloorpebbles_diff` and `lw_floorpebbles_norm` at Isla Cruces A/C | The same rocks appear above water. Whitecap A already uses the pack's `ga_rockflat_01`, `ga_rockedge_01/02` and `ga_rockpool_01` pairs. |

No separate coral texture was identified in the NXG level and common object texture tables. The pack leaves shared
LEGO pieces, geometry and the underwater color maps untouched.

### Generating the textures locally

`python -B tools/ui_hd.py` reads the game archives at the location set in `tools/dat.py`. It decompresses the LZ2K blocks,
extracts the DDS textures of the interface, minifigures, skies and particles, then runs Real-ESRGAN ×4 through Vulkan.
The game and the DLL stay unchanged. The inventory is always rebuilt in full; with `--missing`, only textures that have
no result yet go through Real-ESRGAN, which completes a partial batch in minutes.

Decompression is slow, pure Python. `dat.load()` in `tools/dat.py` keeps each decompressed file in `extracted/cache/`, and
every tool reads the archives through it. A full `--missing` run with nothing to upscale takes 46 minutes the first time,
then 26 seconds. The cache takes 1.5 GiB for this script and 6.2 GiB with every tool, `audit_skies.py` included. It is
capped at 8 GiB (`CACHE_CAP`): beyond that, the files unused for longest are deleted. A game update or another install
gets its own entries. The folder can be deleted at any time. A worktree has its own `extracted/`, so its own cache. A first
run writes more than the default limit of `tools/guard.py`: use `--gb 5 --minutes 90`.

Open `extracted/ui/index.html` in a browser to compare the PNGs on a dark, light or checkered background. The originals
are in `original/` and the results in the model's folder, under `extracted/ui/`. A new run rewrites that model's results
and the gallery. The `manifest.json` file keeps the paths, the offsets in the decompressed files and the SHA-256 hashes of
the main DDS level. Fully transparent entries are flagged `empty` and hidden in the gallery.

### Where the pack's textures come from

| Items | Files in the archives | Processing |
|---|---|---|
| Portraits and variants | `stuff/icons/*.tex` and `stuff/icons/*_nxg.gsc` | ×4 |
| Compass and icons | `levels/compassicons/*_nxg.gsc` and `commonobjects/cut_hudbits_nxg.gsc` | ×4 |
| Hearts, rings, shadow, markers and studs | `stuff/things_nxg.gsc` | ×4 on 118 selected DDS |
| Menus, controls, fonts | `framework-data/gui/`, `gui/textures/controller_*` and `gui/font/` | ×4 |
| Localized logos, including `lego_potc_fra.nut` | `levels/titles/titles_*_nxg.gsc` | ×4, 10 regional variants for 9 distinct logos |
| Loading and chapter select artwork | `levels/loading/`, `levels/loadingnight/`, `stuff/loading_nxg.gsc` | ×2 from 1024 pixels on the long side, ×4 below |
| Progress screen backgrounds | `stuff/status_screen/`, `levels/statusscreen/` | ×2 from 1024 pixels on the long side, ×4 below |
| Skies and cloud layers | Scenes in `levels/` listed in `tools/skies.py` | ×4 up to 1024 × 512 included, ×2 above |
| Flames | `levels/vfx/vfx_fire/vfx_fire_nxg.gsc` | 32 frames of 128 × 128 enlarged to 512 × 512 |
| Smoke and water splashes | `stuff/particle_nxg.tex`, `stuff/particle_02_nxg.tex`, `stuff/particle_03_nxg.tex` | ×4 on 21 cells, color and opacity separate |
| Minifigures | `chars/minifigs/`, `chars/creatures/` and the duplicates listed in `tools/minifigs.py` | 531 drawings at ×4 and 10 at ×2 |

Clothing, head and accessory prints are shared between playable variants and cutscenes. The 16 capes keep the original
weave in every color. The pack keeps flat colors, normal and specular maps, as well as Jocard's beard, already
2,048 × 2,048, in their original format. Expressions animated by the mesh stay untouched. 512-pixel images are brought
back to 1,024 after processing to limit the memory used by on-screen minifigures.

The three particle sheets also contain icons and debris. `tools/particles.py` isolates the selected cells before
processing and keeps bilinear filtering for the others. Opacity is balanced per cell to keep the density of droplets and
smoke wisps.

By default, the pack uses the photo model `realesrgan-x4plus` for skies and particles and the anime model for the
interface. Panoramas get a 32-pixel margin from the opposite edge on the left and right. Square images and the four
sunset backgrounds keep independent edges. After upscaling, `tools/skies.py` shades the folds and wider banks of
clouds in 34 of the 61 images. It preserves opacity and uses the same warmth curve and dither for all four sunset
phases. These changes are baked into the PNGs. Open `extracted/ui/index.html#skies` to compare the results.

After generation, `python -B tools/audit_skies.py` rereads the level scenes and writes `extracted/ui/skies.csv`. This
optional check decompresses several gigabytes. It matches each candidate to a PNG by hash or gives the reason it was kept
as is. Distinct LR variants stay original. PC captures confirmed the NXG textures. Reflection maps are excluded.

For loading and chapter-select artwork, processing compares the HD version scaled back to the original size with the
game's texture. It restores the fine brightness variations of the paper and the lost hatching, softening the correction on
high-contrast outlines.

The two sea textures of the chapter summaries also serve the title screen. A 32-pixel margin taken from the opposite side
before enlarging is removed afterwards to keep the seams. Normal and reflection maps stay unchanged. On the Pelegosto
summary, the log confirms that both seas and the treasure glow load. The fourteen other progress images of the pack are
checked in the Direct3D test only.

In `stuff/things_nxg.gsc`, the META table maps internal names to DDS in storage order. Hearts use `heart_full`,
`heart_silver` and `heart_water`. The game tints `icon_greyscale` for the rings. The `stud_pickup_*` series hold 32 frames
each in silver, blue and purple. The selection excludes normal maps, scene masks and cubemaps. Legal and demo screens also
stay unchanged.

After generation, `python -B tools/ui_inventory.py` produces `extracted/ui/gsc-inventory.csv` for the listed scenes other
than the compass. It gives the internal name, the DDS position, the dimensions, the format and the matching PNG when there
is one. The gallery search field also accepts the internal names of `stuff/things_nxg.gsc`.

### Setting up another Windows machine

Use Python with Pillow, NumPy and OpenCV, and a Vulkan driver. Unzip the
[Real-ESRGAN Windows binaries](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.2.5.0) into `build/realesrgan/` so
that `realesrgan-ncnn-vulkan.exe` and `models/` sit directly there. From the repository root, these commands prepare the
dependencies.

```powershell
python -m pip install pillow numpy opencv-python
New-Item -ItemType Directory -Force build | Out-Null
Invoke-WebRequest https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip -OutFile build/realesrgan.zip
if ((Get-FileHash build/realesrgan.zip).Hash -ne 'ABC02804E17982A3BE33675E4D471E91EA374E65B70167ABC09E31ACB412802D') { throw 'Unexpected archive' }
Expand-Archive build/realesrgan.zip -DestinationPath build/realesrgan
```

Processing then works offline. The default model is `realesrgan-x4plus-anime`. The options `--model realesrgan-x4plus` and
`--model realesr-animevideov3` let you compare variants. `--gpu 0` selects the RX 6900 XT here. On another machine, check
the number in the model's `inference.log` file.

## Xbox and PlayStation controllers

The remaster prefers the controller the game already sees through XInput 1.3, including with Steam Input. Failing that,
it tries XInput 1.4 then SDL 3. Controls are mapped by position, for example Cross is A and Options is Menu. The game only
asks for the controller's buttons, axes and capabilities. DualSense adaptive triggers and haptics are not supported.

1. In PowerShell, run `./tools/setup_pads.ps1`. The script checks the SHA-256 of the official SDL SDK then extracts the
   x86 build into `build/`.
2. Run `tools\test_pads.bat` to test virtual devices inside the test process. Real plugged-in controllers are ignored.
3. Copy `build/SDL3.dll` and `build/SDL3-LICENSE.txt` into the game's `remaster/` folder and install the mod DLL as
   described above. No Windows driver to install. Without SDL, XInput remains available.

In `remaster/remaster.ini`, section `[remaster]`, the `pads` setting is read at startup. In a development build,
`pads` under `[dev]` takes precedence: it is where `tools/dev.sh start pads=0` and `tools/game.py start` write it.

| Setting | Effect |
|---|---|
| `pads=1` | Automatic detection, the default. A single source to avoid double inputs. |
| `pads=2` | SDL for every player, useful to pair an Xbox and a DualSense in local co-op. Turn off Steam Input for this game if inputs double up. |
| `pads=0` | Original inputs. |

In the effects settings page, **Controller → Controller icons**, choose Auto (`dualsense=2`, the default), Xbox (`0`)
or DualSense (`1`). The choice is shared by both players. Auto follows the first controller detected. If Steam Input
presents a DualSense as an Xbox controller, choose DualSense by hand. In automatic mode, the `[dev] pad=1` test controller
only takes over when no controller is detected.

### DualSense light bar

Blue for player 1, green for player 2, red on the last heart. Setting **Controller → DualSense light** in the effects
settings page, or `lightbar=0`.

- Whoever presses first becomes player 1, whatever their controller: the color follows the game's table (`Lights` in
  `src/menu.h`), not the plug-in order.
- Steam Input hides the DualSense from SDL through the `SDL_GAMECONTROLLER_IGNORE_DEVICES` variable. With `pads=1`, the mod
  removes it from there. If XInput already sees the controller, SDL only drives the light. If it also sees another
  controller, the light is left alone: nothing says which one is the DualSense.
- When the game closes, the controller gets its usual light back. If the game is killed or crashes, it keeps the last
  color until unplugged.
- Nothing with `pads=0` or without SDL.

### Regenerating the button prompts and guides

After the HD extraction, run `./tools/setup_controls.ps1` in PowerShell. The script fetches
[the dock artwork without text](https://images.launchbox-app.com/fbf80bf3-4855-4467-b196-b4c6759522a7.jpg) from
[LaunchBox](https://gamesdb.launchbox-app.com/games/images/2456-lego-pirates-of-the-caribbean-the-video-game), checks its
hash and enlarges it locally if Real-ESRGAN is installed. It also downloads the
[Kenney Input Prompts](https://kenney.nl/assets/input-prompts) (CC0), checks the archive hash and extracts the Xbox Series
and PlayStation SVGs. Everything stays in `build/`. The framing follows the original help screen. With Node.js and Chrome
installed, then run `npm install --prefix build playwright-core` and `python -B tools/controls.py`. The script reads the
button coordinates from the game's FT2 files, produces the ×4 PNGs and refreshes the gallery. The guides are stored at
4096 × 4096 and previewed in 16:9. The illustrations and their generation prompts are in `assets/controls/`. The Wii keeps
its upscale.

Open `extracted/ui/index.html#controls` to compare controllers and languages. `python -B tools/ui_pack.py` automatically
prepares both guides in the 16 variants of `stuff/text/text.csv` (13 languages, three of which have a second regional
variant). The translations of this help screen are in `tools/guides.json`. The PC archives only ship the English images.
For a single-language pack, add for example `--language fr` or `--language en` and use an empty output folder for
distribution.

Copy the pack as in the HD procedure, including `guides.txt` and the `guide-*.png` files. At startup, the mod reads the
game's 32-bit registry value `LanguageVal`, without changing it. The log shows the selected code. An unknown language or a
missing image falls back to the base image, English in the multilingual pack. Only the requested guide is loaded in memory.

## Rendering

`src/fx.h` duplicates the game's render targets and only uses the copies in remaster mode; in classic mode everything goes
through the originals.

- Internal rendering at 150% (2560x1440 -> 3840x2160) then downscaled by `down.hlsl`; `scale=100..200` in `[remaster]`, on next launch.
- Auto exposure: the game counts the bright pixels in the center of the image. The mod brings that count back to 150%, the
  scale `grade.hlsl` is tuned for: brightness does not depend on `scale`.
- Split screen: the game renders each view in full, then composes it with a mesh covering its share of the screen. The mod's
  passes are redone for each view and draw the composition with that mesh.
- 16-bit float image, 4096 shadows per cascade (1024 originally), 16x anisotropic filtering.
- `sun.hlsl` (sun, shadows, reflections), `ao.hlsl` + `blur.hlsl` + `ao_apply.hlsl` (occlusion), `bloom_down.hlsl` + `bloom_up.hlsl` (bloom: HDR
  pyramid on the final image, threshold at 2 in linear light, replacing the game's own), `grade.hlsl` (colors), `fxaa.hlsl` (anti-aliasing).
- `shaders/effects.def` lists the game shaders that get a fixed treatment, each identified by the FNV-1a hash of its
  bytecode: replaced by one of our files, tagged as a thin surface, bent by the wind ([SDK guide](docs/sdk.md)).
- **Scale**: a character is about 0.3 units tall. A penumbra of a few hundredths is enough to wipe out tree shadows.

## Level of detail (`src/lod.h`)

- The game swaps characters, what they carry and some scene objects for simpler models, usually from 1 unit to the camera, then
  from 5. The mod always keeps the full model, in remaster mode only. In development, `lod off` and `lod on` in
  `remaster/cmd.txt` compare the two without leaving the remaster.
- The game animates a limited number of joints per frame (1500) and makes the characters left over wait for the next one, the
  farthest first (`character_animframeratedistscale` in `stuff/game.txt`). Full models have more joints: the mod raises that
  limit, otherwise two characters of the London banquet would move every other frame.
- The `_lr` files of the archives play no part in this: they are the models of the "enhanced graphics" option turned off.
- The full model's hips have 412 vertices, against 136 and 100 for the simpler ones: `src/costumes.h` recognizes all three.

## Automatic save backups

At each launch, if the save has changed since the last copy, the mod copies it to
`%APPDATA%\DisneyInteractiveStudios\LEGOPirates Backups\<date>_<time>\`. The last 10 copies are kept
("Save backups" in the menu, `backups` in `[remaster]`, 0 to turn off). They stay in place after uninstalling.
A renamed folder, for example `before the boss`, is never deleted.

To restore a copy:

1. Close the game.
2. Press Windows + R and open `%APPDATA%\DisneyInteractiveStudios`.
3. As a precaution, copy the `LEGOPirates\SavedGames` folder somewhere else.
4. Open the copy you want in `LEGOPirates Backups`, then copy its content (`Slot1`, etc.) into `LEGOPirates\SavedGames`,
   replacing the files.
5. Restart the game. If Steam reports a save conflict, keep the files from this computer.

If the copy fails (full disk, protected folder), the game starts anyway and `remaster/remaster.log` says so. With a
`[dev]` option, the separate profile is the one copied, next to itself (`src/backup.h`).

## Release packages

`python -B tools/package.py --verify` builds the released version (`build.bat release`: no F9, no "Version" row, classic
mode is unreachable) and stores in `build/package/<version>/`:

- `Rebricked-<version>.zip`: `d3d9.dll`, `remaster/shaders/`, SDL3, `Rebricked-README.txt` (`release/README.txt`)
  and `Rebricked-CREDITS.txt` (`release/CREDITS.txt`, author and third-party resources with their licenses).
  No `remaster.ini`: the player's own is kept.
- `Rebricked-<version>-hd-textures.zip`: `remaster/ui/`, copied from `build/ui` as `tools/ui_pack.py` prepared it (`--ui`
  for another folder). Nothing is regenerated. Before building anything, `tools/pack_check.py` compares the pack with
  the expected count of each texture group (61 skies, 18 loading images, 9 logos, 35 flames and particle sheets, 17
  progress screens and so on), checks that every listed file exists and refuses files listed nowhere. Run it alone with
  `python -B tools/pack_check.py [folder]`. When a generator deliberately changes a count, update it there.
- `Rebricked-<version>-setup.exe` (Inno Setup, `tools/installer.iss`): the same files, with the HD pack as a checkbox. It
  looks for the game in the Steam libraries, replaces `remaster/shaders` and `remaster/ui` entirely, refuses a `d3d9.dll`
  that is not its own (ReShade) and uninstalls from `remaster/uninstall/`.

`--verify` installs into a fake game folder and checks: same files as the zips, `remaster.ini` kept, old shader deleted,
foreign `d3d9.dll` untouched, complete uninstall. On the first launch of a new version, the DLL itself empties
`remaster/cache` and the game's `CachedShaders/*.shader` (the number is recorded in `remaster/cache/version.txt`).

Inno Setup: `winget install JRSoftware.InnoSetup`. Release page texts: `release/`.

**Publishing.** Rename "Unreleased" in `CHANGELOG.md` to `## x.y.z (YYYY-MM-DD)`, with the same number as `VERSION`
(`src/version.h`), then bring `dev` onto `main`. The `.github/workflows/release.yml` workflow runs on a disposable runner
on the PC (`gh-runners` skill, `.claude/gh-runners.conf`, started with `up`) and creates a draft release `v<version>` with
the three files and the patch notes section (`tools/release_notes.py`). The draft is reviewed and published by hand.
Publishing it starts `.github/workflows/nexus.yml`, which sends the same three files and the notes (`tools/nexus_changelog.py`)
to the Nexus Mods page with the `NEXUSMODS_API_KEY` secret. The API covers neither the page's description nor its
images: the `release` skill (`.claude/skills/release/`) runs the whole release, then updates them in Chrome from
`release/nexus.md` (`tools/nexus_description.py` gives the BBCode).
The HD pack is read from `S:\Git\lego-potc-remaster\build\ui`, or from the repository variable `REBRICKED_UI`.

## Development

To add an effect, a texture or a setting, start with [the SDK guide](docs/sdk.md): recipes and the tool for each step.

The game launched normally reads `remaster/remaster.ini`, the player's settings: never put a `[dev]` section in it in the
Steam-installed game. Launched by `tools/dev.sh start`, it reads `remaster/dev.ini` instead (variable `REMASTER_INI`): a
test therefore changes neither the game mode, nor the settings, nor the player's save.

`[dev]` section: `windowed`, `window` (width), `level` (e.g. `Hub_A`), `pad` (virtual controller), `dump`, `files` (every file
the game opens, in `remaster.log`), `language`
(a `LanguageVal`, e.g. `1049` for Russian: the game and the mod start in that language, the registry untouched). It is set at
launch, `tools/dev.sh start level=Hub_B window=1280`, or with `tools/dev.sh set pad=1`. Values are kept from one launch to
the next; deleting `dev.ini` resets them.

When the player is in a game, `dev.sh` and `game.py` refuse to act (exit code 3) instead of closing their game.

- `python -B tools/showroom.py --list` lists the game's actor names. From a development worktree with a freshly built
  proxy, run `python -B tools/showroom.py Pig LEGO_Chicken Goat Donkey RideBarrel LEGO_Parrot --pair farm`.
  This stages up to six actors in two rows in Port Royal's courtyard. The first run creates `build/courtyard/` on the same
  volume as the game, with a renamed executable, separate saves, a private copy of the archive used to stage the
  scene (about 1.65 GiB), and hard links to the unchanged archives. The game runs muted with the local `build/ui/` pack.
  `--pair` saves two PNGs under `captures/` at the same instant, switching only `animals off` and `animals on`.
  Use `python -B tools/showroom.py --prop cannon --pair cannon` for the cannon and barrel, or choose
  `--prop bottle`, `--prop sword` or `--prop pistol` to see Gibbs, Jack or Pintell holding the item.
  Set `--angle 20` for a front view or `--spacing 1.1` for large models. Use `python -B tools/showroom.py --stop` between
  groups. The list includes actors with special level requirements. Ships, bosses and loose equipment may not spawn
  or fit in the courtyard. Static scenery is part of the level.
- For a playable party on Jack's Island, set `GAME` in Git Bash to a separate copy with a renamed executable,
  development DLL and shaders. Run `python -B tools/studio.py --list` for the character and compass icon names.
  `python -B tools/studio.py --props --light night` brings Jack, Davy Jones, the cannon and the barrel to the beach.
  Without `--props`, choose two to four characters, e.g.
  `python -B tools/studio.py JackSparrow_Captain Angelica --light cave --icons glassbottle sword`.
  The wheel accepts up to eight icons, subject to the level's byte limit. The original trails still control availability.
  Use `--check` to validate a selection without launching. The game starts in the cave and can then travel to the
  beach by day (default, includes the intro) or night. Three tables are replaced in memory for this launch only.
  Close the isolated game before changing the group. The test guard limits each session to ten minutes.
- `python tools/check.py`: every check that does not need the game running, one line each: the build, the text, save,
  controller, costume and HD pack tests, the pack count, and the rules (every setting translated, `symbols.tsv`
  readable, no game content in git). A check whose prerequisite is missing is skipped and says what to install.
  `--fast` keeps what takes a few seconds; `python tools/check.py texts` runs one. Run it before every delivery.
  In a worktree it takes what it only reads from the main folder, without writing there: `extracted/` and the SDL3
  kit through junctions removed at the end, the generated HD packs as copies in the worktree's `build/ui` (1.7 GB).
  A `ui` or `pack` failure there can mean the main folder's pack and the branch are not at the same commit.
- `python tools/worktree_cleanup.py <worktree>`: once its work is on `dev`, removes a worktree, its branch and its
  isolated game copy `<worktree>-game`, junction targets untouched; it refuses while anything would be lost. `--sweep`
  clears what earlier sessions left behind, sparing anything touched in the last 6 hours.
- `pick <x> <y>` in `remaster/cmd.txt` (fractions of the image), or F8 with `inspect=1` under `[dev]`: the development
  inspector shows which draw covers that point, its shaders, textures and print key. `pick tint` paints it pink,
  `pick off` clears. Details in [the SDK guide](docs/sdk.md). Absent from the release build.
- `tools/dev.sh tune [<name> <value>|reset|save]`: tries a value of a shader parameter declared in `shaders/tune.hlsl`
  while the game runs, then saves it as the new default ([SDK guide](docs/sdk.md)). Development build only.
- `python tools/shader_diff.py <before.cso> <after.cso>`: tells whether two compiled shaders compute the same thing,
  when a change that should alter nothing moved their constants. `dump=1` writes ours to `remaster/dump/fx_<name>.cso`.
- `tools/dev.sh`: build, start (game muted; `start sound` to hear it), stop, `fx` (hot-reloads shaders), shot, log.
- With `pad=1`, `pad <buttons> <lx> <ly> <rx> <ry> <frames>` in `remaster/cmd.txt` drives the virtual controller.
  `pad2 <buttons> <frames>` plugs in a second one, for player 2, and `pad2 off` unplugs it. Hold a button 25 frames: a
  shorter press can be lost. `pad2` alone does not make player 2 join: the start of a level stops the game from taking
  new controllers, so Start on that pad pauses player 1. `python tools/game.py join` lifts that and joins, `leave` ends it.
- `tools\test_texts.bat`: every text of the mod menu (`src/texts.h`) in every language, each glyph already drawn by the
  game's font for that language, and the `LanguageVal` mapping of `tools/guides.json`.
- `tools/ab.sh <name>`: original and remaster at the same instant. Each mode first reaches its own exposure, then the
  scene stops for both captures. **F11** stops it by hand, and F9 then switches between both modes on the same instant:
  the game, the mod's sea, clouds, wind and dust stand still, without motion blur (the player's blur setting comes back
  with F11 again). `still on` / `still off` in `remaster/cmd.txt` do the same; `[dev] stillkey=<virtual key>` moves the
  key, 0 removes it. `clock <speed>` only changes the speed: 0 stops, 1 is normal, the motion blur stays.
  `python -B tools/tour.py [level...]`: the same, scene paused, at the start of each level and at places far from it;
  sheets and `tour.tsv` in `captures/tour/`.
  `GAME=<folder>` before `dev.sh` or `ab.sh` targets an isolated copy of the game, whose exe may be renamed.
- One before / after image by hand: `nohud` in `remaster/cmd.txt`
  hides the interface in both modes (`hud on` shows it again). If the camera or the characters move, `still on` (or F11)
  first. Then `tools/ab.sh <name>` and
  `python -B tools/showcase.py <name> <image> [--split 0.5] [--crop x0 y0 x1 y1]`, and look at `media/<image>.jpg`.
  `stillcamera=1` under `[dev]` removes the game's camera sway in both modes, so that fixed shots line up exactly.
  In the copy's `dev.ini`, keep `window=<width>` under `[dev]`: with `window=0`, the game stops drawing once it loses focus.
- `GAME=<isolated copy> python -B tools/media.py take [scene...]`: every before / after image of a release in one command,
  about 6 minutes. The list is `release/scenes.json`: level, what the image shows, crop, layout (one view cut in two, the same
  detail twice side by side, or 16:9 above 21:9), interface shown or hidden. Results in `captures/media/`, with `sheet.jpg` to look at
  everything at once. `build` redoes the images from the last captures after a change of crop. Once looked at, `publish`
  copies them to `media/`, the single set shown by this file, the release notes and the Nexus Mods page. `check` stops a
  release whose images are missing, not shown, or made for another version. A scene starts once the opening cutscene is
  skipped and the camera at rest, so its framing is the same at every run. Characters never hold the same pose: their scenes
  have several `takes`, shown in `captures/media/<scene>_takes.jpg`, and `pick <scene> <number>` uses another one.
- `GAME=<isolated copy> python -B tools/film.py take`: the before / after video of a release, `captures/film/rebricked-<version>.mp4`
  (2560x1440, 60 images per second, no sound) and `sheet.jpg` to look at every shot. The shots are the scenes of
  `release/scenes.json` with a `film` length in seconds. Needs `ffmpeg` in the `PATH` (`winget install Gyan.FFmpeg`) and Pillow with
  NumPy (`pip install pillow numpy`). The two sides are two launches of the game: the original one starts in original mode, with
  the mod's resolution, shadows, filtering and interface settings off. A few game settings forced by the mod remain
  (`src/gameconfig.h`): it is close to the game without the mod, not identical. `build` edits again without playing.
  Each image is drawn one 60th of a second of game time after the previous one, so the film is smooth on any machine.

### Driving the game from the command line

`python tools/game.py <command>` plays without a human: every command answers, with a result, or with the reason of the refusal
and exit code 1. `GAME=<folder>` targets an isolated copy. Without argument, it lists its commands.

```bash
python tools/game.py start level=Hub_A      # muted; answers once the character can move
python tools/game.py move forward 2         # then: level, position, studs, gold bricks
python tools/game.py press y                # opens doors, mounts a barrel
python tools/game.py shot harbor            # captures/harbor.jpg
python tools/game.py goto 1-1PortRoyal_A    # without restarting
python tools/game.py var DoorToCustard      # script variable; add a value to change it
python tools/game.py give bricks 24         # also level, character, hat, nohat
python tools/game.py peek player1.hearts    # any address named in docs/memory/symbols.tsv
python tools/game.py join                   # player 2 joins on the second virtual controller; "leave" drops them out
```

From a named save: `tools/saves.sh load <name>`, `game.py start level=`, `game.py load`. To make one: `game.py save`, then
`tools/saves.sh save <name>`. The module behind it, `src/drive.h`, is absent from the release build and refuses to touch the
game when the player's own save is in use.

What is known of the game's memory (addresses, structures, script actions) and how to find more: [docs/memory](docs/memory/README.md).

### Vulkan rendering (experiment) and measurements

- `tools/dev.sh start vulkan=1` (`[dev]` option of `dev.ini`) routes the game through [DXVK](https://github.com/doitsujin/dxvk):
  copy `x32/d3d9.dll` from the official archive into `remaster/dxvk/`. Without that DLL or without a Vulkan 1.3 card, the
  game starts in Direct3D 9; `remaster.log` says which one is used. Outcome on 2026-12-16: we keep Direct3D 9 (slower or
  equal with DXVK at 150%, about 200 MB more address space); figures in issue #53.
- `bench <name> <seconds>` in `remaster/cmd.txt` measures frames per second, stutters, GPU time and memory. The result is in
  `remaster.log`, each frame in `remaster/bench_<name>.csv`. Close other games before measuring.
- Memory: the exe is 32-bit and has 2 GB of address space. Its Steam protection refuses a modified exe: the "large address
  aware" flag (4 GB) makes it quit at launch (issue #50). Every 600 frames, `remaster.log` records the address space in use
  and the largest free block. When that block is no longer enough, the game crashes (`0xc0000005` in the exe).
  `tools/dev.sh start reserve=600` takes 600 MB at launch to reproduce the shortage.

### Separate saves

Launched by the tools, or as soon as a `[dev]` option is active (neither empty nor 0), the game no longer uses `%APPDATA%`
but `remaster/profile/`, in its own folder: saves, settings and shader cache. `profile=<folder>` picks another one. The
player's settings (`pcconfig.txt`, `Mappings.dat`) are copied there on first launch, not their save. Without a `[dev]`
option, the game uses the normal save. The first line of `remaster/remaster.log` says which case applies.

The game refuses to start, and `remaster.log` ends with `REFUSING TO START`, if the separation fails or if another copy of
the game already uses that profile. Any write to the real folder is blocked as well.

With the game closed (except for `list` and `save`), from Git Bash:

```bash
tools/saves.sh list                # named saves, stored in backup/saves-dev/
tools/saves.sh save quick-dig      # stores the current state; -f replaces a save of the same name
tools/saves.sh load quick-dig      # puts it back; the replaced state is kept under the name _before
tools/saves.sh load fresh          # no save at all
```

`GAME=<game folder>` before the command targets an isolated copy instead of the Steam-installed game.
`tools\test_saves.bat` checks the separation, the refusals and the automatic copy with a fake game and a fake `%APPDATA%`.
