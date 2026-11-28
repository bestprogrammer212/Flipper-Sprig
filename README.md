# Sprig-OS (CircuitPython für Hack Club Sprig)

Flipper-Style-Launcher mit Apps im Ordner `apps/`. Erste App: `synth` (interaktiver Synthesizer).

## Dateien auf das CIRCUITPY-Laufwerk

```
code.py            Launcher (Menue, Boot, Audio, SD, Tasten)
settings.json      wird automatisch angelegt (waveform/octave/volume)
apps/__init__.py   leer
apps/_common.py    gemeinsame Helper/Farben (wird nicht als App gelistet,_PREFIX "_")
apps/synth.py      Synth-App
songs/             WAV-Songs (SD-Karte: /sd/songs, sonst interner Flash)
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

Launcher-Menü: **W/S** = App wählen, **I** = starten.

App `synth`:
- **PLAY-Modus:** W/A/S/D/I/J/K = 7 Halbtöne (chromatisch) ab aktueller Oktave
- **L kurz** = PLAY/EDIT umschalten, **L halten (1 s)** = zurück zum Menü
- **EDIT:** W/S = Oktave, A/D = Waveform (SAW/SQR/SIN/TRI/NOI), I/J = Song wählen, K = Song play/stop
- Display: Status (SD/FLASH + Song), Oszilloskop, Klavier mit 25 Tasten, gespielte Noten

## Songs

microSD (FAT32) in den Slot des TFT-Moduls → `/sd/songs/*.wav`; ohne SD: `songs/` im internen Flash.
Empfohlen: 16-bit PCM, 22050 Hz, mono:

```
ffmpeg -i input.mp3 -ar 22050 -ac 1 -c:a pcm_s16le output.wav
```

## Neue App hinzufügen

`apps/meineapp.py` anlegen mit:

```python
def run(ctx):
    # ctx: display, buttons, led_r, led_l, audio, synth, mixer,
    #      settings, save_settings, songs_dir, width, height
    ...
```

Dateien mit `_` am Anfang (z. B. `_common.py`) werden nicht als App angezeigt.
