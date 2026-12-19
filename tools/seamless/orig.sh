#!/usr/bin/env bash
# orig.sh [level]: the isolated game without the archive (remaster/PATCH.DAT renamed PATCH.off): the original zones, saved
# game loaded, then goto <level>. Put the archive back with: mv "$GAME/remaster/PATCH.off" "$GAME/remaster/PATCH.DAT".
# Do not goto Hub_A_Freeplay from a loaded save in the original: it closes the game (docs/seamless-harbor.md).
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"; : "${GAME:?set GAME to the isolated game copy}"; export GAME
python tools/game.py stop >/dev/null 2>&1
[ -f "$GAME/remaster/PATCH.DAT" ] && mv "$GAME/remaster/PATCH.DAT" "$GAME/remaster/PATCH.off"
python tools/game.py start level= pads=0 pad=1 && python tools/game.py load
[ -n "$1" ] && [ "$1" != Hub_A ] && python tools/game.py goto "$1"
python tools/game.py state
