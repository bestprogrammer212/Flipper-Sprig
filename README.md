# Sprig-OS (CircuitPython für Hack Club Sprig)

Flipper-Style-Launcher mit Apps im Ordner `apps/`. Erste App: `synth` (interaktiver Synthesizer).

## Dateien auf das CIRCUITPY-Laufwerk

```
code.py            Launcher (Menue, Boot, Audio, SD, Tasten)
settings.json      wird automatisch angelegt (waveform/octave/volume)
apps/__init__.py   leer
apps/_common.py    gemeinsame Helper/Farben/Pad/ease_out (Prefix "_" = keine App)
apps/synth.py      Synth (Klavier, Oszilloskop, Songs)
apps/snake.py      Snake-Spiel
apps/pong.py       Pong gegen CPU
apps/dice.py       Wuerfel (mit Roll-Animation)
apps/leds.py       LED-Steuerung (PWM-Balken)
apps/clock.py      Uptime-Uhr (blinkender Doppelpunkt, Sekundenbalken)
apps/selftest.py   Hardware-Check (Display/Tasten/Audio/SD + Piep)
apps/settings.py   Einstellungen on-device (Waveform/Oktave/Volume, speichern)
songs/             WAV-Songs (SD wird lazy gemountet: /sd/songs, sonst interner Flash)
```

## Bibliotheken (circup)

```
circup install adafruit_st7735r adafruit_display_text
```

CircuitPython-UF2 für RP2040 zuerst flashen (circuitpython.org), dann die Libs in `lib/`.

## Pinbelegung (Sprig-Board)

| Funktion | Pin |
|---|---|
| TFT SCK/MOSI/MISO | GP18/GP19/GP16 |
| TFT CS/DC/RST | GP20/GP22/GP26 |
| TFT Backlight | GP17 (wird vor Display-Init auf HIGH gesetzt) |
| I2S (MAX98357A) BCK/WS/DIN | GP10/GP11/GP9 |
| LEDs R/L (PWM) | GP4/GP28 |
| Tasten W/A/S/D/I/J/K/L (active-low) | GP5/6/7/8/12/13/14/15 |
| SD-Karte (am TFT-Modul, teilt SPI0) | CS = GP27 |

## Bedienung

Launcher-Menü (Flipper-Style Icon-Grid, 4x2 Kacheln):
**W/A/S/D** = hoch/links/runter/rechts, **I** = App starten, animierter Auswahlrahmen,
FPS- + Heartbeat-Anzeige oben rechts, App-Beschreibung unten.
In jeder App: **L 1 Sekunde halten** = zurück zum Menü.

App `synth`:
- **PLAY-Modus, 12 Tasten (chromatische Oktave):**
  - rechts allein: I/J/K = Ton 1-3
  - links allein: W/A/S/D = Ton 5-8
  - **links + rechts gleichzeitig** (z. B. W+I, A+J): Ton 1-12 (4x3 Kombinationen)
  - Chorus-Effekt: pro Taste 2 leicht verstimmte Oszillatoren
- **L kurz** = PLAY/EDIT umschalten, **L 1 s halten** = zurück zum Menü
- **EDIT:** W/S = Oktave, A/D = Waveform (SAW/SQR/SIN/TRI/NOI), I/J = Song wählen, K = Song play/stop
- Display: Status (SD/FLASH + Song), Oszilloskop, Klavier mit 25 Tasten, gespielte Noten

Andere Apps:
- **snake:** W/A/S/D = Richtung, I = Pause/Neustart
- **pong:** W/S = Schlaeger, I = Aufschlag/Pause, bis 5 Punkte
- **dice:** beliebige Taste (I) = wuerfeln (mit Animation), History unten
- **leds:** W/S = linke LED, A/D = rechte LED, K = Blink, I = aus
- **clock:** Uptime-Uhr
- **selftest:** I = Piep-Test, zeigt OK/FAIL pro Komponente
- **settings:** W/S = Zeile, A/D = Wert, I = speichern (+Piep), Volume live

UI/Animationen: Boot mit Fortschrittsbalken, Menue mit gleitendem Selektionsbalken,
Header-Scanner und blinkendem Heartbeat. Display refresht in jeder Loop-Iteration
(während Audio laeuft auf 10 fps begrenzt, RP2040 I2S/DMA-Konflikt).

## Songs

microSD (FAT32) in den Slot des TFT-Moduls → `/sd/songs/*.wav`; ohne SD: `songs/` im internen Flash.
SD wird **nicht mehr beim Boot** angefasst (RP2040: SD auf SPI0 kann den Display-Refresh stören),
sondern erst wenn eine App Songs braucht (`ensure_sd()`). Falls eine Karte steckt und etwas hängt: Karte ziehen.
Empfohlen: 16-bit PCM, 22050 Hz, mono:

```
ffmpeg -i input.mp3 -ar 22050 -ac 1 -c:a pcm_s16le output.wav
```

## Neue App hinzufügen

`apps/meineapp.py` anlegen mit:

```python
from apps._common import Pad, make_screen, make_label, screen_refresh, ...

TITLE = "Meine App"
DESC = "kurze Beschreibung fürs Menü"

def run(ctx):
    # ctx: display, buttons, led_r, led_l, audio, synth, mixer,
    #      settings, save_settings, songs_dir, width, height
    pad = Pad(ctx["buttons"])
    while True:
        now, edges, t, exit_req = pad.poll()   # exit_req = L 1s gehalten
        if exit_req:
            break
        ...
```

Dateien mit `_` am Anfang (z. B. `_common.py`) werden nicht als App angezeigt.
