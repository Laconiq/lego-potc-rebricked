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
    --harbor --blend build/<task>/harbor.blend \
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

## Not yet

Collision, camera rails and gizmos (#171), export (#172, #173, #176, #177).
