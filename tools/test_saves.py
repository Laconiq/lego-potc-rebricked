"""Verifie la separation (src/profile.h) et la copie (src/backup.h) des sauvegardes sans lancer le jeu ni toucher au vrai dossier du joueur."""
import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import garde

garde.limite(go=1, minutes=5)

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "build/saves-test"
APP = DIR / "appdata"
REAL = APP / "DisneyInteractiveStudios/LEGOPirates"
LOG = DIR / "remaster/remaster.log"
EXE = DIR / "test_saves.exe"
ENV = {**os.environ, "APPDATA": str(APP)}
bad = 0


def start(mode):
    return subprocess.Popen([str(EXE), mode], env=ENV, cwd=DIR)


def check(name, dev, mode, code, refusal=""):
    global bad
    (DIR / "remaster/remaster.ini").write_text("[remaster]\nstart=1\n" + dev)
    LOG.unlink(missing_ok=True)
    got = start(mode).wait(20)
    log = LOG.read_text(errors="replace") if LOG.exists() else ""
    ok = got == code and (refusal in log if refusal else "REFUS" not in log)
    bad += not ok
    print("ok   " if ok else "ECHEC", name, "" if ok else f"(code {got}, journal : {log.strip()})")


for d in (APP, DIR / "remaster"):
    shutil.rmtree(d, ignore_errors=True)
(REAL / "SavedGames").mkdir(parents=True)
(DIR / "remaster").mkdir()
(REAL / "pcconfig.txt").write_text("FileVersion 4\n")
shutil.copy(ROOT / "build/d3d9.dll", DIR)

check("sans [dev] : sauvegardes du joueur", "", "joueur", 0)
check("[dev] a zero : sauvegardes du joueur", "[dev]\nwindowed=0\nlevel=\n;pad=1\n", "joueur", 0)
check("[dev] actif : profil par defaut", "[dev]\nwindowed=1\n", "profil", 0)
(DIR / "remaster/dev.ini").write_text("[dev]\nlevel=\n")
ENV["REMASTER_INI"] = str(DIR / "remaster/dev.ini")
check("REMASTER_INI : profil separe sans toucher remaster.ini", "", "profil", 0)
del ENV["REMASTER_INI"]
check("sans REMASTER_INI, dev.ini est ignore", "", "joueur", 0)
check("profile= : dossier choisi", f"[dev]\nprofile={DIR / 'remaster/autre'}\n", "profil", 0)
check("profile= vers le vrai dossier : refus", f"[dev]\nprofile={APP}\n", "profil", 1, "vrai dossier")
check("profile= impossible a creer : refus", f"[dev]\nprofile={EXE}\\x\n", "profil", 1, "impossible")
(DIR / "remaster/remaster.ini").write_text("[dev]\npad=1\n")
first = start("tient")
time.sleep(1)
check("deux copies sur un meme profil : refus", "[dev]\npad=1\n", "profil", 1, "une autre copie")
bad += first.wait(20) != 0
check("profil libere a la fermeture", "[dev]\npad=1\n", "profil", 0)
if sorted(p.name for p in REAL.iterdir()) != ["SavedGames", "pcconfig.txt"]:
    bad += 1
    print("ECHEC le vrai dossier a change")

# --- copie automatique
SAVE = REAL / "SavedGames"
GAME = SAVE / "Slot1/GAME1.LEGOPiratesSaveGameData"
COPIES = REAL.with_name("LEGOPirates Backups")


def prints(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*") if p.is_file() and p.suffix != ".vdf"}


def copies():
    return sorted(p.name for p in COPIES.iterdir()) if COPIES.is_dir() else []


def backup(name, expected, said, dev="", mode="joueur", hashes=True):
    """Lance le faux jeu : nombre de copies attendu, mot attendu dans le journal, sauvegarde intacte."""
    global bad
    time.sleep(1.1)  # les copies sont datees a la seconde
    before = prints(SAVE) if hashes else None
    check(name, dev, mode, 0)
    log = LOG.read_text(errors="replace")
    ok = len(copies()) == expected and said in log and (not hashes or prints(SAVE) == before)
    bad += not ok
    if not ok:
        print("ECHEC", name, copies(), log)


backup("copie : aucune partie", 0, "aucune partie")
GAME.parent.mkdir()
GAME.write_bytes(os.urandom(315448))
(SAVE / "steam_autocloud.vdf").write_text("a")
backup("copie : premiere", 1, "copie de la sauvegarde : ")
bad += prints(COPIES / copies()[0]) != prints(SAVE)
backup("copie : rien n'a change", 1, "deja faite")
(SAVE / "steam_autocloud.vdf").write_text("b")
backup("copie : seule l'etiquette de Steam a change", 1, "deja faite")
backup("copie : [dev] ne copie pas la partie du joueur", 1, "aucune partie", "[dev]\nwindowed=1\n", "profil")

first = COPIES / copies()[0]
state = prints(SAVE)
data = bytearray(GAME.read_bytes())
data[200000] ^= 1  # meme taille, un seul octet
GAME.write_bytes(data)
backup("copie : un octet a change", 2, "copie de la sauvegarde : ")
shutil.rmtree(SAVE / "Slot1")  # restauration decrite dans le README
shutil.copytree(first, SAVE, dirs_exist_ok=True)
ok = prints(SAVE) == state
bad += not ok
print("ok   " if ok else "ECHEC", "restauration identique a la partie d'origine")

kept = COPIES / "avant le boss"  # renomme par le joueur : jamais efface
first.rename(kept)
for d in range(1, 13):
    shutil.copytree(kept, COPIES / f"2020-01-{d:02}_00-00-00")
backup("copie : les 10 dernieres gardees", 11, "copie de la sauvegarde : ")
bad += not kept.is_dir() or "2020-01-04_00-00-00" in copies() or "2020-01-05_00-00-00" not in copies()
GAME.write_bytes(os.urandom(1000))
backup("copie : desactivee", 11, "desactivee", "backups=0\n")

# Fichier creux plus grand que la place libre. Par fsutil : truncate() de Python ecrirait vraiment les zeros et remplirait le disque.
subprocess.run(["fsutil", "sparse", "setflag", str(GAME)], check=True, capture_output=True)
subprocess.run(["fsutil", "file", "seteof", str(GAME), str(shutil.disk_usage(DIR).free + 2**30)], check=True, capture_output=True)
backup("copie : disque plein, le jeu demarre", 11, "ECHEC de la copie", hashes=False)
print("       ", [x for x in LOG.read_text(errors="replace").splitlines() if "ECHEC" in x])
GAME.unlink()
GAME.write_bytes(os.urandom(1000))
user = os.environ["USERNAME"]
subprocess.run(["icacls", str(COPIES), "/deny", f"{user}:(OI)(CI)(WD,AD)"], check=True, capture_output=True)
backup("copie : dossier protege, le jeu demarre", 11, "ECHEC de la copie")
print("       ", [x for x in LOG.read_text(errors="replace").splitlines() if "ECHEC" in x])
subprocess.run(["icacls", str(COPIES), "/remove:d", user], check=True, capture_output=True)
with open(GAME, "rb+"):
    backup("copie : reprise apres l'echec", 11, "copie de la sauvegarde : ")
sys.exit(bool(bad))
