#!/usr/bin/env bash
# view.sh <name> <tp x y z> <cam x y z yaw pitch>: teleport, free camera ("seam cam", yaw 0 looks toward +z, 90 toward +x,
# pitch down in degrees), capture captures/<name>.jpg, free camera off. Development build.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"; : "${GAME:?set GAME to the isolated game copy}"; export GAME
python tools/game.py tp $2 $3 $4 >/dev/null; python tools/game.py tp $2 $3 $4 >/dev/null; sleep 3
bash tools/dev.sh cmd "seam cam $5 $6 $7 $8 $9" >/dev/null; sleep 1.5; python tools/game.py shot $1 >/dev/null; bash tools/dev.sh cmd "seam cam off" >/dev/null
