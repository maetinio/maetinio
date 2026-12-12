"""Ende-zu-Ende-Test des Musik-Widgets auf einem Windows-Rechner (CI).

Startet über Windows.Media.Playback eine eigene Wiedergabe mit bekanntem
Titel, prüft dann, ob Deskwerks MediaBackend genau diesen Titel sieht und ob
Play/Pause ankommt. Schreibt das Ergebnis als JSON nach argv[1].
"""
import json
import math
import os
import struct
import sys
import tempfile
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from winrt.windows.foundation import Uri
from winrt.windows.media import MediaPlaybackType
from winrt.windows.media.core import MediaSource
from winrt.windows.media.playback import MediaPlayer

from PySide6.QtCore import QCoreApplication, QTimer
from deskwerk.media import MediaBackend

out = Path(sys.argv[1])
wav = Path(tempfile.gettempdir()) / "deskwerk-test.wav"
with wave.open(str(wav), "wb") as w:  # 60 s leiser Ton
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes(b"".join(struct.pack("<h", int(800 * math.sin(i / 20))) for i in range(22050 * 60)))

player = MediaPlayer()
player.source = MediaSource.create_from_uri(Uri(wav.as_uri()))
du = player.system_media_transport_controls.display_updater
du.type = MediaPlaybackType.MUSIC
du.music_properties.title = "Deskwerk Testtitel"
du.music_properties.artist = "Deskwerk CI"
du.update()
player.play()

app = QCoreApplication([])
backend = MediaBackend.instance()
log = []
result = {"seen_title": None, "seen_artist": None, "playing_before": None, "playing_after_toggle": None}
backend.updated.connect(lambda s: log.append({k: v for k, v in s.items() if k != "thumbnail"}))


def check_title():
    s = backend.state
    result["seen_title"], result["seen_artist"] = s.get("title"), s.get("artist")
    result["playing_before"] = s.get("playing")
    backend.command("toggle")
    QTimer.singleShot(3000, check_toggle)


def check_toggle():
    result["playing_after_toggle"] = backend.state.get("playing")
    result["last_states"] = log[-3:]
    out.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    app.quit()


QTimer.singleShot(6000, check_title)
app.exec()
print(out.read_text(encoding="utf-8"))
