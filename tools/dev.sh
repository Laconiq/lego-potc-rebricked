#!/usr/bin/env bash
# Pilotage du jeu : dev.sh build|start [son]|stop|cmd <commande>|shot <nom>|clean
P="$(cd "$(dirname "$0")/.." && pwd)"; G="$(ls -d /s/SteamLibrary/steamapps/common/LEGO*Pirates*)"; R="$G/remaster/profile/DisneyInteractiveStudios/LEGOPirates"
send(){ while [ -f "$G/remaster/cmd.txt" ] && [ $((++n)) -lt 40 ]; do sleep .1; done; echo -n "$1" > "$G/remaster/c.tmp"; mv "$G/remaster/c.tmp" "$G/remaster/cmd.txt"; }
case $1 in
build) (cd $P && cmd //c '.\build.bat' 2>&1 | grep -E "error|warning C4|erreur"); cp $P/build/d3d9.dll "$G/" && cp $P/shaders/* "$G/remaster/shaders/" && echo installe;;
clean) rm -f "$G"/remaster/cache/*.cso "$R"/CachedShaders/*.shader;;
start) export SteamAppId=311770 SteamGameId=311770  # en direct : marche meme si une autre copie tourne. Muet, sauf "start son"
 if [ "$2" = son ]; then (cd "$G" && nohup ./LEGOPirates.exe >/dev/null 2>&1 &)
 else (nohup powershell -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -w $P/tools/play_muted.ps1)" "$(cygpath -w "$G/LEGOPirates.exe")" >/dev/null 2>&1 &); fi;;
stop) powershell -NoProfile -c '$p=Get-Process LEGOPirates -EA SilentlyContinue;if($p){[void]$p.CloseMainWindow();if(-not $p.WaitForExit(12000)){$p.Kill()}}';;
fx) cp $P/shaders/* "$G/remaster/shaders/"; send reload; sleep 1.5; tail -12 "$G/remaster/remaster.log" | grep ERREUR;;
cmd) send "$2";;
shot) rm -f "$G/remaster/shots/$2.png"; send "shot $2"; for i in $(seq 60); do sleep .5; [ -s "$G/remaster/shots/$2.png" ] && break; done; sleep 1; mkdir -p $P/captures; ffmpeg -v error -y -i "$G/remaster/shots/$2.png" -vf "scale=${3:-1280}:-1" -q:v 3 $P/captures/$2.jpg;;
log) tail -${2:-8} "$G/remaster/remaster.log";;
esac
