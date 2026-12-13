"""Neu in 1.5: Netzwerk, Akku, Kalender, Spulen, Hell/Dunkel, Akzent aus Bild, Tastenkürzel."""
import copy
from collections import namedtuple

import psutil
import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent
from PySide6.QtWidgets import QApplication

from deskwerk import appearance, config, energy, hotkeys, style
from deskwerk.media import seek_ticks
from deskwerk.widgets.calendar import CalendarPopup, popup_position, toggle_calendar
from deskwerk.widgets.extra import SeekBar
from deskwerk.widgets.monitor import battery_text, format_duration, format_rate, rates

Batt = namedtuple("Batt", "percent secsleft power_plugged")


def _data(widgets, **app):
    data = copy.deepcopy(config.DEFAULT_CONFIG)
    data["widgets"] = widgets
    data["app"].update(app)
    return data


# --- A1 Netzwerk -----------------------------------------------------------------
@pytest.mark.parametrize("value, text", [(0, "0 B/s"), (512, "512 B/s"), (1536, "1,5 KB/s"),
                                         (150 * 1024, "150 KB/s"), (3.25 * 1024**2, "3,2 MB/s"),
                                         (-5, "0 B/s")])
def test_format_rate(value, text):
    assert format_rate(value) == text


def test_rates_and_counter_reset():
    assert rates((1000, 5000), (3000, 9000), 2.0) == (1000.0, 2000.0)
    assert rates((9000, 9000), (10, 10), 1.0) == (0.0, 0.0)  # Zähler nach Ruhezustand zurückgesetzt
    assert rates((0, 0), (10, 10), 0) == (0.0, 0.0)


def test_network_widget_shows_rates(make_app):
    dw = make_app(_data([{"type": "network", "x": 50, "y": 50}]))
    w = dw.widgets[0]
    w.refresh()
    assert w.down_label.text().startswith("↓ ") and w.up_label.text().startswith("↑ ")
    assert w.graph is not None and len(w.graph.down) >= 1


def test_network_widget_unknown_interface(make_app):
    dw = make_app(_data([{"type": "network", "interface": "gibt-es-nicht", "graph": False}]))
    w = dw.widgets[0]
    w.refresh()
    assert w.up_label.text() == "nicht gefunden" and w.graph is None


# --- A2 Akku ----------------------------------------------------------------------
def test_battery_texts():
    assert battery_text(None) == (0.0, "kein Akku gefunden")
    assert battery_text(Batt(55.0, 5400, False))[1] == "55 % · noch 1 Std. 30 Min."
    assert battery_text(Batt(80.0, psutil.POWER_TIME_UNLIMITED, True))[1] == "80 % · lädt"
    assert battery_text(Batt(100.0, psutil.POWER_TIME_UNLIMITED, True))[1] == "100 % · voll"
    assert battery_text(Batt(30.0, psutil.POWER_TIME_UNKNOWN, False))[1] == "30 % · Akkubetrieb"
    assert format_duration(600) == "10 Min."


def test_battery_widget_builds(make_app):
    dw = make_app(_data([{"type": "battery"}]))
    assert dw.widgets[0].meter.value.text()


def test_new_types_are_in_settings_menu_and_migration():
    assert {"network", "battery"} <= set(config.NEW_WIDGET) and {"network", "battery"} <= set(config.TYPE_NAMES)
    off = [s for s in config.DEFAULT_CONFIG["widgets"] if s["type"] in ("network", "battery")]
    assert len(off) == 2 and all(s["enabled"] is False for s in off)


# --- A3 Kalender ------------------------------------------------------------------
def test_popup_position_below_above_and_clamped():
    screen = QRect(0, 0, 1920, 1040)
    assert popup_position(QRect(100, 100, 200, 80), (300, 250), screen) == QPoint(100, 188)
    assert popup_position(QRect(100, 900, 200, 80), (300, 250), screen) == QPoint(100, 642)
    assert popup_position(QRect(1800, 100, 100, 50), (300, 250), screen).x() == 1620


def test_click_on_clock_toggles_calendar(make_app, qapp):
    dw = make_app(_data([{"type": "clock"}, {"type": "date", "calendar": False}]))
    clock, date = dw.widgets
    clock.clicked()
    popup = clock._calendar
    assert isinstance(popup, CalendarPopup) and popup.isVisible()
    assert popup.calendar.firstDayOfWeek() == Qt.Monday
    assert toggle_calendar(clock) is None and not popup.isVisible()
    date.clicked()
    assert getattr(date, "_calendar", None) is None


# --- A4 Spulen --------------------------------------------------------------------
def test_seek_ticks_are_100ns():
    assert seek_ticks(0, 90.5) == 905_000_000
    assert seek_ticks(2.0, -3) == 20_000_000


def _press(widget, kind, x):
    return QMouseEvent(kind, QPointF(x, 5), QPointF(x, 5), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)


