"""Hintergrund: Diashow (wechselnde Bilder im Stundentakt) und Video als Live-Hintergrund."""
from __future__ import annotations

import random
import shutil
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRect, Qt, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QWidget

from . import APP_NAME, winapi

DEFAULTS = {
    "mode": "off",            # off | slideshow | video
    "images": [],             # Pfade der Diashow-Bilder (Kopien im Deskwerk-Ordner)
    "interval_hours": 1.0,    # Wechsel alle x Stunden
    "shuffle": False,
    "index": -1,              # zuletzt gezeigtes Bild
    "last_change": 0.0,       # Zeitpunkt des letzten Wechsels (Unix-Zeit)
    "original_wallpaper": "", # Hintergrundbild vor der Diashow, wird beim Abschalten zurückgesetzt
    "video": "",
    "video_pause_battery": True,
    "video_fps": 30,
}

IMAGE_FILTER = "Bilder (*.jpg *.jpeg *.png *.bmp *.webp)"
VIDEO_FILTER = "Videos (*.mp4 *.mkv *.webm *.mov *.avi *.wmv)"


# --- Diashow: reine Logik --------------------------------------------------------
def is_due(now: float, last_change: float, hours: float) -> bool:
    """True, wenn seit dem letzten Wechsel mindestens `hours` Stunden vergangen sind."""
    hours = max(float(hours), 1 / 60)  # mindestens eine Minute
    return last_change <= 0 or now - last_change >= hours * 3600


def next_index(index: int, count: int, shuffle: bool, rng: random.Random | None = None) -> int:
    if count <= 0:
        return -1
    if not shuffle or count == 1:
        return (index + 1) % count
    rng = rng or random
    choice = rng.randrange(count - 1)
    return choice if choice < index else choice + 1  # nie dasselbe Bild zweimal hintereinander


def seconds_until_next(now: float, last_change: float, hours: float) -> float:
    return max(0.0, last_change + max(float(hours), 1 / 60) * 3600 - now)


def import_images(files: list[str], folder: Path) -> list[str]:
    """Bilder in den Deskwerk-Ordner kopieren, damit die Diashow auch läuft, wenn
    die Originale verschoben werden. Gibt die neuen Pfade zurück."""
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for f in files:
        src = Path(f)
        if not src.is_file():
            continue
        dst = folder / src.name
        n = 1
        while dst.exists() and dst.read_bytes() != src.read_bytes():
            dst = folder / f"{src.stem}-{n}{src.suffix}"
            n += 1
        if not dst.exists():
            shutil.copy2(src, dst)
        out.append(str(dst))
    return out


class Slideshow(QObject):
    """Wechselt das Windows-Hintergrundbild. Prüft einmal pro Minute, ob ein Wechsel fällig ist."""

    def __init__(self, settings: dict, on_save, set_wallpaper=winapi.set_wallpaper,
                 get_wallpaper=winapi.get_wallpaper, clock=time.time):
        super().__init__()
        self.s = settings
        self._save = on_save
        self._set = set_wallpaper
        self._get = get_wallpaper
        self._clock = clock
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.last_error = ""

    def start(self) -> None:
        if not self.s.get("original_wallpaper"):
            self.s["original_wallpaper"] = self._get() or ""
        self.tick()
        self.timer.start(60_000)

    def stop(self, restore: bool = True) -> None:
        self.timer.stop()
        if restore and self.s.get("original_wallpaper"):
            self._set(self.s["original_wallpaper"])
            self.s["original_wallpaper"] = ""
            self._save()

    def images(self) -> list[str]:
        return [p for p in self.s.get("images", []) if Path(p).is_file()]

    def tick(self, force: bool = False) -> bool:
        imgs = self.images()
        if not imgs:
            self.last_error = "Keine Bilder gefunden"
            return False
        now = self._clock()
        if not force and not is_due(now, float(self.s.get("last_change", 0)), self.s.get("interval_hours", 1)):
            return False
        idx = next_index(int(self.s.get("index", -1)), len(imgs), bool(self.s.get("shuffle")))
        ok = self._set(imgs[idx])
        self.last_error = "" if ok else "Hintergrundbild konnte nicht gesetzt werden"
        self.s["index"], self.s["last_change"] = idx, now
        self._save()
        return ok

    def next_now(self) -> bool:
        return self.tick(force=True)


# --- Video-Hintergrund ---------------------------------------------------------------
class VideoScreen(QWidget):
    """Zeigt die Videobilder auf einem Bildschirm (randlos, unter allem)."""

    def __init__(self, rect: QRect):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnBottomHint
                         | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setWindowTitle(f"{APP_NAME} – Video-Hintergrund")
        self.setGeometry(rect)
        self.screen_rect = QRect(rect)
        self.image = QImage()
        self.mode = ""

    def set_image(self, img: QImage) -> None:
        self.image = img
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.black)
        if not self.image.isNull():
            # "Füllen": Seitenverhältnis halten, überstehende Ränder abschneiden
            src = self.image.size()
            scale = max(self.width() / src.width(), self.height() / src.height())
            w, h = src.width() * scale, src.height() * scale
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(QRect(int((self.width() - w) / 2), int((self.height() - h) / 2), int(w), int(h)), self.image)
        p.end()


class VideoWallpaper(QObject):
    """Ein stummes Video in Endlosschleife hinter den Desktop-Symbolen."""

    def __init__(self, path: str, fps: int = 30, attach: bool = True):
        super().__init__()
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
        self.path = path
        self.attach = attach and winapi.IS_WINDOWS
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setMuted(True)
        self.player.setAudioOutput(self.audio)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.player.setLoops(QMediaPlayer.Infinite)
        self.sink.videoFrameChanged.connect(self._frame)
        self.min_interval = 1.0 / max(1, int(fps))
        self._last = 0.0
        self.frames = 0
        self.screens: list[VideoScreen] = []
        self.paused = False

    def start(self) -> None:
        for s in QGuiApplication.screens():
            win = VideoScreen(s.geometry())
            win.show()
            if self.attach:
                g = s.geometry()
                win.mode = winapi.attach_behind_icons(int(win.winId()), g.x(), g.y(), g.width(), g.height())
            self.screens.append(win)
        self.player.setSource(QUrl.fromLocalFile(str(self.path)))
        self.player.play()

    def _frame(self, frame) -> None:
        now = time.monotonic()
        if now - self._last < self.min_interval:  # Bildrate begrenzen spart Rechenzeit
            return
        self._last = now
        img = frame.toImage()
        if img.isNull():
            return
        self.frames += 1
        for win in self.screens:
            win.set_image(img)

    def set_paused(self, paused: bool) -> None:
        if paused == self.paused:
            return
        self.paused = paused
        self.player.pause() if paused else self.player.play()

    @property
    def error(self) -> str:
        return self.player.errorString()

    def stop(self) -> None:
        self.player.stop()
        for win in self.screens:
            win.close()
            win.deleteLater()
        self.screens = []
