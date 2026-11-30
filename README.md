# Sprigware – Orange CRT Hacker-Firmware fuer Hack Club Sprig (RP2040, CircuitPython)

Komplett neu aufgebaut. Display-Init folgt der offiziellen CircuitPython-Board-Definition
(`hack_club_sprig`): auf dem offiziellen Sprig-UF2 ist `board.DISPLAY` bereits von der
Firmware initialisiert (160x128, rotation 270, auto_refresh, Backlight GP17 active-high) –
dies wird zuerst benutzt. Fallback (generic RP2040-UF2): Backlight GP17 zuerst HIGH, dann
`busio.SPI(GP18/19/16)` + `FourWire(GP20 CS, GP22 DC, GP26 RST)` + `ST7735R(160x128, rotation=270, bgr=True)`.

## Dateien auf das CIRCUITPY-Laufwerk

```
code.py            komplette Firmware (Boot, Display, Karussell-Launcher, Audio, Apps)
apps/__init__.py   leer
apps/_common.py    Farben (Amber), Pad, make_label/tilegrid/scanlines, Waveforms (Prefix "_" = keine App)
apps/synth.py      Synth (12 Tasten, Chorus, Oszilloskop, Songs aus Flash)
apps/snake.py      Snake
apps/pong.py       Pong vs CPU
apps/dice.py       Wuerfel
apps/leds.py       LED-Steuerung (GP4/GP28 PWM)
apps/clock.py      Uptime-Uhr
apps/selftest.py   Hardware-Check + Piep
apps/settings.py   Waveform/Oktave/Volume speichern (settings.json)
apps/lichess.py    Lichess Board API (nur Pico W mit WLAN): Seek / Challenge / Events, 8-Bit-Brett chess.com-gruen
apps/_net.py       Config (TOKEN, WIFI_SSID, WIFI_PASSWORD) + WLAN + HTTPS + NDJSON-Stream (Prefix "_" = keine App)
apps/_chess.py     Schachlogik: FEN, legale Zuege, UCI/SAN
apps/_pieces.py    16x16 8-Bit-Figuren-Sprites
settings.json      wird automatisch angelegt
songs/             WAV-Songs im internen Flash (16-bit PCM, 22050 Hz, mono)
```

## Bibliotheken (circup)

```
circup install adafruit_st7735r adafruit_display_text
```

WICHTIG: komplettes Paket kopieren (`code.py` + `apps/` + `lib/`), alte Reste loeschen.

**Display-Diagnose manuell:** `display_test.py` aufs CIRCUITPY kopieren und im REPL (Thonny) ausfuehren mit:
`import display_test`  (oder Datei in `code.py` umbenennen). Testet Backlight, Roh-SPI-Fuellung
(orange/gruen/blau) und displayio-Text – Ergebnis im REPL.

**Display-Diagnose beim Boot (generic RP2040-UF2, also ohne `board.DISPLAY`):**
- kurzer **ORANGE Blitz** beim Einschalten = Display + Backlight + SPI OK (Roh-Selbsttest direkt per SPI, Init-Sequenz aus der offiziellen `board.c`)
- danach normaler Boot (`//SPRIGWARE` + Balken). Bleibt es danach schwarz: Software-Fehler -> `!! FEHLER !!` oder REPL (Thonny)
- **ROTER Screen** = Display-Treiber fehlt -> `circup install adafruit_st7735r adafruit_display_text` in `lib/`
- gar kein Blitz (komplett schwarz, auch kein Aufleuchten) = Backlight/Hardware/Pins
Auf dem offiziellen `hack_club_sprig`-UF2 wird `board.DISPLAY` direkt benutzt (kein Blitz noetig).

## Pinbelegung (laut offizieller CircuitPython-Board-Def `hack_club_sprig`)

| Funktion | Pin |
|---|---|
| TFT SCK/MOSI/MISO | GP18/GP19/GP16 |
| TFT CS/DC/RST | GP20/GP22/GP26 |
| TFT Backlight (active high) | GP17 |
| I2S DIN/BCLK/LRCLK (MAX98357A) | GP9/GP10/GP11 |
| LEDs blau/weiss (PWM) | GP4/GP28 |
| Tasten W/A/S/D | GP5/GP6/GP7/GP8 |
| Tasten I/J/K/L (active-low) | GP12/GP13/GP14/GP15 |

SD-Karte: **deaktiviert** (SD haengt an SPI0 = Display-Bus; ohne Karte blockiert der
sdcardio-Probe den Bus -> schwarzer Screen). Songs kommen aus `songs/` im Flash.

## Bedienung

Synth-Haertung: `note_on` ist komplett try/except-gekapselt – selbst wenn der Audio-Pfad
(I2S/press) auf der 1. Note fehlschlaegt, stuerzt die App nicht ab (visuelles Feedback bleibt,
Fehler im REPL); der run()-Wrapper aller Apps fängt Frame-Fehler ab (max. 50, dann sauberer Exit).

