"""Widgets "Netzwerk" und "Akku" (seit 1.5).

Beide lesen ihre Werte über psutil (https://psutil.readthedocs.io/):
`net_io_counters` liefert die seit dem Systemstart gesendeten und empfangenen
Bytes, `sensors_battery` Ladestand, Netzteil und Restlaufzeit.
"""
from __future__ import annotations

import time
from collections import deque

import psutil
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from .. import style
from .basic import TimerWidget, _Meter


# --- reine Hilfsfunktionen (ohne Qt, getestet) ----------------------------
def format_rate(bytes_per_second: float) -> str:
    """1536 -> "1,5 KB/s" (Basis 1024, deutsche Schreibweise)."""
    value = max(0.0, float(bytes_per_second))
    for unit in ("B/s", "KB/s", "MB/s", "GB/s"):
        if value < 1024 or unit == "GB/s":
            text = f"{value:.0f}" if unit == "B/s" or value >= 100 else f"{value:.1f}"
            return f"{text.replace('.', ',')} {unit}"
        value /= 1024
    return ""  # nicht erreichbar


def rates(prev: tuple[int, int], cur: tuple[int, int], seconds: float) -> tuple[float, float]:
    """(gesendet, empfangen) in Bytes pro Sekunde aus zwei Zählerständen.

    Zähler können nach dem Ruhezustand oder beim Wechsel der Netzwerkkarte
    zurückspringen; dann gilt 0 statt eines negativen Werts.
    """
    if seconds <= 0:
        return 0.0, 0.0
    sent = max(0, cur[0] - prev[0]) / seconds
    recv = max(0, cur[1] - prev[1]) / seconds
    return sent, recv


def counters(interface: str = "") -> tuple[int, int] | None:
    """Gesendete und empfangene Bytes; leer = alle Netzwerkkarten zusammen."""
    try:
        if interface:
            nic = psutil.net_io_counters(pernic=True).get(interface)
        else:
            nic = psutil.net_io_counters()
    except Exception:
        return None
    if nic is None:
        return None
    return int(nic.bytes_sent), int(nic.bytes_recv)


def format_duration(seconds: int) -> str:
    """5400 -> "1 Std. 30 Min."; unter einer Stunde nur Minuten."""
    minutes = max(0, int(seconds)) // 60
    hours, minutes = divmod(minutes, 60)
    return f"{hours} Std. {minutes} Min." if hours else f"{minutes} Min."


def battery_text(batt) -> tuple[float, str]:
    """(Prozent, Text) für die Anzeige; batt ist das Ergebnis von psutil.sensors_battery()."""
    if batt is None:
        return 0.0, "kein Akku gefunden"
    percent = float(batt.percent)
    secs = batt.secsleft
    if batt.power_plugged:
        state = "voll" if percent >= 99.5 else "lädt"
    elif secs in (None, psutil.POWER_TIME_UNKNOWN, psutil.POWER_TIME_UNLIMITED) or secs < 0:
        state = "Akkubetrieb"
    else:
        state = f"noch {format_duration(secs)}"
    return percent, f"{percent:.0f} % · {state}"


