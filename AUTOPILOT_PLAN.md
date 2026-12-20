# Autopilot plan: Blender as the editor (#168)

- Branch: `feat/blender-editor` (worktree `S:\Git\lego-potc-blender`), from `origin/dev` at `5a8ec88`
- Order: #169 → #174 → #175 → #170 → #171 → #172 → #173 → #176 → #177
- This file is removed before the branch is rebased onto `dev`.

## Tickets

- [x] #169 Read every mesh of the big level scenes: `tools/nu20.py`, `docs/nu20.md`
- [ ] #174 Decode NU20 materials (`UMTL`) and their shaders
- [ ] #175 Decode the display list (`DISP`) and its instances
- [ ] #170 Blender add-on imports the harbor scenes with their textures
- [ ] #171 Blender add-on shows ground collision, camera rails and gizmos
- [ ] #172 A new model made in Blender is drawn in the harbor
- [ ] #173 The player can walk on a ground exported from Blender
- [ ] #176 Grow an existing scene from Blender
- [ ] #177 Export a whole new level from Blender

## REPRENDRE ICI

Next: #174, `UMTL` (tag read at `0x48c124`, version 0x38). Mirror its serializer in `tools/nu20.py` the way `MESH`
was (`python tools/re/exe.py dis <address>`; the exe image is `build/exe_mem.bin`, copied from `lego-potc-9`).
`nu20.meshes()` returns the reader positioned at the end of `MESH`: `UMTL` follows after a u32 1.

Worktree setup (not committed): `extracted/` and `build/teague/` are junctions to the main folder's.