def test_seekbar_only_seeks_when_allowed(qapp):
    got = []
    bar = SeekBar(QColor("blue"), QColor("purple"), QColor("yellow"), got.append)
    bar.resize(200, 14)
    ev = _press(bar, QMouseEvent.MouseButtonPress, 50)
    bar.mousePressEvent(ev)
    assert not ev.isAccepted() and not got  # nicht spulbar: Klick geht an das Widget (verschieben)
    bar.set_seekable(True)
    bar.mousePressEvent(_press(bar, QMouseEvent.MouseButtonPress, 50))
    bar.mouseReleaseEvent(_press(bar, QMouseEvent.MouseButtonRelease, 150))
    assert got == [pytest.approx(0.75)]


def test_media_widget_sends_seek(make_app):
    dw = make_app(_data([{"type": "media"}]))
    w = dw.widgets[0]
    sent = []
    w.backend.command = lambda name, value=None: sent.append((name, value))
    w.on_state({"available": True, "active": True, "title": "T", "duration": 200.0, "position": 10.0,
                "can_seek": True, "playing": False})
    assert w.bar.seekable
    w._seek(0.5)
    assert sent == [("seek", 100.0)] and w.pos_label.text() == "1:40"
    w.on_state(dict(w.state, can_seek=False))
    assert not w.bar.seekable


# --- A5 Hell/Dunkel ---------------------------------------------------------------
@pytest.mark.parametrize("setting, system, mode", [("dark", True, "dark"), ("light", False, "light"),
                                                   ("auto", True, "light"), ("auto", False, "dark"),
                                                   ("auto", None, "dark")])
def test_resolve_mode(setting, system, mode):
    assert appearance.resolve_mode(setting, system) == mode


@pytest.mark.parametrize("wallpaper", ["#000000", "#FFFFFF"])
def test_light_theme_meets_wcag_aa(wallpaper):
    card = style.over(style.parse_color(appearance.LIGHT_THEME["background"]), QColor(wallpaper))
    for key in ("color", "accent"):
        assert style.contrast_ratio(QColor(appearance.LIGHT_THEME[key]), card) >= 4.5, (key, wallpaper)


def test_auto_mode_follows_windows_and_rebuilds(make_app):
    dw = make_app(_data([{"type": "clock", "color": "#FFD23F"}], theme_mode="auto"))
    dw._update_appearance(system_light=False)
    assert dw.theme_mode == "dark" and dw.widgets[0].opt("color") == "#FFD23F"
    before = dw.widgets[0]
    assert dw._update_appearance(system_light=True)
    w = dw.widgets[0]
    assert w is not before and dw.theme_mode == "light" and dw.theme_key == "theme_light"
    assert w.theme["background"] == appearance.LIGHT_THEME["background"]
    # Gelb wäre auf der hellen Karte unlesbar: es gilt die Standard-Textfarbe
    assert w.opt("color") == appearance.LIGHT_THEME["color"]
    assert "_mode" not in dw.data["theme_light"]  # Laufzeitwert landet nie in der Datei


# --- A6 Akzent aus dem Hintergrundbild --------------------------------------------
def _image(color: str, w=40, h=40) -> QImage:
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(QColor(color))
    return img


def test_dominant_color_finds_strong_hue_and_ignores_gray():
    img = _image("#808080")
    for y in range(10):  # ein Viertel kräftiges Blau auf Grau
        for x in range(40):
            img.setPixelColor(x, y, QColor("#1E64FF"))
    c = appearance.dominant_color(img)
    assert c is not None and c.blue() > 200 and c.red() < 60
    assert appearance.dominant_color(_image("#777777")) is None
    assert appearance.dominant_color(QImage()) is None


@pytest.mark.parametrize("background", [style.WIDGET_THEME["background"], appearance.LIGHT_THEME["background"]])
def test_readable_accent_reaches_aa(background):
    card = style.parse_color(background)
    for raw in ("#FFD23F", "#2F7BFF", "#101040", "#F0F0FF"):
        c = appearance.readable(QColor(raw), card)
        assert appearance._worst_contrast(c, card) >= 4.5, (raw, background, c.name())


def test_accent_from_wallpaper_reaches_widgets(make_app, tmp_path, monkeypatch):
    pic = tmp_path / "wall.png"
    _image("#C0182A", 64, 64).save(str(pic))
    dw = make_app(_data([{"type": "system"}], accent_from_wallpaper=True))
    monkeypatch.setattr(dw, "current_wallpaper", lambda: str(pic))
    dw.apply_appearance()
    assert dw.wallpaper_accent is not None
    accent = QColor(dw.wallpaper_accent)
    assert accent.red() > accent.blue() and dw.widgets[0].accent().name() == dw.wallpaper_accent
    assert dw.data["theme"]["accent"] == style.YELLOW  # gespeicherter Akzent bleibt unangetastet
    dw.data["app"]["accent_from_wallpaper"] = False
    dw.apply_appearance()
    assert dw.wallpaper_accent is None and dw.widgets[0].accent().name().upper() == style.YELLOW


