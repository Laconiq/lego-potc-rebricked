# Capture the same surface twice

Use an isolated worktree, its own muted game copy and a uniquely renamed executable per AGENTS.md.
Point `GAME` at that copy and keep Git Bash on PATH. Hard-link the large DAT archives. If you also
link the pack, replace each trial file by renaming a new private file over the link. Writing through
a link changes the shared pack. Keep the candidate outside all installed game folders.

Run commands under the repository guard. An example session in the isolated worktree follows.

```powershell
python tools/guard.py python -B tools/game.py start level=Hub_A window=1600
Get-Content "$env:GAME/remaster/remaster.log" -First 8
python tools/guard.py python -B tools/game.py raw nohud
python tools/guard.py python -B tools/game.py tp -15.82 0.73 -3.58
python tools/guard.py python -B tools/game.py state
python tools/guard.py python -B tools/game.py raw "still on"
python tools/guard.py python -B tools/game.py raw "shot banka"
```

Check for separate saves and the expected HD filename in the log. Let the camera settle before freezing:
`still on` (F11 by hand) stops the game, the sea, the wind and the clouds, and turns motion blur off. Level entry direction can change the camera. The example position sees the large
plants by the harbor gate when approaching from the pier. Record the settled position and framing.
Use the PNG in `remaster/shots` for the gallery. The higher-level shot command also produces a reduced JPEG.

Keep the mod and the current HD pack active on both sides. F9 changes other effects too. For a matched
pair, use a temporary isolated build that toggles just the target at binding time. In `src/ui.h`:

- Identify the HD pointer in `Attach` by exact filename after validation. Load the trial with the same
  dimensions, format, mip settings and pool. The normal PNG path uses A8R8G8B8 and box-filtered mips.
  Scenery DDS carries its own levels. Keep a separate optional solid marker for locating the target.
- In `Bind`, switch only that pointer using a flag local to the isolated copy. Preserve reference
  ownership, original texture tracking, leaf direction and sail state. Release temporary resources
  on reset. Check the load result. Keep this instrumentation out of production commits.
- Wait several rendered frames after each switch, even with the simulation frozen. Save both PNGs.
  Verify that A is the current HD file and B is the exact proposed file. Inspect them for camera
  drift, ghosting, animated objects crossing the target and unintended changes to other materials.
  If using separate launches instead, recreate the same shot and disclose any framing or lighting drift.

Resume with `tools/game.py raw "still off"` for motion checks and further angles. Review wind and alpha
in motion for foliage. Stop only the isolated instance with `tools/game.py stop`. Copy the selected
files to the main checkout's numbered proposal folder before cleaning up the test worktree.
