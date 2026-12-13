"""Reine Logik ohne Fenster: Geometrie, Tastenkürzel, Energie, Autostart, Farben, Pfade."""
import json
from pathlib import Path

import pytest
from PySide6.QtGui import QColor

from deskwerk import autostart, config, energy, geometry, hotkeys, paths, style
from deskwerk.winapi import QUNS_ACCEPTS_NOTIFICATIONS, QUNS_BUSY, QUNS_NOT_PRESENT, QUNS_PRESENTATION_MODE

SCREEN = (0, 0, 1920, 1040)
SECOND = (1920, 0, 2560, 1400)


# --- Geometrie ---------------------------------------------------------------
def test_widget_on_screen_stays():
    assert geometry.clamp_to_screens((100, 100, 200, 80), [SCREEN]) == (100, 100)


def test_widget_far_away_is_rescued():
    x, y = geometry.clamp_to_screens((99999, 99999, 200, 80), [SCREEN])
    assert (x, y) == (1720, 960)


def test_widget_negative_is_rescued():
    assert geometry.clamp_to_screens((-5000, -300, 200, 80), [SCREEN]) == (0, 0)


def test_widget_on_removed_monitor_goes_to_nearest():
    # stand auf dem zweiten Monitor, der jetzt fehlt
    assert geometry.clamp_to_screens((3000, 200, 300, 100), [SCREEN]) == (1620, 200)


def test_widget_on_second_monitor_stays():
    assert geometry.clamp_to_screens((3000, 200, 300, 100), [SCREEN, SECOND]) == (3000, 200)


def test_partly_visible_widget_stays():
    assert geometry.is_reachable((1880, 100, 200, 80), [SCREEN])


def test_sliver_is_not_reachable():
    assert not geometry.is_reachable((1915, 100, 200, 80), [SCREEN])


# --- Tastenkürzel -------------------------------------------------------------
def test_hotkey_parse_default():
    assert hotkeys.parse("Ctrl+Alt+W") == (hotkeys.MOD_CONTROL | hotkeys.MOD_ALT, ord("W"))


def test_hotkey_parse_german_and_function_key():
    assert hotkeys.parse("Strg+Umschalt+F9") == (hotkeys.MOD_CONTROL | hotkeys.MOD_SHIFT, 0x78)


@pytest.mark.parametrize("text", ["", "W", "Ctrl+", "Ctrl+Alt+Ä", "Hyper+W", "Ctrl+F25"])
def test_hotkey_parse_invalid(text):
    assert hotkeys.parse(text) is None


# --- Energie ------------------------------------------------------------------
@pytest.mark.parametrize("state", [QUNS_BUSY, QUNS_NOT_PRESENT, QUNS_PRESENTATION_MODE])
def test_pause_when_nobody_sees_desktop(state):
    assert energy.should_pause(state, energy.APP_DEFAULTS)


def test_no_pause_normally_or_when_disabled():
    assert not energy.should_pause(QUNS_ACCEPTS_NOTIFICATIONS, energy.APP_DEFAULTS)
    assert not energy.should_pause(None, energy.APP_DEFAULTS)
    assert not energy.should_pause(QUNS_BUSY, {"pause_fullscreen": False})


def test_saving_only_on_battery_and_when_enabled():
    assert energy.should_save(True, energy.APP_DEFAULTS)
    assert not energy.should_save(False, energy.APP_DEFAULTS)
    assert not energy.should_save(True, {"save_battery": False})


# --- Autostart ----------------------------------------------------------------
def test_autostart_enable_disable_with_memory_store():
    store = autostart.MemoryStore()
    assert not autostart.is_enabled(store)
    cmd = autostart.enable(Path("C:/cfg.json"), store=store)
    assert autostart.is_enabled(store)
    assert cmd.endswith('cfg.json"') and autostart.current(store) == cmd
    autostart.disable(store)
    assert not autostart.is_enabled(store)


def test_autostart_command_frozen_exe():
    assert autostart.command(frozen=True, executable="C:/Apps/DeskCoordinator.exe").startswith('"C:')
    assert "DeskCoordinator.exe" in autostart.command(frozen=True, executable="C:/Apps/DeskCoordinator.exe")


