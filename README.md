# Sprigware (picoware-style Firmware fuer Hack Club Sprig, RP2040)

Adaptiert von [jblanked/picoware](https://github.com/jblanked/picoware) (CircuitPython-Variante)
fuer die Sprig-Hardware: ViewManager/View-Modell, AppLoader, Desktop-Launcher mit
Icon-Grid + Listenansicht, Splash-Animation, Alert-Dialoge – auf Basis von displayio
(picowares eigene C-Module `picoware_lcd`/`picoware_boards` existieren nur in dessen
Custom-Builds, deshalb Spreig-spezifische displayio-Implementierung).

## Dateien auf das CIRCUITPY-Laufwerk

```
code.py                     Boot (mit Fortschrittsbalken) + ViewManager-Hauptschleife
picoware/
  system/
    colors.py               TFT_* + App-Farben
    vector.py               Vector + ease_out
    buttons.py              BUTTON_* Konstanten + Sprig-Tastenbelegung
    display.py              ST7735R-Init (Backlight zuerst!), refresh mit Audio-Throttle
    input.py                init_buttons/init_leds, Pad (L-halten = exit), Input
    audio.py                lazy I2S + synthio + Mixer (audio_start/audio_stop)
    storage.py              settings.json + lazy SD (ensure_sd, nie beim Boot)
    view.py                 View (start/run/stop, Fehler -> Alert -> back)
    view_manager.py         ViewManager (add/switch_to/back/alert/run, refresh pro Frame)
    app_loader.py           AppLoader: listet apps/, oeffnet apps als View
  gui/
    alert.py                Alert-Dialog (wartet auf L/I, refresht im Loop)
    menu.py                 Menu/Liste mit Selektionsbalken (picoware gui.menu Stil)
  applications/
    desktop.py              Desktop-View: Splash "SPRIGWARE", 4x2 Icon-Grid mit
                            animiertem Selektionsrahmen, K = Listenansicht, FPS/Heartbeat
apps/
  _common.py                ctx_of(vm), Pad, Farben, Waveforms, make_screen (Prefix "_" = keine App)
  synth.py snake.py pong.py dice.py leds.py clock.py selftest.py settings.py
settings.json               wird automatisch angelegt (waveform/octave/volume)
songs/                      WAV-Songs im internen Flash (SD ist deaktiviert, s. README)
```

## Bibliotheken (circup)

```
circup install adafruit_st7735r adafruit_display_text
```

CircuitPython-UF2 fuer RP2040 zuerst flashen (circuitpython.org), dann die Libs in `lib/`.

## Wichtig: ALLE Dateien kopieren!

Beim Update **das komplette Paket** auf CIRCUITPY kopieren und alte Reste loeschen:
`code.py`, `picoware/` (komplett), `apps/` (komplett), `lib/` – gemischte alte/neue Staende
fuehren zu Import-Fehlern. Symptom frueher: schwarzer Screen (Backlight ging erst nach den
Imports an). Jetzt: Backlight sofort an + "!! BOOT FEHLER !!" mit Meldung auf dem Screen,
Details im REPL (Thonny). Falls der Screen schwarz bleibt: im REPL nachsehen und die
Traceback-Zeile melden.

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

## UI: Amber CRT Hacker-Theme

Bernstein/Amber auf Schwarz (0xFFB000), **Scanline-Overlay** auf jedem Screen (Desktop,
Splash, Menues, alle Apps), blinkender Cursor `_` im Header.

Desktop = **Karussell**: ausgewaehlte App als grosses 48x48 Pixel-Icon in der Mitte
(mit Rahmen), darunter Name + Beschreibung, unten eine **horizontal scrollende Mini-Leiste**
aller Apps. **A/D** (oder W/S) blaettert mit ease_out-Slide-Animation, **I** startet die App
(Launch-Animation: Icon-Flash + Sweep-Balken), **K** = textuelle Listenansicht (gleitender Balken).
Header: `//SPRIGWARE` + Scanner + Uptime-Uhr + FPS + Cursor.
Splash beim ersten Start ("SPRIGWARE" faellt ein + Unterstrich); Taste bricht ab.
Nach Splash/Back wird auf Tasten-losgelassen gewartet (kein Phantom-Launch).
In jeder App: **L 1 Sekunde halten** = zurueck zum Desktop (`vm.back()`), Desktop baut sich
mit Sweep-Animation neu auf.

## SD-Karte: AUS (absichtlich)

Die SD-Karte haengt am TFT-Modul auf **SPI0 – derselbe Bus wie das Display**. Ohne gesteckte
Karte blockiert der `sdcardio`-Probe den Bus, der Display-Refresh haengt -> **schwarzer/
freeze-Screen**. Deshalb: `SD_ENABLED = False` in `picoware/system/storage.py` – SD wird
**niemals angefasst**, `ensure_sd()` liefert sofort `songs/` (interner Flash) zurueck.
Songs liegen in `songs/` auf CIRCUITPY. Wer SD trotzdem will: `SD_ENABLED = True` setzen
UND Karte stecken (sonst Freeze!) -> `/sd/songs`.

App `synth`:
- **PLAY-Modus, 12 Tasten (chromatische Oktave):**
  - rechts allein: I/J/K = Ton 1-3
  - links allein: W/A/S/D = Ton 5-8
  - **links + rechts gleichzeitig** (z. B. W+I, A+J): Ton 1-12 (4x3 Kombinationen)
  - Chorus-Effekt: pro Taste 2 leicht verstimmte Oszillatoren
- **L kurz** = PLAY/EDIT umschalten, **L 1 s halten** = zurueck
- **EDIT:** W/S = Oktave, A/D = Waveform (SAW/SQR/SIN/TRI/NOI), I/J = Song waehlen, K = play/stop
- Display: Status (SD/FLASH + Song), Oszilloskop, Klavier mit 25 Tasten, gespielte Noten

Andere Apps: snake (WASD + I Pause), pong (W/S + I Aufschlag), dice (Taste = wuerfeln),
leds (W/S links, A/D rechts, K Blink, I aus), clock (Uptime), selftest (I = Piep-Test),
settings (W/S Zeile, A/D Wert, I speichern + Piep, Volume live).

Display refresht in **jeder** ViewManager-Loop-Iteration (waehrend Audio laeuft auf 10 fps
begrenzt – RP2040 I2S/DMA vs. Display-Refresh). Boot-Steps sind einzeln try/except-gekapselt:
bei Display-Fehler bootet das Geraet trotzdem weiter und meldet alles im REPL.

## Songs

WAV-Dateien in `songs/` auf dem internen Flash (CIRCUITPY) – SD siehe oben (deaktiviert).
16-bit PCM, 22050 Hz, mono:

```
ffmpeg -i input.mp3 -ar 22050 -ac 1 -c:a pcm_s16le output.wav
```

## Neue App hinzufuegen (picoware-App-Protokoll)

`apps/meineapp.py` anlegen – picoware-kompatibel mit `start(view_manager)` / `run(view_manager)`
(nicht-blockierend, eine Frame pro Aufruf) / `stop(view_manager)`:

```python
import gc, traceback
from apps._common import Pad, ctx_of, make_screen, make_label, screen_refresh

TITLE = "Meine App"
DESC = "kurze Beschreibung fuers Menue"

_app = {}

class App:
    def __init__(self, ctx):
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(ctx["display"], 4)
        ...  # UI bauen
    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True          # True = App beenden
        ...                      # eine Frame-Logik
        return False
    def cleanup(self):
        ...

def start(vm):
    try:
        _app["a"] = App(ctx_of(vm))   # ctx wie frueher: display, buttons, synth, ...
        return True
    except Exception:
        traceback.print_exc()
        return False

def run(vm):
    a = _app.get("a")
    if a is not None and a.frame():
        vm.back()                    # zurueck zum Desktop

def stop(vm):
    a = _app.pop("a", None)
    if a is not None:
        try: a.cleanup()
        except Exception: traceback.print_exc()
    gc.collect()
```

Dateien mit `_` am Anfang (z. B. `_common.py`) werden nicht als App angezeigt.
