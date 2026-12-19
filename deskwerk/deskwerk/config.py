"""Laden und Speichern der Konfigurationsdatei (JSON)."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from .energy import APP_DEFAULTS
from .style import WIDGET_THEME

DEFAULT_CONFIG = {
    "version": 5,
    "app": dict(APP_DEFAULTS),
    "theme": dict(WIDGET_THEME),
    "widgets": [
        {"type": "clock", "x": 80, "y": 80, "format": "HH:mm", "seconds": True,
         "color": "#FFD23F", "font": "Orbitron"},
        {"type": "date", "x": 80, "y": 200, "format": "dddd, d. MMMM yyyy"},
        {"type": "system", "x": 80, "y": 260, "interval_ms": 1000},
        {"type": "disk", "x": 80, "y": 360, "path": "C:\\" if os.name == "nt" else "/"},
        {"type": "text", "x": 80, "y": 420, "text": "Hallo von Desk Coordinator", "size": 16},
        {"type": "image", "x": 520, "y": 80, "path": "deskwerk:ordner.png", "width": 96,
         "cutout": True, "link": "~", "caption": "Mein Ordner"},
        {"type": "image", "x": 680, "y": 80, "path": "deskwerk:web.png", "width": 96,
         "cutout": True, "link": "https://www.google.com", "caption": "Web"},
        {"type": "bigday", "x": 820, "y": 140, "size": 56, "cutout": True,
         "font": "Lexend Zetta", "weight": "extralight"},
        {"type": "media", "x": 900, "y": 420, "width": 300},
        {"type": "network", "x": 80, "y": 500, "enabled": False},
        {"type": "battery", "x": 420, "y": 500, "enabled": False},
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
    "bigday": {"type": "bigday", "size": 64, "cutout": True, "font": "Lexend Zetta", "weight": "extralight"},
    "media": {"type": "media", "width": 300},
    "network": {"type": "network", "graph": True},
    "battery": {"type": "battery"},
}

TYPE_NAMES = {
    "clock": "Uhr", "date": "Datum", "system": "CPU & RAM",
    "disk": "Laufwerk", "text": "Text", "image": "Bild / Verknüpfung",
    "bigday": "Großer Tag", "media": "Musik",
    "network": "Netzwerk", "battery": "Akku",
}


def _config_base(app_id: str) -> Path:
    if os.name == "nt" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / app_id
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / app_id.lower()


def default_config_path() -> Path:
    """%APPDATA%\\DeskCoordinator\\config.json unter Windows, sonst ~/.config/deskcoordinator."""
    from . import APP_ID
    return _config_base(APP_ID) / "config.json"


def legacy_config_path() -> Path:
    """Ort der Einstellungen bis 1.5.0 (Name "Deskwerk")."""
    from . import LEGACY_ID
    return _config_base(LEGACY_ID) / "config.json"


def _replace_prefix(value, old: str, new: str):
    """Pfade in der Konfiguration, die im alten Ordner liegen, auf den neuen umbiegen."""
    if isinstance(value, str):
        if os.path.normcase(value).startswith(os.path.normcase(old)):
            return new + value[len(old):]
        return value
    if isinstance(value, list):
        return [_replace_prefix(v, old, new) for v in value]
    if isinstance(value, dict):
        return {k: _replace_prefix(v, old, new) for k, v in value.items()}
    return value


def adopt_legacy(new_path: Path, old_path: Path | None = None) -> bool:
    """Einmalig: Einstellungen des alten Namens übernehmen.

    Nur wenn am neuen Ort noch nichts liegt. Der ganze alte Ordner wird kopiert
    (auch die Diashow-Bilder), Pfade darin werden angepasst. Der alte Ordner
    bleibt unverändert liegen, damit nichts verloren geht.
    """
    import shutil
    old_path = old_path or legacy_config_path()
    if new_path.exists() or not old_path.is_file():
        return False
    shutil.copytree(old_path.parent, new_path.parent, dirs_exist_ok=True)
    try:
        with new_path.open(encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return True  # kaputte alte Datei: so übernehmen, load() meldet den Fehler wie bisher
    data = _replace_prefix(data, str(old_path.parent), str(new_path.parent))
    save(new_path, data)
    return True


def load(path: Path) -> dict:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        save(path, DEFAULT_CONFIG)
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("theme", {})
    data.setdefault("widgets", [])
    changed = _migrate_from_1_0(data)
    changed = _migrate_to_3(data) or changed
    changed = _migrate_to_4(data) or changed
    changed = _migrate_to_5(data) or changed
    if changed:
        save(path, data)
    for key, value in DEFAULT_CONFIG["theme"].items():
        data["theme"].setdefault(key, value)
    from .appearance import LIGHT_THEME
    data.setdefault("theme_light", {})
    for key, value in LIGHT_THEME.items():
        data["theme_light"].setdefault(key, value)
    data.setdefault("app", {})
    for key, value in APP_DEFAULTS.items():
        data["app"].setdefault(key, value)
    from .background import DEFAULTS as BG_DEFAULTS
    data.setdefault("background", {})
    for key, value in BG_DEFAULTS.items():
        data["background"].setdefault(key, list(value) if isinstance(value, list) else value)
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


def _migrate_to_3(data: dict) -> bool:
    """1.2: "Großer Tag" und "Musik" einmalig hinzufügen."""
    if int(data.get("version") or 0) >= 3:
        return False
    have = {s.get("type") for s in data["widgets"]}
    for spec in DEFAULT_CONFIG["widgets"]:
        if spec["type"] in ("bigday", "media") and spec["type"] not in have:
            data["widgets"].append(dict(spec))
    data["version"] = 3
    return True


_OLD_BACKGROUND = "rgba(10, 10, 18, 185)"


def _migrate_to_4(data: dict) -> bool:
    """Stufe 1: Programm-Einstellungen anlegen; unveränderten Kartenhintergrund
    von 185 auf 215 Deckkraft heben (Lesbarkeit nach WCAG AA)."""
    if int(data.get("version") or 0) >= 4:
        return False
    data.setdefault("app", dict(APP_DEFAULTS))
    if data["theme"].get("background") == _OLD_BACKGROUND:
        data["theme"]["background"] = WIDGET_THEME["background"]
    data["version"] = 4
    return True


def _migrate_to_5(data: dict) -> bool:
    """1.5: Netzwerk und Akku einmalig in die Liste aufnehmen, aber ausgeschaltet
    (ein Akku-Widget ist auf einem Rechner ohne Akku nutzlos)."""
    if int(data.get("version") or 0) >= 5:
        return False
    have = {s.get("type") for s in data["widgets"]}
    for spec in DEFAULT_CONFIG["widgets"]:
        if spec["type"] in ("network", "battery") and spec["type"] not in have:
            data["widgets"].append(dict(spec))
    data["version"] = 5
    return True


def save(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    # Unter Windows kann die Zieldatei kurz von einem anderen Prozess geöffnet sein
    # (in der CI beobachtet: WinError 5). Dann kurz warten und erneut versuchen.
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.05)


def resolve_path(argv: list[str]) -> Path:
    if len(argv) > 1:
        return Path(argv[1]).expanduser().resolve()
    return default_config_path()


if __name__ == "__main__":
    print(resolve_path(sys.argv))
