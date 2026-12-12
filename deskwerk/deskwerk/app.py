"""Programmstart: Tray-Symbol, Widgets, Einstellungsfenster, Live-Reload."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QMessageBox, QSystemTrayIcon

from . import __version__, config, fonts, style
from .widgets import REGISTRY


def app_icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(0, 0, 0, 0))
    p.setBrush(QColor(style.BLACK))
    p.drawRoundedRect(2, 2, 60, 60, 14, 14)
    p.setBrush(QColor(style.BLUE))
    p.drawRoundedRect(12, 12, 18, 18, 4, 4)
    p.setBrush(QColor(style.PURPLE))
    p.drawRoundedRect(34, 12, 18, 40, 4, 4)
    p.setBrush(QColor(style.YELLOW))
    p.drawRoundedRect(12, 34, 18, 18, 4, 4)
    p.end()
    return QIcon(pix)


class Deskwerk:
    def __init__(self, app: QApplication, path: Path, families: list[str]):
        self.app = app
        self.path = path
        self.families = families
        self.widgets = []
        self.settings = None
        self._last_written: bytes | None = None
        self._debounce = QTimer(singleShot=True)
        self._debounce.timeout.connect(self._after_change)

        # Datei und Ordner überwachen: Editoren und os.replace ersetzen die
        # Datei oft durch eine neue, dann meldet nur noch der Ordner etwas.
        self.watcher = QFileSystemWatcher()
        self.watcher.fileChanged.connect(self._file_changed)
        self.watcher.directoryChanged.connect(self._file_changed)

        self.first_start = not path.exists()
        self.data: dict = {"theme": {}, "widgets": []}
        self.reload()
        self.watcher.addPath(str(path.parent))
        self._rewatch()

        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(app_icon())
            self.tray.setToolTip("Deskwerk – Klick öffnet die Einstellungen")
            menu = QMenu()
            menu.setStyleSheet(style.MENU_QSS)
            self.fill_menu(menu)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self._tray_activated)
            self.tray.show()

    # --- Menü (Tray und Rechtsklick auf ein Widget) ------------------------
    def fill_menu(self, menu: QMenu) -> None:
        for text, slot in (
            ("Einstellungen …", self.open_settings),
            ("Alle sperren / entsperren", self.toggle_lock_all),
            (None, None),
            ("Konfigurationsdatei öffnen", self.open_config),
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

    def _tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_settings()

    def open_settings(self) -> None:
        from .settings import SettingsWindow
        if self.settings is None:
            self.settings = SettingsWindow(self, self.families)
            self.settings.setWindowIcon(app_icon())
        self.settings.refresh()
        self.settings.show()
        self.settings.raise_()
        self.settings.activateWindow()

    def toggle_lock_all(self) -> None:
        value = not all(s.get("locked") for s in self.data["widgets"])
        for s in self.data["widgets"]:
            s["locked"] = value
        self.apply(rebuild=True)
        if self.settings:
            self.settings.refresh()

    def open_config(self) -> None:
        if os.name == "nt":
            subprocess.Popen(["notepad.exe", str(self.path)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path)))

    # --- Laden / Anzeigen / Speichern --------------------------------------
    def reload(self) -> None:
        try:
            self.data = config.load(self.path)
        except Exception as exc:  # fehlerhaftes JSON: alte Widgets behalten
            QMessageBox.warning(None, "Deskwerk", f"Konfiguration fehlerhaft:\n{exc}")
            return
        self._last_written = self.path.read_bytes()
        self.rebuild()
        if self.settings and self.settings.isVisible():
            self.settings.refresh()

    def rebuild(self) -> None:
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
            w = cls(spec, theme, on_changed=self._widget_changed, app_menu=self.fill_menu)
            w.show()
            self.widgets.append(w)

    def apply(self, rebuild: bool = False) -> None:
        """Nach Änderungen aus dem Einstellungsfenster: speichern, neu zeichnen."""
        self._save()
        if rebuild:
            self.rebuild()

    def _widget_changed(self, _widget=None, rebuild: bool = False) -> None:
        if rebuild:
            QTimer.singleShot(0, lambda: self.apply(rebuild=True))
        else:
            self._save()
        if self.settings and self.settings.isVisible():
            QTimer.singleShot(0, self.settings.refresh)

    def _save(self) -> None:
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
        self.reload()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Deskwerk")
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)
    families = fonts.load_all()
    path = config.resolve_path(sys.argv)
    dw = Deskwerk(app, path, families)

    report = os.environ.get("DESKWERK_SELFTEST")
    if report:
        # Selbsttest für die automatische Prüfung (CI): Einstellungsfenster
        # öffnen, nach kurzer Laufzeit einen Bericht schreiben und beenden.
        dw.open_settings()

        def _selftest() -> None:
            s = dw.settings
            from .media import MediaBackend
            media = MediaBackend.instance().state
            data = {
                "media_available": bool(media.get("available")) and not media.get("error"),
                "media_error": media.get("error", ""),
                "media_active": bool(media.get("active")),
                "version": __version__,
                "config": str(path),
                "fonts": families,
                "widgets": [type(w).__name__ for w in dw.widgets],
                "visible": sum(1 for w in dw.widgets if w.isVisible()),
                "images_loaded": sum(
                    1 for w in dw.widgets for lab in w.findChildren(QLabel)
                    if lab.pixmap() is not None and not lab.pixmap().isNull()),
                "settings_visible": bool(s and s.isVisible()),
                "settings_rows": s.list.count() if s else 0,
            }
            Path(report).write_text(json.dumps(data, indent=2), encoding="utf-8")
            app.quit()
        QTimer.singleShot(3000, _selftest)
    elif dw.first_start:
        QTimer.singleShot(300, dw.open_settings)
    return app.exec()
