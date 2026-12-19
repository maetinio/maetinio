"""Widgets und Programmsteuerung im Offscreen-Modus von Qt."""
import copy

from PySide6.QtCore import Qt

from deskwerk import config
from deskwerk.widgets.basic import open_link
from deskwerk.winapi import QUNS_ACCEPTS_NOTIFICATIONS, QUNS_BUSY


def _data(widgets):
    data = copy.deepcopy(config.DEFAULT_CONFIG)
    data["widgets"] = widgets
    return data


def test_default_widgets_are_created(make_app):
    dw = make_app()
    enabled = [s for s in config.DEFAULT_CONFIG["widgets"] if s.get("enabled", True)]
    assert len(dw.widgets) == len(enabled)
    assert all(w.isVisible() for w in dw.widgets)


def test_every_widget_has_an_accessible_name(make_app):
    dw = make_app()
    assert all(w.accessibleName().startswith("Desk Coordinator-Widget") for w in dw.widgets)


def test_offscreen_widget_is_moved_onto_screen(make_app, qapp):
    dw = make_app(_data([{"type": "text", "text": "weg", "x": 99999, "y": 99999}]))
    w = dw.widgets[0]
    screen = qapp.primaryScreen().availableGeometry()
    assert screen.contains(w.geometry())
    assert w.spec["x"] == 99999  # gespeicherte Position bleibt für den zweiten Monitor erhalten


def test_change_rebuilds_only_one_widget(make_app):
    dw = make_app(_data([{"type": "text", "text": "a"}, {"type": "text", "text": "b"},
                         {"type": "clock"}]))
    before = list(dw.widgets)
    dw.data["widgets"][1]["color"] = "#2F7BFF"
    dw.apply(specs=[dw.data["widgets"][1]])
    after = dw.widgets
    assert after[0] is before[0] and after[2] is before[2]
    assert after[1] is not before[1] and after[1].spec["color"] == "#2F7BFF"


def test_disable_and_remove_single_widget(make_app):
    dw = make_app(_data([{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]))
    keep = dw.widgets[0]
    spec = dw.data["widgets"][1]
    spec["enabled"] = False
    dw.apply(specs=[spec])
    assert dw.widgets == [keep]
    spec["enabled"] = True
    dw.apply(specs=[spec])
    assert len(dw.widgets) == 2 and dw.widgets[0] is keep
    dw.data["widgets"].remove(spec)
    dw.apply(specs=[spec])
    assert dw.widgets == [keep]


def test_fullscreen_pauses_all_timers(make_app):
    dw = make_app(_data([{"type": "clock"}, {"type": "system"}, {"type": "bigday"}, {"type": "media"}]))
    dw.check_environment(state=QUNS_BUSY, battery=False, desktop=False)
    assert dw.paused and dw.pause_reason == "Vollbild-Programm"
    timers = [w.timer for w in dw.widgets if hasattr(w, "timer")] + [w.tick for w in dw.widgets if hasattr(w, "tick")]
    assert timers and not any(t.isActive() for t in timers)
    dw.check_environment(state=QUNS_ACCEPTS_NOTIFICATIONS, battery=False, desktop=False)
    assert not dw.paused and all(t.isActive() for t in timers)


def test_new_widget_while_paused_starts_paused(make_app):
    dw = make_app(_data([]))
    dw.check_environment(state=QUNS_BUSY, battery=False, desktop=False)
    spec = {"type": "clock"}
    dw.data["widgets"].append(spec)
    dw.apply(specs=[spec])
    assert not dw.widgets[0].timer.isActive()


def test_battery_slows_system_widget_but_not_clock(make_app):
    dw = make_app(_data([{"type": "clock"}, {"type": "system"}]))
    clock, system = dw.widgets
    dw.check_environment(state=None, battery=True, desktop=False)
    assert dw.saving
    assert clock.timer.interval() == 1000
    assert system.timer.interval() == 4000
    dw.check_environment(state=None, battery=False, desktop=False)
    assert system.timer.interval() == 1000


def test_peek_brings_widgets_to_front_and_back(make_app):
    dw = make_app(_data([{"type": "text", "text": "a", "x": 50, "y": 60},
                         {"type": "text", "text": "oben", "layer": "top"}]))
    normal, top = dw.widgets
    pos = normal.pos()
    dw.peek()
    assert normal.windowFlags() & Qt.WindowStaysOnTopHint
    assert not normal.windowFlags() & Qt.WindowStaysOnBottomHint
    assert normal.isVisible() and normal.pos() == pos
    dw.end_peek()
    assert normal.windowFlags() & Qt.WindowStaysOnBottomHint
    assert not normal.windowFlags() & Qt.WindowStaysOnTopHint
    assert top.windowFlags() & Qt.WindowStaysOnTopHint  # "Immer im Vordergrund" bleibt oben


def test_bigday_layout_only_when_text_changes(make_app):
    dw = make_app(_data([{"type": "bigday"}]))
    w = dw.widgets[0]
    calls = []
    original = w.adjustSize
    w.adjustSize = lambda: (calls.append(1), original())
    for _ in range(60):
        w.refresh()
    assert len(calls) <= 1  # nur beim Minutenwechsel, nicht 60-mal


def test_cutout_widgets_get_a_shadow(make_app):
    dw = make_app(_data([{"type": "bigday", "cutout": True}, {"type": "text", "text": "Karte"}]))
    bigday, text = dw.widgets
    assert bigday.card.graphicsEffect() is not None
    assert text.card.graphicsEffect() is None


def test_lock_all_does_not_rebuild(make_app):
    dw = make_app(_data([{"type": "text", "text": "a"}, {"type": "clock"}]))
    before = list(dw.widgets)
    dw.toggle_lock_all()
    assert dw.widgets == before and all(w.locked for w in dw.widgets)


def test_settings_change_rebuilds_only_edited_widget(make_app):
    dw = make_app(_data([{"type": "text", "text": "a"}, {"type": "clock"}]))
    dw.open_settings()
    s = dw.settings
    s.list.setCurrentRow(0)
    before = list(dw.widgets)
    dw.data["widgets"][0]["text"] = "neu"
    s._changed()
    s._flush()
    assert dw.widgets[1] is before[1] and dw.widgets[0] is not before[0]
    assert s.list.count() == 2
    s.close()


def test_open_link_ignores_empty():
    assert open_link("") is False
    assert open_link("   ") is False
