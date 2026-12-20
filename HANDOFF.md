# Handoff: Blender as the editor (#168)

Branch `feat/blender-editor` (worktree `S:\Git\lego-potc-blender`), from `origin/dev`, pushed. Nothing merged.
All nine tickets are done, each with a comment on its issue (what is done, how to check, what is left). The issues
stay open for Bastien.

| Ticket | Commit | State |
| --- | --- | --- |
| #169 read every draw of NU20 scenes | c91d1a4 | done |
| #174 materials, textures, shader cache | 128ecf6 | done |
| #175 display list (placements) | 0054028 | done |
| #170 import the harbor into Blender | 7e6e01d | done, checked by Blender render |
| #171 logic overlays (collision, rails, gizmos, AI) | 8a79809 | done, checked by Blender render |
| #172 a Blender model added to a scene | 459e38a | done, checked in game |
| #173 a Blender object added to a ground | 73b80e6 | done, checked in game |
| #176 an imported scene written back, edited | cba1edd | done, checked in game (day and night) |
| #177 a whole new level from Blender | a146fc3 | done, checked in game (room, camera, door both ways) |

## Captures

Moved to the main folder's `captures/` (all `blender_*.jpg`). For #177: `blender_level_room.jpg`,
`blender_level_corner.jpg`, `blender_level_front.jpg`, `blender_level_enter.jpg`, `blender_level_back.jpg`.

## To review before the rebase onto dev

- The docs: `docs/blender-editor.md` (the whole workflow, "A level of its own" last), `docs/nu20.md`,
  `docs/seamless-harbor.md` (door record corrected: 10 zero bytes at the end; arrival by door name), `docs/sdk.md`.
- `tools/terr.py`: a ground face's 12-bit value is learnt from the game's grounds (`code_table`), not decoded.
- `tools/level.py` uses Hub_D as the template and Hub_A's day lighting.
- No CHANGELOG line: nothing changes for the player (development tools only).
- Remove `AUTOPILOT_PLAN.md` and this `HANDOFF.md` before the rebase, and the worktree's junction `extracted`
  (to the main folder's `extracted/`) before `git worktree remove` (`python tools/worktree_cleanup.py`).

## Left for later (in the issue comments)

- Night harbor: no door to the new level yet (#186).
- A scene written from nothing (the new level still uses the template's draws: five materials at most).  (#185)
- The two u16 of a ground face, deleting an object from a scene.
