#!/usr/bin/env bash
# ab.sh <nom> : original (haut) et remaster (bas). Le mode affiche est pris tout de suite, l'autre apres que l'exposition
# du jeu s'est stabilisee (quelques secondes : ne pas bouger la camera entre les deux)
P="$(cd "$(dirname "$0")/.." && pwd)"; C=$P/captures; G="$(find /s/SteamLibrary/steamapps/common -maxdepth 1 -name 'LEGO*Pirates*')"; S="$G/remaster/shots"
mkdir -p $C; rm -f "$S/$1"_[01].png; bash $P/tools/dev.sh cmd "pair $1"
for i in $(seq 70); do grep -q "paire $1 ok" "$G/remaster/remaster.log" && [ -f "$S/$1_1.png" ] && break; sleep .5; done; sleep 1
for i in 0 1; do ffmpeg -v error -y -i "$S/$1_$i.png" -vf scale=1600:-1 -q:v 2 $C/$1_$i.jpg; done
ffmpeg -v error -y -i $C/$1_0.jpg -i $C/$1_1.jpg -filter_complex "[0]scale=1280:-1[a];[1]scale=1280:-1[b];[a][b]vstack" -q:v 3 $C/$1_ab.jpg
