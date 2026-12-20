---
name: portrait-sync
description: "Keeps HUD and selection portraits faithful to remastered characters. Use for 3D model or print changes, hats, faces, hair, braids, outfits, character icons, a portrait review or a portrait-sync hook warning."
---

# Match portraits to PC character artwork

1. Read `AGENTS.md` and `docs/print-lab.md`. Compare the changed character in game with the HD
   portraits in `extracted/ui/realesrgan-x4plus-anime/`. Check the face, hair, hat, beard and visible
   collar. Keep pose, expression, lighting, silhouette, proportions and transparent edges intact.
   A change to the model print itself still needs both print-lab angles.
2. Trace the part to every wearer. Search the PC `chars/minifigs/*/*.cd` records with `tools/dat.py`,
   inspect the character's icon in its TXT, and check the whole portrait inventory in
   `extracted/ui/manifest.json`. Include legacy `icon_*`, autosave, cursed, disguise and custom variants.
   Skip empty entries. The first nonempty entry per digest is the pack target. The review lists its aliases.
   Jack's bandana-only icons lack his tricorn. Blackbeard and Davy Jones share geometry but use different ink.
3. For an invisible change only, record the reason against its current bytes. For example, run
   `python -B .claude/hooks/portrait_sync.py --outside "Boots below the portrait crop" assets/outfits/boots.png`.
   Use exact paths. This local decision expires on a content change. Never mark an unexamined asset as outside.
   When the portrait must be redone rather than patched (a new model, a new character), render it in game with
   `python -B tools/portrait_shot.py <name>`: bind pose, neutral face, flat studio light, exact edges, in 512 px and as
   the game's 128 px DXT5 icon. See "Portrait studio" in `docs/characters.md`.
4. For a visible change, edit `assets/portraits/layouts.json`. List canonical names without the
   `portraits-` prefix or extension. Each plate gives a transparent image under `assets/`, its left, top,
   width and height in 512 px portrait space, clockwise degrees and brightness. Use the actual print
   whenever possible. Adapt the artwork to the perspective if needed. Use per-variant offsets or separate
   groups for different crops. Add repository-relative `sources` for dependencies beyond the plates,
   such as a geometry generator. For a changed face without a transparent plate, prepare a localized
   overlay and list its model source. Refresh the reference with a current game capture. The reference
   tuple gives its path below `captures/`, normalized centre X and Y and crop width relative to the image.
5. Install `npm install --prefix build/portraits --no-save pngjs@7.0.0` once. Run
   `python tools/guard.py node tools/portraits.cjs review .`. Replace the final dot with the checkout
   containing the HD batch and reference shots if using a worktree. Outputs stay in this worktree.
   Inspect every pair at full and HUD size. Check the actual HUD and selection screen in a muted
   isolated game with separate saves. Keep the existing texture index, swap only private portrait copies.
   Place matching 1600 × 900 studio screenshots in `captures/portraits/<revision>-before.png` and
   `<revision>-after.png` using the SHA-256 from `proofs.json`. For the roster, use the selection capture key
   printed by the tool and `<key>-selection-before.png` and `<key>-selection-after.png`. Regenerate the page.
6. Open `captures/portraits/index.html` for Bastien. Explain any missing live checks. Wait for his
   choice before accepting or merging. The Stop hook allows a current gallery while waiting.
   Never fabricate votes. Keep the old approval until a revision is selected. Revisit every rejection,
   missing vote and note before merging. Changes to a plate, dependency, portrait or projection invalidate votes.
7. With his exported JSON, run `python tools/guard.py node tools/portraits.cjs approve . <votes.json>`
   using the same checkout as for review. Only explicit yes votes add approvals. Inspect the diff of
   `assets/portraits/approved.json`. Rebuild with `node tools/prop_art.cjs` and `python -B tools/ui_pack.py`,
   run `python -B tools/pack_check.py` and verify the accepted pack in game. Update the patch notes.
   Never commit the extracted textures, generated portraits, screenshots or vote export.
