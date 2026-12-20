# Blender as the editor

`tools/blender_editor.py` opens the game's scenes (`.gsc`) in Blender, straight from the `GAME*.DAT` archives: every
draw of the display list with its mesh, material, textures and placement. It is a Blender add-on and a command line
for headless use. The format it reads is in [nu20.md](nu20.md); the epic is #168.

## Install

- **Interactive**: Edit > Preferences > Add-ons > Install from disk, pick `tools/blender_editor.py`, enable
  "LEGO POTC scenes". File > Import > LEGO POTC scene, then type the archive path (`levels/hub/hub_a/hub_a_nxg.gsc`).
  The add-on finds `tools/` next to itself: install it from the repository, not from a copy.
- **Headless**, from the repository root (Blender 4.2 or later; checked with 5.3):

```
python tools/guard.py "<blender.exe>" -b --factory-startup --python-exit-code 1 --python tools/blender_editor.py -- \
    import levels/hub/hub_a/hub_a_nxg.gsc levels/hub/hub_a/tech/hub_a_tech_nxg.gsc \
    --harbor --logic --blend build/<task>/harbor.blend \
    --render build/<task>/top.png --view top \
    --render build/<task>/pier.png "--view=-10.05,0.886,-6.06:-10.42,0.376,-3.70:45" --size 1600x900
```

`--view` is `top` (orthographic, sky hidden), `pier`, or `eye x,y,z:target x,y,z[:vertical field of view]` in game
coordinates; write it `--view=...` when it starts with a minus sign. One `--render` per `--view`, in order.

The whole harbor (about 10 s, a 14 MB `.blend`): the six scenes `levels/hub/hub_{a,b,c}/hub_?_nxg.gsc` and
`levels/hub/hub_?/tech/hub_?_tech_nxg.gsc` with `--harbor`.

## What you get

- One collection per scene, named after the file (`hub_a`, `hub_a_tech`); every object is one placement of the
  display list, named `<scene>:<placement> draw<mesh>`. A mesh drawn several times is one Blender mesh shared by its
  objects. The custom property `nu20` of an object holds its draw, matrix, material and lightmap indices; that of the
  collection, the counts.
- A root empty `game axes` turns the game's Y-up space into Blender's Z-up one (game x, y, z = Blender x, z, y). An
  object's own matrix is the one stored in the scene, unchanged: read and written as is.
- Materials: colour texture x vertex colour (key 2) x material colour, times the light baked per vertex (key 6), as an
  emission: the game draws its scenery unlit, with its light baked in. Alpha blend, alpha test (with its reference) and
  additive materials are kept; back faces are culled unless the material is two-sided. The water has no colour texture
  (its shader works from normal maps and reflections), so it gets a stand-in sea colour.
- Textures are written once to `extracted/blender/<scene>/NNN.dds` and packed by name (`<scene>:NNN <texture name>`).
- `<scene> shadow casters`, hidden: the grey copies of the scenery drawn into the shadow map only.
- With `--harbor`, `<scene> stand-ins`, hidden: what each zone's scene draws of its neighbours, cut away with the
  areas the mod uses in the merged harbor ([seamless-harbor.md](seamless-harbor.md)). A placed object goes when the
  middle of its vertices is outside its zone; baked geometry (at the origin) loses its faces outside. B is lowered by
  0.14, as in the merge. A's tech scene is not cut.

## Checked against the game

`captures/blender_pier_side.jpg`: the game on Hub_A's pier (left) and Blender from the same camera (right; camera read
in game with `tools/re/live.py`). The planks, posts, ropes, map board frame, flags, mansion and hill match in place and
colour. Not in the scene files, so not in Blender: the characters, the ship, the map's picture (a dynamic texture),
the sky's colour (drawn by the game's sky shader). `captures/blender_harbor_top.jpg`: the three zones from above.

## Logic overlays (`--logic`)

For every hub zone imported, a collection `hub_<zone> logic` with one child per overlay, each can be hidden:

