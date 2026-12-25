"""Runs a command at low priority on the last six processors, so that a game which the owner plays meanwhile keeps the others. Whatever the command starts is held to the same.

    python tools/gently.py build.cmd test
    python tools/gently.py python tools/try_faults.py FAULTS.txt ToTheSong

It ends with what the command ended with.
"""

import ctypes
import os
import subprocess
import sys

PROCESSORS = 6
BELOW_NORMAL = 0x4000


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.SetPriorityClass.argtypes = ctypes.c_void_p, ctypes.c_uint32
    kernel.SetProcessAffinityMask.argtypes = ctypes.c_void_p, ctypes.c_size_t
    own, there = kernel.GetCurrentProcess(), os.cpu_count() or 1
    mask = (1 << there) - 1 & ~((1 << max(there - PROCESSORS, 0)) - 1)
    if not kernel.SetPriorityClass(own, BELOW_NORMAL) or not kernel.SetProcessAffinityMask(own, mask):
        sys.exit(f"Windows does not let it run gently: {ctypes.WinError(ctypes.get_last_error())}")
    command = sys.argv[1:]
    if os.path.isfile(command[0]):  # started from Git Bash, Windows does not look for it in the folder one is in
        command[0] = os.path.abspath(command[0])
    return subprocess.run(subprocess.list2cmdline(command), shell=True).returncode


if __name__ == "__main__":
    sys.exit(main())
