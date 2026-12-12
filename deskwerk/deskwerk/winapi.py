"""Windows-Anbindung über ctypes. Auf anderen Systemen liefern alle Funktionen
neutrale Werte, damit Deskwerk (und die Tests) überall laufen.

Quellen (Microsoft Learn): SHQueryUserNotificationState / QUERY_USER_NOTIFICATION_STATE,
RegisterHotKey, SetWindowPos, GetForegroundWindow, GetClassNameW.
"""
from __future__ import annotations

import sys
import threading

from PySide6.QtCore import QObject, Signal

IS_WINDOWS = sys.platform == "win32"

# QUERY_USER_NOTIFICATION_STATE
QUNS_NOT_PRESENT = 1          # Bildschirmschoner, gesperrt, anderer Benutzer aktiv
QUNS_BUSY = 2                 # Vollbild-Programm oder Präsentationseinstellungen
QUNS_RUNNING_D3D_FULL_SCREEN = 3
QUNS_PRESENTATION_MODE = 4
QUNS_ACCEPTS_NOTIFICATIONS = 5
#: Zustände, in denen niemand auf den Desktop schaut
IDLE_STATES = {QUNS_NOT_PRESENT, QUNS_BUSY, QUNS_RUNNING_D3D_FULL_SCREEN, QUNS_PRESENTATION_MODE}

#: Fensterklassen des Windows-Desktops (Annahme aus der Praxis, nicht offiziell dokumentiert)
DESKTOP_CLASSES = {"Progman", "WorkerW"}

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _shell32 = ctypes.WinDLL("shell32")
    _kernel32 = ctypes.WinDLL("kernel32")
    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    _user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
    _user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, ctypes.c_uint, ctypes.c_uint]
    _user32.PostThreadMessageW.argtypes = [wintypes.DWORD, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]


def notification_state() -> int | None:
    """Wert von SHQueryUserNotificationState oder None, wenn nicht verfügbar."""
    if not IS_WINDOWS:
        return None
    value = ctypes.c_int(0)
    try:
        if _shell32.SHQueryUserNotificationState(ctypes.byref(value)) != 0:
            return None
    except (AttributeError, OSError):
        return None
    return value.value


def foreground_class() -> str:
    if not IS_WINDOWS:
        return ""
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return ""
    buf = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def desktop_in_front() -> bool:
    """True, wenn gerade der Desktop selbst im Vordergrund ist (z. B. nach Win+D)."""
    return foreground_class() in DESKTOP_CLASSES


def raise_without_focus(win_id: int) -> None:
    """Fenster nach oben holen, ohne ihm den Fokus zu geben (SetWindowPos, HWND_TOP)."""
    if not IS_WINDOWS or not win_id:
        return
    SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x1, 0x2, 0x10, 0x40
    _user32.SetWindowPos(wintypes.HWND(int(win_id)), wintypes.HWND(0), 0, 0, 0, 0,
                         SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_SHOWWINDOW)


class HotkeyListener(QObject):
    """Globales Tastenkürzel in einem eigenen Thread mit Nachrichtenschleife."""

    triggered = Signal()
    WM_HOTKEY, WM_QUIT = 0x0312, 0x0012

    def __init__(self):
        super().__init__()
        self.registered = False
        self.error = ""
        self._thread: threading.Thread | None = None
        self._tid = 0
        self._ready = threading.Event()

    def start(self, mods: int, vk: int) -> bool:
        self.stop()
        if not IS_WINDOWS:
            self.error = "nur unter Windows"
            return False
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, args=(mods, vk), name="deskwerk-hotkey", daemon=True)
        self._thread.start()
        self._ready.wait(2.0)
        return self.registered

    def _run(self, mods: int, vk: int) -> None:
        from .hotkeys import MOD_NOREPEAT
        self._tid = _kernel32.GetCurrentThreadId()
        self.registered = bool(_user32.RegisterHotKey(None, 1, mods | MOD_NOREPEAT, vk))
        self.error = "" if self.registered else f"Tastenkürzel belegt (Fehler {ctypes.get_last_error()})"
        self._ready.set()
        if not self.registered:
            return
        msg = wintypes.MSG()
        while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == self.WM_HOTKEY:
                self.triggered.emit()
        _user32.UnregisterHotKey(None, 1)

    def stop(self) -> None:
        if IS_WINDOWS and self._thread and self._thread.is_alive() and self._tid:
            _user32.PostThreadMessageW(self._tid, self.WM_QUIT, 0, 0)
            self._thread.join(1.0)
        self._thread = None
        self.registered = False