| Overlay | Read from | Drawn as |
|---|---|---|
| `collision` | `tech/hub_<zone>_tech_terr.dno` (`seamless_patch.meshes`) | one see-through object per mesh, a colour per surface type (the u8 per face; 7 types in A: 0 to 6) |
| `rails` | `tech/hub_<zone>_tech_cam_nxg.gsc` (`HGXT` splines) | tubes, named after the spline |
| `gizmos` | `tech/hub_<zone>_tech.giz` | a named empty per instance (with its template), per door its arrival point, trigger and the line between, and the templates of the placed sections |
| `dyno` | `tech/hub_<zone>_tech.dno` | a marker per object matrix (planks, gates, winches: what moves or breaks) |
| `ai` | `hub_<zone>_ai_graph.led`, `hub_<zone>_ai.led` (`tools/led.py`) | the walking graph's convex nodes as faces; locators, areas (boxes), wander paths, links, creatures |

Empties do not render: each carries a small solid marker. With `--harbor`, the overlays are the files the merged
harbor reads (`seamless_patch.build_files`): A's camera, gizmo and AI files then hold B's and C's too, every ground is
cut to its zone and B's is lowered; B's and C's own logic collections hold only their ground and dyno objects.
`--overlay collision,rails` (one per `--render`, `-` for none) chooses what each render shows; `top:x,z,width` frames
a top view on a point.

**`*_tech.dno`**: pairs of big-endian 4x4 matrices (rows, translation last), 128 bytes a pair: the object's world
matrix, then a small local offset (translation about 0.02). 190 world matrices in `hub_b_tech.dno` from `0x94f`; the
names of the objects (`PlankB1`, `Bridge2_a`, `GoldWinch_01`...) are listed at the start of the file, their order
against the matrices is not decoded yet.

What the overlays show of the harbor's known defects:

- `captures/blender_logic_bridge.jpg`: B's drawbridge over the crocodile pond. The dyno markers stand 0.14 above the
  planks, which `--harbor` lowers with B: the collision of B's dyno objects is not lowered (#147).
- `captures/blender_logic_cgate.jpg` (`top:3.4,-2.5,14`, collision): C's ground ends at x 3.4 north of the gate,
  A's takes over west of it.
- `captures/blender_logic_top_coll.jpg`: every ground of the merged harbor by surface type; the stand-ins are in the
  hidden `stand-ins` collections.
- `captures/blender_logic_pier.jpg`: rails, gizmos, walking graph and locators over A's pier.

## Export: a new model in a scene of the game

```sh
blender -b --python tools/blender_editor.py -- export my.blend \
    --object Crate=levels/hub/hub_a/hub_a_nxg.gsc \
    --object Crate=levels/hub/hub_a/freeplay/hub_a_freeplay_nxg.gsc \
    --ground Crate.ground=levels/hub/hub_a/tech/hub_a_tech_terr.dno --out build/props
python tools/props.py build/props/PATCH.DAT build/props [<base PATCH.DAT>]
```

Each `--object` adds a Blender mesh object to a scene of the game, written under its archive path in `--out` (the
day and the night harbor are two scenes: name both). Each `--ground` adds the faces of an object to a ground
collision (`<path>.json` in `--out`: faces in game space with their outward normal; faces turned down are left out).
A plain box with the model's transform makes a good collision object, hidden from render (`Crate.ground`): the
model's bevels are not worth the faces. `tools/props.py` then builds a PATCH.DAT with them: scenes replaced, faces
added (`tools/terr.py`, `add_faces`) to the ground as the base PATCH.DAT has it (in the merged harbor, A's ground is
already cut), or as the game has it. Both harbors share A's ground. Blender's Python has no PIL: the PATCH.DAT is
built by the system Python.

The object is added to the draw it stands on (`ground_draw`: the opaque draw with the highest triangle under its
origin), with `nu20.extend_draw`: it gets that draw's material and texture, its UVs map onto that texture, and each of
its vertices takes the baked colour and light of the nearest vertex of the draw, so it is lit like what it stands on.
Positions, normals and tangents are its own, in the draw's space (through the draw's placement). The draw's box and
`BNDS` entry grow to hold it; no other draw moves. Blender's triangle order is kept: checked in game, the other one
shows the inside of a box.

Checked: a crate of 0.16 on Hub_A's pier, before (`captures/blender_crate_before.jpg`), after by day
(`blender_crate_after.jpg`, `blender_crate_close.jpg`) and by night (`blender_crate_night.jpg`), and its Blender
render (`import` of the exported scene). The player still walks on the pier.

