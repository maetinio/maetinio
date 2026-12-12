# Deskwerk

Ein eigenes, kleines Programm für Desktop-Widgets unter Windows: randlose,
halbtransparente Kacheln (Uhr, Datum, CPU/RAM, Laufwerk, Text, Bild), die auf
dem Desktop liegen, sich mit der Maus verschieben lassen und über eine
JSON-Datei konfiguriert werden. Version 1.1.

![Beispiel](docs/screenshot.png)

![Einstellungsfenster](docs/einstellungen.png)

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

- **Einstellungen:** Klick auf das Deskwerk-Symbol im Infobereich der
  Taskleiste (bei Bedarf über den Pfeil `^` ausklappen). Beim allerersten
  Start öffnet sich das Fenster von selbst.
  - Tab **Widgets:** Häkchen = auf dem Desktop sichtbar. „+ Widget“ legt neue
    an, „Kopie“ und „Löschen“ wirken auf das markierte. Rechts lassen sich
    Text, Format, Schrift, Farben, Deckkraft und Ebene einstellen.
  - Tab **Design:** Standard-Schrift und -Farben für alle Widgets, dazu der
    Knopf für das Farbschema Blau · Gelb · Lila · Schwarz.
- **Schloss oben rechts** erscheint, wenn die Maus über einem Widget ist.
  Klick sperrt bzw. entsperrt das Verschieben (gelbes Schloss = gesperrt).
- **Linke Maustaste gedrückt halten** verschiebt ein Widget; die Position wird
  sofort gespeichert.
- **Bild-Verknüpfungen:** ein Klick öffnet den hinterlegten Link (Webseite,
  Datei, Ordner oder Programm), Ziehen verschiebt nur.
- **Rechtsklick auf ein Widget:** sperren, vom Desktop nehmen, Einstellungen,
  alle sperren, Konfigurationsdatei öffnen, neu laden, beenden.
- Wer die JSON-Datei von Hand ändert: Speichern lädt alle Widgets neu.

## Schriften

20 Schriften werden mitgeliefert und stehen in jeder Schriftauswahl:
Audiowide, Bebas Neue, Bungee, Comfortaa, Exo 2, Inter, JetBrains Mono, Lato,
Montserrat, Nunito, Orbitron, Oswald, Pacifico, Poppins, Press Start 2P,
Quicksand, Rajdhani, Raleway, Righteous, Space Grotesk.

Alle stehen unter der SIL Open Font License 1.1, die das Weitergeben zusammen
mit Software erlaubt. Die Schriftdateien stammen von Google Fonts
(`fonts.googleapis.com`), die Lizenztexte aus den gleichnamigen
`@fontsource`-Paketen auf npm; beides liegt in `deskwerk/fonts/`, Herkunft und
Version in `fonts.json`. Lizenztext: https://openfontlicense.org/

## Ausgeschnittene Bilder mit Link

Widget-Typ „Bild / Verknüpfung“: am besten ein PNG mit transparentem
Hintergrund wählen, dann schwebt nur das Motiv auf dem Desktop
(„Ausgeschnitten“ ist voreingestellt). Deskwerk stellt Bilder nicht selbst
frei; ein bereits freigestelltes PNG ist nötig. Zwei Beispielbilder (Ordner,
Web) sind dabei. Als Link geht eine Webadresse (`https://…`), eine Datei, ein
Ordner oder ein Programm (`C:\Pfad\Programm.exe`); unter Windows öffnet
Deskwerk lokale Ziele mit `os.startfile`, also wie ein Doppelklick im Explorer.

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
| `image`  | `path` (Datei oder `deskwerk:ordner.png` / `deskwerk:web.png`), `width`, `cutout`, `link`, `caption`, `tooltip` |

Für alle Widgets: `opacity` (0–1), `background` (CSS-Farbe, z. B.
`rgba(0,0,0,120)`), `border`, `color`, `accent`, `accent2`/`accent3`
(Balkenverlauf), `font`, `radius`, `padding`,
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
- Kein Klick-durch-Modus, keine Skins mit eigenen Skripten, kein Installer,
  kein automatisches Freistellen von Bildern.
- Beim Update von 1.0 wird eine unveränderte 1.0-Konfiguration einmalig auf
  das neue Farbschema umgestellt und um die zwei Beispiel-Verknüpfungen
  ergänzt; Positionen bleiben erhalten.
- Der automatische Windows-Test prüft, dass Programm und EXE starten, sieben
  Widgets anzeigen, 20 Schriften und beide Beispielbilder laden und das
  Einstellungsfenster öffnet. Klicks, Schloss und Verschieben sind nur unter
  Linux automatisch getestet.

## Selbsttest

Ist die Umgebungsvariable `DESKWERK_SELFTEST` auf einen Dateipfad gesetzt,
öffnet Deskwerk das Einstellungsfenster, schreibt nach drei Sekunden einen
kurzen JSON-Bericht (Version, Schriften, Widgets, sichtbare Fenster, geladene
Bilder, Einstellungsfenster) dorthin und beendet sich. Das
nutzt der Windows-Workflow.
