"""Farbschema Blau, Gelb, Lila, Schwarz und Hilfsfunktionen für Farben."""
from __future__ import annotations

import re

from PySide6.QtGui import QColor

BLACK = "#0A0A12"
PANEL = "#13131F"
PANEL2 = "#1B1B2B"
BLUE = "#2F7BFF"
YELLOW = "#FFD23F"
PURPLE = "#9B5CFF"
TEXT = "#F4F4FA"
MUTED = "#9A9AB8"

WIDGET_THEME = {
    "font": "Montserrat",
    "color": TEXT,
    "accent": YELLOW,
    "accent2": BLUE,
    "accent3": PURPLE,
    "background": "rgba(10, 10, 18, 215)",  # 215 statt 185: Texte erreichen WCAG AA auch auf weißem Hintergrundbild
    "border": "rgba(155, 92, 255, 150)",
    "radius": 16,
}


def parse_color(value: str | None, fallback: str = TEXT) -> QColor:
    """Versteht #RGB, #RRGGBB, #AARRGGBB, Farbnamen und rgba(r, g, b, a)."""
    if not value:
        return QColor(fallback)
    m = re.fullmatch(r"\s*rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)\s*", value)
    if m:
        r, g, b = (int(m.group(i)) for i in (1, 2, 3))
        a = m.group(4)
        alpha = 255 if a is None else (int(float(a) * 255) if "." in a and float(a) <= 1 else int(float(a)))
        return QColor(r, g, b, max(0, min(255, alpha)))
    c = QColor(value)
    return c if c.isValid() else QColor(fallback)


def relative_luminance(c: QColor) -> float:
    """Relative Leuchtdichte nach WCAG 2.2 (sRGB)."""
    def lin(v: int) -> float:
        v = v / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c.red()) + 0.7152 * lin(c.green()) + 0.0722 * lin(c.blue())


def contrast_ratio(a: QColor, b: QColor) -> float:
    """Kontrastverhältnis nach WCAG 2.2, 1 bis 21."""
    la, lb = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def over(top: QColor, bottom: QColor) -> QColor:
    """Halbtransparente Farbe auf einen deckenden Untergrund rechnen."""
    a = top.alpha() / 255
    return QColor(round(top.red() * a + bottom.red() * (1 - a)),
                  round(top.green() * a + bottom.green() * (1 - a)),
                  round(top.blue() * a + bottom.blue() * (1 - a)))


def css(c: QColor) -> str:
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha()})"


SETTINGS_QSS = f"""
QWidget {{ color: {TEXT}; font-family: "Montserrat"; font-size: 10pt; }}
QWidget#settingsRoot, QTabWidget > QWidget, QTabWidget QStackedWidget > QWidget {{ background: {BLACK}; }}
QLabel, QCheckBox, QWidget#row, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QToolTip {{ background: {PANEL2}; color: {TEXT}; border: 1px solid {PURPLE}; padding: 4px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #2E2E4A; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QLabel#title {{ font-family: "Orbitron"; font-size: 20pt; font-weight: 700; color: {YELLOW}; letter-spacing: 3px; }}
QLabel#subtitle {{ color: {MUTED}; }}
QLabel#section {{ font-family: "Orbitron"; font-size: 10pt; font-weight: 700; color: {PURPLE}; letter-spacing: 1px; padding-top: 6px; }}
QFrame#stripe {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {BLUE}, stop:0.5 {PURPLE}, stop:1 {YELLOW}); }}
QFrame#panel {{ background: {PANEL}; border: 1px solid #262640; border-radius: 14px; }}
QListWidget {{ background: {PANEL}; border: 1px solid #262640; border-radius: 14px; padding: 6px; outline: none; }}
QListWidget::item {{ padding: 9px 8px; border-radius: 10px; margin: 2px 0; }}
QListWidget::item:hover {{ background: {PANEL2}; }}
QListWidget::item:selected {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {BLUE}, stop:1 {PURPLE}); color: white; }}
QListWidget::indicator, QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 2px solid {PURPLE}; background: {BLACK}; }}
QListWidget::indicator:checked, QCheckBox::indicator:checked {{ background: {YELLOW}; border-color: {YELLOW}; }}
QPushButton, QToolButton {{ background: {PANEL2}; border: 1px solid #2E2E4A; border-radius: 10px; padding: 8px 14px; }}
QPushButton:hover, QToolButton:hover {{ border-color: {BLUE}; }}
QPushButton#primary, QToolButton#primary {{ background: {YELLOW}; color: {BLACK}; border: none; font-weight: 700; }}
QPushButton#primary:hover, QToolButton#primary:hover {{ background: #FFE07A; }}
QPushButton#danger {{ color: #FF7A9A; }}
QPushButton#swatch {{ min-width: 46px; max-width: 46px; min-height: 22px; border: 2px solid #2E2E4A; }}
QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {PANEL2}; border: 1px solid #2E2E4A; border-radius: 8px; padding: 6px 8px; selection-background-color: {PURPLE}; }}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {YELLOW}; }}
QComboBox QAbstractItemView {{ background: {PANEL2}; border: 1px solid {PURPLE}; selection-background-color: {BLUE}; }}
QSlider::groove:horizontal {{ height: 6px; background: #2E2E4A; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {BLUE}, stop:1 {PURPLE}); border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {YELLOW}; width: 16px; margin: -6px 0; border-radius: 8px; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 8px 18px; font-weight: 700; border-bottom: 3px solid transparent; }}
QTabBar::tab:selected {{ color: {YELLOW}; border-bottom: 3px solid {YELLOW}; }}
QScrollArea {{ border: none; }}
QMenu {{ background: {PANEL}; border: 1px solid {PURPLE}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {BLUE}; }}
"""

MENU_QSS = f"""
QMenu {{ background: {PANEL}; color: {TEXT}; border: 1px solid {PURPLE}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {BLUE}; }}
QMenu::separator {{ height: 1px; background: #2E2E4A; margin: 4px 8px; }}
"""
