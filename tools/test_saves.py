"""Verifie la separation des sauvegardes (src/profile.h) sans lancer le jeu ni toucher au vrai dossier du joueur."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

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
sys.exit(bool(bad))
