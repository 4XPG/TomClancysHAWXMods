#!/usr/bin/env python3
"""Stand-alone entry point for the DX10 patcher."""
import sys

from hawx_unlocker import cli

if __name__ == "__main__":
    sys.exit(cli("dx10"))
