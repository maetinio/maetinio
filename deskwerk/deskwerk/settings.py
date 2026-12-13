"""Einstellungsfenster: Widgets an- und ausschalten, hinzufügen, gestalten."""
from __future__ import annotations

import copy
import os
from typing import Callable

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QPlainTextEdit, QPushButton,
    QScrollArea, QSlider, QSpinBox, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from . import APP_NAME, appearance, autostart, config, hotkeys, paths, style

THEME_DEFAULT = "(Design-Standard)"


def type_icon(kind: str) -> QIcon:
    colors = {"clock": style.YELLOW, "date": style.BLUE, "system": style.PURPLE,
              "disk": style.BLUE, "text": style.TEXT, "image": style.YELLOW,
              "network": style.BLUE, "battery": style.YELLOW}
    pix = QPixmap(28, 28)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colors.get(kind, style.TEXT)))
    p.drawRoundedRect(4, 4, 20, 20, 6, 6)
    p.setPen(QColor(style.BLACK))
    f = QFont("Orbitron")
    f.setPixelSize(12)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pix.rect(), Qt.AlignCenter, config.TYPE_NAMES.get(kind, "?")[0])
    p.end()
    return QIcon(pix)


class ColorButton(QPushButton):
    """Farbfeld; Klick öffnet die Farbauswahl (mit Deckkraft)."""

    def __init__(self, value: str, on_change: Callable[[str], None], alpha: bool = False):
        super().__init__()
        self.setObjectName("swatch")
        self.setCursor(Qt.PointingHandCursor)
        self._alpha = alpha
        self._on_change = on_change
        self.set_value(value)
        self.clicked.connect(self._pick)

    def set_value(self, value: str) -> None:
        self.value = value
        c = style.parse_color(value)
        self.setStyleSheet(f"QPushButton#swatch {{ background: {style.css(c)}; }}")
        self.setToolTip(value)

    def _pick(self) -> None:
        opts = QColorDialog.ShowAlphaChannel if self._alpha else QColorDialog.ColorDialogOption(0)
        c = QColorDialog.getColor(style.parse_color(self.value), self, "Farbe wählen", opts)
        if c.isValid():
            v = style.css(c) if self._alpha else c.name()
            self.set_value(v)
            self._on_change(v)


class FontCombo(QComboBox):
    """Auswahl der 20 mitgelieferten Schriften, jede in ihrer eigenen Schrift."""

    def __init__(self, families: list[str], current: str | None, allow_default: bool):
        super().__init__()
        if allow_default:
            self.addItem(THEME_DEFAULT, None)
        for fam in families:
            self.addItem(fam, fam)
            f = QFont(fam)
            f.setPointSize(11)
            self.setItemData(self.count() - 1, f, Qt.FontRole)
        if current and current not in families:
            self.addItem(current, current)  # z. B. eine Windows-Schrift aus der JSON-Datei
        idx = self.findData(current) if current else 0
        self.setCurrentIndex(max(idx, 0))
        self.setMaxVisibleItems(22)


