"""Beispiel-Widgets: Uhr, Datum, Text, Systemlast, Laufwerk, Bild."""
from __future__ import annotations

import os
from pathlib import Path

import psutil
from PySide6.QtCore import QDateTime, QLocale, Qt, QTimer, QUrl
from PySide6.QtGui import QCursor, QDesktopServices, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QWidget

from .. import paths, style
from .base import BaseWidget


def _gib(n: float) -> str:
    return f"{n / 1024**3:.1f} GB"


class TimerWidget(BaseWidget):
    """Widget, das sich in festem Takt selbst aktualisiert."""
    default_interval = 1000
    #: im Akkubetrieb wird der Takt um diesen Faktor verlängert (Uhren: 1 = unverändert)
    saving_factor = 1

    def build(self) -> None:
        self.setup()
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(self.interval())

    def interval(self) -> int:
        base = int(self.spec.get("interval_ms", self.default_interval))
        return base * (self.saving_factor if self.saving else 1)

    def stop(self) -> None:
        self.timer.stop()

    def on_pause(self, paused: bool) -> None:
        if paused:
            self.timer.stop()
        else:
            self.refresh()
            self.timer.start(self.interval())

    def on_saving(self, saving: bool) -> None:
        if not self.paused:
            self.timer.start(self.interval())

    def setup(self) -> None:
        raise NotImplementedError

    def refresh(self) -> None:
        raise NotImplementedError


class CalendarClickMixin:
    """Klick ohne Verschieben öffnet den Monatskalender (abschaltbar mit "calendar": false)."""

    def clicked(self) -> None:
        if self.spec.get("calendar", True):
            from .calendar import toggle_calendar
            toggle_calendar(self)


class ClockWidget(CalendarClickMixin, TimerWidget):
    def setup(self) -> None:
        self.label = QLabel()
        self.label.setFont(self.font(self.spec.get("size", 48), bold=True))
        self.label.setAlignment(Qt.AlignCenter)
        if self.spec.get("color"):
            self.label.setStyleSheet(f"color: {self.opt('color')};")
        self.body.addWidget(self.label)

    def refresh(self) -> None:
        fmt = self.spec.get("format", "HH:mm")
        if self.spec.get("seconds") and "ss" not in fmt:
            fmt += ":ss"
        self.label.setText(QDateTime.currentDateTime().toString(fmt))


class DateWidget(CalendarClickMixin, TimerWidget):
    default_interval = 30_000

    def setup(self) -> None:
        self.locale = QLocale(self.spec.get("locale", "de_DE"))
        self.label = QLabel()
        self.label.setFont(self.font(self.spec.get("size", 14)))
        self.body.addWidget(self.label)

    def refresh(self) -> None:
        fmt = self.spec.get("format", "dddd, d. MMMM yyyy")
        self.label.setText(self.locale.toString(QDateTime.currentDateTime(), fmt))


class TextWidget(BaseWidget):
    def build(self) -> None:
        label = QLabel(str(self.spec.get("text", "")))
        label.setFont(self.font(self.spec.get("size", 14), bold=self.spec.get("bold", False)))
        label.setWordWrap(bool(self.spec.get("wrap", False)))
        if self.spec.get("width"):
            label.setFixedWidth(int(self.spec["width"]))
        self.body.addWidget(label)


class _Meter(QWidget):
    """Beschriftung + Balken + Wert in einer Zeile."""

    def __init__(self, owner: BaseWidget, title: str):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.title = QLabel(title)
        self.title.setFont(owner.font(10, bold=True))
        self.title.setFixedWidth(44)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedSize(int(owner.spec.get("bar_width", 160)), 8)
        a = owner.color("accent2", style.BLUE).name()
        b = owner.color("accent3", style.PURPLE).name()
        self.bar.setStyleSheet(
            f"QProgressBar {{ background: {owner.groove()}; border: none; border-radius: 4px; }}"
            " QProgressBar::chunk { border-radius: 4px; background: qlineargradient("
            f"x1:0, y1:0, x2:1, y2:0, stop:0 {a}, stop:1 {b}); }}"
        )
        self.value = QLabel()
        self.value.setFont(owner.font(10))
        self.value.setMinimumWidth(110)
        row.addWidget(self.title)
        row.addWidget(self.bar)
        row.addWidget(self.value)

    def set(self, percent: float, text: str) -> None:
        self.bar.setValue(int(percent * 10))
        self.value.setText(text)


