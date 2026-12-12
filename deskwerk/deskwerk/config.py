"""Laden und Speichern der Konfigurationsdatei (JSON)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .style import WIDGET_THEME

DEFAULT_CONFIG = {
    "version": 2,
    "theme": dict(WIDGET_THEME),
    "widgets": [
        {"type": "clock", "x": 80, "y": 80, "format": "HH:mm", "seconds": True,
         "color": "#FFD23F", "font": "Orbitron"},
        {"type": "date", "x": 80, "y": 200, "format": "dddd, d. MMMM yyyy"},
        {"type": "system", "x": 80, "y": 260, "interval_ms": 1000},
        {"type": "disk", "x": 80, "y": 360, "path": "C:\\" if os.name == "nt" else "/"},
        {"type": "text", "x": 80, "y": 420, "text": "Hallo von Deskwerk", "size": 16},
        {"type": "image", "x": 520, "y": 80, "path": "deskwerk:ordner.png", "width": 96,
         "cutout": True, "link": "~", "caption": "Mein Ordner"},
        {"type": "image", "x": 680, "y": 80, "path": "deskwerk:web.png", "width": 96,
         "cutout": True, "link": "https://www.google.com", "caption": "Web"},
    ],
}

#: Neue Widgets, die im Einstellungsfenster über "+ Widget" angelegt werden
NEW_WIDGET = {
    "clock": {"type": "clock", "format": "HH:mm", "seconds": False},
    "date": {"type": "date", "format": "dddd, d. MMMM yyyy"},
    "system": {"type": "system", "interval_ms": 1000},
    "disk": {"type": "disk", "path": "C:\\" if os.name == "nt" else "/"},
    "text": {"type": "text", "text": "Neuer Text", "size": 16},
    "image": {"type": "image", "path": "", "width": 128, "cutout": True, "link": ""},
}

TYPE_NAMES = {
    "clock": "Uhr", "date": "Datum", "system": "CPU & RAM",
    "disk": "Laufwerk", "text": "Text", "image": "Bild / Verknüpfung",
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
    data.setdefault("widgets", [])
    if _migrate_from_1_0(data):
        save(path, data)
    for key, value in DEFAULT_CONFIG["theme"].items():
        data["theme"].setdefault(key, value)
    data.setdefault("widgets", [])
    return data


_OLD_THEME_1_0 = {"font": "Segoe UI", "color": "#FFFFFF", "accent": "#4FC3F7",
                  "background": "rgba(20, 20, 28, 160)", "radius": 14}


def _migrate_from_1_0(data: dict) -> bool:
    """Unveränderte 1.0-Konfiguration auf das neue Farbschema heben.

    Nur wenn das Design noch exakt dem Auslieferungszustand von 1.0 entspricht;
    eigene Anpassungen bleiben unangetastet. Die beiden Beispiel-Verknüpfungen
    kommen einmalig dazu.
    """
    if data.get("version") or data["theme"] != _OLD_THEME_1_0:
        return False
    data["theme"] = dict(WIDGET_THEME)
    for spec in data["widgets"]:
        if spec.get("type") == "clock" and "color" not in spec and "font" not in spec:
            spec.update({"color": "#FFD23F", "font": "Orbitron"})
    if not any(s.get("type") == "image" for s in data["widgets"]):
        data["widgets"] += [dict(s) for s in DEFAULT_CONFIG["widgets"] if s["type"] == "image"]
    data["version"] = 2
    return True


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
