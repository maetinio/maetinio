"""Anbindung an die laufende Medienwiedergabe von Windows.

Windows sammelt alle Player, die sich bei den System-Mediensteuerelementen
anmelden (u. a. Spotify, Browser mit YouTube, Windows-Mediaplayer), unter
GlobalSystemMediaTransportControlsSessionManager. Deskwerk liest dort Titel,
Interpret, Cover und Fortschritt der aktuellen Sitzung und schickt Play/Pause,
Weiter, Zurück und (seit 1.5) Spulen dorthin. Python-Zugriff über die pywinrt-Pakete
(winrt-Windows.Media.Control, https://github.com/pywinrt/pywinrt).
"""
from __future__ import annotations

import asyncio
import datetime as dt
import sys
import threading

from PySide6.QtCore import QObject, Signal

AVAILABLE = False
IMPORT_ERROR = ""
if sys.platform == "win32":
    try:
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as SessionManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
        )
        from winrt.windows.storage.streams import Buffer, InputStreamOptions
        AVAILABLE = True
    except Exception as exc:  # Paket fehlt oder Windows zu alt
        IMPORT_ERROR = f"{type(exc).__name__}: {exc}"
else:
    IMPORT_ERROR = "nur unter Windows"


def _seconds(value) -> float:
    if value is None:
        return 0.0
    if isinstance(value, dt.timedelta):
        return value.total_seconds()
    return float(getattr(value, "duration", 0)) / 10_000_000  # TimeSpan in 100 ns


def seek_ticks(start_seconds: float, target_seconds: float) -> int:
    """Zielposition in Ticks (100 ns) für TryChangePlaybackPositionAsync."""
    return int(round((float(start_seconds) + max(0.0, float(target_seconds))) * 10_000_000))


class MediaBackend(QObject):
    """Fragt die aktuelle Sitzung im Hintergrund ab (eigener Thread)."""

    updated = Signal(dict)
    _instance: "MediaBackend | None" = None

    @classmethod
    def instance(cls) -> "MediaBackend":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        super().__init__()
        self.state: dict = {"available": AVAILABLE, "error": IMPORT_ERROR, "active": False}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._manager = None
        self._thumb_key = None
        self._thumb = b""
        #: vom Energie-Wächter gesetzt: pausiert = keine Abfragen, sparen = alle 3 s
        self.paused = False
        self.saving = False
        if AVAILABLE:
            threading.Thread(target=self._run, name="deskwerk-media", daemon=True).start()

    # --- Befehle aus der Oberfläche --------------------------------------
    def command(self, name: str, value: float | None = None) -> None:
        """toggle, next, previous oder seek (value = Sekunden ab Titelanfang)."""
        if self._loop is not None:
            asyncio.run_coroutine_threadsafe(self._command(name, value), self._loop)

    async def _command(self, name: str, value: float | None = None) -> None:
        session = self._manager.get_current_session() if self._manager else None
        if session is None:
            return
        if name == "toggle":
            await session.try_toggle_play_pause_async()
        elif name == "next":
            await session.try_skip_next_async()
        elif name == "previous":
            await session.try_skip_previous_async()
        elif name == "seek" and value is not None:
            # TryChangePlaybackPositionAsync erwartet Ticks (100 ns), gemessen wie StartTime/Position
            start = _seconds(session.get_timeline_properties().start_time)
            await session.try_change_playback_position_async(seek_ticks(start, value))
        await asyncio.sleep(0.25)
        await self._poll()

    # --- Hintergrund-Schleife --------------------------------------------
    def _run(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._main())

    async def _main(self) -> None:
        try:
            self._manager = await SessionManager.request_async()
        except Exception as exc:
            self._emit({"available": False, "error": f"{type(exc).__name__}: {exc}", "active": False})
            return
        while True:
            if not self.paused:
                try:
                    await self._poll()
                except Exception as exc:  # eine fehlerhafte Sitzung darf nichts lahmlegen
                    self._emit({"available": True, "error": f"{type(exc).__name__}: {exc}", "active": False})
            await asyncio.sleep(3.0 if self.saving else 1.0)

    async def _poll(self) -> None:
        session = self._manager.get_current_session()
        if session is None:
            self._emit({"available": True, "error": "", "active": False})
            return
        props = await session.try_get_media_properties_async()
        playback = session.get_playback_info()
        timeline = session.get_timeline_properties()
        title = props.title or ""
        artist = props.artist or props.album_artist or ""
        key = (session.source_app_user_model_id, title, artist)
        if key != self._thumb_key:
            self._thumb_key = key
            self._thumb = await self._read_thumbnail(props.thumbnail)
        updated = getattr(timeline, "last_updated_time", None)
        controls = getattr(playback, "controls", None)
        self._emit({
            "available": True,
            "error": "",
            "active": True,
            "app": session.source_app_user_model_id or "",
            "title": title,
            "artist": artist,
            "album": props.album_title or "",
            "playing": playback.playback_status == PlaybackStatus.PLAYING,
            # meldet der Player, ob er Spulen erlaubt (IsPlaybackPositionEnabled)
            "can_seek": bool(getattr(controls, "is_playback_position_enabled", False)),
            "position": _seconds(timeline.position),
            "duration": _seconds(timeline.end_time) - _seconds(timeline.start_time),
            "updated": updated.timestamp() if isinstance(updated, dt.datetime) else None,
            "thumbnail": self._thumb,
        })

    async def _read_thumbnail(self, ref) -> bytes:
        if ref is None:
            return b""
        try:
            stream = await ref.open_read_async()
            size = int(stream.size)
            if not size:
                return b""
            buf = Buffer(size)
            result = await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
            return bytes(memoryview(result))[: result.length]
        except Exception:
            return b""

    def _emit(self, state: dict) -> None:
        self.state = state
        self.updated.emit(state)
