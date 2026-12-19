"""Hell/Dunkel und Akzentfarbe aus dem Hintergrundbild (seit 1.5).

* Hell/Dunkel: Einstellung "dark", "light" oder "auto". Bei "auto" folgt
  Deskwerk der Farbeinstellung von Windows. Gelesen wird sie über Qt
  (QStyleHints.colorScheme, seit Qt 6.5:
  https://doc.qt.io/qt-6/qstylehints.html#colorScheme-prop); meldet Qt nichts,
  liest Deskwerk unter Windows den Registry-Wert AppsUseLightTheme. Dieser Wert
  ist verbreitet, aber von Microsoft nicht als Schnittstelle dokumentiert.
* Akzentfarbe: Deskwerk verkleinert das aktuelle Hintergrundbild, sucht den
  häufigsten kräftigen Farbton und hellt bzw. dunkelt ihn so weit ab, dass Text
  in dieser Farbe auf der Widget-Karte mindestens 4,5:1 Kontrast hat (WCAG AA).
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage

from . import style

MODES = ("dark", "light", "auto")

#: Helle Variante im selben Farbschema. Akzent ist ein dunkleres Lila, weil Gelb
#: und das helle Lila auf hellem Grund unter 4,5:1 Kontrast bleiben.
LIGHT_THEME = {
    "font": "Montserrat",
    "color": style.BLACK,
    "accent": "#6B2FE0",
    "accent2": style.BLUE,
    "accent3": style.PURPLE,
    "background": "rgba(244, 244, 250, 225)",
    "border": "rgba(155, 92, 255, 150)",
    "radius": 16,
}


# --- Hell/Dunkel ------------------------------------------------------------
def _registry_light() -> bool | None:
    if os.name != "nt":
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return bool(value)
    except OSError:
        return None


def system_prefers_light() -> bool | None:
    """True = Windows steht auf Hell, False = Dunkel, None = unbekannt."""
    try:
        from PySide6.QtGui import QGuiApplication
        app = QGuiApplication.instance()
        if app is not None:
            scheme = app.styleHints().colorScheme()
            if scheme == Qt.ColorScheme.Light:
                return True
            if scheme == Qt.ColorScheme.Dark:
                return False
    except AttributeError:  # Qt älter als 6.5
        pass
    return _registry_light()


def resolve_mode(setting: str, system_light: bool | None) -> str:
    """Einstellung + Systemzustand -> "dark" oder "light". Unbekannt bleibt dunkel."""
    if setting == "light":
        return "light"
    if setting == "auto" and system_light:
        return "light"
    return "dark"


# --- Akzentfarbe aus einem Bild ---------------------------------------------
def dominant_color(image: QImage, buckets: int = 24) -> QColor | None:
    """Häufigster kräftige Farbton eines Bildes, gewichtet nach Sättigung und Helligkeit.

    Graue, sehr dunkle und sehr helle Pixel zählen nicht. None, wenn das Bild
    leer ist oder keine kräftigen Farben hat.
    """
    if image.isNull():
        return None
    small = image.scaled(64, 64, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    weights = [0.0] * buckets
    sums = [[0.0, 0.0, 0.0] for _ in range(buckets)]
    for y in range(small.height()):
        for x in range(small.width()):
            c = small.pixelColor(x, y)
            h, s, v = c.hsvHueF(), c.hsvSaturationF(), c.valueF()
            if h < 0 or s < 0.25 or v < 0.2:
                continue
            w = s * v
            b = min(buckets - 1, int(h * buckets))
            weights[b] += w
            sums[b][0] += c.redF() * w
            sums[b][1] += c.greenF() * w
            sums[b][2] += c.blueF() * w
    best = max(range(buckets), key=lambda i: weights[i])
    total = weights[best]
    if total < 0.5:  # weniger als etwa ein halber "voller" Pixel: keine echte Farbe
        return None
    r, g, b = (sums[best][i] / total for i in range(3))
    return QColor.fromRgbF(r, g, b)


def _worst_contrast(text: QColor, card: QColor) -> float:
    """Kontrast auf der halbtransparenten Karte, ungünstigster Fall über Schwarz und Weiß."""
    return min(style.contrast_ratio(text, style.over(card, QColor(bg))) for bg in ("#000000", "#FFFFFF"))


def readable(color: QColor, card: QColor, target: float = 4.5) -> QColor:
    """Farbton behalten, Helligkeit so verschieben, dass der Kontrast reicht."""
    if _worst_contrast(color, card) >= target:
        return QColor(color)
    h, s, l_, _a = color.getHslF()
    h = max(h, 0.0)
    card_dark = style.relative_luminance(style.over(card, QColor("#000000"))) < 0.2
    step = 0.02 if card_dark else -0.02
    light = l_
    for _ in range(60):
        light = min(1.0, max(0.0, light + step))
        c = QColor.fromHslF(h, s, light)
        if _worst_contrast(c, card) >= target:
            return c
    return QColor(style.TEXT if card_dark else style.BLACK)


def accent_from_image(path: str, card_background: str) -> QColor | None:
    """Lesbare Akzentfarbe aus einer Bilddatei, None wenn keine passende Farbe."""
    if not path or not os.path.isfile(path):
        return None
    color = dominant_color(QImage(path))
    if color is None:
        return None
    return readable(color, style.parse_color(card_background))


# --- wirksames Design -------------------------------------------------------
def theme_key(mode: str) -> str:
    """Wo das Design der jeweiligen Variante in der Konfiguration liegt."""
    return "theme_light" if mode == "light" else "theme"


def effective_theme(data: dict, mode: str, wallpaper_accent: str | None = None) -> dict:
    """Design, das die Widgets bekommen: Variante nach Modus, ggf. mit Akzent aus dem Bild."""
    theme = dict(data.get(theme_key(mode)) or (LIGHT_THEME if mode == "light" else style.WIDGET_THEME))
    if wallpaper_accent:
        theme["accent"] = wallpaper_accent
    theme["_mode"] = mode  # nur zur Laufzeit, wird nie gespeichert
    return theme
