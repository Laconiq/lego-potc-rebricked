#!/usr/bin/env bash
# tour.sh <level>...: launches each level, lists its waters and captures original / remaster.
# GAME=<folder>: as in dev.sh. Without arguments: all playable scenes. Result in captures/tour.txt and captures/t_<level>_ab.jpg
D="$(cd "$(dirname "$0")" && pwd)"; C=$D/../captures; G="${GAME:-$(ls -d /s/SteamLibrary/steamapps/common/LEGO*Pirates*)}"; L="$G/remaster/remaster.log"
ALL="Hub_A Hub_B Hub_C Hub_D Hub_Sunrise Hub_Sunset
1-1PortRoyal_A 1-1PortRoyal_B 1-1PortRoyal_C 1-2Tortuga_A 1-2Tortuga_B 1-2Tortuga_C 1-3PearlvInter_A 1-3PearlvInter_B 1-3PearlvInter_C 1-3PearlvInter_D
1-4JacksIsland_A 1-4JacksIsland_B 1-4JacksIsland_C 1-4JacksIsland_Sunset 1-5IslaDeMuerta_A 1-5IslaDeMuerta_B 1-5IslaDeMuerta_C 1-5IslaDeMuerta_D
2-1Pelegosto_A 2-1Pelegosto_B 2-1Pelegosto_C 2-2Upriver_A 2-2Upriver_B 2-2Upriver_C 2-3DutchmanKey_A 2-3DutchmanKey_B 2-3DutchmanKey_C 2-3DutchmanKey_D
2-4IslaCruces_A 2-4IslaCruces_B 2-4IslaCruces_C 2-4IslaCruces_D 2-5Kraken_A 2-5Kraken_B 2-5Kraken_C
3-1Singapore_A 3-1Singapore_B 3-1Singapore_C 3-2Locker_A 3-2Locker_B 3-2Locker_C 3-3DutchmanEscape_A 3-3DutchmanEscape_B 3-3DutchmanEscape_C 3-3DutchmanEscape_D
3-4ShipwreckCove_A 3-4ShipwreckCove_B 3-4ShipwreckCove_C 3-5Maelstrom_A 3-5Maelstrom_B 3-5Maelstrom_C 3-5Maelstrom_D
4-1London_A 4-1London_B 4-1London_C 4-1London_D 4-1London_E 4-2QueenAnn_A 4-2QueenAnn_B 4-2QueenAnn_C 4-2QueenAnn_IntroA 4-2QueenAnn_IntroB 4-3WhiteCap_A 4-3WhiteCap_B
4-4PoncedeLeon_A 4-4PoncedeLeon_B 4-4PoncedeLeon_C 4-5Fountain_A 4-5Fountain_B 4-5Fountain_C 4-5Fountain_D 4-5Fountain_E TheRide_A TheRide_B TheRide_C"
for l in ${@:-$ALL}; do
 bash $D/dev.sh stop || exit; sleep 2; : > "$L"; bash $D/dev.sh start level=$l || exit
 n=0; for i in $(seq 45); do sleep 2; s=$(grep -oE "swaps=[0-9]+" "$L" | tail -1 | cut -d= -f2); [ "${s:-0}" -gt 12000 ] && n=$((n+1)); [ $n -ge 3 ] && break; done; sleep ${WAIT:-6}
 bash $D/dev.sh cmd water; sleep 3; bash $D/dev.sh cmd water; for i in $(seq 20); do [ $(grep -c "water end" "$L") -ge 2 ] && break; sleep .5; done
 { echo "== $l $((i)) $(grep frames/s "$L" | tail -1) load=$n"; awk '/water end/{k++} k==1&&/water (seen|light)/' "$L"; grep -E "kept original|ERROR|FAILED|hr=8" "$L" | sort | uniq -c | head -8; } | tee -a $C/tour.txt
 bash $D/ab.sh "t_$l"
done
