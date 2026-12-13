"""Energie-Wächter: entscheidet, wann die Widgets pausieren."""
from __future__ import annotations

import psutil

from .winapi import IDLE_STATES

APP_DEFAULTS = {
    "pause_fullscreen": True,   # Vollbild, Präsentation, gesperrter Bildschirm
    "save_battery": True,       # im Akkubetrieb seltener aktualisieren (Uhren laufen normal)
    "desktop_raise": True,      # Desktop im Vordergrund (Win+D): Widgets nach vorn holen
    "peek_hotkey": "Ctrl+Alt+W",
    "peek_seconds": 5,
    # seit 1.5
    "toggle_hotkey": "Ctrl+Alt+H",      # alle Widgets aus- und wieder einblenden
    "settings_hotkey": "Ctrl+Alt+S",    # Einstellungen öffnen
    "theme_mode": "dark",               # dark, light oder auto (wie Windows)
    "accent_from_wallpaper": False,     # Akzentfarbe aus dem Hintergrundbild
}


def on_battery() -> bool:
    """True, wenn ein Akku vorhanden ist und das Netzteil fehlt."""
    try:
        batt = psutil.sensors_battery()
    except Exception:  # manche Systeme melden Fehler statt None
        return False
    return bool(batt is not None and batt.power_plugged is False)


def should_pause(notification_state: int | None, settings: dict) -> bool:
    """Pausieren, wenn niemand den Desktop sehen kann (Vollbild, gesperrt, Präsentation)."""
    return bool(settings.get("pause_fullscreen", True) and notification_state in IDLE_STATES)


def should_save(battery: bool, settings: dict) -> bool:
    """Sparmodus: Messwerte und Musik seltener abfragen."""
    return bool(settings.get("save_battery", True) and battery)


def reason(notification_state: int | None) -> str:
    return {1: "Bildschirm gesperrt", 4: "Präsentationsmodus"}.get(notification_state, "Vollbild-Programm")
