"""Garde-fou des essais : arrete un script et tout ce qu'il a lance s'il ecrit trop sur le disque ou dure trop longtemps.

Dans un script Python, tout en haut :  import garde; garde.limite()
Devant une commande :                  python tools/garde.py [--go 2] [--place 10] [--minutes 10] <commande> [arguments]

Le 16/12/2026, un essai a ecrit 290 Go sans que personne ne le voie : truncate() de Python remplit vraiment le fichier de
zeros. Deux limites : les octets ecrits par l'essai (2 Go), et la baisse de la place libre du disque (10 Go), car Windows ne
compte pas les copies de fichiers (CopyFile) dans les premiers. La seconde peut venir d'un autre programme : le message le dit.
Code de sortie en cas d'arret : 99.
"""
import ctypes
import os
import shutil
import subprocess
import sys
import threading
import time
from ctypes import wintypes

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateJobObjectW.restype = k32.GetCurrentProcess.restype = wintypes.HANDLE
k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]


class Compteurs(ctypes.Structure):  # JOBOBJECT_BASIC_AND_IO_ACCOUNTING_INFORMATION
    _fields_ = [("temps", ctypes.c_int64 * 4), ("processus", wintypes.DWORD * 4), ("operations", ctypes.c_uint64 * 3),
                ("lus", ctypes.c_uint64), ("ecrits", ctypes.c_uint64), ("autres", ctypes.c_uint64)]


def limite(go=2.0, place=10.0, minutes=10.0):
    """Place ce processus, et ceux qu'il lancera, sous surveillance. Sans surveillance possible, l'essai ne demarre pas."""
    job = k32.CreateJobObjectW(None, None)
    if not job or not k32.AssignProcessToJobObject(job, k32.GetCurrentProcess()):
        sys.exit(f"GARDE-FOU : surveillance impossible (erreur {ctypes.get_last_error()}), essai annule")
    fin, dossier = time.monotonic() + minutes * 60, os.getcwd()
    libre = shutil.disk_usage(dossier).free

    def surveille():
        c = Compteurs()
        while True:
            baisse = (libre - shutil.disk_usage(dossier).free) / 2**30
            lu = k32.QueryInformationJobObject(job, 8, ctypes.byref(c), ctypes.sizeof(c), None)
            raison = ("compteurs illisibles" if not lu else
                      f"{c.ecrits / 2**30:.1f} Go ecrits, limite {go:g} Go" if c.ecrits > go * 2**30 else
                      f"{baisse:.1f} Go de moins sur le disque, limite {place:g} Go (par l'essai ou un autre programme)" if baisse > place else
                      f"plus de {minutes:g} minutes" if time.monotonic() > fin else "")
            if raison:
                os.write(2, f"\nGARDE-FOU : essai arrete, {raison}. Effacer ce qu'il a laisse.\n".encode())
                k32.TerminateJobObject(job, 99)
            time.sleep(0.1)

    threading.Thread(target=surveille, daemon=True).start()


if __name__ == "__main__":
    args, options = sys.argv[1:], {"--go": 2.0, "--place": 10.0, "--minutes": 10.0}
    while len(args) > 1 and args[0] in options:
        options[args[0]] = float(args[1])
        args = args[2:]
    if not args:
        sys.exit(__doc__)
    limite(options["--go"], options["--place"], options["--minutes"])
    sys.exit(subprocess.call(args))
