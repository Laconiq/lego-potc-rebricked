# Autopilot plan: Blender as the editor (#168)

- Branch: `feat/blender-editor` (worktree `S:\Git\lego-potc-blender`), from `origin/dev` at `5a8ec88`
- Order: #169 → #174 → #175 → #170 → #171 → #172 → #173 → #176 → #177
- This file is removed before the branch is rebased onto `dev`.

## Tickets

- [x] #169 Read every mesh of the big level scenes: `tools/nu20.py`, `docs/nu20.md`
- [x] #174 Decode NU20 materials (`UMTL`) and their shaders: decoded; the render check is done with #175 (the
  material of a draw is named by `DISP`)
- [ ] #175 Decode the display list (`DISP`) and its instances
- [ ] #170 Blender add-on imports the harbor scenes with their textures
- [ ] #171 Blender add-on shows ground collision, camera rails and gizmos
- [ ] #172 A new model made in Blender is drawn in the harbor
- [ ] #173 The player can walk on a ground exported from Blender
- [ ] #176 Grow an existing scene from Blender
- [ ] #177 Export a whole new level from Blender

## REPRENDRE ICI

Next: #175, `DISP` (`0x4d22e0`, version 8). The reader is written (kept aside in
`build/blender-editor/nu20_full.py` while #174 is committed): commands, lists, matrices; it ends before `DLGT` in the
harbor. Then the Blender import `tools/blender_editor.py` (untracked so far) renders the harbor for #174/#175/#170.
`tools/re/emu.py <path> SCENE` runs the game's whole scene reader (about 25 s for hub_a) as the reference.

Worktree setup (not committed): `extracted/` and `build/teague/` are junctions to the main folder's.
