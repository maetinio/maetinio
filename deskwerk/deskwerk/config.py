"""Laden und Speichern der Konfigurationsdatei (JSON)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

DEFAULT_CONFIG = {
    "theme": {
        "font": "Segoe UI",
        "color": "#FFFFFF",
        "accent": "#4FC3F7",
        "background": "rgba(20, 20, 28, 160)",
        "radius": 14,
    },
    "widgets": [
        {"type": "clock", "x": 80, "y": 80, "format": "HH:mm", "seconds": True},
        {"type": "date", "x": 80, "y": 200, "format": "dddd, d. MMMM yyyy"},
        {"type": "system", "x": 80, "y": 260, "interval_ms": 1000},
        {"type": "disk", "x": 80, "y": 360, "path": "C:\\" if os.name == "nt" else "/"},
        {"type": "text", "x": 80, "y": 420, "text": "Hallo von Deskwerk", "size": 16},
    ],
}


def default_config_path() -> Path:
    """%APPDATA%\\Deskwerk\\config.json unter Windows, sonst ~/.config/deskwerk."""
    if os.name == "nt" and os.environ.get("APPDATA"):
        base = Path(os.environ["APPDATA"]) / "Deskwerk"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "deskwerk"
    return base / "config.json"


def load(path: Path) -> dict:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        save(path, DEFAULT_CONFIG)
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("theme", {})
    for key, value in DEFAULT_CONFIG["theme"].items():
        data["theme"].setdefault(key, value)
    data.setdefault("widgets", [])
    return data


def save(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def resolve_path(argv: list[str]) -> Path:
    if len(argv) > 1:
        return Path(argv[1]).expanduser().resolve()
    return default_config_path()


if __name__ == "__main__":
    print(resolve_path(sys.argv))