def test_autostart_command_source_uses_pythonw():
    cmd = autostart.command(frozen=False, executable="C:/Python312/python.exe")
    assert "pythonw.exe" in cmd and cmd.rstrip('"').endswith("run.pyw")


# --- Farben und Kontrast (WCAG 2.2) ---------------------------------------------
def test_contrast_reference_values():
    assert style.contrast_ratio(QColor("#000000"), QColor("#FFFFFF")) == pytest.approx(21, abs=0.01)
    assert style.contrast_ratio(QColor("#777777"), QColor("#FFFFFF")) == pytest.approx(4.48, abs=0.02)


@pytest.mark.parametrize("wallpaper", ["#FFFFFF", "#000000", "#808080", "#FFD23F", "#2F7BFF"])
def test_default_theme_text_meets_wcag_aa(wallpaper):
    """Alle Textfarben des Standard-Designs auf der Karte, über beliebigem Hintergrundbild."""
    card = style.over(style.parse_color(style.WIDGET_THEME["background"]), QColor(wallpaper))
    for text in (style.TEXT, style.YELLOW, style.MUTED):
        assert style.contrast_ratio(QColor(text), card) >= 4.5, (text, wallpaper)


def test_parse_color_variants():
    assert style.parse_color("rgba(10, 20, 30, 128)").alpha() == 128
    assert style.parse_color("rgba(10, 20, 30, 0.5)").alpha() == 127
    assert style.parse_color("#FFD23F").name().upper() == "#FFD23F"
    assert style.parse_color("kein-farbname", "#000000").name() == "#000000"


# --- Konfiguration --------------------------------------------------------------
def test_new_config_is_created_with_defaults(tmp_path):
    p = tmp_path / "sub" / "config.json"
    data = config.load(p)
    assert p.exists() and data["version"] == 5
    assert data["app"]["peek_hotkey"] == "Ctrl+Alt+W"
    assert len(data["widgets"]) == len(config.DEFAULT_CONFIG["widgets"])


def test_migration_from_1_0_to_5(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"theme": dict(config._OLD_THEME_1_0),
                             "widgets": [{"type": "clock"}]}), encoding="utf-8")
    data = config.load(p)
    assert data["version"] == 5
    assert data["theme"]["background"] == style.WIDGET_THEME["background"]
    types = [w["type"] for w in data["widgets"]]
    assert types.count("image") == 2 and "bigday" in types and "media" in types
    assert "network" in types and "battery" in types
    assert json.loads(p.read_text(encoding="utf-8"))["version"] == 5


def test_migration_keeps_custom_background(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"version": 3, "theme": {"background": "rgba(1, 2, 3, 99)"},
                             "widgets": []}), encoding="utf-8")
    data = config.load(p)
    assert data["theme"]["background"] == "rgba(1, 2, 3, 99)" and data["version"] == 5


def test_migration_lifts_old_default_background(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"version": 3, "theme": {"background": "rgba(10, 10, 18, 185)"},
                             "widgets": []}), encoding="utf-8")
    assert config.load(p)["theme"]["background"] == "rgba(10, 10, 18, 215)"


def test_save_is_atomic_and_leaves_no_temp_file(tmp_path):
    p = tmp_path / "c.json"
    config.save(p, {"a": "ä"})
    assert json.loads(p.read_text(encoding="utf-8")) == {"a": "ä"}
    assert not (tmp_path / "c.tmp").exists()


def test_broken_json_raises(tmp_path):
    p = tmp_path / "c.json"
    p.write_text("{kaputt", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        config.load(p)


def test_paths_builtin_and_user():
    assert paths.resolve("deskwerk:ordner.png").name == "ordner.png"
    assert paths.resolve("deskwerk:ordner.png").exists()
    assert paths.resolve("~/x.png") == Path.home() / "x.png"


def test_save_retries_when_target_is_briefly_locked(tmp_path, monkeypatch):
    p = tmp_path / "c.json"
    real = config.os.replace
    calls = []

    def flaky(src, dst):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError(5, "Access is denied")
        real(src, dst)
    monkeypatch.setattr(config.os, "replace", flaky)
    config.save(p, {"ok": True})
    assert len(calls) == 3 and json.loads(p.read_text(encoding="utf-8")) == {"ok": True}
