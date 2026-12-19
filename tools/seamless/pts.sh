#!/usr/bin/env bash
# pts.sh <prefix> <a|b|c>...: game-camera captures at three reference points per zone, captures/<prefix>_<zone><n>.jpg
# (compare two runs with grid.py). The same points serve every check of docs/seamless-harbor.md.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"; : "${GAME:?set GAME to the isolated game copy}"; export GAME
p() { python tools/game.py tp $2 $3 $4 >/dev/null; python tools/game.py tp $2 $3 $4 >/dev/null; sleep 6; python tools/game.py shot $1 >/dev/null; }
pre=$1; shift
for z in "$@"; do case $z in
a) p ${pre}_a1 -10.4 0.3 -3.7; p ${pre}_a2 -5 0.6 -3.6; p ${pre}_a3 0.5 0.6 -3.8 ;;
b) p ${pre}_b1 -16 1.0 -2.5; p ${pre}_b2 -18 1.0 -1.5; p ${pre}_b3 -20 1.0 -3 ;;
c) p ${pre}_c1 5.0 1.0 -3.8; p ${pre}_c2 6.0 1.0 -3.8; p ${pre}_c3 8.5 1.2 -2.5 ;;
esac; done
