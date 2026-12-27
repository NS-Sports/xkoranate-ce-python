"""Locate bundled resources (sports definitions, icons) in dev and frozen runs,
and the settings store."""

import os
import sys

from PySide6.QtCore import QSettings


def resourceRoot():
    if getattr(sys, "frozen", False):
        exeDir = os.path.dirname(sys.executable)
        meipass = getattr(sys, "_MEIPASS", None)
        candidates = [
            # Windows/Linux onedir: sports/ sits beside the executable
            exeDir,
            # macOS .app: Contents/MacOS/<exe>, resources in Contents/Resources
            os.path.normpath(os.path.join(exeDir, "..", "Resources")),
            # older builds that bundled sports/ inside PyInstaller's _internal/
            meipass,
        ]
        for root in candidates:
            if root and os.path.isdir(os.path.join(root, "sports")):
                return root
        return meipass or exeDir
    # development: repository root (parent of this package)
    return os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))


def sportsDir():
    return os.path.join(resourceRoot(), "sports")


def iconsDir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")


def appSettings():
    """The store xkoranate keeps its preferences in."""
    return QSettings("thirdgeek.com", "xkoranate")
