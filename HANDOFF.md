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
| #186 a door from the night harbor | 3c2107b | done, checked in game by day and night, both ways |
| #185 a scene written from nothing | 18bd8dd | done, checked in game (7 materials, door back to the harbor) |

## After the first session (2026-12-20)

- Branch rebased onto `origin/dev` (5a8ec88 + 3), pushed.
- #186: two doors in the room (day, night) and a `.git` switching them on `CurrentDayNight`; door heading (u16 in the
  flags) and 16-byte target field found (docs/seamless-harbor.md). 4c2270e: untextured materials take their Base Color.
- Test kit kept for #185: `build/185/make_room.py` (writes `room.blend`, door on a side wall), isolated game copy
  `S:\Git\lego-potc-blender-game` (exe `LEGOPirates_blender.exe`, `pads=0`). Night test: `game.py load`,
  `var CurrentDayNight 1`, `goto Hub_A_Freeplay`; the door is opened walking east at (-5, 0.061, -3.6).

- #185: `nu20.new_scene` / `nu20.Writer` (docs/nu20.md, "Writing a scene from nothing"). Test scripts in `build/185/`
  (`roundtrip.py`: icon_torch rewritten against the game's bytes; `try.sh` + `door.sh`: load and leave in game).
  #188 opened for the triangle size in the two older writers.
- A session "Portage de BrickBench" relays Bastien's decision to move the format layer to a Rust crate (CLI + Python
  module); no Python reader is to be added for #170 meanwhile. Cut-over point proposed: after this branch is merged.

## Captures

Moved to the main folder's `captures/` (all `blender_*.jpg`). For #177: `blender_level_room.jpg`,
`blender_level_corner.jpg`, `blender_level_front.jpg`, `blender_level_enter.jpg`, `blender_level_back.jpg`. For #185:
`blender_level_scene_from_nothing.jpg`.

## To review before the rebase onto dev

- The docs: `docs/blender-editor.md` (the whole workflow, "A level of its own" last), `docs/nu20.md`,
  `docs/seamless-harbor.md` (door record corrected: 10 zero bytes at the end; arrival by door name), `docs/sdk.md`.
- `tools/terr.py`: a ground face's 12-bit value is learnt from the game's grounds (`code_table`), not decoded.
- `tools/level.py` uses Hub_D as the template and Hub_A's day lighting.
- No CHANGELOG line: nothing changes for the player (development tools only).
- Remove `AUTOPILOT_PLAN.md` and this `HANDOFF.md` before the rebase, and the worktree's junction `extracted`
  (to the main folder's `extracted/`) before `git worktree remove` (`python tools/worktree_cleanup.py`).

## Left for later (in the issue comments)

- The two u16 of a ground face, deleting an object from a scene.
