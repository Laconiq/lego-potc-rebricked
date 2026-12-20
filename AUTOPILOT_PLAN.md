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
- [x] #172 A new model made in Blender is drawn in the harbor: `export` + `tools/props.py`, captures `blender_crate_*`
- [ ] #173 The player can walk on a ground exported from Blender
- [ ] #176 Grow an existing scene from Blender
- [ ] #177 Export a whole new level from Blender

## REPRENDRE ICI

Next: #173 (walk on a ground exported from Blender): add the crate's top (or a ramp) to the collision of A
(`hub_a_tech_terr.dno` in the merged PATCH, or the original's for the plain test); start from
`seamless_patch.meshes` (the reader of `_terr.dno`) and write a mesh into it. Test PATCH base:
`build/blender-editor/PATCH.orig.DAT` (the game copy's), crate scenes in `build/blender-editor/out/`.

Worktree setup (not committed): `extracted/` and `build/teague/` are junctions to the main folder's; `captures/` of
the worktree holds the session's captures (move them to the main folder's `captures/` at the end).
