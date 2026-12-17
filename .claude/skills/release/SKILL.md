---
name: release
description: "Releases a version of Rebricked from start to finish: patch notes and version number, dev onto main, draft GitHub release, publication, automatic upload to Nexus Mods, then updates in Chrome everything on the Nexus page that the API cannot change (description, tags, images, video). Use for « /release 0.9.2 », « fais une release », « sors la version », « publie la 1.0 », « mets à jour la page Nexus », « la release est passée, mets Nexus à jour », “release a new version”, “update the Nexus page”."
argument-hint: "[version, or \"nexus\" for the Nexus page alone]"
---

# Release Rebricked

Read first: `AGENTS.md` (Patch notes, Delivery), README "Release packages", `release/nexus.md`.
Talk to Bastien in French; everything written in the repository or on the pages is in English.

With `nexus` as argument, or when the release is already published, go straight to step 4.

**NEVER without Bastien's explicit go in the current conversation**: moving `main`, publishing the GitHub release, clicking
"Publish" on Nexus, putting a video on YouTube. Asking for a release is the go for `main`, not for the publications.
**NEVER** read, display or paste the Nexus API key: it lives in the `NEXUSMODS_API_KEY` secret. If it is missing or
refused, Bastien sets it himself.

## 1. Prepare

1. `git fetch`, then check that `dev` is up to date and that its work is meant to ship. List what "Unreleased" announces.
2. In `CHANGELOG.md`, rename "Unreleased" to `## x.y.z (YYYY-MM-DD)`, summarize the open bugs under "Known limitations" and
   open an empty "Unreleased" above. Same number in `VERSION` (`src/version.h`).
3. Bring up to date, against the patch notes: the README "Features" list, `release/nexus.md` (summary, description, tags),
   `release/steam-guide.md`, `release/CREDITS.txt`. Nothing from "In progress", unless Bastien asks for it.
   **The Nexus description is exhaustive**: every line of every released version of `CHANGELOG.md` has its own there, small
   comforts included (skipping cutscenes, DualSense light bar...). Go through the new section line by line: add, correct or
   remove the matching line, in its category. Never just a summary of the latest version.
4. Before / after images: `GAME=<isolated copy> python -B tools/media.py take` replays `release/scenes.json`. Add a scene for
   each new visible effect, then show it in `release/nexus.md` and in the README. **Open every image** before keeping it:
   subject in view, characters facing the camera, nothing in the way, no interface. Poses change all the time: for the scenes
   with several takes, open `captures/media/<scene>_takes.jpg`, then `pick <scene> <number>` the best one. Then `python -B tools/media.py publish`: `media/` is the single set, shown by the README,
   the notes and the Nexus page. All of them are made again at **every** release, even if nothing seems to have changed.
   Video: `GAME=<isolated copy> python -B tools/film.py take`, then open `captures/film/sheet.jpg` and a few moments of the
   film: no menu, no hint on screen, both sides framed alike. To show a new effect, give its scene a `film` length.
5. `python -B tools/media.py check`, `python -B tools/release_notes.py build/notes.md` and `python -B tools/pack_check.py` must pass.
   Commit `chore(release): prepare x.y.z` and push `dev`.

## 2. Draft

1. Start the runner with the `workflow:gh-runners` skill (`up`), then `git push origin dev:main` (fast-forward only).
2. Follow the "Release packages" run to its end. Check the draft: three files, notes, images that load.
3. Show Bastien the draft's link and ask for the go to publish.

## 3. Publish

1. After the go: `gh release edit vx.y.z --draft=false --latest`. This starts `.github/workflows/nexus.yml`.
2. Follow the "Nexus Mods" run to its end. Three jobs, one per file. If one fails, read its log, then
   `gh run rerun <id> --failed`: rerunning everything would upload the other files twice.
   If the upload succeeded but the changelog failed, do not rerun: add the changelog by hand in step 4.
   The API's changelog can take several minutes to show on the page. Reload `/edit/documents` ("More options", Documents)
   before adding one by hand: a second entry for the same version is appended to the first, and every line appears twice.

## 4. Nexus page in Chrome

Only once the "Nexus Mods" run is green. Load the `claude-in-chrome` skill. Editor:
`https://www.nexusmods.com/games/legopiratesofthecaribbean/mods/10/edit/general` (then `/media`, `/files`, `/permissions`).
If Nexus asks to sign in, Bastien does it.

1. **Files**: check what the API did. Three files at the new version, the installer as "Primary", the old versions archived.
2. **General**: version, short description, tags and AI boxes as in `release/nexus.md`. For the full description, take
   `python -B tools/nexus_description.py --json` and set it through the page's own editor:

   ```js
   const ed = sceditor.instance([...document.querySelectorAll('textarea')].find(t => t._sceditor));
   ed.val(TEXT); ed.updateOriginal();
   ```

   The images come with it: they are read from `media/` on GitHub. Check on the public page that all of them load.
3. **Media**: the gallery is a copy of `media/`. "Add image(s)" takes the new `media/*.jpg` (`file_upload`, 10 MB per call at
   most), then remove the previous version's, and say so. The first image is the thumbnail.
   Deleting cannot be undone: ask Bastien first. The images vanish from the page before they are really deleted: wait for
   "Successfully deleted N images" before leaving it, then reload and count.
4. **Video**: Nexus only takes YouTube links. Give Bastien the path of `captures/film/rebricked-<version>.mp4`, a title and a description; Bastien uploads it and
   sends the link, then "Add video link".
5. **Permissions**: touch only if the credits changed. Leave "Does your mod include content created by others?" empty:
   its "Yes" claims a permission nobody gave for the game's textures.
6. Save each tab, wait for "Mod saved successfully", reload and check the values. The page moves while it saves: a click by
   coordinates can miss, so use the button's reference.

Some image titles are refused with "Request failed (403)", even one at a time, while the page shows them as saved (cause
unknown, 2026-12-17). Only a reload tells what was kept. Do not insist: a title is optional. Open the public "Files" tab too: Nexus quarantines an installer (.exe) until its support has
reviewed it; say so to Bastien, and never write to the support without an explicit go.

A published page shows saved changes at once. If it is still "Unpublished", ask Bastien before clicking "Publish".
Large files cannot be sent from Chrome: a file missing from Nexus goes through the workflow, or Bastien drops it on the page.

## 5. Finish

- Look at the public page as a visitor: text, images, files, version.
- If `release/nexus.md` no longer matches the page (tags, limits, IDs), correct it and commit.
- Close the issues the release finishes, open one for everything left to do.
- Tell Bastien, with links: what is online, what was changed by hand, what is missing.
