"""Diashow und Video-Hintergrund."""
import random
import time
from pathlib import Path

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QColor, QImage

from deskwerk import background
from deskwerk.winapi import QUNS_ACCEPTS_NOTIFICATIONS, QUNS_BUSY

VIDEO = Path(__file__).parent / "data" / "test.mp4"


def _wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def _images(tmp_path, n=3):
    files = []
    for i in range(n):
        img = QImage(16, 16, QImage.Format_RGB32)
        img.fill(QColor(40 * i, 80, 160))
        f = tmp_path / f"bild{i}.png"
        img.save(str(f))
        files.append(str(f))
    return files


def test_due_after_interval_in_hours():
    assert background.is_due(1000, 0, 1)                     # noch nie gewechselt
    assert not background.is_due(3599, 0.001, 1)
    assert background.is_due(3600.001, 0.001, 1)
    assert not background.is_due(1800 - 1, 0.001, 0.5)
    assert background.is_due(2 * 3600 + 1, 1, 2)


def test_next_index_in_order_and_wraps():
    assert background.next_index(-1, 3, False) == 0
    assert background.next_index(2, 3, False) == 0
    assert background.next_index(0, 0, False) == -1


def test_shuffle_never_repeats_same_image():
    rng = random.Random(1)
    idx = 0
    for _ in range(200):
        new = background.next_index(idx, 4, True, rng)
        assert new != idx and 0 <= new < 4
        idx = new


def test_import_copies_images_and_skips_missing(tmp_path):
    (tmp_path / "quelle").mkdir()
    files = _images(tmp_path / "quelle", 2)
    out = background.import_images(files + [str(tmp_path / "fehlt.png")], tmp_path / "ziel")
    assert len(out) == 2 and all(Path(p).parent == tmp_path / "ziel" for p in out)
    assert background.import_images(files, tmp_path / "ziel") == out  # kein Doppelkopieren


def test_slideshow_changes_only_when_due(qapp, tmp_path):
    now = [10_000.0]
    shown, saved = [], []
    settings = dict(background.DEFAULTS, images=_images(tmp_path), interval_hours=2)
    show = background.Slideshow(settings, lambda: saved.append(1), set_wallpaper=lambda p: shown.append(p) or True,
                                get_wallpaper=lambda: "C:/original.jpg", clock=lambda: now[0])
    show.start()
    assert len(shown) == 1 and settings["original_wallpaper"] == "C:/original.jpg"
    now[0] += 3600
    show.tick()
    assert len(shown) == 1          # erst 1 von 2 Stunden vorbei
    now[0] += 3600
    show.tick()
    assert len(shown) == 2 and shown[1] != shown[0]
    show.next_now()
    assert len(shown) == 3
    show.stop()
    assert shown[-1] == "C:/original.jpg" and settings["original_wallpaper"] == ""


def test_slideshow_skips_deleted_images(qapp, tmp_path):
    imgs = _images(tmp_path, 2)
    Path(imgs[0]).unlink()
    shown = []
    settings = dict(background.DEFAULTS, images=imgs)
    show = background.Slideshow(settings, lambda: None, set_wallpaper=lambda p: shown.append(p) or True,
                                get_wallpaper=lambda: "")
    show.start()
    show.stop(restore=False)
    assert shown == [imgs[1]]


def test_video_plays_and_loops(qapp):
    video = background.VideoWallpaper(str(VIDEO), fps=30, attach=False)
    video.start()
    _wait(3000)  # das Testvideo ist 2 s lang, läuft also über das Ende hinaus
    frames = video.frames
    assert frames > 20, (frames, video.error)
    assert all(not w.image.isNull() for w in video.screens)
    video.stop()


def test_video_fps_cap(qapp):
    video = background.VideoWallpaper(str(VIDEO), fps=5, attach=False)
    video.start()
    _wait(2000)
    assert 3 <= video.frames <= 13, video.frames
    video.stop()


def test_video_pauses_in_fullscreen_and_on_battery(make_app):
    dw = make_app()
    dw.data["background"].update({"mode": "video", "video": str(VIDEO)})
    dw.apply_background(attach=False)
    assert dw.video is not None and not dw.video.paused
    dw.check_environment(state=QUNS_BUSY, battery=False, desktop=False)
    assert dw.video.paused
    dw.check_environment(state=QUNS_ACCEPTS_NOTIFICATIONS, battery=False, desktop=False)
    assert not dw.video.paused
    dw.check_environment(state=QUNS_ACCEPTS_NOTIFICATIONS, battery=True, desktop=False)
    assert dw.video.paused
    dw.data["background"]["mode"] = "off"
    dw.apply_background()
    assert dw.video is None


def test_config_has_background_defaults(tmp_path):
    from deskwerk import config
    data = config.load(tmp_path / "c.json")
    assert data["background"]["mode"] == "off" and data["background"]["interval_hours"] == 1.0
