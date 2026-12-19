"""Widgets "Großer Tag" und "Musik"."""
from __future__ import annotations

import time

from PySide6.QtCore import QDateTime, QLocale, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPixmap, QPolygonF
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from .. import style
from .base import BaseWidget
from .basic import CalendarClickMixin

WEIGHTS = {"thin": QFont.Thin, "extralight": QFont.ExtraLight, "light": QFont.Light,
           "regular": QFont.Normal, "bold": QFont.Bold}


def styled_font(owner: BaseWidget, size: float, weight: str = "regular",
                spacing: float = 0.0, family: str | None = None) -> QFont:
    f = QFont(family or owner.opt("font", "Montserrat"))
    f.setPixelSize(max(1, int(size)))
    f.setWeight(WEIGHTS.get(weight, QFont.Normal))
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


class DayWidget(CalendarClickMixin, BaseWidget):
    """Großer Wochentag mit weitem Zeichenabstand, darunter Datum und Uhrzeit."""

    def __init__(self, spec: dict, theme: dict, **kw):
        self.has_card = not spec.get("cutout", True)
        super().__init__(spec, theme, **kw)

    def build(self) -> None:
        self.locale = QLocale(self.spec.get("locale", "de_DE"))
        size = float(self.spec.get("size", 64))
        family = self.opt("font", "Lexend Zetta")
        weight = self.spec.get("weight", "extralight")
        color = self.opt("color", style.TEXT)
        self.day = QLabel()
        self.day.setFont(styled_font(self, size, weight, size * float(self.spec.get("spacing", 0.45)), family))
        self.date = QLabel()
        self.date.setFont(styled_font(self, size * 0.2, "regular", size * 0.06,
                                      self.spec.get("small_font", "Montserrat")))
        self.clock = QLabel()
        self.clock.setFont(styled_font(self, size * 0.2, "regular", size * 0.05,
                                       self.spec.get("small_font", "Montserrat")))
        for lab in (self.day, self.date, self.clock):
            lab.setAlignment(Qt.AlignCenter)
            lab.setStyleSheet(f"color: {color}; background: transparent;")
        self.date.setStyleSheet(f"color: {self.spec.get('date_color', color)}; background: transparent;")
        self.clock.setStyleSheet(f"color: {self.spec.get('time_color', self.opt('accent', style.YELLOW))};"
                                 " background: transparent;")
        self.body.setSpacing(int(size * 0.12))
        self.body.addWidget(self.day)
        if self.spec.get("show_date", True):
            self.body.addWidget(self.date)
        if self.spec.get("show_time", True):
            self.body.addWidget(self.clock)
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)

    def refresh(self) -> None:
        now = QDateTime.currentDateTime()
        day = self.locale.toString(now, "dddd").upper()
        if self.spec.get("lambda_a", True):
            day = day.replace("A", "Λ")  # A ohne Querstrich, wie auf vielen Desktop-Setups
        self.day.setText(day)
        self.date.setText(self.locale.toString(now, self.spec.get("date_format", "d. MMMM, yyyy")).upper())
        t = now.toString(self.spec.get("time_format", "HH:mm"))
        self.clock.setText(f"—  {t}  —" if self.spec.get("time_dashes", True) else t)
        texts = (self.day.text(), self.date.text(), self.clock.text())
        if texts != getattr(self, "_last_texts", None):  # Layout nur neu, wenn sich etwas ändert
            self._last_texts = texts
            self.adjustSize()

    def stop(self) -> None:
        self.timer.stop()

    def on_pause(self, paused: bool) -> None:
        if paused:
            self.timer.stop()
        else:
            self.refresh()
            self.timer.start(1000)


def _icon(kind: str, color: QColor, size: int = 40) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    s = size / 40
    if kind == "play":
        p.drawPolygon(QPolygonF([QPointF(13 * s, 9 * s), QPointF(31 * s, 20 * s), QPointF(13 * s, 31 * s)]))
    elif kind == "pause":
        p.drawRoundedRect(QRectF(12 * s, 9 * s, 6 * s, 22 * s), 2 * s, 2 * s)
        p.drawRoundedRect(QRectF(22 * s, 9 * s, 6 * s, 22 * s), 2 * s, 2 * s)
    else:
        flip = kind == "previous"

        def x(v: float) -> float:
            return (40 - v) * s if flip else v * s
        p.drawPolygon(QPolygonF([QPointF(x(9), 11 * s), QPointF(x(22), 20 * s), QPointF(x(9), 29 * s)]))
        p.drawPolygon(QPolygonF([QPointF(x(19), 11 * s), QPointF(x(32), 20 * s), QPointF(x(19), 29 * s)]))
        p.drawRoundedRect(QRectF(min(x(31), x(34)), 11 * s, 3 * s, 18 * s), 1, 1)
    p.end()
    return QIcon(pix)


