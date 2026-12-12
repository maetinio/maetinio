"""Mitgelieferte Schriften (alle SIL Open Font License 1.1) laden."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtGui import QFontDatabase

from .paths import package_dir


def fonts_dir() -> Path:
    return package_dir() / "fonts"


def manifest() -> list[dict]:
    path = fonts_dir() / "fonts.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def load_all() -> list[str]:
    """Registriert alle Schriftdateien bei Qt und gibt die Familiennamen zurück."""
    families: list[str] = []
    folder = fonts_dir()
    for entry in manifest():
        ok = False
        for fn in entry["files"]:
            fid = QFontDatabase.addApplicationFont(str(folder / fn))
            if fid >= 0:
                ok = True
        if ok:
            families.append(entry["family"])
    return families