Orange CRT Hacker-UI (0xFF8000) mit Scanline-Overlay. Boot: `//SPRIGWARE` + Fortschrittsbalken,
danach Splash-Animation. Launcher = **Karussell**: ausgewaehlte App als grosses 48x48
Pixel-Icon in der Mitte (Parallax beim Scrollen), unten **nahtlos zirkulaer scrollende**
Mini-Leiste (unendlich in beide Richtungen).
**A/D** (oder W/S) blaettert (ease_out-Animation), **I** startet (Flash + Sweep-Animation),
**K** = Listenansicht (scrollt bei mehr als 6 Apps mit). Header: Titel + Scanner + Uptime-Uhr + FPS + Cursor.
In jeder App: **L 1 Sekunde halten** = zurueck zum Launcher.

Synth: PLAY – rechts allein I/J/K = Ton 1-3, links allein W/A/S/D = Ton 5-8,
links+rechts kombiniert = 12 Tasten; Chorus (2 verstimmte Oszillatoren); L kurz = EDIT
(W/S Oktave, A/D Waveform, I/J Song waehlen, K play/stop).

Display refresht in **jedem Loop** (waehrend Audio auf 10 fps begrenzt). Audio (I2S) wird
lazy gestartet. Speicher-Hygiene gegen Absturz nach laengerer Zeit: Scanline-Bitmap und
Big-Icons werden nur einmal allokiert und wiederverwendet, gc.collect() alle 2 s + nach
jedem App-Wechsel, Menu-Loop fängt Fehler ab und baut den Launcher neu auf. Boot-Steps sind einzeln try/except-gekapselt – bei Display-Fehler bootet das
Geraet weiter und meldet alles im REPL.

## Lichess-App (nur Pico W / RP2040 mit WLAN)

Spielt echte Lichess-Partien ueber die **Board API** (Menschen-Account, Scope `board:play`), direkt vom Geraet ohne eigenen Server.

**Config in `apps/_net.py` (oben eintragen):**
- `TOKEN` = Personal Access Token von https://lichess.org/account/oauth/token mit Scope **board:play**
- `WIFI_SSID` / `WIFI_PASSWORD` = WLAN-Zugangsdaten

Keine zusaetzlichen circup-Bibliotheken noetig (`wifi`, `socketpool`, `ssl` sind im Pico-W-CircuitPython-Build integriert). HTTPS + NDJSON-Streams laufen ueber einen eigenen minimalen HTTP-Client in `_net.py` (chunked decoding, Read-Timeout, Reconnect mit Backoff, max. ~1 Request/s fuer Nicht-Stream-Requests).

**Bedienung:** W/S/A/D = Cursor ueber das Brett, **I** = Figur waehlen / Zug ausfuehren (bei Umwandlung oeffnet sich ein Dialog: A/D Figur, I senden, J abbrechen), **J** = Auswahl aufheben / abbrechen, **K** = Menue (Aufgeben [2x I], Remis anbieten/annehmen/ablehnen, Ruecknahme anbieten/annehmen/ablehnen, Sieg fordern bei gegnerischem Zeitueber, Brett drehen), **L 1s halten** = App verlassen ( Partie laeuft auf lichess.org weiter).

**Lobby:** Zeitkontrolle waehlen (10+0, 10+5, 15+10, 30+0, 30+20 - fuer Seek sind nur Rapid/Classical erlaubt) + I = Suche starten (J = abbrechen), `Challenge...` = Gegner per Name herausfordern, `Events warten` = eingehende Herausforderungen annehmen (I) / ablehnen (J).

Brett: eigene Farbe unten, letzte Zug-Highlight, legale Ziele als Punkte/Ringe, Schach = roter King-Feld-Flash, Uhren laufen lokal weiter und syncen bei jedem gameState, Reconnect bei Stream-Abbruch mit Backoff (neues gameFull = kompletter Resync). Design: chess.com-gruen (#EEEED2/#769656) mit 16x16 8-Bit-Sprites auf 8bpp-Bitmap, rechte Seite = Uhren/Namen/Status.

## Neue App

`apps/meineapp.py` mit `TITLE`, `DESC` und `run(ctx)`:

```python
import time
from apps._common import Pad, make_screen, make_label, screen_refresh

TITLE = "Meine App"
DESC = "Beschreibung"

def run(ctx):
    pad = Pad(ctx["buttons"])
    g, bmp, pal = make_screen(ctx["display"], 4)
    g.append(make_label("HI", 2, 12))
    while True:
        now, edges, t, exit_req = pad.poll()
        if exit_req:      # L 1s gehalten
            break
        screen_refresh(ctx["display"])
        time.sleep(0.002)
```

Dateien mit `_` am Anfang werden nicht als App angezeigt.
