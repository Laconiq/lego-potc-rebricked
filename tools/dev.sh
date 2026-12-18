#!/usr/bin/env bash
# Game control: dev.sh build|start [sound] [key=value...]|set <key=value...>|stop|cmd <command>|shot <name>|clean|tune [<name> <value>|reset|save]
# Tests read remaster/dev.ini; remaster.ini is the player's and stays in normal mode.
P="$(cd "$(dirname "$0")/.." && pwd)"; G="${GAME:-$(ls -d /s/SteamLibrary/steamapps/common/LEGO*Pirates*)}"; X="$(cd "$G" && ls LEGOPirates*.exe | head -1)"; R="$G/remaster/profile/DisneyInteractiveStudios/LEGOPirates"
send(){ while [ -f "$G/remaster/cmd.txt" ] && [ $((++n)) -lt 40 ]; do sleep .1; done; echo -n "$1" > "$G/remaster/c.tmp"; mv "$G/remaster/c.tmp" "$G/remaster/cmd.txt"; }
I="$G/remaster/dev.ini"
settings(){ [ -f "$I" ] || { tr -d '\r' < "$G/remaster/remaster.ini" 2>/dev/null | sed '/^\[dev\]/,$d;/^size=/d'; printf '[dev]\nwindowed=1\nwindow=1120\nlevel=Hub_A\n'; } | sed 's/$/\r/' > "$I"
 for kv in "$@"; do [[ $kv == *=* ]] || continue; k=${kv%%=*}; sed -i "/^$k=/d" "$I"; sed -i "s|^\[dev\].*|&\n$kv\r|" "$I"; done; }
# The player is in a game (launched outside the tools): close nothing, drive nothing.
case $1 in build|clean|start|stop|fx|cmd|shot) if head -1 "$G/remaster/remaster.log" 2>/dev/null | grep -q "the player's own" && tasklist //nh //fi "IMAGENAME eq $X" | grep -qi legopirates; then echo "dev.sh: the player is in a game, nothing was done" >&2; exit 3; fi;; esac
case $1 in
set) settings "${@:2}"; cat "$I";;
build) (cd $P && cmd //c '.\build.bat' 2>&1 | grep -E "error|warning C4|erreur"); cp $P/build/d3d9.dll "$G/" && cp $P/shaders/* "$G/remaster/shaders/" && echo installed;;
clean) rm -f "$G"/remaster/cache/*.cso "$R"/CachedShaders/*.shader;;
start) grep -qa REMASTER_INI "$G/d3d9.dll" || { echo "dev.sh: the installed mod is too old and would open the player's save; run dev.sh build" >&2; exit 4; }
 settings "${@:2}"; : > "$G/remaster/remaster.log"; export REMASTER_INI="$(cygpath -w "$I")" SteamAppId=311770 SteamGameId=311770  # directly: works even if another copy is running. Muted, except "start sound"
 if [ "$2" = sound ]; then (cd "$G" && nohup "./$X" >/dev/null 2>&1 &)
 else (nohup powershell -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -w $P/tools/play_muted.ps1)" "$(cygpath -w "$G/$X")" >/dev/null 2>&1 &); fi;;
stop) powershell -NoProfile -c '$p=Get-Process '"${X%.exe}"' -EA SilentlyContinue;if($p){[void]$p.CloseMainWindow();if(-not $p.WaitForExit(12000)){$p.Kill()}}';;
fx) n=$(wc -l < "$G/remaster/remaster.log"); cp $P/shaders/* "$G/remaster/shaders/"; send reload; sleep 1.5; tail -n +$((n + 1)) "$G/remaster/remaster.log" | grep ERROR;;  # shaders and effects.def
cmd) send "$2";;
shot) rm -f "$G/remaster/shots/$2.png"; send "shot $2"; for i in $(seq 60); do sleep .5; [ -s "$G/remaster/shots/$2.png" ] && break; done; sleep 1; mkdir -p $P/captures; ffmpeg -v error -y -i "$G/remaster/shots/$2.png" -vf "scale=${3:-1280}:-1" -q:v 3 $P/captures/$2.jpg;;
log) tail -${2:-8} "$G/remaster/remaster.log";;
tune) GAME="$G" python -B "$P/tools/tune.py" "${@:2}";;  # shader parameters, tried live (docs/sdk.md)
esac
