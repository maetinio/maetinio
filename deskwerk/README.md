# Desk Coordinator

*Bis Version 1.5.0 hieß das Programm „Deskwerk“. Der Ordner im Repository und
das Python-Paket heißen weiterhin `deskwerk`.*

Ein eigenes, kleines Programm für Desktop-Widgets unter Windows: randlose,
halbtransparente Kacheln (Uhr, Datum, CPU/RAM, Laufwerk, Text, Bild), die auf
dem Desktop liegen, sich mit der Maus verschieben lassen und über eine
JSON-Datei konfiguriert werden. Version 1.5.

![Beispiel](docs/screenshot.png)

![Einstellungsfenster](docs/einstellungen.png)

*Der Screenshot stammt aus einem Linux-Testlauf (Qt-Plattform „offscreen“, die
Widgets wurden auf einen Farbverlauf montiert).*

## Starten mit der fertigen EXE (Windows)

Der Workflow `.github/workflows/deskwerk-windows.yml` baut bei jeder Änderung
auf einem Windows-Server von GitHub eine `DeskCoordinator.exe` (PyInstaller, eine
Datei, ohne Konsolenfenster), startet sie dort testweise und legt sie als
Artefakt **DeskCoordinator-windows** ab (GitHub → Actions → letzter Lauf → Artifacts).
ZIP entpacken, `DeskCoordinator.exe` doppelklicken. Python ist dafür nicht nötig.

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

Beim ersten Start legt Desk Coordinator `%APPDATA%\DeskCoordinator\config.json` mit fünf
Beispiel-Widgets an. Eine andere Datei lässt sich als Argument übergeben:
`py -m deskwerk C:\pfad\meine-config.json`.

## Bedienung

- **Einstellungen:** Klick auf das Desk-Coordinator-Symbol im Infobereich der
  Taskleiste (bei Bedarf über den Pfeil `^` ausklappen). Beim allerersten
  Start öffnet sich das Fenster von selbst.
  - Tab **Widgets:** Häkchen = auf dem Desktop sichtbar. „+ Widget“ legt neue
    an, „Kopie“ und „Löschen“ wirken auf das markierte. Rechts lassen sich
    Text, Format, Schrift, Farben, Deckkraft und Ebene einstellen.
  - Tab **Design:** Hell, Dunkel oder wie Windows, Akzentfarbe aus dem
    Hintergrundbild, Standard-Schrift und -Farben für alle Widgets, dazu der
    Knopf für das Farbschema Blau · Gelb · Lila · Schwarz.
  - Tab **Allgemein:** Autostart, drei Tastenkürzel,
    Energie-Einstellungen und der aktuelle Zustand (läuft, pausiert, Sparmodus).
- **Widgets aus- und einblenden:** `Strg + Alt + H` (änderbar) oder Tray-Menü.
- **Einstellungen öffnen:** `Strg + Alt + S` (änderbar).
- **Kalender:** Klick auf Uhr, Datum oder Großer Tag öffnet einen
  Monatskalender (Wochen ab Montag, mit Kalenderwoche). Klick daneben oder
  `Esc` schließt ihn.
- **Widgets nach vorn holen:** `Strg + Alt + W` (änderbar) oder Tray-Menü
  „Widgets nach vorn holen“. Die Widgets liegen dann 5 Sekunden (änderbar)
  über allen Fenstern und gleiten danach zurück auf den Desktop.
- **Schloss oben rechts** erscheint, wenn die Maus über einem Widget ist.
  Klick sperrt bzw. entsperrt das Verschieben (gelbes Schloss = gesperrt).
- **Linke Maustaste gedrückt halten** verschiebt ein Widget; die Position wird
  sofort gespeichert.
- **Bild-Verknüpfungen:** ein Klick öffnet den hinterlegten Link (Webseite,
  Datei, Ordner oder Programm), Ziehen verschiebt nur.
- **Rechtsklick auf ein Widget:** sperren, vom Desktop nehmen, Einstellungen,
  alle sperren, Konfigurationsdatei öffnen, neu laden, beenden.
- Wer die JSON-Datei von Hand ändert: Speichern lädt alle Widgets neu.

