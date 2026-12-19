"""Kalender-Popup für Uhr, Datum und Großer Tag (seit 1.5).

Ein Klick auf das Widget (ohne Verschieben) öffnet einen Monatskalender
neben dem Widget; ein Klick daneben oder Esc schließt ihn. Grundlage ist
QCalendarWidget aus Qt: https://doc.qt.io/qt-6/qcalendarwidget.html
"""
from __future__ import annotations

from PySide6.QtCore import QDate, QLocale, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPixmap, QPolygonF, QTextCharFormat
from PySide6.QtWidgets import QCalendarWidget, QFrame, QLabel, QToolButton, QVBoxLayout

from .. import style


def popup_position(anchor: QRect, size: tuple[int, int], screen: QRect, gap: int = 8) -> QPoint:
    """Unter dem Widget, sonst darüber; immer ganz auf dem Bildschirm."""
    w, h = size
    x = anchor.left()
    y = anchor.top() + anchor.height() + gap
    if y + h > screen.top() + screen.height():
        y = anchor.top() - gap - h
    x = max(screen.left(), min(x, screen.right() - w + 1))
    y = max(screen.top(), min(y, screen.bottom() - h + 1))
    return QPoint(x, y)


def _arrow(kind: str, color: QColor, size: int = 16) -> QIcon:
    """Pfeil für die Monatsnavigation in der Textfarbe (die Qt-Pfeile sind auf dunklem Grund unsichtbar)."""
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    pts = [QPointF(11, 3), QPointF(4, 8), QPointF(11, 13)] if kind == "left" else \
        [QPointF(5, 3), QPointF(12, 8), QPointF(5, 13)]
    p.drawPolygon(QPolygonF(pts))
    p.end()
    return QIcon(pix)


class CalendarPopup(QFrame):
    """Monatskalender als Popup; heute ist hervorgehoben, Wochen beginnen am Montag."""

    def __init__(self, owner):
        super().__init__(None, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setObjectName("calendarPopup")
        accent = owner.color("accent", style.YELLOW).name()
        # Textfarbe aus dem Design, nicht die eigene Farbe des Widgets (bei der Uhr oft Gelb)
        text = owner.theme.get("color", style.TEXT)
        bg = style.parse_color(owner.opt("background", style.WIDGET_THEME["background"]))
        bg.setAlpha(255)  # ein Popup ist kein Desktop-Widget: deckend, damit es lesbar bleibt
        light = style.relative_luminance(bg) > 0.5
        muted = "#5A5A78" if light else style.MUTED
        hover = "rgba(0,0,0,25)" if light else "rgba(255,255,255,30)"
        self.setStyleSheet(
            f"#calendarPopup {{ background: {bg.name()}; border: 1px solid {style.PURPLE}; border-radius: 12px; }}"
            f" QLabel {{ color: {accent}; background: transparent; }}"
            f" #qt_calendar_navigationbar {{ background: {bg.name()}; }}"
            f" QCalendarWidget QAbstractItemView {{ background: {bg.name()}; color: {text};"
            f" selection-background-color: {style.BLUE}; selection-color: white; outline: none; border: none; }}"
            f" QCalendarWidget QAbstractItemView:disabled {{ color: {muted}; }}"
            f" QCalendarWidget QToolButton {{ color: {text}; background: transparent; border: none;"
            f" padding: 4px 8px; font-weight: 700; }}"
            f" QCalendarWidget QToolButton:hover {{ background: {hover}; border-radius: 6px; }}"
            f" QCalendarWidget QToolButton::menu-indicator {{ image: none; }}"
            f" QCalendarWidget QSpinBox {{ color: {text}; background: {bg.name()}; border: none; }}"
            f" QCalendarWidget QMenu {{ background: {bg.name()}; color: {text}; }}"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(4)
        locale = QLocale(owner.spec.get("locale", "de_DE"))
        today = QDate.currentDate()
        head = QLabel(locale.toString(today, "dddd, d. MMMM yyyy"))
        head.setFont(owner.font(10, bold=True))
        lay.addWidget(head)
        self.calendar = QCalendarWidget()
        self.calendar.setLocale(locale)
        self.calendar.setFirstDayOfWeek(Qt.Monday)
        self.calendar.setGridVisible(False)
        self.calendar.setVerticalHeaderFormat(QCalendarWidget.ISOWeekNumbers)
        self.calendar.setHorizontalHeaderFormat(QCalendarWidget.ShortDayNames)
        self.calendar.setSelectedDate(today)
        header = QTextCharFormat()
        header.setForeground(QColor(muted))
        header.setBackground(bg)
        self.calendar.setHeaderTextFormat(header)
        for day in (Qt.Monday, Qt.Tuesday, Qt.Wednesday, Qt.Thursday, Qt.Friday):
            normal = QTextCharFormat()
            normal.setForeground(QColor(text))
            self.calendar.setWeekdayTextFormat(day, normal)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(style.BLACK))
        fmt.setBackground(QColor(accent))
        fmt.setFontWeight(700)
        self.calendar.setDateTextFormat(today, fmt)
        weekend = QTextCharFormat()
        weekend.setForeground(QColor("#6B2FE0") if light else QColor(style.PURPLE).lighter(140))
        for day in (Qt.Saturday, Qt.Sunday):
            self.calendar.setWeekdayTextFormat(day, weekend)
        for name, kind in (("qt_calendar_prevmonth", "left"), ("qt_calendar_nextmonth", "right")):
            btn = self.calendar.findChild(QToolButton, name)
            if btn is not None:
                btn.setIcon(_arrow(kind, QColor(text)))
                btn.setAccessibleName("Vorheriger Monat" if kind == "left" else "Nächster Monat")
        self.calendar.setMinimumSize(300, 220)
        lay.addWidget(self.calendar)
        self.setAccessibleName("Kalender")

    def show_near(self, anchor: QRect) -> None:
        self.adjustSize()
        screen = QGuiApplication.screenAt(anchor.center()) or QGuiApplication.primaryScreen()
        self.move(popup_position(anchor, (self.width(), self.height()), screen.availableGeometry()))
        self.show()
        self.raise_()
        self.activateWindow()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)


def toggle_calendar(owner) -> CalendarPopup | None:
    """Öffnet den Kalender neben dem Widget oder schließt einen offenen."""
    current = getattr(owner, "_calendar", None)
    try:
        if current is not None and current.isVisible():
            current.close()
            owner._calendar = None
            return None
    except RuntimeError:  # bereits von Qt gelöscht
        pass
    popup = CalendarPopup(owner)
    popup.show_near(owner.frameGeometry())
    owner._calendar = popup
    return popup
