# LEGO POTC Rebricked

Rules for agents working in this repository: Claude Code reads them through `CLAUDE.md`, ChatGPT (Codex) directly.

A graphics mod for the PC game LEGO Pirates of the Caribbean: a proxy `d3d9.dll` that replaces shaders, render targets
and interface textures. How it works, how to build it, and the tools: `README.md`. The mod is not released yet.

Before adding an effect, a texture or a setting, read [the SDK guide](docs/sdk.md): which tool to use at which step.

## Project language

Use English for documentation, `CHANGELOG.md`, new code comments and identifiers, commit messages (type, scope and
subject), issue titles, bodies and comments, labels and release texts. Older commits stay as they are. Talking with
Bastien in chat stays in French.

## In-game settings localization

- Every new or changed player setting must ship in **every language and regional variant supported by the game** in
  the same commit. Translate categories, labels, value names, help, reset actions, confirmations and restart notices.
  Keep configuration keys stable.
- Follow the game's `LanguageVal` through `Guides::GameLanguage()`. Use the language columns of `stuff/text/text.csv`
  and the locale mapping in `tools/guides.json` (currently 13 languages, 16 variants). Share identical wording across
  regions where appropriate. English is a safety fallback for unknown IDs or missing text. Fallback does not count
  as translation coverage.
- Before marking the change complete, check that every supported locale resolves all changed strings and that the
  game displays them without clipping or missing glyphs, including Cyrillic.

## Agent configuration

The source is this file and `.claude/`. `CLAUDE.md` imports this file and highlights the localization rule. A project
rule goes here and a project skill in `.claude/skills/<name>/SKILL.md`. Run `python tools/agent-config/sync.py` once per
clone or worktree, then after any change to `.claude/agents/`, hooks or `.mcp.json`, and when the first skill is created
(`--check` says what is out of date). `.agents/` and `.codex/` are generated: never edited by hand, never committed.

## Texture proofs

For model or print work, start with [the print lab](docs/print-lab.md) and its measured batch table.
The shared roles [mesh-reader](.claude/agents/mesh-reader.md) and [print-artist](.claude/agents/print-artist.md)
cover geometry and artwork respectively. Reuse unchanged captures and check the vote revision before reworking a print.
Keep proposals in `captures/` until selected. For every new or revised model print, capture both in-game
before/after angles with `tools/print_game.py` in the dedicated worktree before rebuilding the gallery.
Verify both angles visually. Distinguish the Port Royal test rig from the original gameplay or cutscene.

## Completion

Anything the mod adds that counts in the game's completion percentage (a character for sale, an outfit, a collectible)
must stay reachable, or a finished save can never reach 100% again. For characters, `python tools/check.py roster`
checks it and the expected total; read the "Completion" section of [docs/characters.md](docs/characters.md) before adding one.

## Character portraits

Use [portrait-sync](.claude/skills/portrait-sync/SKILL.md) whenever a character model, print, face,
hair, headgear or outfit changes, including changes made through a generator. Check every shared variant
and alias. Update visible details in the HUD and selection portraits in the same change. Record why a
change outside the frame needs no update. Open the local comparison for Bastien and wait for approval
before accepting artwork or merging. The shared Stop hook checks the worktree and commits since session start.

## Branches

- `dev`: the working branch. Commits go straight there, without a PR.
- `main`: empty until the first release. It only moves on request, to publish.
- **Linear history, rebase only**: never a merge commit on `dev` or `main`. To catch up: `git pull --rebase` (or
  `git fetch origin && git rebase origin/dev`), never `git merge` without `--ff-only`. A pull request is merged with
  "Rebase and merge". GitHub refuses a push that contains a merge commit.
- Conventional Commits in English.

## Issues

The backlog is the issue list of `Laconiq/lego-potc-rebricked`. No parallel list in a file.

- **Record**: the `create-ticket` skill of the `workflow` plugin, or `gh issue create` in English with a type label and a
  domain label. Everything noticed and left for later goes there: a bug seen in passing, an untested level, a value to
  tune by eye.
