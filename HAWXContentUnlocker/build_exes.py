#!/usr/bin/env python3
"""Build the stand-alone patcher executables with PyInstaller."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENTRIES = [
    ("dx9", "HAWXContentUnlocker-DX9"),
    ("dx10", "HAWXContentUnlocker-DX10"),
    ("lua", "HAWXContentUnlocker-Lua"),
]


def main():
    for key, name in ENTRIES:
        entry = os.path.join(HERE, "entry_%s.py" % key)
        command = [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean", "--onefile", "--console",
            "--name", name, entry,
        ]
        print("> " + " ".join(command))
        subprocess.check_call(command, cwd=HERE)
    print("Executables written to %s" % os.path.join(HERE, "dist"))


if __name__ == "__main__":
    main()
