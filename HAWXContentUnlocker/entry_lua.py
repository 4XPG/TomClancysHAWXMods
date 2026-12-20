#!/usr/bin/env python3
"""Stand-alone entry point for the optional mainmenu.lua patcher."""
import sys

from hawx_unlocker import cli

if __name__ == "__main__":
    sys.exit(cli("lua"))