## Umbenennung in Desk Coordinator (1.5.1)

- Programm, Fenster, Tray-Symbol und EXE heißen jetzt Desk Coordinator
  (`DeskCoordinator.exe`), das Artefakt der CI `DeskCoordinator-windows`.
- Einstellungen liegen jetzt unter `%APPDATA%\DeskCoordinator`. Beim ersten
  Start kopiert Desk Coordinator den alten Ordner `%APPDATA%\Deskwerk`
  komplett dorthin (auch die Diashow-Bilder) und passt die Pfade in der
  `config.json` an. Der alte Ordner bleibt unverändert liegen und kann später
  von Hand gelöscht werden.
- War „Mit Windows starten“ eingeschaltet, ersetzt Desk Coordinator den alten
  Autostart-Eintrag `Deskwerk` durch `DeskCoordinator`, der auf die neue EXE
  zeigt.
- Die alte `Deskwerk.exe` vor dem ersten Start der neuen über das Tray-Menü
  „Beenden“ schließen, sonst liegen alle Widgets doppelt auf dem Desktop.

## Neu in 1.5

Umgesetzt sind die Punkte A1 bis A7 aus dem Vergleich mit Seelen UI.

![Neue Widgets und Kalender, dunkel](docs/neu-1.5-dunkel.png)
![Dasselbe in der hellen Variante](docs/neu-1.5-hell.png)

*Beide Bilder stammen aus einem Linux-Testlauf (Qt „offscreen“, Widgets auf
einen Farbverlauf montiert, Netzwerk-Verlauf mit Zufallswerten, Musik mit
Beispieldaten).*

- **Netzwerk** (Widget-Typ `network`): Download und Upload pro Sekunde, darunter
  der Verlauf der letzten Minute (Fläche = Download, Linie = Upload). Wahlweise
  alle Netzwerkkarten zusammen oder eine bestimmte. Werte aus
  `psutil.net_io_counters`.
- **Akku** (Widget-Typ `battery`): Ladestand, „lädt“ bzw. „voll“ am Netzteil,
  sonst die Restlaufzeit, die Windows meldet. Werte aus `psutil.sensors_battery`;
  ohne Akku steht dort „kein Akku gefunden“. Beide neuen Widgets stehen nach dem
  Update ausgeschaltet in der Liste und lassen sich per Häkchen einschalten.
- **Kalender** an Uhr, Datum und Großer Tag (abschaltbar pro Widget:
  „Klick öffnet den Kalender“).
