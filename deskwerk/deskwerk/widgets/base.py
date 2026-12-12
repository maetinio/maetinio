"""Basisfenster für alle Widgets: randlos, transparent, verschiebbar."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QColor, QFont, QMouseEvent
from PySide6.QtWidgets import QFrame, QMenu, QVBoxLayout, QWidget


class BaseWidget(QWidget):
    """Ein einzelnes Desktop-Widget in einem eigenen Top-Level-Fenster.

    * Kein Rahmen, keine Titelleiste (FramelessWindowHint)
    * Durchsichtiger Hintergrund (WA_TranslucentBackground); sichtbar ist nur
      die abgerundete "Karte" im Inneren
    * Kein Eintrag in der Taskleiste (Qt.Tool)
    * Liegt unter normalen Fenstern (WindowStaysOnBottomHint)
    * Mit gedrückter linker Maustaste verschiebbar; die neue Position wird
      über on_moved zurück in die Konfiguration geschrieben
    """

    def __init__(self, spec: dict, theme: dict, *,
                 on_moved: Callable[["BaseWidget"], None],
                 app_menu: Callable[[QMenu], None]):
        super().__init__(None)
        self.spec = spec
        self.theme = theme
        self._on_moved = on_moved
        self._app_menu = app_menu
        self._drag_offset: QPoint | None = None

        flags = Qt.FramelessWindowHint | Qt.Tool
        if spec.get("layer", "bottom") == "top":
            flags |= Qt.WindowStaysOnTopHint
        else:
            flags |= Qt.WindowStaysOnBottomHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(f"Deskwerk – {spec.get('type', 'widget')}")

        self.card = QFrame(self)
        self.card.setObjectName("card")
        bg = spec.get("background", theme["background"])
        radius = int(spec.get("radius", theme["radius"]))
        self.card.setStyleSheet(
            f"#card {{ background: {bg}; border-radius: {radius}px; }}"
            f" QLabel {{ color: {spec.get('color', theme['color'])}; background: transparent; }}"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.card)
        self.body = QVBoxLayout(self.card)
        pad = int(spec.get("padding", 14))
        self.body.setContentsMargins(pad, pad - 4, pad, pad - 4)
        self.body.setSpacing(4)

        self.setWindowOpacity(float(spec.get("opacity", 1.0)))
        self.build()
        self.adjustSize()
        self.move(int(spec.get("x", 100)), int(spec.get("y", 100)))

    # --- von Unterklassen zu überschreiben -------------------------------
    def build(self) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        """Timer o. Ä. anhalten, bevor das Fenster geschlossen wird."""

    # --- Hilfen -----------------------------------------------------------
    def font(self, size: float, bold: bool = False) -> QFont:  # noqa: A003
        f = QFont(self.spec.get("font", self.theme["font"]))
        f.setPointSizeF(float(size))
        f.setBold(bold)
        return f

    def accent(self) -> QColor:
        return QColor(self.spec.get("accent", self.theme["accent"]))

    @property
    def locked(self) -> bool:
        return bool(self.spec.get("locked", False))

    # --- Maus: verschieben und Kontextmenü --------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton and not self.locked:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton and self._drag_offset is not None:
            self._drag_offset = None
            self.spec["x"], self.spec["y"] = self.x(), self.y()
            self._on_moved(self)

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        lock = QAction("Position sperren", menu, checkable=True)
        lock.setChecked(self.locked)
        lock.toggled.connect(self._set_locked)
        menu.addAction(lock)
        menu.addSeparator()
        self._app_menu(menu)
        menu.exec(event.globalPos())

    def _set_locked(self, value: bool) -> None:
        self.spec["locked"] = value
        self._on_moved(self)
