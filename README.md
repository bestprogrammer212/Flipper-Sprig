# Sprigware – Orange CRT Hacker-Firmware fuer Hack Club Sprig (RP2040, CircuitPython)

Komplett neu aufgebaut. Display-Init folgt der offiziellen CircuitPython-Board-Definition
(`hack_club_sprig`): auf dem offiziellen Sprig-UF2 ist `board.DISPLAY` bereits von der
Firmware initialisiert (160x128, rotation 270, auto_refresh, Backlight GP17 active-high) –
dies wird zuerst benutzt. Fallback (generic RP2040-UF2): Backlight GP17 zuerst HIGH, dann
`busio.SPI(GP18/19/16)` + `FourWire(GP20 CS, GP22 DC, GP26 RST)` + `ST7735R(160x128, rotation=270, bgr=True)`.

## Dateien auf das CIRCUITPY-Laufwerk

```
code.py            komplette Firmware (Boot, Display, Karussell-Launcher, Themes, Audio, Apps)
apps/__init__.py   leer
apps/_common.py    Farben + THEMES (amber/green/cyan/ice/magma/mono), Pad, make_label/tilegrid/scanlines, Waveforms (Prefix "_" = keine App)
apps/synth.py      Synth (12 Tasten, Chorus, Oszilloskop, Songs aus Flash)
apps/snake.py      Snake
apps/pong.py       Pong vs CPU
apps/dice.py       Wuerfel
apps/leds.py       LED-Steuerung (GP4/GP28 PWM)
apps/clock.py      Uptime-Uhr
apps/selftest.py   Hardware-Check + Piep
apps/settings.py   Scanlines + Theme waehlen (settings.json)
apps/rainbow.py    Farb-Animationen (diagonal/plasma/waves/noise)
apps/matrix.py     Matrix digital rain
apps/fire.py       Doom-Feuer
apps/life.py       Conway Game of Life
apps/etch.py       Etch-A-Sketch (WASD zeichnen)
apps/reaction.py   Reaktionszeit-Test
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

Orange CRT Hacker-UI (0xFF8000) mit Scanline-Overlay. **Themes**: in Settings waehlbar
(`amber`, `green`, `cyan`, `ice`, `magma`, `mono`) - wird in `settings.json` gespeichert und
beim Boot auf Launcher + alle Apps angewendet. Boot: `//SPRIGWARE` + Fortschrittsbalken mit
heller Comet-Spitze, danach Splash-Animation mit Glitch-Phase. Launcher = **Karussell**: ausgewaehlte
App als grosses 48x48 Pixel-Icon in der Mitte (Parallax beim Scrollen + sanftes Bobbing im Idle),
unten **nahtlos zirkulaer scrollende** Mini-Leiste (ausgewaehlte Mini pulsiert, unendlich in beide
Richtungen), plus Footer mit Bedienhinweisen. **A/D** (oder W/S) blaettert (ease_out-Animation),
**I** startet (Doppelflash + Sweep-Animation), **K** = Listenansicht (scrollt bei mehr als 6 Apps
mit, inkl. Seitenanzeige x/y). Header: Titel + Scanner + Uptime-Uhr + FPS + Cursor.
In jeder App: **L 1 Sekunde halten** = zurueck zum Launcher.

Synth: PLAY – rechts allein I/J/K = Ton 1-3, links allein W/A/S/D = Ton 5-8,
links+rechts kombiniert = 12 Tasten; Chorus (2 verstimmte Oszillatoren); L kurz = EDIT
(W/S Oktave, A/D Waveform, I/J Song waehlen, K play/stop).

Display refresht in **jedem Loop** (waehrend Audio auf 10 fps begrenzt). Audio (I2S) wird
lazy gestartet. Speicher-Hygiene gegen Absturz nach laengerer Zeit: Scanline-Bitmap und
Big-Icons werden nur einmal allokiert und wiederverwendet, gc.collect() alle 2 s + nach
jedem App-Wechsel, Menu-Loop fängt Fehler ab und baut den Launcher neu auf. Boot-Steps sind einzeln try/except-gekapselt – bei Display-Fehler bootet das
Geraet weiter und meldet alles im REPL.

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
