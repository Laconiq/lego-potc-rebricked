#!/usr/bin/env bash
# zfight.sh <name> <cam x y z yaw pitch>: two free-camera captures 1 mm apart; pixels that change are in red in
# captures/<name>_z.jpg. Surfaces fighting for depth, or a crack along a cut, change; still scenery does not
# (characters moving do: read the red on the scenery only).
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"; : "${GAME:?set GAME to the isolated game copy}"; export GAME
bash tools/dev.sh cmd "seam cam $2 $3 $4 $5 $6" >/dev/null; sleep 1.5; python tools/game.py shot $1_a >/dev/null
x=$(python -c "print($2 + 0.001)"); bash tools/dev.sh cmd "seam cam $x $3 $4 $5 $6" >/dev/null; sleep 1.5; python tools/game.py shot $1_b >/dev/null
bash tools/dev.sh cmd "seam cam off" >/dev/null
python tools/seamless/diff.py captures/$1_z.jpg captures/$1_a.jpg captures/$1_b.jpg
