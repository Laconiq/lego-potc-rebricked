# Model prints on PC

The [exporter](../tools/print_lab.py), [artwork](../tools/print_art.cjs) and
[Blender scene](../tools/print_render.py) prepare the source artwork. The [game rig](../tools/print_game.py) captures the actual PC draw calls. Open `captures/atelier-objets/index.html`
locally. This folder contains game data. Never commit or distribute it.

## Review coverage

47 rigid PC batches have two pairs of live captures and two additional Blender pairs each. All were
tested in the private Port Royal rig. The comparison covers the original draw and the proposal with
the rest of the remaster enabled. All 47 revisions were approved for the HD pack. At review time none of their keys
matched the 750 rows of `build/ui/animals/index.txt` or the eight rows of `build/ui/hats/index.txt` on this
machine. This comparison only covers those indexes. A cinematic prop can look like a held item or a compass
icon without sharing its mesh. The compass axe and hammer icons each yielded two two-triangle draws.
Use the cutscene archive for solid tools.

Each Blender pair compares a single PC batch with vertex swatches alone and with the proposed print. Cycles uses
a neutral studio, three bounces, eight samples, denoising, AgX and one ABS material at roughness 0.285.
Camera and lighting stay fixed within each pair. The studio omits instance tint, animation, other draws and
level lighting. The in-game tab is the default.

## Approved artwork and pack builds

