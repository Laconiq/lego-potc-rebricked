#!/usr/bin/env bash
# gates.sh <prefix>: free-camera views of the two gates (three each) and of the land south-west of the mansion's gate,
# captures/<prefix>_<view>.jpg. Run once merged, once on the original zones (orig.sh) to compare with sheet.py.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"; : "${GAME:?set GAME to the isolated game copy}"; export GAME
v() { bash tools/seamless/view.sh "$@"; }
v $1_b_fromA -12 0.6 -3.6   -10.5 2.2 -3.6 270 14
v $1_b_back  -18 1.0 -1.5   -20.5 3.0 -1.0 100 16
v $1_b_top   -16 1.0 -2.5   -15.5 11 -3.0 0 82
v $1_c_fromA 1.5 0.6 -3.8   0.0 2.2 -3.8 90 14
v $1_c_back  6.0 1.0 -3.8   8.5 3.0 -3.8 270 16
v $1_c_top   5.0 1.0 -3.8   4.5 11 -4.0 0 82
v $1_c_rock  0.5 0.6 -3.8   -0.13 0.886 -6.02 15.8 11.7
v $1_c_sea   0.5 0.6 -3.8   0.8 3.0 -6.8 30 28
v $1_beachW  -9 0.4 -13     -6.5 2.5 -13.5 285 8
v $1_pierSW  -12 0.6 -3.6   -10.5 2.4 -3.2 235 12
v $1_top     0.5 0.6 -3.8   -4 40 -4 0 89