# --- A7 Tastenkürzel --------------------------------------------------------------
def test_hotkey_bindings_defaults_duplicates_invalid():
    valid, errors = hotkeys.bindings(energy.APP_DEFAULTS)
    assert set(valid) == {"peek", "toggle", "settings"} and not errors
    valid, errors = hotkeys.bindings({"peek_hotkey": "Ctrl+Alt+W", "toggle_hotkey": "Strg+Alt+W",
                                      "settings_hotkey": "Quatsch"})
    assert set(valid) == {"peek"}
    assert "schon vergeben" in errors["toggle"] and errors["settings"] == "kein gültiges Tastenkürzel"
    valid, errors = hotkeys.bindings({"peek_hotkey": "", "toggle_hotkey": "", "settings_hotkey": ""})
    assert valid == {} and errors == {}


def test_toggle_hides_and_peek_shows_again(make_app):
    dw = make_app(_data([{"type": "clock"}, {"type": "text", "text": "x"}]))
    dw._hotkey("toggle")
    assert dw.hidden and not any(w.isVisible() for w in dw.widgets)
    spec = {"type": "date"}
    dw.data["widgets"].append(spec)
    dw.apply(specs=[spec])
    assert not any(w.isVisible() for w in dw.widgets)  # neues Widget bleibt ausgeblendet
    dw._hotkey("peek")
    assert not dw.hidden and all(w.isVisible() for w in dw.widgets)
    dw.end_peek()


def test_settings_hotkey_opens_settings_and_shows_states(make_app, qapp):
    dw = make_app(_data([{"type": "clock"}]))
    dw._hotkey("settings")
    s = dw.settings
    assert s is not None and s.isVisible()
    assert set(s.hotkey_edits) == {"peek", "toggle", "settings"}
    assert all(lab.text() for lab in s.hotkey_states.values())
    s.close()


def test_design_tab_switches_to_light(make_app, qapp):
    dw = make_app(_data([{"type": "clock"}]))
    dw.open_settings()
    s = dw.settings
    s._set_appearance("theme_mode", "light")
    for _ in range(5):
        QApplication.processEvents()
    assert dw.theme_mode == "light" and s.theme is dw.data["theme_light"]
    s._apply_scheme()
    assert dw.data["theme_light"]["accent"] == appearance.LIGHT_THEME["accent"]
    s.close()


# --- Umbenennung in Desk Coordinator (1.5.1) -----------------------------------------
def test_new_name_and_paths():
    import deskwerk
    from deskwerk import autostart
    assert deskwerk.APP_NAME == "Desk Coordinator" and deskwerk.APP_ID == "DeskCoordinator"
    assert autostart.NAME == "DeskCoordinator" and autostart.LEGACY_NAME == "Deskwerk"
    # unter Windows %APPDATA%\\DeskCoordinator bzw. %APPDATA%\\Deskwerk, sonst kleingeschrieben
    assert config.default_config_path().parent.name.lower() == "deskcoordinator"
    assert config.legacy_config_path().parent.name.lower() == "deskwerk"


def test_adopt_legacy_copies_folder_and_rewrites_paths(tmp_path):
    old_dir = tmp_path / "Deskwerk"
    (old_dir / "hintergrund").mkdir(parents=True)
    (old_dir / "hintergrund" / "a.jpg").write_bytes(b"x")
    data = copy.deepcopy(config.DEFAULT_CONFIG)
    data["background"] = {"mode": "slideshow", "images": [str(old_dir / "hintergrund" / "a.jpg")],
                          "video": "D:/Videos/v.mp4"}
    config.save(old_dir / "config.json", data)
    new = tmp_path / "DeskCoordinator" / "config.json"
    assert config.adopt_legacy(new, old_dir / "config.json")
    moved = config.load(new)
    assert moved["background"]["images"] == [str(tmp_path / "DeskCoordinator" / "hintergrund" / "a.jpg")]
    assert moved["background"]["video"] == "D:/Videos/v.mp4"  # Pfade außerhalb bleiben
    assert (tmp_path / "DeskCoordinator" / "hintergrund" / "a.jpg").exists()
    assert (old_dir / "config.json").exists()  # alter Ordner bleibt
    assert not config.adopt_legacy(new, old_dir / "config.json")  # nur einmal


def test_adopt_legacy_without_old_config(tmp_path):
    assert not config.adopt_legacy(tmp_path / "neu" / "config.json", tmp_path / "alt" / "config.json")
    assert not (tmp_path / "neu").exists()


def test_autostart_entry_moves_to_new_name():
    from deskwerk import autostart
    new, old = autostart.MemoryStore(), autostart.MemoryStore()
    assert not autostart.adopt_legacy(store=new, legacy_store=old)
    old.set('"C:/Alt/Deskwerk.exe"')
    assert autostart.adopt_legacy(store=new, legacy_store=old)
    assert old.get() is None and new.get()
