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
    """Globale Tastenkürzel in einem eigenen Thread mit Nachrichtenschleife.

    Seit 1.5 mehrere Kürzel: `start({name: (mods, vk)})` registriert alle
    (RegisterHotKey mit je eigener Nummer), `triggered(name)` meldet, welches
    gedrückt wurde. `errors[name]` nennt den Grund, falls eines belegt ist.
    """

    triggered = Signal(str)
    WM_HOTKEY, WM_QUIT = 0x0312, 0x0012

    def __init__(self):
        super().__init__()
        self.active: set[str] = set()
        self.errors: dict[str, str] = {}
        self._ids: dict[int, str] = {}
        self._thread: threading.Thread | None = None
        self._tid = 0
        self._ready = threading.Event()

    # Kompatibilität mit 1.3/1.4: "registered"/"error" beziehen sich auf die Peek-Taste
    @property
    def registered(self) -> bool:
        return "peek" in self.active

    @property
    def error(self) -> str:
        return self.errors.get("peek", "")

    def is_active(self, name: str) -> bool:
        return name in self.active

    def start(self, bindings: dict[str, tuple[int, int]]) -> set[str]:
        self.stop()
        self.errors = {}
        if not bindings:
            return set()
        if not IS_WINDOWS:
            self.errors = {name: "nur unter Windows" for name in bindings}
            return set()
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, args=(dict(bindings),), name="deskwerk-hotkey",
                                        daemon=True)
        self._thread.start()
        self._ready.wait(2.0)
        return set(self.active)

    def _run(self, bindings: dict[str, tuple[int, int]]) -> None:
        from .hotkeys import MOD_NOREPEAT
        self._tid = _kernel32.GetCurrentThreadId()
        self._ids = {}
        active = set()
        for number, (name, (mods, vk)) in enumerate(bindings.items(), start=1):
            if _user32.RegisterHotKey(None, number, mods | MOD_NOREPEAT, vk):
                self._ids[number] = name
                active.add(name)
            else:
                self.errors[name] = f"Tastenkürzel belegt (Fehler {ctypes.get_last_error()})"
        self.active = active
        self._ready.set()
        if not self._ids:
            return
        msg = wintypes.MSG()
        while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == self.WM_HOTKEY and int(msg.wParam) in self._ids:
                self.triggered.emit(self._ids[int(msg.wParam)])
        for number in self._ids:
            _user32.UnregisterHotKey(None, number)

    def stop(self) -> None:
        if IS_WINDOWS and self._thread and self._thread.is_alive() and self._tid:
            _user32.PostThreadMessageW(self._tid, self.WM_QUIT, 0, 0)
            self._thread.join(1.0)
        self._thread = None
        self.active = set()


# --- Hintergrundbild (Diashow) ------------------------------------------------
SPI_SETDESKWALLPAPER, SPI_GETDESKWALLPAPER = 0x0014, 0x0073
SPIF_UPDATEINIFILE, SPIF_SENDCHANGE = 0x01, 0x02


def get_wallpaper() -> str:
    """Pfad des aktuellen Windows-Hintergrundbilds (SystemParametersInfoW)."""
    if not IS_WINDOWS:
        return ""
    buf = ctypes.create_unicode_buffer(1024)
    if not _user32.SystemParametersInfoW(SPI_GETDESKWALLPAPER, len(buf), buf, 0):
        return ""
    return buf.value


def set_wallpaper(path: str) -> bool:
    """Windows-Hintergrundbild setzen und dauerhaft speichern."""
    if not IS_WINDOWS:
        return False
    return bool(_user32.SystemParametersInfoW(SPI_SETDESKWALLPAPER, 0, str(path),
                                              SPIF_UPDATEINIFILE | SPIF_SENDCHANGE))


# --- Video-Hintergrund hinter den Desktop-Symbolen ------------------------------
# Nicht offiziell dokumentiert. Vorgehen wie in Live-Wallpaper-Programmen üblich,
# beschrieben z. B. von Abdelhamid Qaiss (dev.to, "How I put a video wallpaper
# behind the Windows 11 desktop icons"): Progman die Nachricht 0x052C schicken,
# danach
#  * klassisch (bis 23H2): Fenster in den WorkerW hinter dem Symbol-Fenster setzen,
#  * ab 24H2 ("raised desktop"): Kind von Progman, direkt unter SHELLDLL_DefView,
#    als Layered-Fenster mit voller Deckkraft.
GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_CHILD, WS_POPUP = 0x40000000, 0x80000000
WS_EX_LAYERED, LWA_ALPHA = 0x00080000, 0x2