- **Spulen im Musik-Widget:** Klick oder Ziehen auf dem Fortschrittsbalken.
  Desk Coordinator fragt dafür die Windows-Eigenschaft `IsPlaybackPositionEnabled` ab
  (https://learn.microsoft.com/en-us/uwp/api/windows.media.control.globalsystemmediatransportcontrolssessionplaybackcontrols)
  und spult über `TryChangePlaybackPositionAsync`. Erlaubt ein Player das
  nicht, bleibt der Balken eine reine Anzeige. Mit echter Wiedergabe von
  Spotify & Co. ist das noch nicht geprüft.
- **Hell und Dunkel:** Tab Design → „Darstellung“: Dunkel (wie bisher), Hell
  oder „Wie Windows“. Bei „Wie Windows“ liest Desk Coordinator den Farbmodus über Qt
  (`QStyleHints.colorScheme`, https://doc.qt.io/qt-6/qstylehints.html#colorScheme-prop),
  ersatzweise den Registry-Wert `AppsUseLightTheme`, und schaltet beim Wechsel
  sofort um. Hell und Dunkel haben je ein eigenes Design (`theme` und
  `theme_light`); der Tab Design bearbeitet das, das gerade wirkt. Die helle
  Variante nutzt ein dunkleres Lila als Akzent, weil Gelb auf hellem Grund unter
  4,5:1 Kontrast bleibt. Eigene Textfarben einzelner Widgets, die auf der hellen
  Karte unter 3:1 Kontrast hätten (z. B. die gelbe Uhr), ersetzt Desk Coordinator im
  hellen Modus durch die Standard-Textfarbe.
- **Akzentfarbe aus dem Hintergrundbild:** Häkchen im Tab Design. Desk Coordinator
  verkleinert das aktuelle Windows-Hintergrundbild, nimmt den häufigsten
  kräftigen Farbton und verschiebt seine Helligkeit, bis Text in dieser Farbe
  auf der Karte mindestens 4,5:1 Kontrast hat (WCAG AA). Geprüft wird alle
  30 Sekunden und nach jedem Diashow-Wechsel. Beim Video-Hintergrund gibt es
  kein Bild, dann gilt der normale Akzent. Der gespeicherte Akzent bleibt
  unverändert.
- **Drei Tastenkürzel:** nach vorn holen (`Strg + Alt + W`), aus- und
  einblenden (`Strg + Alt + H`), Einstellungen (`Strg + Alt + S`). Jedes lässt
  sich ändern oder leeren; doppelt vergebene Kürzel meldet der Tab Allgemein.
  Strg + Alt mit Q, E oder M besser meiden: auf der deutschen Tastatur ergibt
  AltGr (= Strg + Alt) damit @, € und µ.

## Großer Tag

Widget-Typ „Großer Tag“: der Wochentag in Großbuchstaben mit weitem
Zeichenabstand, darunter Datum und Uhrzeit, frei schwebend ohne Karte.
Standard ist Lexend Zetta in einem extra dünnen Schnitt; das A wird ohne
Querstrich gezeigt (als griechisches Λ). Schrift, Stärke, Abstand, Formate und
Farben lassen sich in den Einstellungen ändern.

## Musik

Widget-Typ „Musik“: Cover, Titel, Interpret, Fortschritt sowie Zurück,
Play/Pause und Weiter für das, was gerade läuft. Desk Coordinator nutzt dafür die
Windows-Mediensteuerung (`GlobalSystemMediaTransportControlsSessionManager`),
über die sich Player wie Spotify oder Browser bei Windows anmelden. Zugriff aus Python über die pywinrt-Pakete
(https://github.com/pywinrt/pywinrt).

Getestet ist bisher nur, dass die Schnittstelle auf Windows erreichbar ist.
Eine echte Wiedergabe ließ sich auf den GitHub-Servern nicht starten (siehe
`tools/media_e2e.py`); ob Titel und Cover von Spotify & Co. ankommen, muss sich
auf einem echten PC zeigen.

## Schriften

20 Schriften werden mitgeliefert und stehen in jeder Schriftauswahl, mit
Schwerpunkt auf futuristischen Formen: Audiowide, Bebas Neue, Chakra Petch,
Exo 2, Jura, Lexend Zetta, Megrim, Michroma, Montserrat, Orbitron, Oxanium,
Press Start 2P, Rajdhani, Righteous, Saira, Space Grotesk, Syncopate, Tektur,
Turret Road, Zen Dots. Wo vorhanden, sind dünne Schnitte (200/300) dabei; die
Stärke ist pro Widget wählbar.

Syncopate steht unter der Apache License 2.0, alle anderen unter der SIL Open
Font License 1.1; beide erlauben das Weitergeben zusammen mit Software. Die Schriftdateien stammen von Google Fonts
(`fonts.googleapis.com`), die Lizenztexte aus den gleichnamigen
`@fontsource`-Paketen auf npm; beides liegt in `deskwerk/fonts/`, Herkunft und
Version in `fonts.json`. Lizenztext: https://openfontlicense.org/

## Ausgeschnittene Bilder mit Link

Widget-Typ „Bild / Verknüpfung“: am besten ein PNG mit transparentem
Hintergrund wählen, dann schwebt nur das Motiv auf dem Desktop
(„Ausgeschnitten“ ist voreingestellt). Desk Coordinator stellt Bilder nicht selbst
frei; ein bereits freigestelltes PNG ist nötig. Zwei Beispielbilder (Ordner,
Web) sind dabei. Als Link geht eine Webadresse (`https://…`), eine Datei, ein
Ordner oder ein Programm (`C:\Pfad\Programm.exe`); unter Windows öffnet
Desk Coordinator lokale Ziele mit `os.startfile`, also wie ein Doppelklick im Explorer.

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
| `bigday` | `size`, `font`, `weight`, `spacing`, `lambda_a`, `show_date`, `show_time`, `date_format`, `time_format`, `time_dashes`, `time_color`, `cutout` |
| `media`  | `width`, `cover`, `size` |
| `image`  | `path` (Datei oder `deskwerk:ordner.png` / `deskwerk:web.png`), `width`, `cutout`, `link`, `caption`, `tooltip` |
| `network` | `title`, `interface` (leer = alle), `graph`, `interval_ms`, `bar_width` |
| `battery` | `title`, `interval_ms` (Standard 15000), `bar_width` |

Uhr, Datum und Großer Tag haben zusätzlich `calendar` (Standard `true`).
Programmweit unter `app`: `peek_hotkey`, `toggle_hotkey`, `settings_hotkey`,
`theme_mode` (`dark`, `light`, `auto`), `accent_from_wallpaper`.

Für alle Widgets: `opacity` (0–1), `background` (CSS-Farbe, z. B.
`rgba(0,0,0,120)`), `border`, `color`, `accent`, `accent2`/`accent3`
(Balkenverlauf), `font`, `radius`, `padding`,
`layer` (`bottom` = unter normalen Fenstern, `top` = immer im Vordergrund),
`locked`, `enabled`.

## Mit Windows starten

Seit 1.3: Häkchen „Desk Coordinator mit Windows starten“ im Tab **Allgemein**. Es
schreibt den Eintrag `DeskCoordinator` unter
`HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run` und
entfernt ihn wieder. Wird die EXE danach verschoben, das Häkchen einmal aus-
und wieder einschalten.

Alternativ von Hand: eine Verknüpfung auf `DeskCoordinator.exe` (oder `run.pyw`) in den Autostart-Ordner des Benutzers legen
(`Win + R`, `shell:startup` eingeben, Verknüpfung hineinkopieren). Danach
erscheint Desk Coordinator in der Windows-Liste der Autostart-Apps und lässt sich dort
abschalten; Microsoft beschreibt diese Liste unter „Configure Startup
applications in Windows“: https://support.microsoft.com/en-us/help/4558286

## Hintergrund: Diashow und Video (seit 1.4)

Tab **Hintergrund** im Einstellungsfenster:

- **Diashow:** „Bilder hinzufügen …“ (mehrere auf einmal wählbar). Desk Coordinator
  kopiert sie nach `%APPDATA%\DeskCoordinator\hintergrund` und setzt sie im
  eingestellten Abstand als Windows-Hintergrundbild (`SystemParametersInfoW`,
  `SPI_SETDESKWALLPAPER`). Abstand in Stunden, 0,25 bis 168, wahlweise
  zufällig, nie zweimal dasselbe Bild hintereinander. Der Zeitpunkt des letzten
  Wechsels wird gespeichert, die Diashow läuft also nach einem Neustart im
  gleichen Takt weiter. Beim Abschalten kommt das vorherige Hintergrundbild
  zurück.
- **Video als Live-Hintergrund:** „Video wählen …“ (MP4, MKV, WEBM, MOV, AVI,
  WMV; welche Codecs gehen, entscheidet das FFmpeg in Qt Multimedia). Das Video
  läuft stumm in Endlosschleife auf jedem Bildschirm, höchstens mit der
  eingestellten Bildrate (Standard 30 Bilder/s). Es hält bei Vollbild,
  Präsentation und gesperrtem Bildschirm an, auf Wunsch auch im Akkubetrieb.
- **Hinter die Desktop-Symbole:** Dafür gibt es keine offizielle
  Windows-Schnittstelle. Desk Coordinator nutzt das unter Live-Wallpaper-Programmen
  übliche Vorgehen (Nachricht `0x052C` an `Progman`, dann klassisch in den
  `WorkerW`, ab Windows 11 24H2 als Layered-Kind von `Progman` unter
  `SHELLDLL_DefView`). Beschrieben z. B. von Abdelhamid Qaiss:
  https://dev.to/abdelhamid_qaiss_16bb6fd9/how-i-put-a-video-wallpaper-behind-the-windows-11-desktop-icons-and-what-changed-in-24h2-56j0
  Startet der Explorer neu, muss der Video-Hintergrund einmal aus- und
  wieder eingeschaltet werden.

## Energie und Sichtbarkeit (seit 1.3)

- **Pausieren:** Meldet Windows über `SHQueryUserNotificationState`, dass ein
  Vollbild-Programm läuft, Präsentationseinstellungen aktiv sind oder der
  Bildschirm gesperrt ist, halten alle Widgets ihren Takt an; die Musik-Abfrage
  ruht ebenfalls. Danach aktualisieren sie sich sofort.
  Werte laut Microsoft: https://learn.microsoft.com/windows/win32/api/shellapi/ne-shellapi-query_user_notification_state
- **Sparmodus im Akkubetrieb:** CPU/RAM alle 4 statt jede Sekunde, Laufwerk
  alle 30 statt 10 Sekunden, Musik alle 3 statt jede Sekunde. Uhren laufen
  normal weiter.
- **Desktop im Vordergrund (z. B. nach `Win + D`):** Desk Coordinator holt die Widgets
  ohne Fokuswechsel nach oben (`SetWindowPos`), damit sie auf dem Desktop
  sichtbar sind. Erkannt wird das an den Fensterklassen `Progman`/`WorkerW`;
  das ist gängige Praxis, aber nicht offiziell dokumentiert, und auf echtem
  Windows mit `Win + D` noch nicht von Hand geprüft.
- **Bildschirm-Treue:** Liegt ein Widget nicht mehr auf einem vorhandenen
  Bildschirm (z. B. Monitor abgezogen), erscheint es am nächstgelegenen Rand.
  Die gespeicherte Position bleibt, damit es mit dem Monitor zurückkehrt.
- **Lesbarkeit:** Freischwebende Widgets haben einen Schatten; der
  Standard-Kartenhintergrund ist deckender (215 statt 185 von 255), damit Text
  auch auf weißem Hintergrundbild WCAG AA (mindestens 4,5:1) erreicht.
  Eigene Hintergrundfarben bleiben unverändert.

## Tests

```
pip install -r requirements.txt pytest
set QT_QPA_PLATFORM=offscreen
python -m pytest -q tests
```

95 Tests für Konfiguration und Migration, Geometrie, Tastenkürzel, Energie,
Autostart, Kontraste, Hell/Dunkel, Akzentfarbe und das Verhalten der Widgets. Die CI führt sie unter
Linux und Windows aus.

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

- Die Widgets nutzen `Qt.WindowStaysOnBottomHint`. Das Verhalten bei
  `Win + D` und beim Nach-vorn-Holen ist auf echtem Windows noch nicht von
  Hand geprüft; die CI prüft nur, dass die Fenster-Flags richtig wechseln.
- Kein Klick-durch-Modus, keine Skins mit eigenen Skripten, kein Installer,
  kein automatisches Freistellen von Bildern.
- Beim Update von 1.0 wird eine unveränderte 1.0-Konfiguration einmalig auf
  das neue Farbschema umgestellt und um die zwei Beispiel-Verknüpfungen
  ergänzt; Positionen bleiben erhalten.
- Der automatische Windows-Test prüft, dass Programm und EXE starten, alle
  eingeschalteten Widgets anzeigen, alle Schriften und die Bilder laden, die
  Mediensteuerung erreichbar ist, das Einstellungsfenster öffnet, das
  Tastenkürzel registriert wird, der Autostart-Eintrag gesetzt und entfernt
  wird und jedes Widget einen Screenreader-Namen hat. Klicks, Schloss und Verschieben sind nur unter
  Linux automatisch getestet.

## Selbsttest

Ist die Umgebungsvariable `DESKWERK_SELFTEST` auf einen Dateipfad gesetzt,
öffnet Desk Coordinator das Einstellungsfenster, schreibt nach drei Sekunden einen
kurzen JSON-Bericht (Version, Schriften, Widgets, sichtbare Fenster, geladene
Bilder, Einstellungsfenster) dorthin und beendet sich. Das
nutzt der Windows-Workflow.
