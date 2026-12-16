#!/usr/bin/env bash
# Development saves: saves.sh list | save <name> [-f] | load <name>. GAME=<folder> targets another copy of the game.
# Only touches <game>/remaster/profile and the library, never the player's real folder.
G="${GAME:-$(ls -d /s/SteamLibrary/steamapps/common/LEGO*Pirates*)}"; L=/s/Git/lego-potc-remaster/backup/saves-dev
p=$(sed -n '/^\[dev\]/,/^\[/s/^profile *= *//p' "$([ -f "$G/remaster/dev.ini" ] && echo "$G/remaster/dev.ini" || echo "$G/remaster/remaster.ini")" 2>/dev/null | tr -d '\r' | head -1)
[ -n "$p" ] && p=$(cygpath -u "$p") || p="$G/remaster/profile"
S="$p/DisneyInteractiveStudios/LEGOPirates/SavedGames"
die(){ echo "saves.sh : $*" >&2; exit 1; }
[ -d "$G/remaster" ] || die "no mod in $G"
[ "$(realpath -m "$S")" != "$(realpath -m "$(cygpath -u "$APPDATA")/DisneyInteractiveStudios/LEGOPirates/SavedGames")" ] || die "the profile is the player's real folder"
copy(){ rm -rf "$2.tmp"; mkdir -p "$2.tmp" && { [ ! -d "$1" ] || cp -rp "$1/." "$2.tmp/"; } && { [ ! -d "$1" ] || diff -rq "$1" "$2.tmp" >/dev/null; } && rm -rf "$2" && mv "$2.tmp" "$2"; }
case $1 in save|load) [[ $2 =~ ^[A-Za-z0-9_-]+$ ]] || die "expected name: letters, digits, - and _";; esac
case $1 in
list) echo "profile: $p"; echo "fresh (no save)"; for d in "$L"/*/; do [ -d "$d" ] && echo "$(basename "$d") ($(date -d "@$(find "$d" -type f -printf '%T@\n' | sort -n | tail -1)" +%d/%m\ %H:%M), $(find "$d" -name '*SaveGameData' | wc -l) save(s))"; done;;
save) [ "$2" != fresh ] || die "fresh is reserved"
  [ -n "$(find "$S" -name '*SaveGameData' 2>/dev/null)" ] || die "no save in $S"
  [ ! -e "$L/$2" ] || [ "$3" = -f ] || die "$2 already exists, add -f to replace it"
  mkdir -p "$L" && copy "$S" "$L/$2" || die "incomplete copy: the game may be saving, try again"; echo "saved: $2";;
load) [ ! -e "$p/.verrou" ] || die "close the game that uses $p first"
  [ "$2" = fresh ] || [ -d "$L/$2" ] || die "$2 unknown, see saves.sh list"
  [ "$2" = _before ] || [ -z "$(find "$S" -name '*SaveGameData' 2>/dev/null)" ] || copy "$S" "$L/_before" || die "current state not copied to _before, nothing changed"
  mkdir -p "$(dirname "$S")" && copy "$([ "$2" = fresh ] || echo "$L/$2")" "$S" || die "incomplete restore"; echo "restored: $2 (previous state: _before)";;
*) sed -n 2,3p "$0"; exit 1;;
esac