if IS_WINDOWS:
    _user32.FindWindowW.restype = wintypes.HWND
    _user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    _user32.FindWindowExW.restype = wintypes.HWND
    _user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    _user32.GetParent.restype = wintypes.HWND
    _user32.GetParent.argtypes = [wintypes.HWND]
    _user32.SetParent.restype = wintypes.HWND
    _user32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
    _user32.SendMessageTimeoutW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM,
                                            ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(ctypes.c_size_t)]
    _user32.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_ubyte, wintypes.DWORD]
    _GetLong = getattr(_user32, "GetWindowLongPtrW", _user32.GetWindowLongW)
    _SetLong = getattr(_user32, "SetWindowLongPtrW", _user32.SetWindowLongW)
    _GetLong.restype = ctypes.c_ssize_t
    _GetLong.argtypes = [wintypes.HWND, ctypes.c_int]
    _SetLong.restype = ctypes.c_ssize_t
    _SetLong.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    _EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _desktop_layers():
    """(progman, defview, Ziel-Elternfenster, Modus) ermitteln."""
    progman = _user32.FindWindowW("Progman", None)
    if not progman:
        return None
    result = ctypes.c_size_t(0)
    _user32.SendMessageTimeoutW(progman, 0x052C, 0xD, 1, 0, 1000, ctypes.byref(result))
    _user32.SendMessageTimeoutW(progman, 0x052C, 0, 0, 0, 1000, ctypes.byref(result))
    found = {}

    def _enum(hwnd, _lp):
        dv = _user32.FindWindowExW(hwnd, None, "SHELLDLL_DefView", None)
        if dv:
            found["defview"], found["host"] = dv, hwnd
            return False
        return True
    _user32.EnumWindows(_EnumProc(_enum), 0)
    defview = found.get("defview") or _user32.FindWindowExW(progman, None, "SHELLDLL_DefView", None)
    host = found.get("host") or (_user32.GetParent(defview) if defview else None)
    if defview and host and int(host) == int(progman):
        return progman, defview, progman, "raised"
    worker = _user32.FindWindowExW(None, host, "WorkerW", None) if host else None
    if worker:
        return progman, defview, worker, "classic"
    return progman, defview, progman, "progman"


def attach_behind_icons(win_id: int, x: int, y: int, w: int, h: int) -> str:
    """Fenster hinter die Desktop-Symbole setzen. Gibt den Modus zurück oder "".

    x/y sind Bildschirmkoordinaten; sie werden in Koordinaten des Elternfensters
    umgerechnet (dessen linke obere Ecke ist der linke obere Rand des virtuellen Bildschirms).
    """
    if not IS_WINDOWS or not win_id:
        return ""
    layers = _desktop_layers()
    if not layers:
        return ""
    _progman, defview, parent, mode = layers
    hwnd = wintypes.HWND(int(win_id))
    if mode == "raised":
        _SetLong(hwnd, GWL_EXSTYLE, _GetLong(hwnd, GWL_EXSTYLE) | WS_EX_LAYERED)
        _user32.SetLayeredWindowAttributes(hwnd, 0, 255, LWA_ALPHA)
    style = (_GetLong(hwnd, GWL_STYLE) & ~WS_POPUP) | WS_CHILD
    _SetLong(hwnd, GWL_STYLE, style)
    _user32.SetParent(hwnd, parent)
    vx = _user32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
    vy = _user32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
    after = defview if mode == "raised" else wintypes.HWND(1)  # 1 = HWND_BOTTOM
    SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x10, 0x40
    _user32.SetWindowPos(hwnd, after, x - vx, y - vy, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
    return mode


def parent_class(win_id: int) -> str:
    if not IS_WINDOWS or not win_id:
        return ""
    parent = _user32.GetParent(wintypes.HWND(int(win_id)))
    if not parent:
        return ""
    buf = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(parent, buf, 256)
    return buf.value