**Ground**: the new faces go into the leaf of the nearest face of the ground, as triangles, with the attributes of the
nearest faces turned the same way (the top of a box on the pier takes the pier's surface type, so its footsteps);
the format and what is not decoded are in [seamless-harbor.md](seamless-harbor.md#walking-between-the-zones) ("Ground
collision format"). Checked in game with the crate, 0.4 x 0.12 x 0.4: the player stands on it by day and by night
(`captures/blender_ground_on.jpg`, `blender_ground_night.jpg`), jumps on it from the pier, walks off it, is stopped by
its sides (`blender_ground_side.jpg`), and Will follows (`blender_ground_follow.jpg`).

Not yet: a texture or material of its own (a draw's are used).

**What did not work**, kept for whoever tries again:

- A scene of its own, written from the torch compass icon (`levels/compassicons/icon_torch_nxg.gsc`, two draws, one
  shared buffer set) and added as a scene resource of `hub_a_tech.led`: the game loads it (`seam file` in
  `remaster.log`) and draws nothing, even 30 times bigger. Its draws are specials (past the `0x87`, see
  [nu20.md](nu20.md)), drawn only on request; moved into its material block, still nothing.
- **The merged harbor takes no tenth scene.** Its `hub_a_tech.led` lists nine (A_TECH, B, B_TECH, B_TERR, C, C_TECH,
  C_TERR, A_TERR, A_CAM). A tenth before A_TERR, even the torch icon unchanged, loads but A's ground is gone: the
  player falls through the pier at (-10.3, -4.3). After A_TERR the game crashes on load (`seam crash at 7f80d7`).
  The game's original three-scene `hub_a_tech.led` with a fourth works. The size of that list in the exe is not
  found yet: adding to a scene already loaded avoids it.

## Export: an imported scene, edited

```sh
blender -b --python tools/blender_editor.py -- import levels/hub/hub_a/hub_a_nxg.gsc \
    levels/hub/hub_a/freeplay/hub_a_freeplay_nxg.gsc --blend harbor.blend
# edit harbor.blend: move objects, add meshes with a material of the scene
blender -b --python tools/blender_editor.py -- export harbor.blend \
    --scene levels/hub/hub_a/hub_a_nxg.gsc --scene levels/hub/hub_a/freeplay/hub_a_freeplay_nxg.gsc --out build/props
python tools/props.py build/props/PATCH.DAT build/props [<base PATCH.DAT>]
```

`--scene` writes back a scene imported in the .blend (its collection keeps the archive path) with what changed in
Blender, starting from the game's bytes:

- **Unchanged**: the game's bytes, byte for byte (checked on the day and the night harbor, 46.8 and 46.9 MB). Each
  imported object keeps its matrix as Blender stored it at import (`nu20_basis`; Blender keeps location, rotation and
  scale, not the file's floats), and only an object that moved from it is written.
- **Moved**: its `DISP` matrix (`nu20.set_matrix`), the `BNDS` item of each placement that uses it (the world box,
  `nu20.set_bnds`) and, for a draw past the `0x87`, its special (found by its copy of the old matrix; not for an
  identity matrix, which many share). A matrix shared by several objects moves them all.
- **New mesh object**: added with `export_into`. A material of the scene (each imported material keeps its index,
  `nu20_index`) sends it to the nearest draw with that material; it is lit like the draw it stands on (the baked colour
  and light of its nearest vertex), not like the draw it joins. Without one, it joins the draw it stands on, as above.

Checked in game on Hub_A's pier: a hut (walls of `millWall` bricks, a roof of the pier's planks) and the map board's
frame raised by 0.6 (its posts' ropes, two specials, with it), before (`captures/blender_scene_before.jpg`), after by
day (`blender_scene_after.jpg`, `blender_scene_moved.jpg`) and by night (`blender_scene_night.jpg`). The map picture
inside the frame stays: it is not part of this scene. A first try with the sea wall's rocks (`seaWallRocks`) came out
almost black: that draw is under the water and its baked light is dark, hence the light of the ground.

Not yet: deleting an object, a new draw with a material or texture of its own (an object always joins a draw).

## Not yet

A whole new level (#177).