The [approval manifest](../assets/print-lab/approved.json) maps each accepted name to its reviewed
SHA-256 revision. The corresponding original RGBA plates live in `assets/print-lab/approved/`.
Run `python -B tools/animals.py` to rebuild both print groups and `python -B tools/pack_check.py` to
verify the full pack. The builder reads the original archives, recalculates geometry and depth, verifies
the revision and writes 58 accessory rows, including eight earlier designs and three meshes for the
[seagull print](#animated-seagulls). No local captures, Blender
installation or Node process are required for this step. The approved files remain independent of new studies.

When revising a piece, leave the accepted artwork and manifest unchanged until approval. A changed
review revision starts without a vote. On approval, copy only the selected colour plate, record its
reviewed revision, rebuild and verify the pack. Keep extracted geometry, depth images and captures local.
The review defaults to yes for the exact accepted revisions. Notes and subsequent votes stay local.
The saved initial decision is `captures/atelier-objets/approved-votes.json`.

The integration pass used a normal development build without PRINT_STAGE and the complete HD pack in
the private courtyard. The eight `integrated/pack0` through `pack7` before/after pairs and logs in the
local lab cover all 47 successful colour loads. These are grouped shots at held-item scale. Some items
are partly obscured by other actors. Use the individual review views for surface inspection.

## Reproduce the gallery

Use the PC archives located by [dat.py](../tools/dat.py), Python with NumPy and Pillow, Node.js and Blender.
The tested setup used Python 3.13, Node 22 and Blender 5.3. Run from the repository root in PowerShell.
The exporter guards itself. The Blender script runs inside Blender under the parent guard.

```powershell
python tools/guard.py npm.cmd install --prefix build/atelier-objets --no-save @napi-rs/canvas@1.2.1
python -B tools/print_lab.py
python tools/guard.py node tools/print_art.cjs
$blender = 'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
python tools/guard.py $blender -b -t 18 --factory-startup --python-exit-code 1 --python tools/print_render.py --
# Follow the private worktree instructions below before building the HTML.
python tools/guard.py node tools/print_review.cjs
```

For a color change to one already exported piece, leave the rest of the batch in place.

```powershell
python tools/guard.py node tools/print_art.cjs hipflask
python tools/guard.py $blender -b -t 18 --factory-startup --python-exit-code 1 --python tools/print_render.py -- hipflask --variant b
# Recapture hipflask in the separate worktree before rebuilding the gallery.
python tools/guard.py node tools/print_review.cjs
```

After a geometry, projection or depth change, also run `python -B tools/print_lab.py hipflask` first and
render both variants. A camera change also requires both variants. Start with a full export. If the guard
ends a long render, rerun the same command. Matching shots are reused.

| Local file below captures/atelier-objets | Meaning |
| --- | --- |
| `measurements.json` | Archive SHA-256, path, batch list and attributes, bounds, key, axes and shader constants |
| `models/<name>.json` | Measurements plus local positions expressed in the viewing basis, decoded normals, colors, UVs and local triangle indices |
| `prints/<name>.png` | 1024 × 768 RGBA print without studio lighting |
| `prints/<name>-depth.png` | 512 × 384 visibility or 32 × 32 constant accept map |
| `candidates.txt` | Proposed accessory rows in Animals::ReadIndex order, for the private rig. **Do not install this file.** |
| `shots/<name>-0a.png`, `-0b.png`, `-1a.png`, `-1b.png` | Two 1000 × 800 views by default. A is the base and B adds the print |
| `shots/*.sha256` | Blender version, renderer source, model and settings hashed together. B also includes both PNG inputs |
| `game/<name>-0-a.png`, `-0-b.png`, `-1-a.png`, `-1-b.png` | 1600 × 900 game captures at fixed poses with the candidate disabled and enabled |
| `game/<name>.json` | Input revision, level, colour shader, stride, index offset, poses, changed pixels and four PNG SHA-256 hashes |
| `game/<name>-0.log`, `-1.log` | Local game logs. Keep private as these include absolute paths |
| `index.html` | [Template](../tools/print_review.html) with the [curated list](../tools/print_review.cjs) and revision keys embedded. Keep the sibling folders |

Votes and notes live in the current browser profile. File URL storage can depend on the exact path.
Export the JSON before moving the folder or switching browsers. A row carries the title, internal name,
draw key, SHA-256 revision, vote (`yes`, `no`, `revise` or null) and note. The revision covers the model
JSON, print PNG and depth PNG in that order. Reordering the list and changing cameras keep votes.
An art or model change gets a new revision. Retain the previous export to compare revisions.
Inspect both angles in each mode. The builder checks the four Blender files, the live revision and all
four game file digests. The Blender renderer checks its own cache, so run it first.

## Reproduce the live captures

Use a dedicated linked worktree of the same revision with an empty build folder on the game volume.
The lab reads the source artwork from the main checkout. Never deploy this DLL to the player's game.
The existing worktree for this run is `S:/Git/lego-potc-print-tests`. It can be reused. Ensure it contains
the matching versions of `src/animals.h`, `src/d3d9.cpp`, `src/print_stage.h` and `tools/print_game.py`.
The stage is compiled only with PRINT_STAGE in a development build. Ordinary and release builds
omit the command and camera override. All builds support the approved split streams and materials.

```powershell
# In the dedicated worktree. Only rebuild when the rig or proxy changes.
$lab = (Resolve-Path ../lego-potc-remaster/captures/atelier-objets).Path
$previous = $env:CL
try {
    $env:CL = '/DPRINT_STAGE'
    python tools/guard.py cmd.exe /c build.bat
    if ($LASTEXITCODE) { throw 'Private proxy build failed' }
} finally { $env:CL = $previous }
python -B tools/print_game.py --lab $lab hipflask
# For a first run or a change affecting every material, replace the last command with these two lines.
$names = (Get-Content "$lab/measurements.json" -Raw | ConvertFrom-Json).name
python -B tools/print_game.py --lab $lab @names
```

Return to the main checkout to run the HTML builder. For changed art only, pass just those names.
If a long capture hits the disk or time guard, use smaller groups. The first run copies GAME0.DAT.
The showroom marker, unique executable, game process checks, muted start, isolated profile log and
private file checks protect the installation. Do not populate build/ui in this worktree. The general
showroom can link those files, while this rig needs to write its own private index.

### What the rig measures

- In 1-1PortRoyal_C, up to six actors load the original GSC bytes as held accessories. The private
  copy routes existing builder slots and item scripts through the GlassBottle template. The game
  supplies its original mesh buffers, shader, illumination and material. The foreground shot temporarily
  replaces the matched batch's c48–55 world and world-view matrices, restoring them on return. No image
  compositing is used. It does not test the original cutscene timing, every level, a worn costume or
  attachments in separate draws. A nearby character, reflection or shadow can vary between frames.
- The pose uses the signed basis, a half turn around Y, yaw, pitch and the calibrated camera basis.
  Centre (−6.928, 1.265, 13.87), typical yaw/pitch pairs (14°, −12°) and (−40°, −23°).
  The third pose number is the longest extent in game units. Positive pitch 57° and 27° brings the
  table legs below the top. Use −25° and −57° yaw to expose the officer's flower. The calibration
  assumes stillcamera, a player at (−6.84, 0.84, 15.10) and the existing courtyard script.
- A draw must match base, span, triangles and fingerprint. The colour pass has 38 interleaved streams
  of stride 20 and nine split streams with 12-byte positions and BGRA at byte 4 of stream 1. The split
  group is goldcup, telescope, goldweapons_1, cup, hookhand, hatbicorner, hatbigpirate, hattricorner and
  apple. Hashing only positions would weaken the identity check. The depth-only pass b1052c499248b10e
  is excluded from evidence. StartIndex differs from the base vertex. It is 540 for the hull, 36 for the
  oilcan, 174 for the trident and 0, 348, 1128, 1500, 1896, 2256, 3096, 3804 for tools 0–7 respectively.
- 43 colour passes use 1d9fe36d4aba8162. Teapot uses df0b151574dbb6b7. Dagger and daveykey use
  a9571699c4804f5b with diffuse and specular constants c4 and c8. The proxy routes them through the
  existing steel variant. Apple uses a598e648be799997 with s15 occupied by the shadow map. Keep s15
  intact, accept all depths and insert the colour after multiplication by the vertex tint. Revisit this
  path if changing the apple from the constant accept mask.
- The recorder checks the isolated profile, the logged pass and loaded print, four distinct PNGs,
  dimensions and input revision. At least 500 pixels in the central 480 × 700 must change by more
  than 25 in one RGB channel per pair. This catches blank comparisons. Movement can also change
  pixels, so look at both views. The narrow ladder had the smallest measured difference at 1,412
  pixels on its second angle. Its attachment bands are easiest to check at full size.
- The original 36 pairs of poses were captured while developing the rig. The first 45 pieces used
  the same checks against the saved frames and logs after capture. Apple and the large pirate hat
  were recaptured after retouching. The flask was captured again to verify the single-item workflow.
  Reuse unchanged captures by revision.
  Any change to shader logic or camera calibration still needs a new in-game pass on affected models.

## Geometry and draw matching

1. Read `commonobjects/cut_<asset>_nxg.gsc`. The table suffixes on tools, goldweapons, rowingboat and oilcan
   identify a batch and are absent from the archive name.
2. [animals.parts and animals.mesh](../tools/animals.py) decode streams between HSEM and LTMU, skip
   flagged draws and resolve shared vertex ranges. Batch numbers below are zero-based in the resulting list.
   Only attributes 0, 1 and 2 together with three-component positions enter this experiment. Attribute 5
   marks a UV stream in the secondary draws examined here. Do not equate it with a lower LOD.
3. Keep every vertex from the lowest to highest referenced index inclusive. Subtract the lowest index
   for the local mesh. Leave the original span and triangle count in the candidate key. Compute the
   [proxy fingerprint](../src/animals.h) with initial value 14695981039346656037 and multiplier
   1099511628211, XOR then multiply modulo 2⁶⁴ per byte. Hash the three little-endian float32 coordinates,
   then BGRA bytes for each vertex. Skip the normal. This is the accessory path for strides 20 or 24.
   The archive minimum is only a prediction of the D3D base vertex. Confirm it on a live draw before packaging.
4. Subtract one after dividing the first three normal bytes by 127. Normalize the resulting vector in Blender.
   Double the first three swatch bytes and saturate to 255 for the sRGB approximation. Vertex alpha, additional
   surface passes and VS register 73 are absent from the Blender proof. The actual accessory shader scales the
   instance constant by 0.82. Check shader compatibility, stride, tint and hash collisions in game.
5. The first signed axis points right, the second up. Upper case reverses an axis. The third is their
   cross product and points toward the projection viewer. For signed screen coordinates X and Y,
   U = 0.01 + 0.98 (X − Xmin) / ΔX and V = 0.99 − 0.98 (Y − Ymin) / ΔY. Blender uses (U, 1 − V).
   The drawing commands use a 1000 × 1000 coordinate frame. A circle of horizontal radius r needs vertical
   radius r ΔX / ΔY in this frame, even when the PNG itself is 4:3.
6. Each candidate has 25 constants after its name. The first twelve are three affine model rows, the next
   twelve are the U, V and depth rows, and the last value selects the fold. The proxy interpolates positions
   before applying the fold. The absolute z difference from the point-sampled mask must be within 0.025.

### Depth and reprojection

- **all** uses z = 0.5 and mask byte 128. Ink can reach either side. Use this for continuous color bands.
- **front** maps signed Z to 0.04 through 0.96, keeping the maximum Z per texel with
  [depth_buffer](../tools/animals.py). This keeps the compass off table legs and the rosette off the guitar back.
- **fold** places centered Z in the first model row and uses fold −1. The depth is
  0.1 + 1.32 |Z − Zmid| / ΔZ. Rasterize the two signed projections independently and take the greater
  depth at each texel. Folding vertices before interpolation bridges triangles that cross the middle plane.
  The two-sided mask protects the inside of the cups, small barrel and boat. On the rum barrel the anchor
  was still visible from inside with this technique. The one-sided mask removed it.
- Large gradients near a silhouette can exceed the depth tolerance within one texel. Inspect glancing
  views for missing pixels or leakage before increasing the tolerance. The mug handle and bicorne tips
  are particularly sensitive. Keep decorative lines short of those edges.

### Findings that affect future edits

- `rowingboat_1` is the hull. Batch 0 is the separate oar with 90 triangles. Exclude its bounds
  from the hull projection. Both tables use X and −Z, with positive Y toward the camera. Treat their top
  as horizontal in the studio. The guitar uses X and positive Z instead.
- `tools_1` has 42 zero-area faces out of 130, including two triangles with repeated indices.
  Blender 5.3 crashed in custom split normals on the raw batch. Only the render mesh drops collapsed faces.
  Keep all 130 in the key. The eight tools share one archive and have different base indices. The broad head in batch 0 is named CUT_Brush.
- The four harp string X intervals in thousandths of U are 258–289, 358–389, 457–488 and 555–586.
  Their lower ends reach V ≈ 760, 677, 597 and 506 thousandths. Wider vertical stripes color the frame.
- The small bowl intentionally repeats its pattern inside and outside. The red chair cushion is color
  on the seat, with no geometry added.
- The bicorne and two tricorns use reversed X. A full dark flood on Norrington's hat partly covered
  its white edge. Transparent artwork now leaves the swatches and crown exposed on both tricorns.
  These are cutscene models, separate from the existing character hat entries.

- The apple needs two reversed axes. Its leaf and stem share a projection near the fruit. The stem
  reaches (310, 769) in the pre-rotation grid. Extending the brown area to (321, 796) removes a red stripe.
  The large pirate hat's original continuous trim reached the crown. The new arc ends in brass buttons
  at (347, 166) and (685, 153), inside the folded brim.

## Animated seagulls

The birds on the harbor map board and posts take off using the same mesh. Each PC file in
`GAME0.DAT` under `levels/krawlies/krawly_seagull/` has a single batch (0) for Fly, Fly2 and Idle.
`levels/krawlies/krawly_seagull.txt` reserves VeryLo and UltraLo for Wii.

| File | Poses | Base, vertices, triangles and stream 2 hash |
| --- | ---: | --- |
| `krawly_seagull_hi_nxg.gsc` | 123 | `0 768 868 c6eace7b70b31f1d` |
| `krawly_seagull_med_nxg.gsc` | 81 | `0 504 558 5cf4a769c1fdcdf0` |
| `krawly_seagull_lo_nxg.gsc` | 61 | `0 264 254 30b729f58a7b485f` |

The game interpolates half4 positions in streams 0 and 1. Hash all eight bytes of the fixed packed
normal and BGRA in stream 2 per vertex. All three models matched the colour pass `df0b151574dbb6b7`
at StartIndex 0 in the Port Royal rig. Only Hi was identified at close range in Hub_A.

The lab uses one revision for the three archive hashes, UV sets and shared artwork. The Blender
views show Idle and the private Port Royal rig shows the first flight pose. The profile uses Z and Y
from the last pose. The wings use absolute X and Z from the first pose. Their UVs stay on the same
vertices throughout the animation. Each `seagull-<vertex count>.uv` in the accessory folder holds
one little-endian float32 pair per vertex for stream 3. The depth mask accepts both faces.

## Measured PC batches

Dimensions follow the archive XYZ axes in thousandths of one game unit. Keys contain verified base,
vertex span, original triangles and 64-bit fingerprint. The JSON preserves full precision and the other draws.

| Name | Batch | Axes | XYZ × 1000 | Candidate key | Depth |
| --- | ---: | --- | --- | --- | --- |
| `goldcup` | 0 | `xy` | 76.2 × 151.9 × 76.2 | `0 128 150 a43d91af27b274eb` | fold |
| `hipflask` | 0 | `xy` | 76.2 × 86.1 × 25.9 | `0 194 186 47ab8d540f5f3719` | all |
| `gobletwood` | 0 | `xy` | 89.1 × 182.9 × 89.1 | `0 146 198 1cfa8d8c4c166c5a` | fold |
| `telescope` | 0 | `xy` | 62.8 × 169.6 × 62.8 | `0 164 114 bc9d7ddfb2c9f157` | all |
| `chair` | 0 | `xy` | 202.7 × 280.9 × 160.1 | `0 1440 1224 c71c84ed8ec57efb` | all |
| `harp` | 0 | `xy` | 457.1 × 678.2 × 304.8 | `0 1400 1230 3fe8bce685d90f4b` | all |
| `candlestick` | 0 | `xy` | 76.2 × 186.6 × 76.2 | `0 313 256 55f748cdba1bd351` | all |
| `smallbarrel` | 0 | `xy` | 152.4 × 167.6 × 152.4 | `0 432 358 2fa84fc2ba8e411c` | fold |
| `woodenglass` | 0 | `xy` | 76.2 × 152.4 × 76.2 | `0 136 156 0eecf237029176fc` | fold |
| `rowingboat_1` | 1 | `xy` | 1051.7 × 230.3 × 381.1 | `51 671 787 c9ef14232a7c7cf5` | fold |
| `keynormal` | 0 | `xy` | 99.2 × 196.5 × 45.3 | `0 535 580 764bab5f8a08627c` | all |
| `oilcan_1` | 1 | `xy` | 192.5 × 126.4 × 76.3 | `0 223 202 fe26d5b5f246e74d` | all |
| `smallbowl` | 0 | `xy` | 228.6 × 72.4 × 228.6 | `0 287 394 2ce31e59704decc3` | all |
| `guardspear` | 0 | `xy` | 58.3 × 605.6 × 46.2 | `0 146 122 afe2d2b82381c164` | all |
| `daveykey` | 0 | `xy` | 86.8 × 244.1 × 31.1 | `0 417 424 9c3df5c58473c282` | all |
| `tools_0` | 0 | `xy` | 131.4 × 325.9 × 64.8 | `0 88 58 391943833e3063ab` | all |
| `tools_1` | 1 | `xy` | 77.7 × 281.2 × 28.2 | `88 133 130 998035d8f514ed1f` | all |
| `tools_2` | 2 | `xy` | 91.4 × 228.6 × 30.5 | `221 82 62 2831d3397407e6c9` | all |
| `tools_3` | 3 | `xy` | 63.1 × 167.6 × 28.2 | `303 72 66 ab7fcdbb20c42113` | all |
| `rumbarrel` | 0 | `xy` | 152.4 × 182.9 × 152.4 | `0 388 362 8670380a5bc3192e` | front |
| `cup` | 0 | `zy` | 76.2 × 91.4 × 129.5 | `0 127 136 8a07914631ccca73` | fold |
| `mug` | 0 | `zy` | 84.1 × 94.4 × 136.0 | `0 168 278 e419dc3d6db09f59` | fold |
| `dagger` | 0 | `zy` | 34.8 × 185.5 × 59.0 | `0 325 344 b011dbad3922d2ac` | all |
| `teapot` | 0 | `zy` | 93.4 × 139.2 × 170.1 | `0 298 450 3ae3a89d2d087a63` | all |
| `swordnorrington` | 0 | `zy` | 47.8 × 289.8 × 81.4 | `0 363 420 3bd4311ba152c49c` | all |
| `chickenleg` | 0 | `zy` | 85.0 × 74.2 × 194.0 | `0 188 340 dce1c31b9326b8ec` | all |
| `crossbow` | 0 | `xz` | 251.3 × 100.4 × 258.9 | `0 306 398 ea38e8b161876bd9` | all |
| `teagueguitar` | 0 | `xz` | 312.2 × 37.6 × 122.2 | `0 509 566 20b55d45c5e89e57` | front |
| `trumpet` | 0 | `xz` | 183.0 × 79.1 × 121.2 | `0 208 294 91255f75a3525c6f` | all |
| `tableround` | 0 | `xZ` | 304.8 × 213.4 × 304.8 | `0 160 152 e6e04ee495ecda6c` | front |
| `tablesquare` | 0 | `xZ` | 304.8 × 239.8 × 457.2 | `0 1004 724 5799b3e2544fcd8a` | front |
| `pan` | 0 | `zx` | 114.3 × 45.7 × 171.5 | `0 136 162 0bcb0ee54b4b8b42` | all |
| `ladder` | 0 | `XZ` | 199.1 × 46.7 × 1066.8 | `0 628 482 06dcb88717ae1733` | all |
| `hatbicorner` | 0 | `Xy` | 200.0 × 100.0 × 113.5 | `0 363 418 5438ccdc52e29f79` | front |
| `hatnorrington` | 0 | `Xy` | 182.1 × 60.7 × 182.3 | `0 974 1114 3f819f6aa251c4f2` | front |
| `hatbigpirate` | 0 | `Xy` | 212.6 × 156.7 × 186.9 | `0 1030 820 3d15c753e7a574f5` | front |
| `hattricorner` | 0 | `Xy` | 182.0 × 60.3 × 171.8 | `0 614 594 e7d2323001dffb2b` | front |
| `carrot` | 0 | `xy` | 60.1 × 215.4 × 60.9 | `0 336 454 d8e3565e70d25869` | all |
| `tools_5` | 5 | `xy` | 68.0 × 180.9 × 30.5 | `441 138 140 4321d33275177919` | all |
| `tools_6` | 6 | `xy` | 67.9 × 188.1 × 30.5 | `579 126 118 fa38502e2ec2732f` | all |
| `tools_7` | 7 | `xy` | 30.5 × 160.0 × 30.5 | `705 62 60 64723a247a26b188` | all |
| `goldweapons_1` | 1 | `xy` | 150.5 × 762.5 × 40.6 | `55 440 388 eb0d676aabc23616` | all |
| `apple` | 0 | `XY` | 140.8 × 171.6 × 97.2 | `0 248 208 f38b1a152ec6cb84` | all |
| `tools_4` | 4 | `zy` | 27.9 × 242.9 × 90.5 | `375 66 60 096e98f77c89d4a9` | all |
| `daveypipe` | 0 | `zy` | 47.9 × 102.6 × 105.3 | `0 513 704 8c19ab85dd17bcbe` | all |
| `hookhand` | 0 | `xz` | 56.4 × 38.0 × 122.4 | `0 194 122 6147643f737a8245` | all |
| `rowingboat_0` | 0 | `zx` | 76.9 × 30.5 × 533.4 | `0 51 90 9be72907550bcd7f` | all |

## Visual references

The [generated material atlas](../assets/print-lab/materials.png) contains horizontal teak, brass, leather
and indigo linen in reading order. The print generator samples six pixels inside each quadrant and adds
original line drawings in model space. Reference photos were not baked into the artwork.

- [LEGO Pirates of Barracuda Bay](https://www.lego.com/en-us/product/pirates-of-barracuda-bay-21322)
  informed the choice of accessories and cabin furniture.
- Royal Museums Greenwich supplied examples of [telescope materials](https://www.rmg.co.uk/collections/objects/rmgc-object-43776),
  [hat edging and cockade](https://www.rmg.co.uk/collections/objects/rmgc-object-71316)
  and [boat construction](https://www.rmg.co.uk/collections/objects/rmgc-object-548000).
- The [Horniman pipe](https://www.horniman.ac.uk/object/2006.214/) informed the contrast between
  the carved bowl and the curved stem. The small compass and brass bands are original additions.
- The Met supplied examples of [guitar rosettes](https://www.metmuseum.org/art/collection/search/503932),
  [crossbow inlays](https://www.metmuseum.org/art/collection/search/23336) and
  [Delft blue decoration](https://www.metmuseum.org/art/collection/search/232031).
  The objects span several periods. The designs use selected material cues without claiming historical fidelity.
