---
name: texture-workshop
description: "Remaster LEGO POTC PC textures one at a time with image generation, in-game comparisons and a local HTML vote. Use for new textures, visual revisions, approvals and continuing the workshop across wood, masonry, props, cloth, vegetation and other HD pack surfaces."
---

# Texture workshop

Work from the repository root. Read AGENTS.md. Keep the conversation and the local review in French.
Use English for project files. Follow the user's latest choice of subject and pace.

## Resume the review

- Inspect `captures/atelier-textures/index.html`, the latest numbered folder and the conversation.
  Identify the texture, attempt and exact candidate hash before acting on feedback. Older reviews
  embed the digest in `rev`. New ones have a versioned JSON manifest and an HTML marker.
- Keep one proposal pending at a time by default. A request to tweak it creates a new attempt.
  A choice to keep the current texture leaves the pack unchanged. On approval, integrate those
  exact bytes. When asked to continue, finish that step before presenting the next texture.
- Use explicit chat feedback or a matching exported vote. With an export, run the gallery command
  below with `--check-vote <file.json>` in place of `--publish`. Read the note too. Browser storage is
  local to the page and can contain test votes. Never infer approval from a default or a stale vote.
  If a reply could refer to more than one candidate, resolve that ambiguity before integration.

## Find a visible target

1. Check the HD pack indexes in `build/ui`. Use the source digest, dimensions and format to tell
   variants apart. Names can be shared across levels or resolutions. Check the matching generator
   and loaded files in the game log. Use a temporary flat marker in an isolated game when unsure
   which surfaces share a texture. Check other uses before choosing distinctive details.
2. Start from the actual current texture. Inspect RGB and alpha separately for cutouts. Use
   `imagegen` with that reference for artwork. Aim for recognizable detail at gameplay distance,
   with restrained color under the game's lighting. Keep the source, prompt and packed proposal in
   `captures/atelier-textures/NN/`. Keep working files in `build/<task>/`.
3. Match the asset contract.
   - Scenery uses `tools/scenery.py` and `scenery.txt`. Preserve UV landmarks, tiling, plank or
     mortar spacing and alignment with existing relief. Check repeats and distant mip levels.
     For DDS, compare the actual compressed result, including the mip chain.
   - Foliage uses `tools/foliage.py` and `foliage.txt`. Preserve the root edge encoded in the filename
     and the expected RGBA dimensions. Request transparent output, check gaps, coverage, cut tips
     and color bleeding around edges at smaller scales. Check light and dark backgrounds, wind and
     backlighting. Disclose silhouette or density changes.
   - For sails, preserve tear masks and rigging alignment. For cloth, props and interface atlases,
     keep UV islands, padding, alpha meaning, labels and neighboring cells intact. Follow the owning
     generator and index. Route model prints through `docs/print-lab.md` and the required paired
     captures. Use `portrait-sync` for affected portraits. Keep their review gates intact.
4. Follow [the capture procedure](capture.md). Review every pair. If the change is invisible at
   playing distance, try another angle, improve the artwork or say so. A crop supplements a full view.

## Build and open the HTML

Use a fresh numbered directory for a new subject and a new version within it for each revision.
Keep previous images and manifests intact. Put all files used by a manifest in its directory.
Example `captures/atelier-textures/11/v1.json` structure, with the hash computed from the actual
PNG or DDS tested in game using `(Get-FileHash $candidate).Hash.ToLowerInvariant()` in PowerShell.

```json
{
  "title": "Les grandes feuilles du port",
  "texture": "lw_beachplant1_diff",
  "candidate": "leaf-v1.png",
  "revision": "19a407a20d1bb1d0567479817bded3e2bb9bef17784e7107a16af9ac0779c96c",
  "summary": "Les nervures sont plus fines et la touffe est plus dense.",
  "context": "Captures PC · Hub_A · Pack HD actif des deux côtés.",
  "source": "leaf-source.png",
  "prompt": "leaf-prompt.txt",
  "views": [
    {"label":"En jeu","a":"banka.png","b":"bankb.png","split":14,"caption":"Regarde en bas à gauche."},
    {"label":"Détail","a":"banka.png","b":"bankb.png","zoom":245,"x":0,"y":87,"caption":"Observe les pointes."},
    {"label":"Texture","a":"leaf-hd.png","b":"leaf-v1.png","matte":true,"caption":"Vérifie les contours."}
  ]
}
```

`source` and `prompt` are optional. Zoom, background position and split are percentages. For a revision
include the previous attempt as an additional pair, with explicit `left` and `right` labels.
Use the same direct comparison with the current HD pack. For DDS, provide decoded PNGs for the flat view.
Record the source index row, level and reproducible camera position in the manifest or its local folder.

```powershell
$review = 'captures/atelier-textures/11/v1.json'
python tools/guard.py python -B .claude/skills/texture-workshop/scripts/gallery.py $review --publish
```

This writes a versioned HTML archive and the local index. Omit `--publish` to build only the archive.
If a legacy index has no identical archive, preserve it and its links first. Test each view, slider,
A/B shortcuts, vote persistence and JSON export in an isolated browser profile. Confirm the status
is pending in a fresh profile. Then open the local page for Bastien automatically.

```powershell
Invoke-Item -LiteralPath 'captures/atelier-textures/index.html'
```

Link the page in chat. Stop for the vote before changing the shared pack, shipping assets or proceeding
to another proposal. Leave the review available after cleaning up the test environment.

## Apply a decision

Set `decision` in the matching manifest to `yes`, `no` or `revise` only from actual feedback.
Regenerate the current archive and index together before moving on. Leave this field out of new attempts.
On approval, verify the candidate hash again, preserve the original lookup digest and make the generator
reproduce the selected file. For scenery, put the approved DDS under `assets/scenery/` and pin its full
SHA-256 in `tools/pack_check.py` under `APPROVED_SCENERY`. Check the paired normal stays unchanged when
only color was approved. For other groups, inspect the existing build path and add a verified override
if needed so the next rebuild retains the approved art.

Rebuild and compare the output byte for byte, exercise the relevant cases in `tools/test_ui.py`, and
run `python tools/guard.py python -B tools/pack_check.py`. Update player-facing notes and commit only
the approved change and its supporting files according to AGENTS.md. Keep gallery content out of Git.
