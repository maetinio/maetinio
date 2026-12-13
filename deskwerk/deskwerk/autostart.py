"""Mit Windows starten: Eintrag unter HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run."""
from __future__ import annotations

import sys
from pathlib import Path

from . import APP_ID, LEGACY_ID

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = APP_ID              # "DeskCoordinator"
LEGACY_NAME = LEGACY_ID    # "Deskwerk", bis 1.5.0


class RegistryStore:
    """Echte Registry (nur Windows), ein Wert unter dem Run-Schlüssel."""

    def __init__(self, name: str = NAME):
        self.name = name

    def get(self) -> str | None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                return winreg.QueryValueEx(key, self.name)[0]
        except OSError:
            return None

    def set(self, value: str) -> None:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.SetValueEx(key, self.name, 0, winreg.REG_SZ, value)

    def delete(self) -> None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, self.name)
        except OSError:
            pass


class MemoryStore:
    """Ersatz für Tests und andere Systeme."""

    def __init__(self):
        self.value: str | None = None

    def get(self) -> str | None:
        return self.value

    def set(self, value: str) -> None:
        self.value = value

    def delete(self) -> None:
        self.value = None


_default_store = RegistryStore() if sys.platform == "win32" else MemoryStore()
_legacy_store = RegistryStore(LEGACY_NAME) if sys.platform == "win32" else MemoryStore()


def supported() -> bool:
    return sys.platform == "win32"


def command(config_path: Path | None = None, frozen: bool | None = None, executable: str | None = None) -> str:
    """Befehlszeile für den Autostart: die EXE bzw. pythonw mit run.pyw."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    exe = Path(executable or sys.executable)
    if frozen:
        cmd = f'"{exe}"'
    else:
        pyw = exe.with_name("pythonw.exe") if exe.name.lower() == "python.exe" else exe
        script = Path(__file__).resolve().parent.parent / "run.pyw"
        cmd = f'"{pyw}" "{script}"'
    if config_path is not None:
        cmd += f' "{config_path}"'
    return cmd


def is_enabled(store=None) -> bool:
    return bool((store or _default_store).get())


def enable(config_path: Path | None = None, store=None) -> str:
    cmd = command(config_path)
    (store or _default_store).set(cmd)
    return cmd


def disable(store=None) -> None:
    (store or _default_store).delete()


def current(store=None) -> str | None:
    return (store or _default_store).get()


def adopt_legacy(config_path: Path | None = None, store=None, legacy_store=None) -> bool:
    """War der alte Eintrag "Deskwerk" gesetzt: entfernen und als "DeskCoordinator" neu anlegen.

    Der neue Eintrag zeigt auf das Programm, das gerade läuft (die neue EXE).
    """
    legacy_store = legacy_store or _legacy_store
    if not legacy_store.get():
        return False
    legacy_store.delete()
    enable(config_path, store)
    return True
