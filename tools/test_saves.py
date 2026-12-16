"""Checks the separation (src/profile.h) and the copy (src/backup.h) of the saves without launching the game or touching the player's real folder."""
import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import guard

guard.limit(gb=1, minutes=5)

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
    ok = got == code and (refusal in log if refusal else "REFUSING" not in log)
    bad += not ok
    print("ok    " if ok else "FAILED", name, "" if ok else f"(code {got}, log: {log.strip()})")


for d in (APP, DIR / "remaster"):
    shutil.rmtree(d, ignore_errors=True)
(REAL / "SavedGames").mkdir(parents=True)
(DIR / "remaster").mkdir()
(REAL / "pcconfig.txt").write_text("FileVersion 4\n")
shutil.copy(ROOT / "build/d3d9.dll", DIR)

check("without [dev]: the player's saves", "", "player", 0)
check("[dev] at zero: the player's saves", "[dev]\nwindowed=0\nlevel=\n;pad=1\n", "player", 0)
check("[dev] active: default profile", "[dev]\nwindowed=1\n", "profile", 0)
(DIR / "remaster/dev.ini").write_text("[dev]\nlevel=\n")
ENV["REMASTER_INI"] = str(DIR / "remaster/dev.ini")
check("REMASTER_INI: separate profile without touching remaster.ini", "", "profile", 0)
del ENV["REMASTER_INI"]
check("without REMASTER_INI, dev.ini is ignored", "", "player", 0)
check("profile=: chosen folder", f"[dev]\nprofile={DIR / 'remaster/other'}\n", "profile", 0)
check("profile= to the real folder: refusal", f"[dev]\nprofile={APP}\n", "profile", 1, "real folder")
check("profile= cannot be created: refusal", f"[dev]\nprofile={EXE}\\x\n", "profile", 1, "cannot")
(DIR / "remaster/remaster.ini").write_text("[dev]\npad=1\n")
first = start("holds")
time.sleep(1)
check("two copies on the same profile: refusal", "[dev]\npad=1\n", "profile", 1, "another copy")
bad += first.wait(20) != 0
check("profile released on close", "[dev]\npad=1\n", "profile", 0)
if sorted(p.name for p in REAL.iterdir()) != ["SavedGames", "pcconfig.txt"]:
    bad += 1
    print("FAILED the real folder changed")

# --- automatic copy
SAVE = REAL / "SavedGames"
GAME = SAVE / "Slot1/GAME1.LEGOPiratesSaveGameData"
COPIES = REAL.with_name("LEGOPirates Backups")


def prints(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*") if p.is_file() and p.suffix != ".vdf"}


def copies():
    return sorted(p.name for p in COPIES.iterdir()) if COPIES.is_dir() else []


def backup(name, expected, said, dev="", mode="player", hashes=True):
    """Runs the fake game: expected number of copies, expected word in the log, save intact."""
    global bad
    time.sleep(1.1)  # the copies are dated to the second
    before = prints(SAVE) if hashes else None
    check(name, dev, mode, 0)
    log = LOG.read_text(errors="replace")
    ok = len(copies()) == expected and said in log and (not hashes or prints(SAVE) == before)
    bad += not ok
    if not ok:
        print("FAILED", name, copies(), log)


backup("copy: no save", 0, "no save")
GAME.parent.mkdir()
GAME.write_bytes(os.urandom(315448))
(SAVE / "steam_autocloud.vdf").write_text("a")
backup("copy: first", 1, "save copied: ")
bad += prints(COPIES / copies()[0]) != prints(SAVE)
backup("copy: nothing changed", 1, "already done")
(SAVE / "steam_autocloud.vdf").write_text("b")
backup("copy: only the Steam label changed", 1, "already done")
backup("copy: [dev] does not copy the player's save", 1, "no save", "[dev]\nwindowed=1\n", "profile")

first = COPIES / copies()[0]
state = prints(SAVE)
data = bytearray(GAME.read_bytes())
data[200000] ^= 1  # same size, a single byte
GAME.write_bytes(data)
backup("copy: one byte changed", 2, "save copied: ")
shutil.rmtree(SAVE / "Slot1")  # restore described in the README
shutil.copytree(first, SAVE, dirs_exist_ok=True)
ok = prints(SAVE) == state
bad += not ok
print("ok    " if ok else "FAILED", "restore identical to the original save")

kept = COPIES / "before the boss"  # renamed by the player: never deleted
first.rename(kept)
for d in range(1, 13):
    shutil.copytree(kept, COPIES / f"2020-01-{d:02}_00-00-00")
backup("copy: the last 10 kept", 11, "save copied: ")
bad += not kept.is_dir() or "2020-01-04_00-00-00" in copies() or "2020-01-05_00-00-00" not in copies()
GAME.write_bytes(os.urandom(1000))
backup("copy: disabled", 11, "disabled", "backups=0\n")

# Sparse file larger than the free space. Through fsutil: Python's truncate() would really write the zeros and fill the disk.
subprocess.run(["fsutil", "sparse", "setflag", str(GAME)], check=True, capture_output=True)
subprocess.run(["fsutil", "file", "seteof", str(GAME), str(shutil.disk_usage(DIR).free + 2**30)], check=True, capture_output=True)
backup("copy: disk full, the game starts", 11, "FAILED to copy the save", hashes=False)
print("       ", [x for x in LOG.read_text(errors="replace").splitlines() if "FAILED" in x])
GAME.unlink()
GAME.write_bytes(os.urandom(1000))
user = os.environ["USERNAME"]
subprocess.run(["icacls", str(COPIES), "/deny", f"{user}:(OI)(CI)(WD,AD)"], check=True, capture_output=True)
backup("copy: protected folder, the game starts", 11, "FAILED to copy the save")
print("       ", [x for x in LOG.read_text(errors="replace").splitlines() if "FAILED" in x])
subprocess.run(["icacls", str(COPIES), "/remove:d", user], check=True, capture_output=True)
with open(GAME, "rb+"):
    backup("copy: recovery after the failure", 11, "save copied: ")
sys.exit(bool(bad))
