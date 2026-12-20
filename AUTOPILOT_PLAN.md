# Autopilot plan: Blender as the editor (#168)

- Branch: `feat/blender-editor` (worktree `S:\Git\lego-potc-blender`), from `origin/dev` at `5a8ec88`
- Order: #169 → #174 → #175 → #170 → #171 → #172 → #173 → #176 → #177
- This file is removed before the branch is rebased onto `dev`.

## Tickets

- [x] #169 Read every mesh of the big level scenes: `tools/nu20.py`, `docs/nu20.md`
- [x] #174 Decode NU20 materials (`UMTL`) and their shaders: decoded; the render check is done with #175 (the
  material of a draw is named by `DISP`)
- [x] #175 Decode the display list (`DISP`) and its instances: decoded on 2,017 scenes; render vs game with #170
- [x] #170 Blender add-on imports the harbor scenes with their textures: `tools/blender_editor.py`,
  `docs/blender-editor.md`; pier render vs game in `captures/blender_pier_side.jpg`
- [x] #171 Blender add-on shows ground collision, camera rails and gizmos: `--logic`, captures `blender_logic_*`
- [ ] #172 A new model made in Blender is drawn in the harbor
- [ ] #173 The player can walk on a ground exported from Blender
- [ ] #176 Grow an existing scene from Blender
- [ ] #177 Export a whole new level from Blender

## REPRENDRE ICI

Next: #172 (a new model made in Blender drawn in the harbor): write a mesh, its material and texture into a scene
(`hub_a_nxg.gsc` or a new scene listed in `hub_a_tech.led` with `led.add_scenes`), shipped in `remaster/PATCH.DAT`
(`tools/patchdat.py`), checked in the isolated game. Writing needs a NU20 writer (the reader is symmetric; ids global).

Worktree setup (not committed): `extracted/` and `build/teague/` are junctions to the main folder's; `captures/` of
the worktree holds the session's captures (move them to the main folder's `captures/` at the end).