class MediaWidget(BaseWidget):
    """Zeigt und steuert die laufende Wiedergabe (Windows-Mediensteuerung)."""

    def build(self) -> None:
        from ..media import MediaBackend
        self.backend = MediaBackend.instance()
        cover_size = int(self.spec.get("cover", 64))
        width = int(self.spec.get("width", 300))
        self.text_color = self.opt("color", style.TEXT)

        top = QHBoxLayout()
        top.setSpacing(12)
        self.cover = QLabel()
        self.cover.setFixedSize(cover_size, cover_size)
        top.addWidget(self.cover)
        info = QVBoxLayout()
        info.setSpacing(2)
        self.title = QLabel()
        self.title.setFont(self.font(self.spec.get("size", 11), bold=True))
        self.artist = QLabel()
        self.artist.setFont(self.font(float(self.spec.get("size", 11)) - 1.5))
        self.artist.setStyleSheet(f"color: {self.opt('accent', style.YELLOW)};")
        info.addStretch(1)
        info.addWidget(self.title)
        info.addWidget(self.artist)
        info.addStretch(1)
        top.addLayout(info, 1)
        self.body.addLayout(top)

        self.bar = SeekBar(self.color("accent2", style.BLUE), self.color("accent3", style.PURPLE),
                           self.color("accent", style.YELLOW), self._seek, style.parse_color(self.groove()))
        self.body.addWidget(self.bar)
        times = QHBoxLayout()
        self.pos_label = QLabel("0:00")
        self.len_label = QLabel("0:00")
        for lab in (self.pos_label, self.len_label):
            lab.setFont(self.font(8))
            lab.setStyleSheet(f"color: {'#5A5A78' if self.theme.get('_mode') == 'light' else style.MUTED};")
        times.addWidget(self.pos_label)
        times.addStretch(1)
        times.addWidget(self.len_label)
        self.body.addLayout(times)

        controls = QHBoxLayout()
        controls.setSpacing(14)
        controls.addStretch(1)
        icon_col = QColor(self.text_color)
        self.btn_prev = self._button(_icon("previous", icon_col), "Zurück", lambda: self.backend.command("previous"))
        self.btn_play = self._button(_icon("play", QColor(style.BLACK)), "Play/Pause",
                                     lambda: self.backend.command("toggle"), primary=True)
        self.btn_next = self._button(_icon("next", icon_col), "Weiter", lambda: self.backend.command("next"))
        for btn in (self.btn_prev, self.btn_play, self.btn_next):
            controls.addWidget(btn)
        controls.addStretch(1)
        self.body.addLayout(controls)

        self.card.setFixedWidth(width)
        self._title_width = width - cover_size - 12 - 2 * int(self.spec.get("padding", 14))
        self.state: dict = {}
        self.backend.updated.connect(self.on_state)
        self.on_state(self.backend.state)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self._update_progress)
        self.tick.start(500)

    def _seek(self, fraction: float) -> None:
        dur = float(self.state.get("duration") or 0)
        if dur and self.state.get("can_seek"):
            target = fraction * dur
            self.backend.command("seek", target)
            # sofort anzeigen; die nächste Abfrage bestätigt die echte Position
            self.state = dict(self.state, position=target, updated=time.time())
            self._update_progress()

    def _button(self, icon: QIcon, tip: str, slot, primary: bool = False) -> QToolButton:
        b = QToolButton()
        b.setIcon(icon)
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.setCursor(Qt.PointingHandCursor)
        size = 38 if primary else 30
        b.setFixedSize(size, size)
        b.setIconSize(QSize(size - 12, size - 12) if primary else QSize(22, 22))
        bg = style.YELLOW if primary else "transparent"
        b.setStyleSheet(f"QToolButton {{ background: {bg}; border: none; border-radius: {size // 2}px; }}"
                        f" QToolButton:hover {{ background: {'#FFE07A' if primary else 'rgba(255,255,255,30)'}; }}")
        b.clicked.connect(slot)
        return b

    def _elide(self, label: QLabel, text: str) -> None:
        label.setText(label.fontMetrics().elidedText(text, Qt.ElideRight, self._title_width))
        label.setToolTip(text)

    def on_state(self, state: dict) -> None:
        self.state = state
        if not state.get("available"):
            self._elide(self.title, "Musik-Player")
            self._elide(self.artist, "Nur unter Windows verfügbar" if state.get("error") == "nur unter Windows"
                        else "Mediensteuerung nicht verfügbar")
        elif not state.get("active"):
            self._elide(self.title, "Keine Wiedergabe")
            self._elide(self.artist, "Starte Musik in Spotify, im Browser …")
        else:
            self._elide(self.title, state.get("title") or "Unbekannter Titel")
            self._elide(self.artist, state.get("artist") or state.get("app", ""))
        self.btn_play.setIcon(_icon("pause" if state.get("playing") else "play", QColor(style.BLACK)))
        self.bar.set_seekable(bool(state.get("active") and state.get("can_seek") and state.get("duration")))
        self._set_cover(state.get("thumbnail") or b"")
        self._update_progress()

    def _set_cover(self, data: bytes) -> None:
        size = self.cover.width()
        out = QPixmap(size, size)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, size, size), 10, 10)
        p.setClipPath(path)
        src = QPixmap()
        if data and src.loadFromData(data):
            src = src.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.drawPixmap((size - src.width()) // 2, (size - src.height()) // 2, src)
        else:
            from PySide6.QtGui import QLinearGradient
            g = QLinearGradient(0, 0, size, size)
            g.setColorAt(0, QColor(style.BLUE))
            g.setColorAt(1, QColor(style.PURPLE))
            p.fillRect(out.rect(), g)
            p.setPen(QColor(style.YELLOW))
            f = QFont("Montserrat")
            f.setPixelSize(int(size * 0.45))
            f.setBold(True)
            p.setFont(f)
            p.drawText(out.rect(), Qt.AlignCenter, "♪")
        p.end()
        self.cover.setPixmap(out)

    def _update_progress(self) -> None:
        s = self.state
        dur = float(s.get("duration") or 0)
        pos = float(s.get("position") or 0)
        if s.get("playing") and s.get("updated"):
            pos += max(0.0, time.time() - float(s["updated"]))
        pos = min(pos, dur) if dur else 0.0
        self.bar.setValue(int(pos / dur * 1000) if dur else 0)
        self.pos_label.setText(_fmt(pos))
        self.len_label.setText(_fmt(dur))

    def on_pause(self, paused: bool) -> None:
        if paused:
            self.tick.stop()
        else:
            self.tick.start(2000 if self.saving else 500)
            self._update_progress()

    def on_saving(self, saving: bool) -> None:
        if not self.paused:
            self.tick.start(2000 if saving else 500)

    def stop(self) -> None:
        self.tick.stop()
        try:
            self.backend.updated.disconnect(self.on_state)
        except (RuntimeError, TypeError):
            pass


class SeekBar(QWidget):
    """Fortschrittsbalken; erlaubt der Player Spulen, setzt ein Klick oder Ziehen die Position."""

    def __init__(self, c1: QColor, c2: QColor, handle: QColor, on_seek, groove: QColor | None = None):
        super().__init__()
        self.groove = QColor(groove) if groove is not None else QColor(255, 255, 255, 35)
        self.c1, self.c2, self.handle = QColor(c1), QColor(c2), QColor(handle)
        self.on_seek = on_seek
        self.value = 0          # 0 bis 1000
        self.seekable = False
        self.dragging = False
        self.hover = False
        self.setFixedHeight(14)
        self.setMouseTracking(True)
        self.setAccessibleName("Fortschritt")

    def setValue(self, value: int) -> None:  # noqa: N802 (wie QProgressBar)
        if not self.dragging:
            self.value = max(0, min(1000, int(value)))
            self.update()

    def set_seekable(self, on: bool) -> None:
        self.seekable = on
        self.setCursor(Qt.PointingHandCursor if on else Qt.ArrowCursor)
        self.setToolTip("Klicken oder ziehen zum Spulen" if on
                        else "Dieser Player erlaubt kein Spulen")

    def fraction_at(self, x: float) -> float:
        return max(0.0, min(1.0, x / max(1, self.width())))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = 6 if (self.hover or self.dragging) and self.seekable else 4
        y = (self.height() - h) / 2
        p.setPen(Qt.NoPen)
        p.setBrush(self.groove)
        p.drawRoundedRect(QRectF(0, y, self.width(), h), h / 2, h / 2)
        done = self.width() * self.value / 1000
        if done > 0:
            from PySide6.QtGui import QLinearGradient
            g = QLinearGradient(0, 0, self.width(), 0)
            g.setColorAt(0, self.c1)
            g.setColorAt(1, self.c2)
            p.setBrush(g)
            p.drawRoundedRect(QRectF(0, y, done, h), h / 2, h / 2)
        if self.seekable and (self.hover or self.dragging):
            p.setBrush(self.handle)
            p.drawEllipse(QPointF(max(5.0, min(self.width() - 5.0, done)), self.height() / 2), 5, 5)
        p.end()

    def enterEvent(self, event) -> None:
        self.hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if self.seekable and event.button() == Qt.LeftButton:
            self.dragging = True
            self.value = int(self.fraction_at(event.position().x()) * 1000)
            self.update()
            event.accept()
        else:
            event.ignore()  # dann verschiebt das Widget sich wie gewohnt

    def mouseMoveEvent(self, event) -> None:
        if self.dragging:
            self.value = int(self.fraction_at(event.position().x()) * 1000)
            self.update()
            event.accept()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event) -> None:
        if self.dragging and event.button() == Qt.LeftButton:
            self.dragging = False
            self.on_seek(self.fraction_at(event.position().x()))
            event.accept()
        else:
            event.ignore()


def _fmt(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"