# --- Widgets ---------------------------------------------------------------
class _Sparkline(QWidget):
    """Kleiner Verlauf der letzten Messwerte: Empfangen als Fläche, Senden als Linie."""

    def __init__(self, owner, width: int, height: int = 34):
        super().__init__()
        self.setFixedSize(width, height)
        self.down: deque[float] = deque(maxlen=60)
        self.up: deque[float] = deque(maxlen=60)
        self.c_down = owner.color("accent2", style.BLUE)
        self.c_up = owner.color("accent", style.YELLOW)
        self.c_end = owner.color("accent3", style.PURPLE)
        self.c_bg = style.parse_color(owner.groove())
        self.c_bg.setAlpha(self.c_bg.alpha() // 2)

    def add(self, up: float, down: float) -> None:
        self.up.append(up)
        self.down.append(down)
        self.update()

    def _path(self, values, top: float) -> QPainterPath:
        w, h = self.width(), self.height() - 2
        n = self.down.maxlen - 1
        path = QPainterPath()
        start = n - len(values) + 1
        for i, v in enumerate(values):
            x = (start + i) / n * w
            y = h - (v / top) * (h - 2) + 1
            path.lineTo(x, y) if i else path.moveTo(x, y)
        return path

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), self.c_bg)
        top = max([1024.0, *self.down, *self.up])
        if len(self.down) >= 2:
            area = self._path(list(self.down), top)
            first_x = (self.down.maxlen - len(self.down)) / (self.down.maxlen - 1) * self.width()
            area.lineTo(self.width(), self.height())
            area.lineTo(first_x, self.height())
            area.closeSubpath()
            g = QLinearGradient(0, 0, self.width(), 0)
            a, b = QColor(self.c_down), QColor(self.c_end)
            a.setAlpha(150)
            b.setAlpha(150)
            g.setColorAt(0, a)
            g.setColorAt(1, b)
            p.fillPath(area, g)
        if len(self.up) >= 2:
            p.setPen(QPen(self.c_up, 1.6))
            p.drawPath(self._path(list(self.up), top))
        p.end()


class NetworkWidget(TimerWidget):
    """Aktuelle Up- und Download-Rate, darunter der Verlauf der letzten Minute."""
    saving_factor = 4

    def setup(self) -> None:
        head = QLabel(self.spec.get("title", "Netzwerk"))
        head.setFont(self.font(12, bold=True))
        head.setStyleSheet(f"color: {self.accent().name()};")
        self.body.addWidget(head)
        row = QHBoxLayout()
        row.setSpacing(16)
        self.down_label = QLabel()
        self.up_label = QLabel()
        for lab in (self.down_label, self.up_label):
            lab.setFont(self.font(10))
            lab.setMinimumWidth(110)
            row.addWidget(lab)
        row.addStretch(1)
        self.body.addLayout(row)
        self.graph = None
        if self.spec.get("graph", True):
            self.graph = _Sparkline(self, int(self.spec.get("bar_width", 160)) + 110)
            self.body.addWidget(self.graph)
        self.interface = str(self.spec.get("interface", "") or "")
        self._prev = counters(self.interface)
        self._prev_t = time.monotonic()
        self.last = (0.0, 0.0)

    def refresh(self) -> None:
        cur = counters(self.interface)
        now = time.monotonic()
        if cur is None:
            self.down_label.setText("↓ –")
            self.up_label.setText("nicht gefunden" if self.interface else "↑ –")
            return
        if self._prev is not None:
            self.last = rates(self._prev, cur, now - self._prev_t)
        self._prev, self._prev_t = cur, now
        up, down = self.last
        self.down_label.setText(f"↓ {format_rate(down)}")
        self.up_label.setText(f"↑ {format_rate(up)}")
        if self.graph is not None:
            self.graph.add(up, down)

    def on_pause(self, paused: bool) -> None:
        if not paused:  # nach der Pause neu ansetzen, sonst zeigt die erste Rate den Mittelwert der Pause
            self._prev = counters(self.interface)
            self._prev_t = time.monotonic()
        super().on_pause(paused)


class BatteryWidget(TimerWidget):
    """Ladestand mit Balken, Netzteil-Zustand und Restlaufzeit."""
    default_interval = 15_000
    saving_factor = 2

    def setup(self) -> None:
        head = QLabel(self.spec.get("title", "Akku"))
        head.setFont(self.font(12, bold=True))
        head.setStyleSheet(f"color: {self.accent().name()};")
        self.body.addWidget(head)
        self.meter = _Meter(self, "")
        self.meter.title.hide()
        self.meter.value.setMinimumWidth(150)
        self.body.addWidget(self.meter)

    def refresh(self) -> None:
        try:
            batt = psutil.sensors_battery()
        except Exception:
            batt = None
        percent, text = battery_text(batt)
        self.meter.set(percent, text)


__all__ = ["NetworkWidget", "BatteryWidget", "format_rate", "rates", "battery_text", "format_duration"]
