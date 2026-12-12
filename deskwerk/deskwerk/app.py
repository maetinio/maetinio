"""Programmstart: Tray-Symbol, Widgets, Einstellungsfenster, Live-Reload."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QMessageBox, QSystemTrayIcon

from . import __version__, autostart, background, config, energy, fonts, hotkeys, style, winapi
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
        self.data: dict = {"theme": {}, "widgets": [], "app": dict(energy.APP_DEFAULTS)}
        self.paused = False
        self.pause_reason = ""
        self.saving = False
        self._desktop_front = False
        self.peeking = False
        self._peek_timer = QTimer(singleShot=True)
        self._peek_timer.timeout.connect(self.end_peek)
        self.hotkey = winapi.HotkeyListener()
        self.hotkey.triggered.connect(self.peek)
        self.slideshow: background.Slideshow | None = None
        self.video: background.VideoWallpaper | None = None
        self._battery = False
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

        # Energie-Wächter und Desktop-Erkennung: ein gemeinsamer, billiger Takt
        self.monitor = QTimer()
        self.monitor.timeout.connect(self.check_environment)
        self.monitor.start(1000)
        self.apply_app_settings(save=False)
        self.apply_background()

    # --- Menü (Tray und Rechtsklick auf ein Widget) ------------------------
    def fill_menu(self, menu: QMenu) -> None:
        for text, slot in (
            ("Einstellungen …", self.open_settings),
            ("Widgets nach vorn holen", self.peek),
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
        self._save()
        for w in self.widgets:
            w._update_lock_button()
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

    def _destroy(self, w) -> None:
        w.stop()
        w.close()
        w.deleteLater()

    def _create(self, spec: dict):
        cls = REGISTRY.get(spec.get("type"))
        if cls is None or spec.get("enabled", True) is False:
            return None
        w = cls(spec, self.data["theme"], on_changed=self._widget_changed, app_menu=self.fill_menu)
        w.set_saving(self.saving)
        w.set_paused(self.paused)
        w.show()
        return w

    def rebuild(self) -> None:
        """Alle Widgets neu aufbauen (Laden, Design-Änderungen)."""
        for w in self.widgets:
            self._destroy(w)
        self.widgets = [w for w in (self._create(s) for s in self.data["widgets"]) if w is not None]
        self.rebuild_count = getattr(self, "rebuild_count", 0) + len(self.widgets)

    def rebuild_specs(self, specs: list[dict]) -> None:
        """Nur die Widgets zu diesen Einträgen neu aufbauen; gelöschte verschwinden."""
        wanted = {id(s) for s in specs}
        for w in [w for w in self.widgets if id(w.spec) in wanted]:
            self._destroy(w)
            self.widgets.remove(w)
        order = {id(s): i for i, s in enumerate(self.data["widgets"])}
        for spec in specs:
            if id(spec) in order:
                w = self._create(spec)
                if w is not None:
                    self.widgets.append(w)
                    self.rebuild_count = getattr(self, "rebuild_count", 0) + 1
        self.widgets.sort(key=lambda w: order.get(id(w.spec), 0))

    def apply(self, rebuild: bool = False, specs: list[dict] | None = None) -> None:
        """Nach Änderungen aus dem Einstellungsfenster: speichern und neu zeichnen,
        wenn möglich nur die betroffenen Widgets."""
        self._save()
        if rebuild:
            self.rebuild()
        elif specs:
            self.rebuild_specs(specs)

    def apply_app_settings(self, save: bool = True) -> None:
        """Programm-Einstellungen (Tastenkürzel, Energie) übernehmen."""
        if save:
            self._save()
        parsed = hotkeys.parse(self.data["app"].get("peek_hotkey", ""))
        if parsed:
            self.hotkey.start(*parsed)
        else:
            self.hotkey.stop()
            self.hotkey.error = "kein gültiges Tastenkürzel" if self.data["app"].get("peek_hotkey") else ""
        self.check_environment()

    # --- Hintergrund: Diashow oder Video ------------------------------------
    @property
    def background_dir(self) -> Path:
        return self.path.parent / "hintergrund"

    def apply_background(self, attach: bool = True) -> None:
        """Diashow bzw. Video nach den Einstellungen starten oder beenden."""
        bg = self.data["background"]
        mode = bg.get("mode", "off")
        if mode != "slideshow" and self.slideshow is not None:
            self.slideshow.stop(restore=True)
            self.slideshow = None
        if self.video is not None and (mode != "video" or self.video.path != bg.get("video")):
            self.video.stop()
            self.video = None
        if mode == "slideshow" and self.slideshow is None:
            self.slideshow = background.Slideshow(bg, self._save)
            self.slideshow.start()
        elif mode == "video" and self.video is None and bg.get("video") and Path(bg["video"]).is_file():
            self.video = background.VideoWallpaper(bg["video"], int(bg.get("video_fps", 30)), attach=attach)
            self.video.start()
            self._update_video_pause()

    def _update_video_pause(self) -> None:
        if self.video is not None:
            on_batt = self._battery and self.data["background"].get("video_pause_battery", True)
            self.video.set_paused(self.paused or on_batt)

    # --- Peek: Widgets kurz über alle Fenster holen ------------------------
    def peek(self) -> None:
        self.peeking = True
        for w in self.widgets:
            w.set_peek(True)
        seconds = max(1, int(self.data["app"].get("peek_seconds", 5)))
        self._peek_timer.start(seconds * 1000)

    def end_peek(self) -> None:
        self.peeking = False
        self._peek_timer.stop()
        for w in self.widgets:
            w.set_peek(False)

    # --- Energie-Wächter und Desktop-Erkennung -------------------------------
    def check_environment(self, state: int | None = ..., battery: bool | None = None,
                          desktop: bool | None = None) -> None:
        """Einmal pro Sekunde: pausieren, sparen, Widgets nach Win+D zeigen.

        Die Parameter dienen den Tests; im Betrieb werden die Werte abgefragt.
        """
        settings = self.data["app"]
        state = winapi.notification_state() if state is ... else state
        if battery is None:  # Akkuzustand ändert sich selten: nur alle 15 Sekunden abfragen
            self._battery_age = getattr(self, "_battery_age", 15) + 1
            if self._battery_age >= 15:
                self._battery_age = 0
                self._battery = energy.on_battery()
            battery = getattr(self, "_battery", False)
        if battery != self._battery:
            self._battery = battery
            self._update_video_pause()
        self.set_paused(energy.should_pause(state, settings), energy.reason(state))
        self.set_saving(energy.should_save(battery, settings))
        if self.paused:
            return
        for w in self.widgets:  # minimierte Widgets (z. B. durch "Alle minimieren") zurückholen
            if w.isMinimized():
                w.showNormal()
        desktop = winapi.desktop_in_front() if desktop is None else desktop
        if desktop and not self._desktop_front and settings.get("desktop_raise", True):
            for w in self.widgets:
                winapi.raise_without_focus(int(w.winId()))
        self._desktop_front = desktop

    def set_paused(self, paused: bool, reason: str = "") -> None:
        if paused == self.paused:
            return
        self.paused = paused
        self.pause_reason = reason if paused else ""
        for w in self.widgets:
            w.set_paused(paused)
        self._update_video_pause()
        from .media import MediaBackend
        if MediaBackend._instance is not None:
            MediaBackend._instance.paused = paused
        if self.tray:
            self.tray.setToolTip("Deskwerk – pausiert: " + self.pause_reason if paused
                                 else "Deskwerk – Klick öffnet die Einstellungen")

    def set_saving(self, saving: bool) -> None:
        if saving == self.saving:
            return
        self.saving = saving
        for w in self.widgets:
            w.set_saving(saving)
        from .media import MediaBackend
        if MediaBackend._instance is not None:
            MediaBackend._instance.saving = saving

    def _widget_changed(self, widget=None, rebuild: bool = False) -> None:
        if rebuild and widget is not None:
            spec = widget.spec
            QTimer.singleShot(0, lambda: self.apply(specs=[spec]))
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
    app.aboutToQuit.connect(dw.hotkey.stop)

    report = os.environ.get("DESKWERK_SELFTEST")
    video_test = os.environ.get("DESKWERK_SELFTEST_VIDEO")
    if report and video_test:
        dw.data["background"].update({"mode": "video", "video": video_test})
        dw.apply_background()
    if report:
        # Selbsttest für die automatische Prüfung (CI): Einstellungsfenster
        # öffnen, nach kurzer Laufzeit einen Bericht schreiben und beenden.
        dw.open_settings()

        def _selftest() -> None:
            s = dw.settings
            from .media import MediaBackend
            media = MediaBackend.instance().state
            visible_before_peek = sum(1 for w in dw.widgets if w.isVisible())
            dw.peek()
            peek_ok = all(w.windowFlags() & Qt.WindowStaysOnTopHint for w in dw.widgets
                          if w.spec.get("layer") != "top")
            dw.end_peek()
            peek_back = all(not (w.windowFlags() & Qt.WindowStaysOnTopHint) for w in dw.widgets
                            if w.spec.get("layer") != "top")
            auto = {}
            if autostart.supported():
                was = autostart.current()
                autostart.enable(path)
                auto["on"] = autostart.is_enabled()
                autostart.disable()
                auto["off"] = not autostart.is_enabled()
                if was:
                    from .autostart import _default_store
                    _default_store.set(was)
            video_info = {}
            if dw.video is not None:
                video_info = {"frames": dw.video.frames, "error": dw.video.error,
                              "modes": [w.mode for w in dw.video.screens],
                              "parents": [winapi.parent_class(int(w.winId())) for w in dw.video.screens]}
            wall_info = {}
            wall_test = os.environ.get("DESKWERK_SELFTEST_WALLPAPER")
            if wall_test and winapi.IS_WINDOWS:
                before = winapi.get_wallpaper()
                wall_info["set"] = winapi.set_wallpaper(wall_test)
                wall_info["read_back"] = winapi.get_wallpaper()
                if before:
                    winapi.set_wallpaper(before)
            data = {
                "video": video_info,
                "wallpaper": wall_info,
                "expected_visible": sum(1 for sp in dw.data["widgets"]
                                        if sp.get("enabled", True) and sp.get("type") in REGISTRY),
                "fonts_expected": len(fonts.manifest()),
                "expected_widgets": len(dw.data["widgets"]),
                "visible_before_peek": visible_before_peek,
                "peek_ok": bool(peek_ok) and bool(peek_back),
                "hotkey_registered": dw.hotkey.registered,
                "hotkey_error": dw.hotkey.error,
                "autostart_ok": bool(auto.get("on") and auto.get("off")),
                "notification_state": winapi.notification_state(),
                "paused": dw.paused,
                "accessible_names": all(w.accessibleName() for w in dw.widgets),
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
            dw.hotkey.stop()
            app.quit()
        QTimer.singleShot(3000, _selftest)
    elif dw.first_start:
        QTimer.singleShot(300, dw.open_settings)
    return app.exec()
