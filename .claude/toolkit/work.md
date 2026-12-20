# work: Rebricked specifics

## Where to work

The main folder stays on `dev` and is often shared by several sessions: never switch branches there. If it holds changes
you do not recognize, work in a worktree:

```bash
git fetch origin
git worktree add ../lego-potc-<id> -b <branch> origin/dev
```

To deliver from that worktree, without a PR: `git fetch origin && git rebase origin/dev`, check again, then
`git push origin HEAD:dev`. The main folder catches up with
`git merge --ff-only origin/dev`; if git refuses because of changes in progress, do not force it and report it.

**Before creating a worktree**, clear what earlier sessions left behind:
`python tools/worktree_cleanup.py --sweep` (`--dry-run` to see first). It only removes a worktree whose commits are all on
`origin/dev`, with nothing uncommitted, no game running from it and nothing touched in the last 6 hours, plus orphan game
copies and empty shells. Name an isolated game copy `../lego-potc-<id>-game`, or put it in the worktree's `build/<task>/`,
so that the cleanup finds it.

**As soon as the work is on `dev`, clean up without asking**, from the main folder:

1. Close the isolated copy of the game with `GAME=<copy> bash tools/dev.sh stop`.
2. `python tools/worktree_cleanup.py ../lego-potc-<id>`. It refuses if a commit is not on `origin/dev`, a change is
   uncommitted or a game runs from it. Otherwise it moves the worktree's `captures/` to `captures/lego-potc-<id>/`
   (sort them: keep only what a vote or a document needs), removes every junction on its own (`extracted/`,
   `.agents/skills`, `build/*/ui`: their targets stay intact), then the worktree, the local and remote branch, and the
   isolated copy `../lego-potc-<id>-game`. Never `git worktree remove --force` by hand.
3. Delete any other temporary worktree or `build/<task>/` folder made for a build or a comparison.

Work that is paused or not yet on `dev` keeps its worktree and its copy: say so in the issue.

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

1. Worktree, branch and isolated copy removed with `tools/worktree_cleanup.py` (above), unless the work is paused.
2. `CHANGELOG.md` up to date if the player sees a difference (rules in `AGENTS.md`).
3. `Closes #<n>` in the commit message, then check that the issue is closed and remove the `in-progress` label.
