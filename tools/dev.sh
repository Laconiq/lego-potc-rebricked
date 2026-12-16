#!/usr/bin/env bash
# Pilotage du jeu : dev.sh build|start|stop|cmd <commande>|shot <nom>|clean
P=/s/Git/lego-potc-remaster; G="$(ls -d /s/SteamLibrary/steamapps/common/LEGO*Pirates*)"; R="/c/Users/lacon/AppData/Roaming/DisneyInteractiveStudios/LEGOPirates"
send(){ while [ -f "$G/remaster/cmd.txt" ] && [ $((++n)) -lt 40 ]; do sleep .1; done; echo -n "$1" > "$G/remaster/c.tmp"; mv "$G/remaster/c.tmp" "$G/remaster/cmd.txt"; }
case $1 in
build) (cd $P && cmd //c '.\build.bat' 2>&1 | grep -E "error|warning C4|erreur"); cp $P/build/d3d9.dll "$G/" && cp $P/shaders/* "$G/remaster/shaders/" && echo installe;;
clean) rm -f "$G"/remaster/cache/*.cso "$R"/CachedShaders/*.shader;;
start) start "" "steam://rungameid/311770";;
stop) powershell -NoProfile -c '$p=Get-Process LEGOPirates -EA SilentlyContinue;if($p){[void]$p.CloseMainWindow();if(-not $p.WaitForExit(12000)){$p.Kill()}}';;
fx) cp $P/shaders/* "$G/remaster/shaders/"; send reload; sleep 1.5; tail -12 "$G/remaster/remaster.log" | grep ERREUR;;
cmd) send "$2";;
shot) rm -f "$G/remaster/shots/$2.png"; send "shot $2"; for i in $(seq 60); do sleep .25; [ -s "$G/remaster/shots/$2.png" ] && break; done; sleep 1; mkdir -p $P/captures; ffmpeg -v error -y -i "$G/remaster/shots/$2.png" -vf "scale=${3:-1280}:-1" -q:v 3 $P/captures/$2.jpg;;
log) tail -${2:-8} "$G/remaster/remaster.log";;
esac
