"""Pfade zu mitgelieferten Dateien, auch in der gebauten EXE (PyInstaller)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def package_dir() -> Path:
    here = Path(__file__).resolve().parent
    if (here / "fonts").is_dir():
        return here
    return Path(getattr(sys, "_MEIPASS", here.parent)) / "deskwerk"


def resolve(path: str) -> Path:
    """`deskwerk:ordner.png` zeigt auf ein mitgeliefertes Bild, sonst normaler Pfad."""
    path = str(path or "")
    if path.startswith("deskwerk:"):
        return package_dir() / "assets" / path.split(":", 1)[1]
    return Path(os.path.expandvars(path)).expanduser()
