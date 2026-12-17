# -*- coding: utf-8 -*-
"""So `python -m scifx` works when the console script is not on PATH.

On Windows the entry point lands in a Scripts directory that is often absent
from a shell's PATH, and "command not found" is a bad first experience for a
tool whose whole job is onboarding.
"""
import sys
from .cli import main

if __name__ == "__main__":
    sys.exit(main())
