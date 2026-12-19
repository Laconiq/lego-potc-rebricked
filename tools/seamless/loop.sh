#!/usr/bin/env bash
# loop.sh [nobuild]: stop the game, rebuild the archive (and the mod), start with the virtual pad, load the saved game
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"; : "${GAME:?set GAME to the isolated game copy}"; export GAME
python tools/game.py stop >/dev/null 2>&1
[ -f "$GAME/remaster/PATCH.off" ] && rm "$GAME/remaster/PATCH.off"
PYTHONPATH=tools python tools/seamless_patch.py "$GAME/remaster/PATCH.DAT" || exit 1
[ "$1" = nobuild ] || env -u NoDefaultCurrentDirectoryInExePath bash tools/dev.sh build
python tools/game.py start level= pads=0 pad=1 && python tools/game.py load && python tools/game.py state
