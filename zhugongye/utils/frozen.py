"""Utilities for frozen executables (e.g. PyInstaller)"""

import os
import sys
from pathlib import Path


def is_frozen():
    """https://pyinstaller.org/en/stable/runtime-information.html"""
    return getattr(sys, "frozen", False)

def fix_cwd_for_frozen_execution():
    """Set cwd to pyinstaller extraction dir"""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        os.chdir(Path(getattr(sys, "_MEIPASS", "..")))

def is_steamdeck() -> bool:
    """Check if the application is running on a Steam Deck.
    This does not check, if the game runs in Desktop mode"""
    return Path("/home/deck").exists()
