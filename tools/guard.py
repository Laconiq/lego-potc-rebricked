"""Test safeguard: stops a script and everything it launched if it writes too much to disk or runs too long.

In a Python script, at the very top:  import guard; guard.limit()
In front of a command:                python tools/guard.py [--gb 2] [--space 10] [--minutes 10] <command> [arguments]

On 12/16/2026, a test wrote 290 GB without anyone noticing: Python's truncate() really fills the file with zeros. Two
limits: the bytes the test wrote (2 GB), and the drop in free disk space (10 GB), because Windows does not count file
copies (CopyFile) in the former. The latter can come from another program: the message says so.
Exit code when stopped: 99.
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


class Counters(ctypes.Structure):  # JOBOBJECT_BASIC_AND_IO_ACCOUNTING_INFORMATION
    _fields_ = [("times", ctypes.c_int64 * 4), ("processes", wintypes.DWORD * 4), ("operations", ctypes.c_uint64 * 3),
                ("read", ctypes.c_uint64), ("written", ctypes.c_uint64), ("other", ctypes.c_uint64)]


def limit(gb=2.0, space=10.0, minutes=10.0):
    """Puts this process, and those it will launch, under watch. If it cannot be watched, the test does not start."""
    job = k32.CreateJobObjectW(None, None)
    if not job or not k32.AssignProcessToJobObject(job, k32.GetCurrentProcess()):
        sys.exit(f"GUARD: cannot watch (error {ctypes.get_last_error()}), test cancelled")
    end, folder = time.monotonic() + minutes * 60, os.getcwd()
    free = shutil.disk_usage(folder).free

    def watch():
        c = Counters()
        while True:
            drop = (free - shutil.disk_usage(folder).free) / 2**30
            ok = k32.QueryInformationJobObject(job, 8, ctypes.byref(c), ctypes.sizeof(c), None)
            reason = ("counters unreadable" if not ok else
                      f"{c.written / 2**30:.1f} GB written, limit {gb:g} GB" if c.written > gb * 2**30 else
                      f"{drop:.1f} GB less on the disk, limit {space:g} GB (by the test or another program)" if drop > space else
                      f"more than {minutes:g} minutes" if time.monotonic() > end else "")
            if reason:
                os.write(2, f"\nGUARD: test stopped, {reason}. Delete what it left behind.\n".encode())
                k32.TerminateJobObject(job, 99)
            time.sleep(0.1)

    threading.Thread(target=watch, daemon=True).start()


if __name__ == "__main__":
    args, options = sys.argv[1:], {"--gb": 2.0, "--space": 10.0, "--minutes": 10.0}
    while len(args) > 1 and args[0] in options:
        options[args[0]] = float(args[1])
        args = args[2:]
    if not args:
        sys.exit(__doc__)
    limit(options["--gb"], options["--space"], options["--minutes"])
    sys.exit(subprocess.call(args))
