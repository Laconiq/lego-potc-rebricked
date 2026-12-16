#!/usr/bin/env bash
# tour.sh <niveau>... : lance chaque niveau et capture original / remaster
D="$(cd "$(dirname "$0")" && pwd)"; G="$(find /s/SteamLibrary/steamapps/common -maxdepth 1 -name 'LEGO*Pirates*')"
for l in "$@"; do bash $D/dev.sh stop; sleep 2; sed -i "s/^level=.*/level=$l\r/" "$G/remaster/remaster.ini"; bash $D/dev.sh start; sleep 34
bash $D/dev.sh cmd on; sleep 12; echo "== $l $(grep images "$G/remaster/remaster.log" | tail -1)"; bash $D/ab.sh "t_$l"; grep -E "ERREUR|ECHEC|hr=8" "$G/remaster/remaster.log" | sort | uniq -c | head -5; done
