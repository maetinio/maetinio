"""Tastenkürzel wie "Ctrl+Alt+W" in Windows-Werte für RegisterHotKey übersetzen.

Werte laut Microsoft-Dokumentation zu RegisterHotKey und den Virtual-Key-Codes:
MOD_ALT 0x1, MOD_CONTROL 0x2, MOD_SHIFT 0x4, MOD_WIN 0x8, MOD_NOREPEAT 0x4000;
Buchstaben und Ziffern entsprechen ihrem ASCII-Code, F1 = 0x70.
"""
from __future__ import annotations

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000

_MODS = {"ctrl": MOD_CONTROL, "strg": MOD_CONTROL, "control": MOD_CONTROL,
         "alt": MOD_ALT, "shift": MOD_SHIFT, "umschalt": MOD_SHIFT, "win": MOD_WIN}
_NAMED = {"space": 0x20, "leertaste": 0x20, "home": 0x24, "pos1": 0x24, "end": 0x23, "ende": 0x23,
          "insert": 0x2D, "einfg": 0x2D, "pause": 0x13}


def parse(text: str) -> tuple[int, int] | None:
    """("Ctrl+Alt+W") -> (Modifikatoren, Tastencode); None bei ungültiger Eingabe.

    Mindestens ein Modifikator ist Pflicht, damit normale Eingaben nicht abgefangen werden.
    """
    parts = [p.strip().lower() for p in str(text or "").replace("-", "+").split("+") if p.strip()]
    if len(parts) < 2:
        return None
    mods = 0
    for p in parts[:-1]:
        if p not in _MODS:
            return None
        mods |= _MODS[p]
    key = parts[-1]
    if len(key) == 1 and (key.isascii() and key.isalnum()):
        vk = ord(key.upper())
    elif key in _NAMED:
        vk = _NAMED[key]
    elif key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x70 + int(key[1:]) - 1
    else:
        return None
    return mods, vk


#: Aktionen mit eigenem Tastenkürzel: Name -> (Schlüssel in "app", Beschriftung)
ACTIONS = {
    "peek": ("peek_hotkey", "Widgets nach vorn holen"),
    "toggle": ("toggle_hotkey", "Widgets aus- und einblenden"),
    "settings": ("settings_hotkey", "Einstellungen öffnen"),
}


def bindings(app_settings: dict) -> tuple[dict[str, tuple[int, int]], dict[str, str]]:
    """Alle gültigen Kürzel aus den Einstellungen und Fehler für die übrigen.

    Leer = bewusst kein Kürzel (kein Fehler). Doppelt vergebene Kürzel gelten
    nur für die erste Aktion.
    """
    valid: dict[str, tuple[int, int]] = {}
    errors: dict[str, str] = {}
    for name, (key, _label) in ACTIONS.items():
        text = str(app_settings.get(key, "") or "").strip()
        if not text:
            continue
        parsed = parse(text)
        if parsed is None:
            errors[name] = "kein gültiges Tastenkürzel"
        elif parsed in valid.values():
            other = next(n for n, v in valid.items() if v == parsed)
            errors[name] = f"schon vergeben an „{ACTIONS[other][1]}“"
        else:
            valid[name] = parsed
    return valid, errors
