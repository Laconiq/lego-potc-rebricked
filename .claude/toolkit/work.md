# work: Rebricked specifics

## Where to work

The main folder stays on `dev` and is often shared by several sessions: never switch branches there. If it holds changes
you do not recognize, work in a worktree:

```bash
git fetch origin
git worktree add ../lego-potc-<id> -b <branch> origin/dev
```

To deliver from that worktree, without a PR: `git fetch origin && git rebase origin/dev`, check again, then
`git push origin HEAD:dev`. Then remove the worktree and the branch. The main folder catches up with
`git merge --ff-only origin/dev`; if git refuses because of changes in progress, do not force it and report it.

## Build and look

- `tools/dev.sh`, `ab.sh`, `game.py` and `tour.py` act on the folder that contains them: run from a worktree, they build its sources
  and store images in its `captures/`. `tools/saves.sh` deliberately keeps a single save library, in the main folder: it
  survives the removal of the worktree.
- The Steam-installed game is shared, and `tools/dev.sh build` copies the DLL and shaders into it: before using it or
  restarting the game, check that it is not running for another session (`Get-Process LEGOPirates`). If it is, ask.
- In order: `tools/dev.sh build`, `start`, then `tools/ab.sh <name>` and **open** `captures/<name>_ab.jpg`.
  After a shader-only change, `tools/dev.sh fx` hot-reloads and shows the errors.

- To reach a place or a state, do not ask Bastien to play: `python tools/game.py` starts the game, moves, changes level,
  gives bricks or Red Hats, reads variables and memory, and captures (README.md, "Driving the game from the command line").
  Wait for a state (`game.py wait`), never for a fixed time.
- `docs/memory/` lists the known addresses, structures and script actions. Look there first; whatever you work out, add it to
  `symbols.tsv` in the same commit.

## Before closing the issue

1. `CHANGELOG.md` up to date if the player sees a difference (rules in `AGENTS.md`).
2. `Closes #<n>` in the commit message, then check that the issue is closed and remove the `in-progress` label.
