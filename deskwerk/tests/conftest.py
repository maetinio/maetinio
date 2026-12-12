import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    from deskwerk import fonts
    fonts.load_all()
    yield app


@pytest.fixture
def make_app(qapp, tmp_path):
    """Startet einen Deskwerk-Controller mit eigener Konfiguration im Temp-Ordner."""
    from deskwerk.app import Deskwerk
    created = []

    def _make(data=None):
        path = tmp_path / "config.json"
        if data is not None:
            from deskwerk import config
            config.save(path, data)
        dw = Deskwerk(qapp, path, [])
        created.append(dw)
        return dw
    yield _make
    for dw in created:
        dw.monitor.stop()
        dw.hotkey.stop()
        for w in dw.widgets:
            w.stop()
            w.close()
        if dw.tray:
            dw.tray.hide()
