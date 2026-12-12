"""Programmstart: Tray-Symbol, Widgets aus der Konfiguration, Live-Reload."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import __version__, config
from .widgets import REGISTRY


def _tray_icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#4FC3F7"))
    p.setPen(QColor(0, 0, 0, 0))
    p.drawRoundedRect(6, 6, 52, 52, 12, 12)
    p.setBrush(QColor("#14141C"))
    p.drawRoundedRect(16, 16, 14, 14, 3, 3)
    p.drawRoundedRect(34, 16, 14, 32, 3, 3)
    p.drawRoundedRect(16, 34, 14, 14, 3, 3)
    p.end()
    return QIcon(pix)


class Deskwerk:
    def __init__(self, app: QApplication, path: Path):
        self.app = app
        self.path = path
        self.widgets = []
        self._last_written: bytes | None = None
        self._debounce = QTimer(singleShot=True)
        self._debounce.timeout.connect(self._after_change)

        # Datei und Ordner überwachen: Editoren und os.replace ersetzen die
        # Datei oft durch eine neue, dann meldet nur noch der Ordner etwas.
        self.watcher = QFileSystemWatcher()
        self.watcher.fileChanged.connect(self._file_changed)
        self.watcher.directoryChanged.connect(self._file_changed)

        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(_tray_icon())
            self.tray.setToolTip("Deskwerk")
            menu = QMenu()
            self.fill_menu(menu)
            self.tray.setContextMenu(menu)
            self.tray.show()

        self.reload()
        self.watcher.addPath(str(path.parent))
        self._rewatch()

    # --- Menü (Tray und Rechtsklick auf ein Widget) ------------------------
    def fill_menu(self, menu: QMenu) -> None:
        for text, slot in (
            ("Konfiguration öffnen", self.open_config),
            ("Neu laden", self.reload),
            (None, None),
            ("Beenden", self.app.quit),
        ):
            if text is None:
                menu.addSeparator()
                continue
            act = QAction(text, menu)
            act.triggered.connect(slot)
            menu.addAction(act)

    def open_config(self) -> None:
        if os.name == "nt":
            subprocess.Popen(["notepad.exe", str(self.path)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path)))

    # --- Laden / Speichern ------------------------------------------------
    def reload(self) -> None:
        try:
            self.data = config.load(self.path)
        except Exception as exc:  # fehlerhaftes JSON: alte Widgets behalten
            QMessageBox.warning(None, "Deskwerk", f"Konfiguration fehlerhaft:\n{exc}")
            return
        for w in self.widgets:
            w.stop()
            w.close()
            w.deleteLater()
        self.widgets = []
        theme = self.data["theme"]
        for spec in self.data["widgets"]:
            cls = REGISTRY.get(spec.get("type"))
            if cls is None or spec.get("enabled", True) is False:
                continue
            w = cls(spec, theme, on_moved=self._save, app_menu=self.fill_menu)
            w.show()
            self.widgets.append(w)

    def _save(self, _widget=None) -> None:
        config.save(self.path, self.data)
        self._last_written = self.path.read_bytes()
        self._rewatch()

    def _rewatch(self) -> None:
        # os.replace ersetzt die Datei; manche Plattformen beenden dann die Überwachung
        if self.path.exists() and str(self.path) not in self.watcher.files():
            self.watcher.addPath(str(self.path))

    def _file_changed(self, _p: str) -> None:
        # mehrere Meldungen kurz hintereinander zu einem Reload bündeln
        self._debounce.start(250)

    def _after_change(self) -> None:
        self._rewatch()
        try:
            current = self.path.read_bytes()
        except OSError:
            return
        if current == self._last_written:  # eigene Speicherung, kein Reload nötig
            return
        self._last_written = current
        self.reload()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Deskwerk")
    app.setQuitOnLastWindowClosed(False)
    path = config.resolve_path(sys.argv)
    dw = Deskwerk(app, path)

    # Selbsttest für die automatische Prüfung (CI): nach kurzer Laufzeit einen
    # Bericht schreiben und beenden. Normale Nutzer setzen die Variable nicht.
    report = os.environ.get("DESKWERK_SELFTEST")
    if report:
        def _selftest() -> None:
            data = {
                "version": __version__,
                "config": str(path),
                "widgets": [type(w).__name__ for w in dw.widgets],
                "visible": sum(1 for w in dw.widgets if w.isVisible()),
            }
            Path(report).write_text(json.dumps(data, indent=2), encoding="utf-8")
            app.quit()
        QTimer.singleShot(3000, _selftest)
    return app.exec()