- **Work on**: the `work` skill of the same plugin (`/work 12`). Configuration: `.claude/toolkit.json` and
  `.claude/toolkit/work.md`.
- **Close**: `Closes #12` in the commit message; the issue closes when the commit lands on `dev`.
- A defect also visible in the game without the mod gets the extra label `original-game`.
- "What is left to do?": answer from `gh issue list`.

## The editor: a sister project

Game-file work (archives, scenes, collision, level files, gizmos, characters) belongs to our own editor,
[Rebricked Studio](https://github.com/Laconiq/rebricked-studio) (local clone `S:\Git\rebricked-studio`, private while
it is tried out, public later). It is written in Rust: a format crate with one version layer per TT Games title, from
LEGO Star Wars: The Complete Saga to the newest title the formats allow, a CLI, a Python module for Blender and, later,
its own editor window. This mod is its first user.

- **The mod goes through the editor.** A map or character change uses the editor. If the editor cannot do it, file an
  issue in the editor repository (label `mod`) and extend it, instead of writing a one-off script here.
- **Tools move one at a time.** The format code of `tools/` (`dat.py`, `lz2k.py`, `patchdat.py`, `led.py`,
  `seamless_patch.py`, `characters.py`, the Blender add-on's scene and collision readers and writers, the Teague builders,
  the archive reading of the pack scripts) moves to the editor. Format findings so far are in `docs/nu20.md`, on the
  `feat/blender-editor` branch until it is merged.
  A Python tool is retired only once the editor gives byte-identical output. Game driving, captures, the HD pack
  pipeline, releases and the DLL stay here.
- **The two projects file issues in each other.** The mod files what it needs from the editor in the editor
  repository. The editor files an `editor` issue here when a feature is ready to adopt or a tool can be retired. Each
  issue links its counterpart.
- **Nothing from the game goes into the editor repository**: no extracted file, texture or dump. Its tests read a local
  game install, and its public CI runs on synthetic files.

## Patch notes: keep them up to date with every change

`CHANGELOG.md` will be the patch notes at release. **Any task that changes what the player sees, hears or can do updates
it before being declared done, in the same commit as the code.**

- **The reference is the original game**, not yesterday's build. Fixing a defect introduced by the mod and never released
  adds no line: if needed, fix the line of the effect concerned.
- **One line per effect, always current.** If an effect changes, edit its line; if it is removed, delete the line.
- **"Original game bugs fixed"** is reserved for defects seen in the game without the mod (F9 in original mode, or better,
  without the DLL): these are the closed `original-game` issues.
- **"In progress"** receives what is coded but not checked in game. Move the entry up to "Unreleased" after looking at a
  before / after capture (`tools/ab.sh`).
- **Write for a player**: what they see first, a figure checked in the code if useful. No source file, function or shader
  name, no issue number.
- **Add nothing** for a refactor, a development tool or documentation.
- **The "Features" list at the top of `README.md` sums up the patch notes** in a few lines. When a change adds, changes or
  removes an effect a player would look for first, update that list in the same commit. Nothing from "In progress".

When a version is released, and only on request (`release` skill): rename "Unreleased" to `## 1.0.0 (YYYY-MM-DD)`, summarize the bugs still
open under "Known limitations", and open a new empty "Unreleased" section above. From then on, the reference becomes the
last released version.

## Delivery

- **A zip and an `.exe` installer, with the same content**: the zip for those wary of an `.exe`, the installer for
  convenience. The HD texture pack is separate from the base mod. Textures are shipped, not generated on the player's
  machine.
- **Do not modify the game's files as long as another solution exists.** In order: replace in memory from the DLL;
  otherwise, have the game read a file placed in `remaster/`; as a last resort and with Bastien's approval, a patcher that
  checks the version, backs up the original and can restore it. The zip should then contain that patcher.

## Classic mode: for us, never for the player