class SystemWidget(TimerWidget):
    """CPU- und Arbeitsspeicher-Auslastung über psutil."""
    saving_factor = 4

    def setup(self) -> None:
        head = QLabel(self.spec.get("title", "System"))
        head.setFont(self.font(12, bold=True))
        head.setStyleSheet(f"color: {self.accent().name()};")
        self.body.addWidget(head)
        self.cpu = _Meter(self, "CPU")
        self.ram = _Meter(self, "RAM")
        self.body.addWidget(self.cpu)
        self.body.addWidget(self.ram)
        psutil.cpu_percent(None)  # erster Aufruf liefert 0.0, dient als Startwert

    def refresh(self) -> None:
        cpu = psutil.cpu_percent(None)
        self.cpu.set(cpu, f"{cpu:.0f} %")
        mem = psutil.virtual_memory()
        self.ram.set(mem.percent, f"{_gib(mem.used)} / {_gib(mem.total)}")


class DiskWidget(TimerWidget):
    default_interval = 10_000
    saving_factor = 3

    def setup(self) -> None:
        self.path = self.spec.get("path", "/")
        self.meter = _Meter(self, self.spec.get("label", self.path.rstrip("\\/") or self.path))
        self.body.addWidget(self.meter)

    def refresh(self) -> None:
        try:
            du = psutil.disk_usage(self.path)
        except OSError:
            self.meter.set(0, "nicht gefunden")
            return
        self.meter.set(du.percent, f"{_gib(du.free)} frei")


class ImageWidget(BaseWidget):
    """Bild, auf Wunsch "ausgeschnitten" (ohne Karte) und mit Link.

    Freigestellte PNGs mit transparentem Hintergrund schweben dann direkt
    auf dem Desktop. Ein Klick (ohne Verschieben) öffnet `link`: eine
    Webadresse, eine Datei, einen Ordner oder ein Programm.
    """

    def __init__(self, spec: dict, theme: dict, **kw):
        self.has_card = not spec.get("cutout", True)
        super().__init__(spec, theme, **kw)

    def build(self) -> None:
        label = QLabel()
        label.setAlignment(Qt.AlignCenter)
        raw = str(self.spec.get("path", ""))
        pix = QPixmap(str(paths.resolve(raw))) if raw else QPixmap()
        if pix.isNull():
            label.setText("Bild wählen:\nRechtsklick → Einstellungen")
            label.setStyleSheet(f"color: {style.TEXT}; background: rgba(10,10,18,185);"
                                f" border: 1px dashed {style.PURPLE}; border-radius: 12px; padding: 14px;")
            label.setFont(self.font(10))
        else:
            w = int(self.spec.get("width", 128))
            if w:
                pix = pix.scaledToWidth(w, Qt.SmoothTransformation)
            label.setPixmap(pix)
        if self.spec.get("link"):
            self.setCursor(QCursor(Qt.PointingHandCursor))
            self.setToolTip(self.spec.get("tooltip") or str(self.spec["link"]))
        self.body.addWidget(label)
        if self.spec.get("caption"):
            cap = QLabel(str(self.spec["caption"]))
            cap.setAlignment(Qt.AlignCenter)
            cap.setFont(self.font(self.spec.get("size", 11), bold=True))
            cap.setStyleSheet(f"color: {self.opt('color', style.TEXT)};")
            self.body.addWidget(cap)

    def clicked(self) -> None:
        open_link(self.spec.get("link", ""))


def open_link(link: str) -> bool:
    """Öffnet eine Webadresse, Datei, einen Ordner oder ein Programm."""
    link = os.path.expandvars(str(link or "").strip())
    if not link:
        return False
    if "://" in link or link.startswith(("mailto:", "www.")):
        return QDesktopServices.openUrl(QUrl.fromUserInput(link))
    path = Path(link).expanduser()
    if os.name == "nt":
        try:
            os.startfile(str(path))  # startet Programme, öffnet Dateien und Ordner
            return True
        except OSError:
            return False
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


REGISTRY = {
    "clock": ClockWidget,
    "date": DateWidget,
    "text": TextWidget,
    "system": SystemWidget,
    "disk": DiskWidget,
    "image": ImageWidget,
}
