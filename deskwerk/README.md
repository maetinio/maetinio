# Deskwerk

Ein eigenes, kleines Programm für Desktop-Widgets unter Windows: randlose,
halbtransparente Kacheln (Uhr, Datum, CPU/RAM, Laufwerk, Text, Bild), die auf
dem Desktop liegen, sich mit der Maus verschieben lassen und über eine
JSON-Datei konfiguriert werden. Version 1.0.

![Beispiel](docs/screenshot.png)

*Der Screenshot stammt aus einem Linux-Testlauf (Qt-Plattform „offscreen“, die
Widgets wurden auf einen Farbverlauf montiert).*

## Starten mit der fertigen EXE (Windows)

Der Workflow `.github/workflows/deskwerk-windows.yml` baut bei jeder Änderung
auf einem Windows-Server von GitHub eine `Deskwerk.exe` (PyInstaller, eine
Datei, ohne Konsolenfenster), startet sie dort testweise und legt sie als
Artefakt **Deskwerk-windows** ab (GitHub → Actions → letzter Lauf → Artifacts).
ZIP entpacken, `Deskwerk.exe` doppelklicken. Python ist dafür nicht nötig.

Windows SmartScreen kann beim ersten Start warnen, weil die EXE nicht signiert
ist („Weitere Informationen“ → „Trotzdem ausführen“).

## Starten aus dem Quellcode (Windows)

Voraussetzung: Python 3.10 oder neuer von python.org.

```bat
cd deskwerk
py -m pip install -r requirements.txt
py -m deskwerk
```

Ohne Konsolenfenster: `run.pyw` doppelklicken (wird mit `pythonw` geöffnet).

Beim ersten Start legt Deskwerk `%APPDATA%\Deskwerk\config.json` mit fünf
Beispiel-Widgets an. Eine andere Datei lässt sich als Argument übergeben:
`py -m deskwerk C:\pfad\meine-config.json`.

## Bedienung

- **Linke Maustaste gedrückt halten** verschiebt ein Widget. Die neue Position
  wird sofort in die Konfiguration geschrieben.
- **Rechtsklick auf ein Widget:** Position sperren, Konfiguration öffnen,
  neu laden, beenden.
- **Tray-Symbol** (Infobereich der Taskleiste): dasselbe Menü.
- **Konfiguration speichern** lädt alle Widgets automatisch neu.

## Konfiguration

Siehe `config.example.json`. Oben steht ein `theme`, darunter die Liste
`widgets`. Jeder Eintrag braucht `type`, `x` und `y`; alle Theme-Werte können
pro Widget überschrieben werden.

| `type`   | Wichtige Optionen |
|----------|-------------------|
| `clock`  | `format` (Qt-Zeitformat, z. B. `HH:mm`), `seconds`, `size` |
| `date`   | `format` (z. B. `dddd, d. MMMM yyyy`), `locale` (Standard `de_DE`) |
| `system` | `interval_ms`, `title`, `bar_width` |
| `disk`   | `path` (z. B. `C:\\`), `label` |
| `text`   | `text`, `size`, `bold`, `wrap`, `width` |
| `image`  | `path`, `width` |

Für alle Widgets: `opacity` (0–1), `background` (CSS-Farbe, z. B.
`rgba(0,0,0,120)`), `color`, `accent`, `font`, `radius`, `padding`,
`layer` (`bottom` = unter normalen Fenstern, `top` = immer im Vordergrund),
`locked`, `enabled`.

## Mit Windows starten

Eine Verknüpfung auf `Deskwerk.exe` (oder `run.pyw`) in den Autostart-Ordner des Benutzers legen
(`Win + R`, `shell:startup` eingeben, Verknüpfung hineinkopieren). Danach
erscheint Deskwerk in der Windows-Liste der Autostart-Apps und lässt sich dort
abschalten; Microsoft beschreibt diese Liste unter „Configure Startup
applications in Windows“: https://support.microsoft.com/en-us/help/4558286

## Technik und warum

- **Python + PySide6 (Qt 6):** Qt bietet randlose (`Qt.FramelessWindowHint`),
  durchsichtige (`Qt.WA_TranslucentBackground`) und taskleistenlose
  (`Qt.Tool`) Fenster direkt an, siehe Qt-Doku zu
  [`Qt::WindowType`](https://doc.qt.io/qt-6/qt.html#WindowType-enum) und
  [`Qt::WidgetAttribute`](https://doc.qt.io/qt-6/qt.html#WidgetAttribute-enum).
  Qt läuft auch unter Linux, deshalb ließ sich das MVP in der
  Cloud-Arbeitsumgebung testen.
- **psutil** liefert CPU-, RAM- und Laufwerkswerte plattformübergreifend:
  https://psutil.readthedocs.io/
- Jedes Widget ist ein eigenes Fenster; ein Widget-Typ ist eine kleine Klasse in
  `deskwerk/widgets/basic.py`, eingetragen in `REGISTRY`.

## Bekannte Grenzen (ungeprüft unter Windows)

- Die Widgets nutzen `Qt.WindowStaysOnBottomHint`. Ob sie unter Windows
  zuverlässig hinter allen Fenstern bleiben und wie sie auf `Win + D`
  reagieren, ist nicht getestet.
- Kein Klick-durch-Modus, keine Skins mit eigenen Skripten, kein Installer.
- Der automatische Test prüft nur, dass Programm und EXE unter Windows starten
  und fünf Widgets anzeigen; Verschieben und Tray-Menü sind dort nicht
  automatisch getestet.

## Selbsttest

Ist die Umgebungsvariable `DESKWERK_SELFTEST` auf einen Dateipfad gesetzt,
schreibt Deskwerk nach drei Sekunden einen kurzen JSON-Bericht (Version,
geladene Widgets, Anzahl sichtbarer Fenster) dorthin und beendet sich. Das
nutzt der Windows-Workflow.
