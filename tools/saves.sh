#!/usr/bin/env bash
# Sauvegardes de developpement : saves.sh list | save <nom> [-f] | load <nom>. JEU=<dossier> vise une autre copie du jeu.
# Ne touche que <jeu>/remaster/profile et la bibliotheque, jamais le vrai dossier du joueur.
G="${JEU:-$(ls -d /s/SteamLibrary/steamapps/common/LEGO*Pirates*)}"; L=/s/Git/lego-potc-remaster/backup/saves-dev
p=$(sed -n '/^\[dev\]/,/^\[/s/^profile *= *//p' "$([ -f "$G/remaster/dev.ini" ] && echo "$G/remaster/dev.ini" || echo "$G/remaster/remaster.ini")" 2>/dev/null | tr -d '\r' | head -1)
[ -n "$p" ] && p=$(cygpath -u "$p") || p="$G/remaster/profile"
S="$p/DisneyInteractiveStudios/LEGOPirates/SavedGames"
die(){ echo "saves.sh : $*" >&2; exit 1; }
[ -d "$G/remaster" ] || die "pas de mod dans $G"
[ "$(realpath -m "$S")" != "$(realpath -m "$(cygpath -u "$APPDATA")/DisneyInteractiveStudios/LEGOPirates/SavedGames")" ] || die "le profil est le vrai dossier du joueur"
copie(){ rm -rf "$2.tmp"; mkdir -p "$2.tmp" && { [ ! -d "$1" ] || cp -rp "$1/." "$2.tmp/"; } && { [ ! -d "$1" ] || diff -rq "$1" "$2.tmp" >/dev/null; } && rm -rf "$2" && mv "$2.tmp" "$2"; }
case $1 in save|load) [[ $2 =~ ^[A-Za-z0-9_-]+$ ]] || die "nom attendu : lettres, chiffres, - et _";; esac
case $1 in
list) echo "profil : $p"; echo "neuve (aucune partie)"; for d in "$L"/*/; do [ -d "$d" ] && echo "$(basename "$d") ($(date -d "@$(find "$d" -type f -printf '%T@\n' | sort -n | tail -1)" +%d/%m\ %H:%M), $(find "$d" -name '*SaveGameData' | wc -l) partie(s))"; done;;
save) [ "$2" != neuve ] || die "neuve est reserve"
  [ -n "$(find "$S" -name '*SaveGameData' 2>/dev/null)" ] || die "aucune partie dans $S"
  [ ! -e "$L/$2" ] || [ "$3" = -f ] || die "$2 existe deja, ajouter -f pour le remplacer"
  mkdir -p "$L" && copie "$S" "$L/$2" || die "copie incomplete : le jeu sauvegarde peut-etre, recommencer"; echo "enregistre : $2";;
load) [ ! -e "$p/.verrou" ] || die "fermer d'abord le jeu qui utilise $p"
  [ "$2" = neuve ] || [ -d "$L/$2" ] || die "$2 inconnu, voir saves.sh list"
  [ "$2" = _avant ] || [ -z "$(find "$S" -name '*SaveGameData' 2>/dev/null)" ] || copie "$S" "$L/_avant" || die "etat actuel non copie dans _avant, rien n'a change"
  mkdir -p "$(dirname "$S")" && copie "$([ "$2" = neuve ] || echo "$L/$2")" "$S" || die "restauration incomplete"; echo "restaure : $2 (etat precedent : _avant)";;
*) sed -n 2,3p "$0"; exit 1;;
esac