class SettingsWindow(QWidget):
    def __init__(self, app_ctl, families: list[str]):
        super().__init__()
        self.ctl = app_ctl
        self.families = families
        self.setObjectName("settingsRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle(f"{APP_NAME} – Einstellungen")
        self.setStyleSheet(style.SETTINGS_QSS)
        self.resize(920, 640)
        self._save_timer = QTimer(self, singleShot=True, interval=350)
        self._save_timer.timeout.connect(self._flush)
        self._dirty: list[dict] = []      # geänderte Widgets: nur diese neu aufbauen
        self._theme_dirty = False         # Design geändert: alle neu aufbauen

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        head = QHBoxLayout()
        title = QLabel(APP_NAME.upper())
        title.setObjectName("title")
        sub = QLabel("Wähle, was auf deinem Desktop liegt.")
        sub.setObjectName("subtitle")
        tbox = QVBoxLayout()
        tbox.setSpacing(0)
        tbox.addWidget(title)
        tbox.addWidget(sub)
        head.addLayout(tbox)
        head.addStretch(1)
        self.lock_all_btn = QPushButton("Alle sperren")
        self.lock_all_btn.clicked.connect(self._lock_all)
        head.addWidget(self.lock_all_btn)
        root.addLayout(head)
        stripe = QFrame()
        stripe.setObjectName("stripe")
        stripe.setFixedHeight(4)
        root.addWidget(stripe)

        tabs = QTabWidget()
        root.addWidget(tabs, 1)
        tabs.addTab(self._build_widgets_tab(), "WIDGETS")
        tabs.addTab(self._build_design_tab(), "DESIGN")
        tabs.addTab(self._build_background_tab(), "HINTERGRUND")
        tabs.addTab(self._build_general_tab(), "ALLGEMEIN")
        self.refresh()

    # ------------------------------------------------------------------ Tabs
    def _build_widgets_tab(self) -> QWidget:
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 12, 0, 0)
        row.setSpacing(14)

        left = QVBoxLayout()
        self.list = QListWidget()
        self.list.setIconSize(QSize(24, 24))
        self.list.setFixedWidth(300)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.currentRowChanged.connect(self._select)
        self.list.itemChanged.connect(self._item_toggled)
        left.addWidget(self.list, 1)
        btns = QHBoxLayout()
        add = QToolButton()
        add.setObjectName("primary")
        add.setText("+  Widget")
        add.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(add)
        for kind, name in config.TYPE_NAMES.items():
            act = menu.addAction(type_icon(kind), name)
            act.triggered.connect(lambda _=False, k=kind: self._add(k))
        add.setMenu(menu)
        btns.addWidget(add)
        dup = QPushButton("Kopie")
        dup.clicked.connect(self._duplicate)
        btns.addWidget(dup)
        rm = QPushButton("Löschen")
        rm.setObjectName("danger")
        rm.clicked.connect(self._remove)
        btns.addWidget(rm)
        left.addLayout(btns)
        hint = QLabel("Häkchen = auf dem Desktop sichtbar")
        hint.setObjectName("subtitle")
        left.addWidget(hint)
        row.addLayout(left)

        self.editor_area = QScrollArea()
        self.editor_area.setWidgetResizable(True)
        row.addWidget(self.editor_area, 1)
        return page

    def _build_design_tab(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 12, 0, 0)
        panel = QFrame()
        panel.setObjectName("panel")
        outer.addWidget(panel)
        outer.addStretch(1)
        form = QFormLayout(panel)
        form.setContentsMargins(20, 16, 20, 16)
        form.setSpacing(12)
        self.design_form = form
        return page

    def _build_general_tab(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 12, 0, 0)
        panel = QFrame()
        panel.setObjectName("panel")
        outer.addWidget(panel)
        outer.addStretch(1)
        form = QFormLayout(panel)
        form.setContentsMargins(20, 16, 20, 16)
        form.setSpacing(12)
        app = self.ctl.data["app"]

        def section(text: str) -> None:
            lab = QLabel(text)
            lab.setObjectName("section")
            form.addRow(lab)

        def app_check(key: str, text: str) -> QCheckBox:
            box = QCheckBox(text)
            box.setChecked(bool(app.get(key)))

            def _set(v: bool) -> None:
                self.ctl.data["app"][key] = bool(v)
                self.ctl.apply_app_settings()
            box.toggled.connect(_set)
            return box

        section("START")
        self.autostart_box = QCheckBox(f"{APP_NAME} mit Windows starten")
        self.autostart_box.setEnabled(autostart.supported())
        self.autostart_box.setChecked(autostart.is_enabled())
        self.autostart_box.toggled.connect(self._toggle_autostart)
        form.addRow("", self.autostart_box)
        if not autostart.supported():
            form.addRow("", self._hint("Nur unter Windows verfügbar."))

        section("TASTENKÜRZEL")
        self.hotkey_edits: dict[str, QLineEdit] = {}
        self.hotkey_states: dict[str, QLabel] = {}
        buttons = {"peek": ("Jetzt nach vorn holen", self.ctl.peek),
                   "toggle": ("Jetzt aus-/einblenden", self.ctl.toggle_widgets)}
        for name, (key, label) in hotkeys.ACTIONS.items():
            edit = QLineEdit(str(app.get(key, "")))
            edit.setPlaceholderText("leer = kein Kürzel")
            edit.setAccessibleName(f"Tastenkürzel: {label}")
            edit.editingFinished.connect(lambda n=name: self._set_hotkey(n))
            self.hotkey_edits[name] = edit
            parts = [edit]
            if name in buttons:
                btn = QPushButton(buttons[name][0])
                btn.clicked.connect(buttons[name][1])
                parts.append(btn)
            form.addRow(label, self._row(*parts))
            state = self._hint("")
            self.hotkey_states[name] = state
            form.addRow("", state)
        self.hotkey_edit = self.hotkey_edits["peek"]
        form.addRow("", self._hint("Schreibweise wie „Ctrl+Alt+W“ oder „Strg+Umschalt+F9“. Strg+Alt mit Q, E oder M "
                                   "besser meiden: auf der deutschen Tastatur ergibt AltGr (= Strg+Alt) damit @, € "
                                   "und µ."))

        section("SICHTBARKEIT")
        secs = QSpinBox()
        secs.setRange(1, 60)
        secs.setSuffix(" s")
        secs.setValue(int(app.get("peek_seconds", 5)))

        def _secs(v: int) -> None:
            self.ctl.data["app"]["peek_seconds"] = int(v)
            self.ctl.apply_app_settings()
        secs.valueChanged.connect(_secs)
        form.addRow("Im Vordergrund für", secs)
        form.addRow("", app_check("desktop_raise", "Widgets zeigen, sobald der Desktop im Vordergrund ist (z. B. nach Win+D)"))

        section("ENERGIE")
        form.addRow("", app_check("pause_fullscreen", "Pausieren bei Vollbild, Präsentation und gesperrtem Bildschirm"))
        form.addRow("", app_check("save_battery", "Im Akkubetrieb sparen (Messwerte und Musik seltener abfragen)"))
        self.energy_status = self._hint("")
        form.addRow("", self.energy_status)
        self._status_timer = QTimer(self, interval=1000)
        self._status_timer.timeout.connect(self._update_status)
        self._status_timer.start()
        self._update_status()
        return page

    def _build_background_tab(self) -> QWidget:
        from . import background
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 12, 0, 0)
        panel = QFrame()
        panel.setObjectName("panel")
        outer.addWidget(panel)
        outer.addStretch(1)
        form = QFormLayout(panel)
        form.setContentsMargins(20, 16, 20, 16)
        form.setSpacing(12)
        bg = self.ctl.data["background"]

        def section(text: str) -> None:
            lab = QLabel(text)
            lab.setObjectName("section")
            form.addRow(lab)

        section("ART")
        self.bg_mode = QComboBox()
        for key, label in (("off", "Aus (normales Windows-Hintergrundbild)"),
                           ("slideshow", "Diashow: wechselnde Bilder"),
                           ("video", "Video als Live-Hintergrund")):
            self.bg_mode.addItem(label, key)
        self.bg_mode.setCurrentIndex(max(self.bg_mode.findData(bg.get("mode", "off")), 0))
        self.bg_mode.currentIndexChanged.connect(self._bg_mode_changed)
        form.addRow("Hintergrund", self.bg_mode)

        section("DIASHOW")
        self.bg_list = QListWidget()
        self.bg_list.setFixedHeight(130)
        self.bg_list.setTextElideMode(Qt.ElideMiddle)
        form.addRow("Bilder", self.bg_list)
        add = QPushButton("Bilder hinzufügen …")
        add.setObjectName("primary")
        add.clicked.connect(self._bg_add_images)
        rm = QPushButton("Entfernen")
        rm.setObjectName("danger")
        rm.clicked.connect(self._bg_remove_image)
        nxt = QPushButton("Nächstes Bild jetzt")
        nxt.clicked.connect(self._bg_next)
        form.addRow("", self._row(add, rm, nxt))
        self.bg_hours = QDoubleSpinBox()
        self.bg_hours.setRange(0.25, 168)
        self.bg_hours.setSingleStep(0.25)
        self.bg_hours.setDecimals(2)
        self.bg_hours.setSuffix(" Std.")
        self.bg_hours.setValue(float(bg.get("interval_hours", 1.0)))
        self.bg_hours.valueChanged.connect(lambda v: self._bg_set("interval_hours", float(v)))
        form.addRow("Wechsel alle", self.bg_hours)
        shuffle = QCheckBox("Zufällige Reihenfolge")
        shuffle.setChecked(bool(bg.get("shuffle")))
        shuffle.toggled.connect(lambda v: self._bg_set("shuffle", bool(v)))
        form.addRow("", shuffle)
        self.bg_next_label = self._hint("")
        form.addRow("", self.bg_next_label)

        section("VIDEO")
        self.bg_video = QLineEdit(str(bg.get("video", "")))
        self.bg_video.setPlaceholderText("MP4, MKV, WEBM …")
        self.bg_video.setReadOnly(True)
        pick = QPushButton("Video wählen …")
        pick.setObjectName("primary")
        pick.clicked.connect(self._bg_pick_video)
        form.addRow("Datei", self._row(self.bg_video, pick))
        fps = QSpinBox()
        fps.setRange(5, 60)
        fps.setSuffix(" Bilder/s")
        fps.setValue(int(bg.get("video_fps", 30)))
        fps.valueChanged.connect(lambda v: self._bg_set("video_fps", int(v), restart=True))
        form.addRow("Höchstens", fps)
        batt = QCheckBox("Im Akkubetrieb anhalten")
        batt.setChecked(bool(bg.get("video_pause_battery", True)))
        batt.toggled.connect(lambda v: self._bg_set("video_pause_battery", bool(v)))
        form.addRow("", batt)
        form.addRow("", self._hint("Das Video läuft stumm in Endlosschleife hinter den Desktop-Symbolen und hält "
                                   "bei Vollbild-Programmen und gesperrtem Bildschirm an."))
        if not background.winapi.IS_WINDOWS:
            form.addRow("", self._hint("Diashow und Video funktionieren nur unter Windows."))
        self._bg_refresh()
        return page

    def _bg_refresh(self) -> None:
        from . import background
        bg = self.ctl.data["background"]
        self.bg_list.clear()
        for p in bg.get("images", []):
            self.bg_list.addItem(os.path.basename(p))
        if bg.get("mode") == "slideshow" and bg.get("last_change"):
            import time
            secs = background.seconds_until_next(time.time(), float(bg["last_change"]), bg.get("interval_hours", 1))
            self.bg_next_label.setText(f"Nächster Wechsel in etwa {secs / 3600:.1f} Stunden.")
        else:
            self.bg_next_label.setText(f"{len(bg.get('images', []))} Bilder in der Diashow.")

    def _bg_set(self, key: str, value, restart: bool = False) -> None:
        self.ctl.data["background"][key] = value
        if restart and self.ctl.video is not None:
            self.ctl.video.stop()
            self.ctl.video = None
        self.ctl._save()
        self.ctl.apply_background()
        self._bg_refresh()

    def _bg_mode_changed(self, _i: int) -> None:
        self._bg_set("mode", self.bg_mode.currentData())

    def _bg_add_images(self) -> None:
        from . import background
        files, _ = QFileDialog.getOpenFileNames(self, "Bilder für die Diashow", os.path.expanduser("~"),
                                                background.IMAGE_FILTER)
        if files:
            new = background.import_images(files, self.ctl.background_dir)
            imgs = self.ctl.data["background"].setdefault("images", [])
            imgs += [p for p in new if p not in imgs]
            if self.ctl.data["background"].get("mode") == "off":
                self.bg_mode.setCurrentIndex(self.bg_mode.findData("slideshow"))
            self._bg_set("images", imgs)

    def _bg_remove_image(self) -> None:
        row = self.bg_list.currentRow()
        imgs = self.ctl.data["background"].get("images", [])
        if 0 <= row < len(imgs):
            del imgs[row]
            self._bg_set("images", imgs)

    def _bg_next(self) -> None:
        if self.ctl.slideshow is not None:
            self.ctl.slideshow.next_now()
        self._bg_refresh()

    def _bg_pick_video(self) -> None:
        from . import background
        fn, _ = QFileDialog.getOpenFileName(self, "Video als Hintergrund", os.path.expanduser("~"),
                                            background.VIDEO_FILTER)
        if fn:
            self.bg_video.setText(os.path.normpath(fn))
            self.ctl.data["background"]["video"] = os.path.normpath(fn)
            self.bg_mode.setCurrentIndex(self.bg_mode.findData("video"))
            self._bg_set("video", os.path.normpath(fn), restart=True)

    def _hint(self, text: str) -> QLabel:
        lab = QLabel(text)
        lab.setObjectName("subtitle")
        lab.setWordWrap(True)
        return lab

    def _toggle_autostart(self, on: bool) -> None:
        default = config.default_config_path()
        cfg = None if self.ctl.path == default else self.ctl.path
        try:
            autostart.enable(cfg) if on else autostart.disable()
        except OSError as exc:
            self.autostart_box.blockSignals(True)
            self.autostart_box.setChecked(autostart.is_enabled())
            self.autostart_box.blockSignals(False)
            self.energy_status.setText(f"Autostart konnte nicht geändert werden: {exc}")

    def _set_hotkey(self, name: str = "peek") -> None:
        key = hotkeys.ACTIONS[name][0]
        text = self.hotkey_edits[name].text().strip()
        if text == self.ctl.data["app"].get(key, ""):
            return
        self.ctl.data["app"][key] = text
        self.ctl.apply_app_settings()
        self._update_status()

    def _update_status(self) -> None:
        hk = self.ctl.hotkey
        for name, (key, _label) in hotkeys.ACTIONS.items():
            if not self.ctl.data["app"].get(key):
                text = "Kein Kürzel gesetzt; das Tray-Menü kann das ebenfalls."
            elif hk.is_active(name):
                text = "Aktiv."
            else:
                text = f"Nicht aktiv: {hk.errors.get(name) or 'unbekannter Grund'}"
            self.hotkey_states[name].setText(text)
        if self.ctl.paused:
            self.energy_status.setText(f"Pausiert: {self.ctl.pause_reason}")
        elif self.ctl.saving:
            self.energy_status.setText("Sparmodus aktiv (Akkubetrieb).")
        else:
            self.energy_status.setText("Widgets laufen normal.")

    # -------------------------------------------------------------- Inhalte
    @property
    def widgets(self) -> list[dict]:
        return self.ctl.data["widgets"]

    @property
    def theme(self) -> dict:
        """Design der Variante, die gerade wirkt (dunkel oder hell)."""
        return self.ctl.data.setdefault(self.ctl.theme_key, {})

    def refresh(self) -> None:
        """Liste und Design-Seite aus der aktuellen Konfiguration neu aufbauen."""
        row = max(self.list.currentRow(), 0)
        self.list.blockSignals(True)
        self.list.clear()
        for spec in self.widgets:
            item = QListWidgetItem(type_icon(spec.get("type", "")), self._label(spec))
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if spec.get("enabled", True) else Qt.Unchecked)
            self.list.addItem(item)
        self.list.blockSignals(False)
        if self.widgets:
            self.list.setCurrentRow(min(row, len(self.widgets) - 1))
            self._select(self.list.currentRow())
        else:
            self.editor_area.setWidget(QLabel("Noch keine Widgets – oben links „+ Widget“."))
        self._fill_design()
        locked = all(s.get("locked") for s in self.widgets) if self.widgets else False
        self.lock_all_btn.setText("Alle entsperren" if locked else "Alle sperren")

    def _label(self, spec: dict) -> str:
        name = config.TYPE_NAMES.get(spec.get("type"), spec.get("type", "?"))
        extra = spec.get("caption") or (spec.get("text", "")[:18] if spec.get("type") == "text" else "")
        lock = "  🔒" if spec.get("locked") else ""
        return f"{name}{' – ' + extra if extra else ''}{lock}"

    def _changed(self, rebuild: bool = True) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self.widgets):
            self.list.blockSignals(True)
            self.list.item(row).setText(self._label(self.widgets[row]))
            self.list.blockSignals(False)
            spec = self.widgets[row]
            if all(spec is not d for d in self._dirty):
                self._dirty.append(spec)
        self._save_timer.start()

    def _flush(self) -> None:
        """Gesammelte Änderungen speichern und nur Betroffenes neu zeichnen."""
        specs, self._dirty = self._dirty, []
        if self._theme_dirty:
            self._theme_dirty = False
            self.ctl.apply(rebuild=True)
        else:
            self.ctl.apply(specs=specs)

    # ------------------------------------------------------------ Aktionen
    def _item_toggled(self, item: QListWidgetItem) -> None:
        row = self.list.row(item)
        self.widgets[row]["enabled"] = item.checkState() == Qt.Checked
        self.ctl.apply(specs=[self.widgets[row]])

    def _add(self, kind: str) -> None:
        spec = copy.deepcopy(config.NEW_WIDGET[kind])
        n = len(self.widgets)
        spec.update({"x": 160 + 30 * (n % 10), "y": 160 + 30 * (n % 10), "enabled": True})
        self.widgets.append(spec)
        self.ctl.apply(specs=[spec])
        self.refresh()
        self.list.setCurrentRow(len(self.widgets) - 1)

    def _duplicate(self) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self.widgets):
            spec = copy.deepcopy(self.widgets[row])
            spec["x"] = int(spec.get("x", 100)) + 30
            spec["y"] = int(spec.get("y", 100)) + 30
            self.widgets.insert(row + 1, spec)
            self.ctl.apply(specs=[spec])
            self.refresh()
            self.list.setCurrentRow(row + 1)

    def _remove(self) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self.widgets):
            spec = self.widgets.pop(row)
            self.ctl.apply(specs=[spec])
            self.refresh()

    def _lock_all(self) -> None:
        value = not all(s.get("locked") for s in self.widgets)
        for s in self.widgets:
            s["locked"] = value
        self.ctl.apply()
        for w in self.ctl.widgets:
            w._update_lock_button()
        self.refresh()

    # --------------------------------------------------------- Widget-Editor
    def _select(self, row: int) -> None:
        if not (0 <= row < len(self.widgets)):
            return
        spec = self.widgets[row]
        panel = QFrame()
        panel.setObjectName("panel")
        form = QFormLayout(panel)
        form.setContentsMargins(20, 16, 20, 16)
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        def section(text: str) -> None:
            lab = QLabel(text.upper())
            lab.setObjectName("section")
            form.addRow(lab)

        def setter(key: str, cast=lambda v: v, rebuild: bool = True):
            def _set(value):
                value = cast(value)
                if value in (None, ""):
                    spec.pop(key, None)
                else:
                    spec[key] = value
                self._changed(rebuild)
            return _set

        def line(key: str, placeholder: str = "") -> QLineEdit:
            w = QLineEdit(str(spec.get(key, "")))
            w.setPlaceholderText(placeholder)
            w.textChanged.connect(setter(key))
            return w

        def spin(key: str, lo: int, hi: int, default: int, suffix: str = "") -> QSpinBox:
            w = QSpinBox()
            w.setRange(lo, hi)
            w.setValue(int(spec.get(key, default)))
            w.setSuffix(suffix)
            w.valueChanged.connect(setter(key, int))
            return w

        def check(key: str, text: str, default: bool = False) -> QCheckBox:
            w = QCheckBox(text)
            w.setChecked(bool(spec.get(key, default)))
            w.toggled.connect(setter(key, bool))
            return w

        kind = spec.get("type")
        section(config.TYPE_NAMES.get(kind, kind or "Widget"))
        form.addRow("", check("locked", "Position sperren (Schloss oben rechts)"))
        layer = QComboBox()
        layer.addItems(["Hinter den Fenstern (Desktop)", "Immer im Vordergrund"])
        layer.setCurrentIndex(1 if spec.get("layer") == "top" else 0)
        layer.currentIndexChanged.connect(lambda i: setter("layer")("top" if i else ""))
        form.addRow("Ebene", layer)

        # --- typabhängige Felder
        if kind == "clock":
            form.addRow("Format", line("format", "HH:mm"))
            form.addRow("", check("seconds", "Sekunden anzeigen"))
            form.addRow("", check("calendar", "Klick öffnet den Kalender", True))
        elif kind == "date":
            form.addRow("Format", line("format", "dddd, d. MMMM yyyy"))
            form.addRow("", check("calendar", "Klick öffnet den Kalender", True))
        elif kind == "network":
            form.addRow("Titel", line("title", "Netzwerk"))
            nics = QComboBox()
            nics.addItem("Alle zusammen", "")
            try:
                import psutil
                for nic in sorted(psutil.net_io_counters(pernic=True)):
                    nics.addItem(nic, nic)
            except Exception:
                pass
            current = spec.get("interface", "")
            if current and nics.findData(current) < 0:
                nics.addItem(current, current)
            nics.setCurrentIndex(max(nics.findData(current), 0))
            nics.currentIndexChanged.connect(lambda _i: setter("interface")(nics.currentData()))
            form.addRow("Netzwerkkarte", nics)
            form.addRow("", check("graph", "Verlauf der letzten Minute zeigen", True))
            form.addRow("Takt", spin("interval_ms", 500, 10000, 1000, " ms"))
        elif kind == "battery":
            form.addRow("Titel", line("title", "Akku"))
            form.addRow("", self._hint("Zeigt Ladestand, Netzteil und Restlaufzeit. Auf Rechnern ohne Akku steht "
                                       "dort „kein Akku gefunden“."))
        elif kind == "text":
            text = QPlainTextEdit(str(spec.get("text", "")))
            text.setFixedHeight(80)
            text.textChanged.connect(lambda: setter("text")(text.toPlainText()))
            form.addRow("Text", text)
            form.addRow("", check("bold", "Fett"))
            form.addRow("", check("wrap", "Zeilenumbruch"))
        elif kind == "system":
            form.addRow("Titel", line("title", "System"))
            form.addRow("Takt", spin("interval_ms", 250, 10000, 1000, " ms"))
        elif kind == "disk":
            form.addRow("Laufwerk", line("path", "C:\\"))
            form.addRow("Beschriftung", line("label", "C:"))
        elif kind == "bigday":
            form.addRow("", check("show_date", "Datum anzeigen", True))
            form.addRow("", check("show_time", "Uhrzeit anzeigen", True))
            form.addRow("", check("lambda_a", "A ohne Querstrich (Λ)", True))
            form.addRow("", check("time_dashes", "Striche um die Uhrzeit", True))
            form.addRow("", check("cutout", "Ohne Karte (frei schwebend)", True))
            form.addRow("", check("calendar", "Klick öffnet den Kalender", True))
            form.addRow("Datumsformat", line("date_format", "d. MMMM, yyyy"))
            form.addRow("Zeitformat", line("time_format", "HH:mm"))
            spacing = QSlider(Qt.Horizontal)
            spacing.setRange(0, 120)
            spacing.setValue(int(float(spec.get("spacing", 0.45)) * 100))
            spacing.valueChanged.connect(lambda v: setter("spacing")(v / 100))
            form.addRow("Zeichenabstand", spacing)
            form.addRow("Uhrzeit-Farbe", self._color_row(spec, "time_color", style.YELLOW))
        elif kind == "media":
            form.addRow("Breite", spin("width", 220, 800, 300, " px"))
            form.addRow("Cover", spin("cover", 32, 200, 64, " px"))
            hint = QLabel("Zeigt, was gerade in Spotify, im Browser usw. läuft (Windows-Mediensteuerung). "
                          "Ein Klick auf den Fortschrittsbalken spult, wenn der Player das erlaubt.")
            hint.setObjectName("subtitle")
            hint.setWordWrap(True)
            form.addRow("", hint)
        elif kind == "image":
            path_edit = line("path", "PNG mit transparentem Hintergrund")
            pick = QPushButton("Bild…")
            pick.clicked.connect(lambda: self._browse_image(path_edit))
            builtin = QComboBox()
            builtin.addItems(["Mitgeliefert …", "Ordner", "Web"])
            builtin.currentIndexChanged.connect(
                lambda i: i and path_edit.setText(["", "deskwerk:ordner.png", "deskwerk:web.png"][i]))
            form.addRow("Bild", self._row(path_edit, pick, builtin))
            form.addRow("Breite", spin("width", 16, 1600, 128, " px"))
            form.addRow("", check("cutout", "Ausgeschnitten (ohne Karte, nur das Bild)", True))
            form.addRow("Beschriftung", line("caption", "optional"))
            link_edit = line("link", "https://…  oder  C:\\Pfad\\Datei / Programm.exe")
            f_btn = QPushButton("Datei/Programm…")
            f_btn.clicked.connect(lambda: self._browse_target(link_edit, folder=False))
            d_btn = QPushButton("Ordner…")
            d_btn.clicked.connect(lambda: self._browse_target(link_edit, folder=True))
            form.addRow("Link", link_edit)
            form.addRow("", self._row(f_btn, d_btn))
            hint = QLabel("Klick auf das Bild öffnet den Link. Zum Verschieben ziehen.")
            hint.setObjectName("subtitle")
            form.addRow("", hint)

        # --- Aussehen
        section("Aussehen")
        if kind != "image":
            fonts = FontCombo(self.families, spec.get("font"), allow_default=True)
            fonts.currentIndexChanged.connect(lambda _i: setter("font")(fonts.currentData()))
            form.addRow("Schrift", fonts)
            weight = QComboBox()
            names = [("", "Standard"), ("thin", "Hauchdünn"), ("extralight", "Extra dünn"),
                     ("light", "Dünn"), ("regular", "Normal"), ("bold", "Fett")]
            for key, label in names:
                weight.addItem(label, key)
            weight.setCurrentIndex(max(weight.findData(spec.get("weight", "")), 0))
            weight.currentIndexChanged.connect(lambda _i: setter("weight")(weight.currentData()))
            form.addRow("Stärke", weight)
        default_size = {"clock": 48, "text": 16, "image": 11, "bigday": 64}.get(kind, 14)
        if kind in ("clock", "date", "text", "image", "bigday", "media"):
            form.addRow("Schriftgröße", spin("size", 6, 200, default_size, " pt"))
        form.addRow("Textfarbe", self._color_row(spec, "color", style.TEXT))
        if kind in ("system", "disk", "network", "battery"):
            form.addRow("Balken", self._color_row(spec, "accent2", style.BLUE, extra=("accent3", style.PURPLE)))
        if kind not in ("image", "bigday") or not spec.get("cutout", True):
            form.addRow("Hintergrund", self._color_row(spec, "background", self.theme.get("background"), alpha=True))
            form.addRow("Rahmen", self._color_row(spec, "border", self.theme.get("border"), alpha=True))
        opacity = QSlider(Qt.Horizontal)
        opacity.setRange(20, 100)
        opacity.setValue(int(float(spec.get("opacity", 1.0)) * 100))
        opacity.valueChanged.connect(lambda v: setter("opacity")(None if v == 100 else v / 100))
        form.addRow("Deckkraft", opacity)

        self.editor_area.setWidget(panel)

    def _row(self, *widgets) -> QWidget:
        box = QWidget()
        box.setObjectName("row")
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        for w in widgets:
            lay.addWidget(w, 1 if isinstance(w, QLineEdit) else 0)
        return box

    def _color_row(self, spec: dict, key: str, default: str, alpha: bool = False, extra=None) -> QWidget:
        widgets = []
        for k, d in [(key, default)] + ([extra] if extra else []):
            def make(k=k):
                def _set(v):
                    spec[k] = v
                    self._changed()
                return _set
            widgets.append(ColorButton(spec.get(k, self.theme.get(k, d)), make(), alpha))
        reset = QPushButton("Standard")
        keys = [key] + ([extra[0]] if extra else [])

        def _reset():
            for k in keys:
                spec.pop(k, None)
            self._changed()
            self._select(self.list.currentRow())
        reset.clicked.connect(_reset)
        widgets.append(reset)
        box = self._row(*widgets)
        box.layout().addStretch(1)
        return box

    def _browse_image(self, edit: QLineEdit) -> None:
        fn, _ = QFileDialog.getOpenFileName(self, "Bild wählen", os.path.expanduser("~"),
                                            "Bilder (*.png *.webp *.jpg *.jpeg *.bmp *.gif *.ico)")
        if fn:
            edit.setText(fn)

    def _browse_target(self, edit: QLineEdit, folder: bool) -> None:
        if folder:
            fn = QFileDialog.getExistingDirectory(self, "Ordner wählen", os.path.expanduser("~"))
        else:
            fn, _ = QFileDialog.getOpenFileName(self, "Datei oder Programm wählen", os.path.expanduser("~"))
        if fn:
            edit.setText(os.path.normpath(fn))

    # ------------------------------------------------------------- Design
    def _fill_design(self) -> None:
        form = self.design_form
        while form.rowCount():
            form.removeRow(0)
        theme = self.theme

        def set_theme(key):
            def _set(v):
                theme[key] = v
                self._theme_dirty = True
                self._save_timer.start()
            return _set

        app = self.ctl.data["app"]
        lab = QLabel("HELL UND DUNKEL")
        lab.setObjectName("section")
        form.addRow(lab)
        mode = QComboBox()
        for key, label in (("dark", "Dunkel"), ("light", "Hell"), ("auto", "Wie Windows (hell oder dunkel)")):
            mode.addItem(label, key)
        mode.setCurrentIndex(max(mode.findData(app.get("theme_mode", "dark")), 0))
        mode.currentIndexChanged.connect(lambda _i: self._set_appearance("theme_mode", mode.currentData()))
        form.addRow("Darstellung", mode)
        accent_box = QCheckBox("Akzentfarbe aus dem Hintergrundbild übernehmen")
        accent_box.setChecked(bool(app.get("accent_from_wallpaper")))
        accent_box.toggled.connect(lambda v: self._set_appearance("accent_from_wallpaper", bool(v)))
        form.addRow("", accent_box)
        if app.get("accent_from_wallpaper"):
            if self.ctl.wallpaper_accent:
                info = (f"Aktuelle Akzentfarbe aus dem Bild: {self.ctl.wallpaper_accent}. "
                        "Sie wird alle 30 Sekunden und bei jedem Diashow-Wechsel geprüft.")
            else:
                info = ("Keine Farbe gefunden: kein Hintergrundbild lesbar (z. B. bei Video-Hintergrund) "
                        "oder das Bild hat keine kräftigen Farben. Es gilt der Akzent unten.")
            form.addRow("", self._hint(info))
        variant = "helle" if self.ctl.theme_mode == "light" else "dunkle"
        lab = QLabel(f"STANDARD FÜR ALLE WIDGETS ({variant.upper()} VARIANTE)")
        lab.setObjectName("section")
        form.addRow(lab)
        form.addRow("", self._hint(f"Du bearbeitest die {variant} Variante, weil sie gerade wirkt. "
                                   "Farben, die ein einzelnes Widget selbst festlegt, gelten in beiden Varianten."))
        fonts = FontCombo(self.families, theme.get("font"), allow_default=False)
        fonts.currentIndexChanged.connect(lambda _i: set_theme("font")(fonts.currentData()))
        form.addRow("Schrift", fonts)
        for key, label, alpha in (("color", "Textfarbe", False), ("accent", "Akzent (Titel)", False),
                                  ("accent2", "Balken links", False), ("accent3", "Balken rechts", False),
                                  ("background", "Hintergrund", True), ("border", "Rahmen", True)):
            btn = ColorButton(theme.get(key, style.WIDGET_THEME.get(key, style.TEXT)), set_theme(key), alpha)
            row = self._row(btn)
            row.layout().addStretch(1)
            form.addRow(label, row)
        radius = QSpinBox()
        radius.setRange(0, 40)
        radius.setSuffix(" px")
        radius.setValue(int(theme.get("radius", 16)))
        radius.valueChanged.connect(set_theme("radius"))
        form.addRow("Ecken-Radius", radius)

        scheme = QPushButton("Farbschema Blau · Gelb · Lila · Schwarz anwenden")
        scheme.setObjectName("primary")
        scheme.clicked.connect(self._apply_scheme)
        form.addRow("", scheme)
        note = QLabel("Setzt die Standardfarben zurück. Farben, die ein einzelnes Widget\n"
                      "selbst festlegt, bleiben erhalten.")
        note.setObjectName("subtitle")
        form.addRow("", note)
        lic = QLabel("Schriften: 20 Schriften unter der SIL Open Font License 1.1, Lizenztexte im Ordner fonts.")
        lic.setObjectName("subtitle")
        form.addRow("", lic)

    def _set_appearance(self, key: str, value) -> None:
        self.ctl.data["app"][key] = value

        def _later() -> None:  # erst nach dem Signal: _fill_design ersetzt das auslösende Feld
            self.ctl.apply_appearance()
            self._fill_design()
        QTimer.singleShot(0, _later)

    def _apply_scheme(self) -> None:
        base = appearance.LIGHT_THEME if self.ctl.theme_mode == "light" else style.WIDGET_THEME
        self.theme.update(copy.deepcopy(base))
        self.ctl.apply(rebuild=True)
        self._fill_design()

    def closeEvent(self, event) -> None:
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._flush()
        super().closeEvent(event)


__all__ = ["SettingsWindow", "paths"]
