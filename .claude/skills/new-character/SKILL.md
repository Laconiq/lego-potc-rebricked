---
name: new-character
description: "Adds a playable character or an alternate outfit to LEGO POTC through the mod: roster line, name in every language, sheet, outfit group of the selection grid, icon, shop price. Use for « ajoute ce personnage », « rends X jouable », « nouveau skin de Y », « un perso qui manque au jeu », an unused character definition, or a TEXT STRING ERROR name in the grid."
---

# Add a character or an outfit

1. Read `docs/characters.md`, then the character list part of `docs/memory/README.md`. Find which of the three cases
   it is: an unused definition (most of what is missing), a brand new definition copying a close one, or a new model.
2. Work in a worktree with an isolated game copy (`AGENTS.md`). Look at the candidate in game before choosing it:
   model, icon, name, moves. Skip test slots and identical twins of a character already in the roster.
3. Change `tools/characters.py` (`ROSTER`, `names()`, `RENAME`, `NEW_SHEETS`) and its group in `src/outfits.h`
   (`kGroups`). Every name in the 16 columns of `stuff/text/text.csv`, from the game's own words; English in a column
   does not count as a translation. A proper name the game never uses: look up the films' official name in each
   language on the web (the dub's spelling, that language's Wikipedia or franchise wiki) and note the source; the order
   of sources and the audit table are in `docs/characters.md`, "Names in every language". Add the new name's row there. Then `python tools/check.py roster`: a sold character must count in the completion
   and be buyable in the port; a new one moves `EXPECTED_TOTAL` and the figures of `CHANGELOG.md` (`docs/characters.md`,
   "Completion").
4. Build the archive with the seamless harbor's, as `tools/package.py` does, into the copy's `remaster/PATCH.DAT`.
   Then `bash tools/dev.sh build`, the 100% save, `game.py start level=` and `game.py load`.
5. Check, with captures you look at: its name in French and in Russian (`language=1049`), locked in the grid until
   bought, on sale in the shop after its level, then LB / RB reach it and the count above the portrait counts it.
6. An icon or portrait that does not match its group goes through `portrait-sync` and Bastien's vote.
7. One line in `CHANGELOG.md` per batch of characters, in the "Characters" section. Record any new finding about the
   game's files in `docs/characters.md` or `docs/memory/` in the same commit.
