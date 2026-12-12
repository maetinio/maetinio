"""Beispiel-Widgets: Uhr, Datum, Text, Systemlast, Laufwerk, Bild."""
from __future__ import annotations

from pathlib import Path

import psutil
from PySide6.QtCore import QDateTime, QLocale, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QWidget

from .base import BaseWidget


def _gib(n: float) -> str:
    return f"{n / 1024**3:.1f} GB"


class TimerWidget(BaseWidget):
    """Widget, das sich in festem Takt selbst aktualisiert."""
    default_interval = 1000

    def build(self) -> None:
        self.setup()
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(int(self.spec.get("interval_ms", self.default_interval)))

    def stop(self) -> None:
        self.timer.stop()

    def setup(self) -> None:
        raise NotImplementedError

    def refresh(self) -> None:
        raise NotImplementedError


class ClockWidget(TimerWidget):
    def setup(self) -> None:
        self.label = QLabel()
        self.label.setFont(self.font(self.spec.get("size", 48), bold=True))
        self.label.setAlignment(Qt.AlignCenter)
        self.body.addWidget(self.label)

    def refresh(self) -> None:
        fmt = self.spec.get("format", "HH:mm")
        if self.spec.get("seconds") and "ss" not in fmt:
            fmt += ":ss"
        self.label.setText(QDateTime.currentDateTime().toString(fmt))


class DateWidget(TimerWidget):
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
        self.bar.setStyleSheet(
            "QProgressBar { background: rgba(255,255,255,40); border: none; border-radius: 4px; }"
            f" QProgressBar::chunk {{ background: {owner.accent().name()}; border-radius: 4px; }}"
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

    def setup(self) -> None:
        head = QLabel(self.spec.get("title", "System"))
        head.setFont(self.font(12, bold=True))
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
    def build(self) -> None:
        label = QLabel()
        pix = QPixmap(str(Path(self.spec.get("path", "")).expanduser()))
        if pix.isNull():
            label.setText("Bild nicht gefunden")
        else:
            w = int(self.spec.get("width", 0))
            if w:
                pix = pix.scaledToWidth(w, Qt.SmoothTransformation)
            label.setPixmap(pix)
        self.body.addWidget(label)


REGISTRY = {
    "clock": ClockWidget,
    "date": DateWidget,
    "text": TextWidget,
    "system": SystemWidget,
    "disk": DiskWidget,
    "image": ImageWidget,
}
