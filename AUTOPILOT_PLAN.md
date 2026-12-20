# Autopilot plan: Blender as the editor (#168)

- Branch: `feat/blender-editor` (worktree `S:\Git\lego-potc-blender`), from `origin/dev` at `5a8ec88`
- Order: #169 → #174 → #175 → #170 → #171 → #172 → #173 → #176 → #177
- This file is removed before the branch is rebased onto `dev`.

## Tickets

- [x] #169 Read every mesh of the big level scenes: `tools/nu20.py`, `docs/nu20.md`
- [x] #174 Decode NU20 materials (`UMTL`) and their shaders: decoded; the render check is done with #175 (the
  material of a draw is named by `DISP`)
- [x] #175 Decode the display list (`DISP`) and its instances: decoded on 2,017 scenes; render vs game with #170
- [ ] #170 Blender add-on imports the harbor scenes with their textures
- [ ] #171 Blender add-on shows ground collision, camera rails and gizmos
- [ ] #172 A new model made in Blender is drawn in the harbor
- [ ] #173 The player can walk on a ground exported from Blender
- [ ] #176 Grow an existing scene from Blender
- [ ] #177 Export a whole new level from Blender

## REPRENDRE ICI

Next: #170 with the render checks of #174 and #175. `tools/blender_editor.py` (untracked) imports a scene (meshes,
materials, textures, DISP placements) and renders `top` or a camera view headless. Isolated game:
`S:/Git/lego-potc-blender-game` (exe `LEGOPiratesBlender.exe`, made by `build/blender-editor/setup_game.py`), used with
`GAME=/s/Git/lego-potc-blender-game python tools/game.py start level=Hub_A pads=0 pad=1`, then `game.py state`,
`tp`, `shot`. Compare a game capture with a Blender render from the same camera.

Worktree setup (not committed): `extracted/` and `build/teague/` are junctions to the main folder's.
