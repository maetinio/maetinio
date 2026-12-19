"""Basisfenster für alle Widgets: randlos, transparent, verschiebbar, sperrbar."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QMouseEvent, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QGraphicsDropShadowEffect, QMenu, QToolButton, QVBoxLayout, QWidget

from .. import APP_NAME, geometry, style


def lock_icon(locked: bool, color: QColor, size: int = 32) -> QIcon:
    """Schloss-Symbol, selbst gezeichnet (keine Emoji-Schrift nötig)."""
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 32
    pen = QPen(color, 3.2 * s)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    # Bügel: geschlossen sitzt er mittig, offen ist er nach rechts oben geklappt
    shackle = QPainterPath()
    if locked:
        shackle.moveTo(10 * s, 15 * s)
        shackle.lineTo(10 * s, 11 * s)
        shackle.arcTo(QRectF(10 * s, 4 * s, 12 * s, 12 * s), 180, -180)
        shackle.lineTo(22 * s, 15 * s)
    else:
        shackle.moveTo(10 * s, 15 * s)
        shackle.lineTo(10 * s, 9 * s)
        shackle.arcTo(QRectF(10 * s, 2 * s, 12 * s, 12 * s), 180, -180)
        shackle.lineTo(22 * s, 10 * s)
    p.drawPath(shackle)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawRoundedRect(QRectF(6 * s, 14 * s, 20 * s, 15 * s), 4 * s, 4 * s)
    p.setBrush(QColor(style.BLACK))
    p.drawEllipse(QRectF(14.2 * s, 18.5 * s, 3.6 * s, 3.6 * s))
    p.end()
    return QIcon(pix)


class BaseWidget(QWidget):
    """Ein einzelnes Desktop-Widget in einem eigenen Top-Level-Fenster.

    * Kein Rahmen, keine Titelleiste (FramelessWindowHint)
    * Durchsichtiger Hintergrund (WA_TranslucentBackground)
    * Kein Eintrag in der Taskleiste (Qt.Tool)
    * Liegt unter normalen Fenstern (WindowStaysOnBottomHint), auf Wunsch oben
    * Verschiebbar mit der linken Maustaste; Schloss oben rechts sperrt das
    """

    #: Bild-Widgets ohne Karte ("ausgeschnitten") setzen das auf False
    has_card = True

    def __init__(self, spec: dict, theme: dict, *,
                 on_changed: Callable[["BaseWidget"], None],
                 app_menu: Callable[[QMenu], None]):
        super().__init__(None)
        self.spec = spec
        self.theme = theme
        self._on_changed = on_changed
        self._app_menu = app_menu
        self._drag_offset: QPoint | None = None
        self._press_pos: QPoint | None = None
        self._moved = False
        self.paused = False
        self.saving = False
        self.peeking = False

        flags = Qt.FramelessWindowHint | Qt.Tool
        flags |= Qt.WindowStaysOnTopHint if spec.get("layer") == "top" else Qt.WindowStaysOnBottomHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        from ..config import TYPE_NAMES
        kind_name = TYPE_NAMES.get(spec.get("type"), spec.get("type", "Widget"))
        self.setWindowTitle(f"{APP_NAME} – {kind_name}")
        self.setAccessibleName(f"{APP_NAME}-Widget {kind_name}")

        self.card = QFrame(self)
        self.card.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.card)
        self.body = QVBoxLayout(self.card)
        self.apply_card_style()

        self.setWindowOpacity(float(spec.get("opacity", 1.0)))
        self.build()

        # Schloss oben rechts: erscheint beim Überfahren mit der Maus
        self.lock_btn = QToolButton(self)
        self.lock_btn.setCursor(Qt.PointingHandCursor)
        self.lock_btn.setIconSize(QSize(16, 16))
        self.lock_btn.setFixedSize(26, 26)
        self.lock_btn.setStyleSheet(
            f"QToolButton {{ background: rgba(10,10,18,210); border: 1px solid {style.PURPLE};"
            " border-radius: 13px; padding: 0; }"
            f" QToolButton:hover {{ border-color: {style.YELLOW}; }}"
        )
        self.lock_btn.clicked.connect(self.toggle_lock)
        self.lock_btn.setAccessibleName("Position sperren oder entsperren")
        self._update_lock_button()
        self.lock_btn.hide()

        if not self.has_card and spec.get("shadow", True):
            # Freischwebende Widgets: Schatten sichert die Lesbarkeit auf hellen Hintergrundbildern
            shadow = QGraphicsDropShadowEffect(self.card)
            shadow.setBlurRadius(14)
            shadow.setOffset(0, 1)
            shadow.setColor(QColor(0, 0, 0, 200))
            self.card.setGraphicsEffect(shadow)

        self.adjustSize()
        self.place()

    def place(self) -> None:
        """An die gespeicherte Position, aber nie unerreichbar neben alle Bildschirme."""
        x, y = int(self.spec.get("x", 100)), int(self.spec.get("y", 100))
        screens = [s.availableGeometry() for s in QGuiApplication.screens()]
        rects = [(r.x(), r.y(), r.width(), r.height()) for r in screens]
        nx, ny = geometry.clamp_to_screens((x, y, self.width(), self.height()), rects)
        self.move(nx, ny)

    # --- von Unterklassen zu überschreiben -------------------------------
    def build(self) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        """Timer o. Ä. anhalten, bevor das Fenster geschlossen wird."""

    def clicked(self) -> None:
        """Einfacher Klick ohne Verschieben (z. B. Link öffnen)."""

    def on_pause(self, paused: bool) -> None:
        """Takt anhalten bzw. fortsetzen (Energie-Wächter)."""

    def on_saving(self, saving: bool) -> None:
        """Sparmodus im Akkubetrieb: seltener aktualisieren."""

    # --- vom Programm aufgerufen ----------------------------------------
    def set_paused(self, paused: bool) -> None:
        if paused != self.paused:
            self.paused = paused
            self.on_pause(paused)

    def set_saving(self, saving: bool) -> None:
        if saving != self.saving:
            self.saving = saving
            self.on_saving(saving)

    def set_peek(self, on: bool) -> None:
        """Kurz über alle Fenster holen und wieder zurück auf den Desktop."""
        if self.spec.get("layer") == "top" or on == self.peeking:
            return
        self.peeking = on
        pos = self.pos()
        self.setWindowFlag(Qt.WindowStaysOnBottomHint, not on)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
        self.move(pos)
        self.show()
        if on:
            self.raise_()

    # --- Aussehen ---------------------------------------------------------
    def opt(self, key: str, default=None):
        value = self.spec.get(key, self.theme.get(key, default))
        if key == "color" and "color" in self.spec and self.has_card and self.theme.get("_mode") == "light":
            # Eigene Textfarbe für dunkle Karten (z. B. Gelb) wäre auf der hellen Karte unlesbar:
            # unter 3:1 Kontrast gilt im hellen Modus die Standard-Textfarbe.
            card = style.over(style.parse_color(self.opt("background", style.WIDGET_THEME["background"])),
                              QColor("#FFFFFF"))
            if style.contrast_ratio(style.parse_color(value, style.TEXT), card) < 3.0:
                return self.theme.get("color", default)
        return value

    def apply_card_style(self) -> None:
        if self.has_card:
            bg = self.opt("background", style.WIDGET_THEME["background"])
            border = self.opt("border", "transparent")
            radius = int(self.opt("radius", 16))
            pad = int(self.spec.get("padding", 14))
            self.card.setStyleSheet(
                f"#card {{ background: {bg}; border: 1px solid {border}; border-radius: {radius}px; }}"
                f" QLabel {{ color: {self.opt('color', style.TEXT)}; background: transparent; }}"
            )
            self.body.setContentsMargins(pad, max(pad - 4, 4), pad, max(pad - 4, 4))
        else:
            self.card.setStyleSheet("#card { background: transparent; border: none; }"
                                    " QLabel { background: transparent; }")
            self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(4)

    def font(self, size: float, bold: bool = False) -> QFont:  # noqa: A003
        f = QFont(self.opt("font", "Segoe UI"))
        f.setPointSizeF(float(size))
        weight = self.spec.get("weight")
        if weight and not bold:
            from .extra import WEIGHTS
            f.setWeight(WEIGHTS.get(weight, QFont.Normal))
        else:
            f.setBold(bool(bold))
        return f

    def color(self, key: str, default: str) -> QColor:
        return style.parse_color(self.opt(key, default), default)

    def groove(self) -> str:
        """Farbe leerer Balken: auf hellen Karten dunkel getönt, sonst hell."""
        return "rgba(0,0,0,30)" if self.theme.get("_mode") == "light" else "rgba(255,255,255,35)"

    def accent(self) -> QColor:
        return self.color("accent", style.YELLOW)

    # --- Sperren ----------------------------------------------------------
    @property
    def locked(self) -> bool:
        return bool(self.spec.get("locked", False))

    def toggle_lock(self) -> None:
        self.spec["locked"] = not self.locked
        self._update_lock_button()
        self._on_changed(self)

    def _update_lock_button(self) -> None:
        col = QColor(style.YELLOW) if self.locked else QColor(style.TEXT)
        self.lock_btn.setIcon(lock_icon(self.locked, col))
        self.lock_btn.setToolTip("Gesperrt – klicken zum Entsperren" if self.locked
                                 else "Verschiebbar – klicken zum Sperren")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.lock_btn.move(self.width() - self.lock_btn.width() - 4, 4)
        self.lock_btn.raise_()

    def enterEvent(self, event) -> None:
        self.lock_btn.show()
        self.lock_btn.raise_()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.lock_btn.hide()
        super().leaveEvent(event)

    # --- Maus: verschieben, klicken, Kontextmenü --------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._moved = False
            if not self.locked:
                self._drag_offset = self._press_pos - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._press_pos is None or not event.buttons() & Qt.LeftButton:
            return
        pos = event.globalPosition().toPoint()
        if (pos - self._press_pos).manhattanLength() > 4:
            self._moved = True
        if self._drag_offset is not None and self._moved:
            self.move(pos - self._drag_offset)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.LeftButton or self._press_pos is None:
            return
        moved = self._moved
        self._press_pos = None
        self._drag_offset = None
        if moved and not self.locked:
            self.spec["x"], self.spec["y"] = self.x(), self.y()
            self._on_changed(self)
        elif not moved:
            self.clicked()

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(style.MENU_QSS)
        act = menu.addAction("Entsperren" if self.locked else "Position sperren")
        act.triggered.connect(self.toggle_lock)
        hide = menu.addAction("Vom Desktop nehmen")
        hide.triggered.connect(self._disable)
        menu.addSeparator()
        self._app_menu(menu)
        menu.exec(event.globalPos())

    def _disable(self) -> None:
        self.spec["enabled"] = False
        self._on_changed(self, rebuild=True)