- **The released version has a single mode: the remaster.** Whoever wants the original game uninstalls the mod.
- The original / remaster toggle (F9) is for development: comparing, settling "mod or original game?", and taking the
  before / after captures that show what the mod brings. Keep it working in the development build.
- In the released version, nothing gives access to it: no key, no menu line, no `remaster.ini` setting.
- Do not present it as a feature of the mod: not in the patch notes, nor on the release pages.

## Launching the game

- **Never through Steam** (`steam://…`): if a copy of the game is already running, Steam starts no other and says nothing.
  `tools/dev.sh start` launches the exe directly with `SteamAppId=311770`, and several copies can run together.
- **Always muted**: Bastien must not hear every test. `tools/dev.sh start` mutes the game, and only the game. For an
  isolated copy, go through `tools/play_muted.ps1 <exe>` (with `SteamAppId=311770`), never the bare exe.
  `tools/dev.sh start sound` only if the test is about sound, or if Bastien asks to hear it.
- A session that needs its own game works in a worktree and an isolated copy, with a renamed exe, so that
  `tools/dev.sh stop` only closes its own.
- A player setting is a row of the `g_opts` table (`src/menu.h`): it is displayed, read and saved.

## Work folders: clean up after yourself

- **One folder per task, never loose files.** Throwaway scripts, dumps and test copies go in `build/<task>/` (issue
  number or short name), not at the root of `build/` nor in the repository root.
- **An isolated game copy links the big files**: hard links (`mklink /H`, `os.link`) for `GAME*.DAT`, never a full
  copy (12 GB each). Only a file the test really modifies is copied.
- **When the task ends** (commit on `dev`, issue closed, branch abandoned), the session that created them deletes its
  `build/<task>/` folder, its isolated game copy, its worktree (`git worktree remove`) and its merged branch. Keep only
  what a commit or a document needs; proposals waiting for a vote stay in `captures/`.
  `python tools/worktree_cleanup.py <worktree>` does it safely; `--sweep` clears the leftovers of earlier sessions.
- **Never delete what another session uses**: a worktree touched in the last hours, a game still running, a folder
  you did not create. Long-lived exceptions: the print lab worktree (`docs/print-lab.md`), `build/ui`,
  `build/ui-test`, `build/pads-game` and the downloaded tools (`build/SDL3-*`, `build/realesrgan`).

## Good to know

- **A test must never be able to fill the disk** (290 GB written by mistake on 2026-12-16). Every Python test script
  starts with `import guard; guard.limit()`; any other test command that writes files, even a throwaway one, runs through
  `python tools/guard.py <command>`. Beyond 2 GB written, 10 GB lost on the disk or 10 minutes, everything is stopped.
  Raise a limit only if the test needs it. Fake huge file: `fsutil file seteof` on a sparse file, never `truncate()`,
  which really writes the zeros.
- Several sessions often work in this folder at the same time. Reread a file right before changing it, commit only your
  own changes (`git commit -- <files>`), never revert changes you do not recognize, never switch the branch of the main
  folder.
- `extracted/`, `captures/`, `backup/` and `build/` contain game content or derive from it: never commit them.
- **The installed game stays normally playable by Bastien.** Never put a `[dev]` section in Bastien's `remaster.ini`: run tests
  through `tools/dev.sh start [key=value...]`, which uses `remaster/dev.ini`. If the tool answers that the player is in a
  game ("the player is in a game", exit code 3), wait or use an isolated copy of the game, do not close Bastien's game.
- **The player's save (100% completion) is untouchable.** It lives in
  `%APPDATA%/DisneyInteractiveStudios/LEGOPirates/SavedGames`, shared by every copy of the game without a `[dev]` option.
  With a `[dev]` option, the game uses `remaster/profile/` and `tools/saves.sh` stores and restores named states
  (`README.md`). Before saving during a test, check that `remaster.log` starts with `separate saves`: an older DLL
  still writes to the real save. Backup copies never to be modified: `backup/saves/2026-12-16_100pourcent/` and
  `Documents/Sauvegardes LEGO Pirates/`.
