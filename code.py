import gc
import math
import os
import random
import sys
import time
import traceback

import board
import digitalio


def print_exc_safe():
    # alte CircuitPython-Versionen haben kein traceback.print_exc()
    pe = getattr(traceback, "print_exc", None)
    if pe is not None:
        try:
            pe()
        except Exception:
            pass
        return
    try:
        ei = sys.exc_info()
        traceback.print_exception(ei[0], ei[1], ei[2])
    except Exception:
        pass

WIDTH = 160
HEIGHT = 128


def _pin(name, fallback):
    return getattr(board, name, fallback)


PIN_BL = _pin("TFT_BACKLIGHT", board.GP17)
PIN_SCK = _pin("SCK", board.GP18)
PIN_MOSI = _pin("MOSI", board.GP19)
PIN_MISO = _pin("MISO", board.GP16)
PIN_TFT_CS = _pin("TFT_CS", board.GP20)
PIN_TFT_DC = _pin("TFT_DC", board.GP22)
PIN_TFT_RST = _pin("TFT_RESET", board.GP26)
PIN_I2S_BCK = _pin("AUDIO_BCLK", board.GP10)
PIN_I2S_WS = _pin("AUDIO_LRCLK", board.GP11)
PIN_I2S_DATA = _pin("AUDIO_DIN", board.GP9)
PIN_LED_R = _pin("BLUE_LED", board.GP4)
PIN_LED_L = _pin("WHITE_LED", board.GP28)

BUTTON_PINS = {
    "W": _pin("BUTTON_W", board.GP5),
    "A": _pin("BUTTON_A", board.GP6),
    "S": _pin("BUTTON_S", board.GP7),
    "D": _pin("BUTTON_D", board.GP8),
    "I": _pin("BUTTON_I", board.GP12),
    "J": _pin("BUTTON_J", board.GP13),
    "K": _pin("BUTTON_K", board.GP14),
    "L": _pin("BUTTON_L", board.GP15),
}

C_BG = 0x1A0600
C_PANEL = 0x3D1500
C_TEXT = 0xFF7A00
C_DIM = 0xA85400
C_ACCENT = 0xFFA028
C_ON = 0xFFB040
C_SEL = 0x7A3A00
C_BAD = 0xFF2020

APP_DIR = "apps"
SONGS_DIR = "songs"


def backlight_on():
    try:
        bl = digitalio.DigitalInOut(PIN_BL)
        bl.direction = digitalio.Direction.OUTPUT
        bl.value = True
    except ValueError:
        pass  # Pin schon belegt (z.B. board.DISPLAY-Backlight) - ok
    except Exception as e:
        print("backlight error:", repr(e))


backlight_on()

ST7735_INIT = [
    0x01, 0x80, 0x96, 0x11, 0x80, 0xFF,
    0xB1, 0x03, 0x01, 0x2C, 0x2D, 0xB2, 0x03, 0x01, 0x2C, 0x2D,
    0xB3, 0x06, 0x01, 0x2C, 0x2D, 0x01, 0x2C, 0x2D, 0xB4, 0x01, 0x07,
    0xC0, 0x03, 0xA2, 0x02, 0x84, 0xC1, 0x01, 0xC5,
    0xC2, 0x02, 0x0A, 0x00, 0xC3, 0x02, 0x8A, 0x2A, 0xC4, 0x02, 0x8A, 0xEE,
    0xC5, 0x01, 0x0E, 0x20, 0x00,
    0x36, 0x01, 0xC0, 0x3A, 0x01, 0x05,
    0xE0, 0x10, 0x02, 0x1C, 0x07, 0x12, 0x37, 0x32, 0x29, 0x2D, 0x29, 0x25, 0x2B, 0x39, 0x00, 0x01, 0x03, 0x10,
    0xE1, 0x10, 0x03, 0x1D, 0x07, 0x06, 0x2E, 0x2C, 0x29, 0x2D, 0x2E, 0x2E, 0x37, 0x3F, 0x00, 0x00, 0x02, 0x10,
    0x13, 0x80, 0x0A, 0x29, 0x80, 0x64,
]


def raw_solid(color565, ms=250):
    spi = None
    cs = dc = rst = None
    try:
        import busio

        try:
            import displayio
            displayio.release_displays()   # Pins freigeben (warmes REPL: GP18/GP17 sonst "in use")
        except Exception:
            pass
        spi = busio.SPI(PIN_SCK, MOSI=PIN_MOSI, MISO=PIN_MISO)
        cs = digitalio.DigitalInOut(PIN_TFT_CS)
        cs.direction = digitalio.Direction.OUTPUT
        cs.value = True
        dc = digitalio.DigitalInOut(PIN_TFT_DC)
        dc.direction = digitalio.Direction.OUTPUT
        dc.value = False
        rst = digitalio.DigitalInOut(PIN_TFT_RST)
        rst.direction = digitalio.Direction.OUTPUT
        rst.value = False
        time.sleep(0.01)
        rst.value = True
        time.sleep(0.05)
        while not spi.try_lock():
            time.sleep(0.001)
        spi.configure(baudrate=30000000, polarity=0, phase=0)
        i = 0
        while i < len(ST7735_INIT):
            c = ST7735_INIT[i]
            n = ST7735_INIT[i + 1]
            i += 2
            delayed = False
            if n & 0x80:
                delayed = True
                n &= 0x7F
            data = bytes(ST7735_INIT[i:i + n])
            i += n
            dc.value = False
            cs.value = False
            spi.write(bytes([c]))
            if data:
                dc.value = True
                spi.write(data)
            cs.value = True
            if delayed and i < len(ST7735_INIT):
                d = ST7735_INIT[i]
                i += 1
                time.sleep(d / 1000.0)
        dc.value = False
        cs.value = False
        spi.write(bytes([0x2A]))
        cs.value = True
        dc.value = True
        cs.value = False
        spi.write(bytes([0, 0, 0, 131]))
        cs.value = True
        dc.value = False
        cs.value = False
        spi.write(bytes([0x2B]))
        cs.value = True
        dc.value = True
        cs.value = False
        spi.write(bytes([0, 0, 0, 161]))
        cs.value = True
        dc.value = False
        cs.value = False
        spi.write(bytes([0x2C]))
        cs.value = True
        dc.value = True
        px = bytes([color565 >> 8, color565 & 0xFF])
        chunk = px * 512
        for _ in range(-(-(132 * 162 * 2) // 1024)):
            spi.write(chunk)
        cs.value = True
        spi.unlock()
        time.sleep(ms / 1000.0)
    except Exception as e:
        print("raw_solid error:", repr(e))
    finally:
        try:
            if spi is not None:
                spi.deinit()
        except Exception:
            pass
        for p in (cs, dc, rst):
            try:
                if p is not None:
                    p.deinit()
            except Exception:
                pass


def get_display():
    d = getattr(board, "DISPLAY", None)
    if d is not None:
        print("display: board.DISPLAY (official Sprig UF2)")
        try:
            d.brightness = 1.0
        except Exception:
            pass
        try:
            d.auto_refresh = False  # manuelles refresh via screen_refresh (spart SPI-Traffic)
        except Exception:
            pass
        return d
    import busio
    import displayio
    import fourwire

    try:
        from adafruit_st7735r import ST7735R
    except ImportError:
        from adafruit_st7735 import ST7735 as ST7735R

    displayio.release_displays()
    backlight_on()
    # SPI0 direkt, exakt wie offizielles board.c: SCK GP18, MOSI GP19, MISO GP16, 30 MHz
    spi = busio.SPI(PIN_SCK, MOSI=PIN_MOSI, MISO=PIN_MISO)
    try:
        spi.configure(baudrate=30000000, polarity=0, phase=0)
    except Exception:
        pass
    bus = fourwire.FourWire(spi, command=PIN_TFT_DC, chip_select=PIN_TFT_CS, reset=PIN_TFT_RST)
    # exakt wie offizielles board.c: 160x128, colstart=0, rowstart=0, rotation=270, bgr
    try:
        d = ST7735R(bus, width=WIDTH, height=HEIGHT, rotation=270, bgr=True,
                    colstart=0, rowstart=0, auto_refresh=False)
    except TypeError:
        d = ST7735R(bus, width=WIDTH, height=HEIGHT, rotation=270, bgr=True)
        try:
            d.auto_refresh = False
        except Exception:
            pass
    try:
        d.brightness = 1.0
    except Exception:
        pass
    print("display: manual ST7735R on SPI0 ready")
    return d


def make_tilegrid(bitmap, pal, x=0, y=0):
    import displayio

    try:
        return displayio.TileGrid(bitmap, pal, x=x, y=y)
    except TypeError:
        pass
    try:
        return displayio.TileGrid(bitmap, pixel_shader=pal, x=x, y=y)
    except TypeError:
        pass
    return displayio.TileGrid(bitmap=bitmap, pixel_shader=pal, x=x, y=y)


def make_label(text, x, y, color=C_TEXT, scale=1):
    import terminalio
    from adafruit_display_text import label

    try:
        lb = label.Label(terminalio.FONT, text=text, color=color, scale=scale)
    except TypeError:
        lb = label.Label(terminalio.FONT, text=text, color=color)
    lb.x = x
    lb.y = y
    return lb


_scan_bmp = None
_scan_pal = None


def make_scanlines():
    global _scan_bmp, _scan_pal
    try:
        if not settings.get("scanlines", 0):
            return None
        import displayio

        if _scan_bmp is None:
            _scan_pal = displayio.Palette(2)
            _scan_pal[0] = 0x000000
            _scan_pal[1] = 0x000000
            try:
                _scan_pal.transparent_index = 0
            except Exception:
                try:
                    _scan_pal.make_transparent(0)
                except Exception:
                    pass
            _scan_bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)  # 1 bit = 2560 B, einmalig
            _scan_bmp.fill(0)
            for y in range(0, HEIGHT, 2):
                for x in range(WIDTH):
                    _scan_bmp[x, y] = 1
        return make_tilegrid(_scan_bmp, _scan_pal)
    except Exception as e:
        print("scanlines skipped:", repr(e))
        return None


def screen_refresh(display):
    global ref_err_shown, last_ref
    if display is None:
        return
    t = time.monotonic()
    if audio_playing and t - last_ref < 0.1:
        return
    last_ref = t
    try:
        display.refresh()
    except Exception as e:
        if not ref_err_shown:
            ref_err_shown = True
            print("display.refresh() error:", repr(e))


ref_err_shown = False
last_ref = 0.0
audio_playing = False


def fatal_screen(msg):
    try:
        import displayio

        disp = get_display()
        g = displayio.Group()
        pal = displayio.Palette(1)
        pal[0] = C_BG
        bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
        bmp.fill(0)
        g.append(make_tilegrid(bmp, pal))
        g.append(make_label("!! ERROR !!", 2, 12, C_ACCENT, scale=2))
        for i, line in enumerate(str(msg).split("\n")[:9]):
            g.append(make_label(line[:26], 2, 34 + i * 10, C_BAD))
        disp.root_group = g
        for _ in range(5):
            disp.refresh()
            time.sleep(0.05)
    except Exception as e:
        print("fatal_screen error:", repr(e))


display = None
boot_label = None
boot_bar = None
buttons = {}
led_r = None
led_l = None
synth = None
mixer = None
audio = None
settings = {"waveform": 0, "octave": 4, "volume": 0.8, "scanlines": 0, "chorus": 1, "theme": "amber"}
app_mods = {}


def boot_msg(msg):
    print("BOOT:", msg)
    if boot_label is not None:
        boot_label.text = ("BOOT " + msg)[:24]
    screen_refresh(display)


def draw_progress(done, total):
    if boot_bar is None:
        return
    w = WIDTH - 20
    filled = w * done // max(1, total)
    head = filled - 1 if filled > 0 else -1
    for x in range(w):
        if x == head:
            v = 2  # helle Comet-Spitze
        elif x < filled:
            v = 1
        else:
            v = 0
        for y in range(4):
            boot_bar[x, y] = v
    screen_refresh(display)


def init_display():
    global display, boot_label, boot_bar
    import displayio

    display = get_display()
    g = displayio.Group()
    pal = displayio.Palette(1)
    pal[0] = C_BG
    bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
    bmp.fill(0)
    g.append(make_tilegrid(bmp, pal))
    display.root_group = g          # erst Hintergrund setzen ...
    try:
        display.auto_refresh = False
    except Exception:
        pass
    for _ in range(3):              # ... dann Refresh hart erzwingen
        try:
            display.refresh()
        except Exception as e:
            print("init_display refresh error:", repr(e))
        time.sleep(0.02)
    try:
        g.append(make_label("//SPRIGWARE", 2, 9, C_ACCENT, scale=2))
    except Exception as e:
        print("init_display: label failed (adafruit_display_text missing?):", repr(e))
    boot_label = None  # Boot-Text sparen, Balken reicht
    bar_pal = displayio.Palette(3)
    bar_pal[0] = C_PANEL
    bar_pal[1] = C_ACCENT
    bar_pal[2] = C_ON
    boot_bar = displayio.Bitmap(WIDTH - 20, 4, 2)
    boot_bar.fill(0)
    g.append(make_tilegrid(boot_bar, bar_pal, x=10, y=112))
    sc = make_scanlines()
    if sc is not None:
        g.append(sc)
    screen_refresh(display)


def apply_theme(name):
    global C_BG, C_PANEL, C_TEXT, C_DIM, C_ACCENT, C_ON, C_SEL, C_BAD
    try:
        import apps._common as _ac

        name = _ac.apply_theme(name)
        th = _ac.THEMES[name]
    except Exception:
        name = "amber"
        th = {
            "C_BG": 0x1A0600, "C_PANEL": 0x3D1500, "C_TEXT": 0xFF7A00, "C_DIM": 0xA85400,
            "C_ACCENT": 0xFFA028, "C_ON": 0xFFB040, "C_SEL": 0x7A3A00, "C_BAD": 0xFF2020,
        }
    C_BG = th["C_BG"]
    C_PANEL = th["C_PANEL"]
    C_TEXT = th["C_TEXT"]
    C_DIM = th["C_DIM"]
    C_ACCENT = th["C_ACCENT"]
    C_ON = th["C_ON"]
    C_SEL = th["C_SEL"]
    C_BAD = th["C_BAD"]
    settings["theme"] = name
    return name


def load_settings():
    try:
        import json

        with open("settings.json") as f:
            settings.update(json.load(f))
    except Exception:
        pass
    try:
        import apps._common as _ac

        _ac.SCANLINES = bool(settings.get("scanlines", 1))
    except Exception:
        pass
    try:
        apply_theme(settings.get("theme", "amber"))
    except Exception:
        print_exc_safe()


def save_settings():
    try:
        import json

        with open("settings.json", "w") as f:
            json.dump(settings, f)
    except Exception:
        pass


def init_inputs():
    global led_r, led_l
    import pwmio

    led_r = pwmio.PWMOut(PIN_LED_R, frequency=1000, duty_cycle=0)
    led_l = pwmio.PWMOut(PIN_LED_L, frequency=1000, duty_cycle=0)
    for name, pin in BUTTON_PINS.items():
        d = digitalio.DigitalInOut(pin)
        d.direction = digitalio.Direction.INPUT
        d.pull = digitalio.Pull.UP
        buttons[name] = d


def init_audio():
    global synth, mixer
    import audiomixer
    import synthio

    synth_cls = getattr(synthio, "Synthesizer", None) or getattr(synthio, "Synth", None)
    if synth_cls is None:
        raise AttributeError("synthio ohne Synthesizer")
    synth = synth_cls(sample_rate=22050, channel_count=1)
    mixer = audiomixer.Mixer(sample_rate=22050, channel_count=1, buffer_size=8192)
    mixer.voice[0].play(synth)
    vol = float(settings.get("volume", 0.8))
    mixer.voice[0].level = vol
    mixer.voice[1].level = vol


def audio_start():
    global audio, audio_playing
    if audio_playing or mixer is None:
        return
    try:
        if audio is None:
            import audiobusio

            audio = audiobusio.I2SOut(bit_clock=PIN_I2S_BCK, word_select=PIN_I2S_WS, data=PIN_I2S_DATA)
        audio.play(mixer)
        audio_playing = True
    except Exception:
        print_exc_safe()


def audio_stop():
    global audio_playing
    if not audio_playing or audio is None:
        return
    try:
        audio.pause()
    except Exception:
        pass
    audio_playing = False


def list_apps():
    out = []
    try:
        for f in os.listdir(APP_DIR):
            if f.endswith(".py") and not f.startswith("_"):
                out.append(f[:-3])
    except Exception as e:
        print("apps list error:", e)
    return sorted(out)


def load_app(name):
    if name in app_mods:
        return app_mods[name]
    pkg = __import__("apps." + name)
    mod = getattr(pkg, name)
    app_mods[name] = mod
    return mod


def app_info(name):
    try:
        mod = load_app(name)
        return getattr(mod, "TITLE", name), getattr(mod, "DESC", "")
    except Exception:
        print_exc_safe()
        return name, "(load error)"


def ease_out(p):
    p = max(0.0, min(1.0, p))
    return 1.0 - (1.0 - p) ** 3


class Pad:
    def __init__(self, btns):
        self.buttons = btns
        self.prev = {n for n, d in btns.items() if not d.value}
        self.last = {}
        self.l_down = -1.0

    def poll(self):
        now = {n for n, d in self.buttons.items() if not d.value}
        t = time.monotonic()
        edges = set()
        for n in now - self.prev:
            if t - self.last.get(n, -1) > 0.04:
                edges.add(n)
                self.last[n] = t
        if "L" in edges:
            self.l_down = t
        exit_req = False
        if self.l_down >= 0.0 and t - self.l_down >= 1.0:
            exit_req = True
            self.l_down = -1.0
        self.prev = now
        return now, edges, t, exit_req


ICONS = {
    "synth": ["................", "..############..", "..#.#..#..#.#.#.", "..#.#..#..#.#.#.", "..#.#..#..#.#.#.", "..#............#", "..#............#", "..#............#", "..#............#", "..#............#", "..#............#", "..#............#", "..############..", "................", "................", "................"],
    "snake": ["................", ".....######.....", "....#......#....", "....#......#....", "....#..#####....", "....#.#.........", "....#.#.####....", "....#.#.#..#....", "....#...#..#....", "....#####..#....", "...........#....", "..##########....", "..#.............", "..#.............", "..##############", "................"],
    "pong": ["#..............#", "#..............#", "#..............#", "#......##......#", "#..............#", "#..............#", "#..............#", "#..............#", "#..............#", "#..............#", "#......##......#", "#..............#", "#..............#", "#..............#", "#..............#", "................"],
    "dice": ["................", "..############..", "..#..........#..", "..#..#....#..#..", "..#..........#..", "..#....##....#..", "..#..........#..", "..#..#....#..#..", "..#..........#..", "..############..", "................", "................", "................", "................", "................", "................"],
    "leds": [".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", ".###........###.", "................"],
    "clock": ["....########....", "...#........#...", "..#..........#..", "..#....#.....#..", "..#...#......#..", ".#....#......#..", ".#....#..#...#..", "#............#..", "#............#..", ".#...........#..", ".#...........#..", "..#..........#..", "..#..........#..", "...#........#...", "....########....", "................"],
    "selftest": ["................", "..############..", "..#..........#..", "..#.........##..", "..#..#.....#.#..", "..#...#...#..#..", "..#....#.#...#..", "..#.....##...#..", "..#..........#..", "..#..........#..", "..############..", "................", "................", "................", "................", "................"],
    "settings": ["................", "...######.#.....", "................", "..#...######....", "................", "...######..#....", "................", "................", "................", "................", "................", "................", "................", "................", "................", "................"],
    "rainbow": ["................", "..############..", "..#..........#..", "..#.######..#...", "..#.#....#.##...", "..#.#.##.#..#...", "..#.#..#.#..#...", "..#..##..#..#...", "..#......#..#...", "..#.####.#..#...", "..#......#..#...", "..#.####.#..#...", "..#......#..#...", "..#......#..#...", "..############..", "................"],
    "matrix": ["#..#...#..#..#..", ".#..#...#..#.#..", "#..#.#.#..#..#..", "..#..#...#..#.#.", "#..#...#.#..#..#", "..#..#.#...#..#.", ".#...#..#.#.#...", "#..#..#...#..#..", "..#...#.#.#..#..", "#..#.#...#..#.#.", ".#..#..#.#..#...", "#..#...#..#..#..", "..#.#..#...#..#.", ".#..#...#.#.#...", "#..#..#.#...#.#.", "................"],
    "fire": ["......##........", ".....####.......", "....######......", "...########.....", "..##########....", "..##########....", ".############...", ".############...", "#############...", "#############...", ".###########....", "..#########.....", "...#######......", "....#####.......", ".....###........", "................"],
    "life": ["................", "................", "..##....##......", "..##....##......", "................", "................", "....####........", "....#..#........", "....#..#........", "....####........", "................", "..##............", "..#.............", "..##............", "................", "................"],
    "etch": ["................", "..############..", "..#..........#..", "..#..........#..", "..#....#.....#..", "..#....#.....#..", "..#....####..#..", "..#..........#..", "..#..........#..", "..#..........#..", "..#..........#..", "..############..", "..#........#....", "..#........#....", ".##........##...", "................"],
    "reaction": [".......##.......", "......###.......", ".....####.......", "....#####.......", "...######.......", "..#####.........", ".####...........", "####............", "..###...........", "...####.........", "....#####.......", ".....######.....", "......#####.....", ".......###......", "........#.......", "................"],
}

MINI = 20
MINI_GAP = 24
BIG = 48


def draw_icon(bmp, name, scale=1, ox=0, oy=0):
    rows = ICONS.get(name)
    if rows is None:
        return False
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "#":
                for dy in range(scale):
                    for dx in range(scale):
                        bmp[ox + x * scale + dx, oy + y * scale + dy] = 1
    return True


def sweep(group, color=C_ACCENT, h=10, step=18, delay=0.012):
    import displayio

    pal = displayio.Palette(1)
    pal[0] = color
    bmp = displayio.Bitmap(WIDTH, h, 1)
    bmp.fill(0)
    bar = make_tilegrid(bmp, pal)
    group.append(bar)
    y = -h
    while y < HEIGHT:
        bar.y = y
        screen_refresh(display)
        y += step
        time.sleep(delay)
    try:
        group.remove(bar)
    except Exception:
        pass
    screen_refresh(display)


S = {}
_splashed = False


def splash():
    global _splashed
    if _splashed or display is None:
        return
    _splashed = True
    if any(not d.value for d in buttons.values()):
        return
    import displayio

    letters = []
    g = displayio.Group()
    pal = displayio.Palette(1)
    pal[0] = C_BG
    bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
    bmp.fill(0)
    g.append(make_tilegrid(bmp, pal))
    cw = 13
    total = 9 * cw
    start_x = (WIDTH - total) // 2
    target_y = HEIGHT // 2 - 6
    for i, ch in enumerate("SPRIGWARE"):
        lb = make_label(ch, start_x + i * cw, -20, C_ACCENT if i % 2 == 0 else C_TEXT, scale=2)
        g.append(lb)
        letters.append({"lb": lb, "ty": target_y, "cy": -20 - i * 8, "delay": i * 0.05})
    sc = make_scanlines()
    if sc is not None:
        g.append(sc)
    display.root_group = g
    t0 = time.monotonic()
    while True:
        t = time.monotonic()
        if any(not d.value for d in buttons.values()):
            break
        done = True
        for L in letters:
            if t - t0 < L["delay"]:
                done = False
                continue
            if L["cy"] < L["ty"]:
                diff = L["ty"] - L["cy"]
                L["cy"] += max(1, diff // 4)
                if L["cy"] > L["ty"]:
                    L["cy"] = L["ty"]
                done = False
            L["lb"].y = int(L["cy"])
        screen_refresh(display)
        if done or t - t0 > 1.6:
            break
        time.sleep(0.02)
    if not any(not d.value for d in buttons.values()):
        gt0 = time.monotonic()
        while time.monotonic() - gt0 < 0.25:
            for i, L in enumerate(letters):
                if random.random() < 0.35:
                    L["lb"].x = start_x + i * cw + random.randint(-2, 2)
                else:
                    L["lb"].x = start_x + i * cw
                if random.random() < 0.2:
                    L["lb"].color = C_ON if random.random() < 0.5 else C_TEXT
            screen_refresh(display)
            time.sleep(0.04)
        for i, L in enumerate(letters):
            L["lb"].x = start_x + i * cw
            L["lb"].color = C_ACCENT if i % 2 == 0 else C_TEXT
        screen_refresh(display)
        upal = displayio.Palette(1)
        upal[0] = C_ACCENT
        ubmp = displayio.Bitmap(2, 3, 1)
        ubmp.fill(0)
        ubar = make_tilegrid(ubmp, upal, x=start_x, y=target_y + 18)
        g.append(ubar)
        w = 2
        while w < total:
            ubmp = displayio.Bitmap(w, 3, 1)
            ubmp.fill(0)
            try:
                g.remove(ubar)
            except Exception:
                pass
            ubar = make_tilegrid(ubmp, upal, x=start_x, y=target_y + 18)
            g.append(ubar)
            w += 8
            screen_refresh(display)
            time.sleep(0.015)
        time.sleep(0.3)
        screen_refresh(display)


def wait_release(timeout=1.5):
    t0 = time.monotonic()
    while any(not d.value for d in buttons.values()):
        if time.monotonic() - t0 > timeout:
            break
        screen_refresh(display)
        time.sleep(0.02)


def build_carousel(names, sel):
    import displayio

    g = displayio.Group()
    pal = displayio.Palette(1)
    pal[0] = C_BG
    bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
    bmp.fill(0)
    g.append(make_tilegrid(bmp, pal))
    hp = displayio.Palette(1)
    hp[0] = C_PANEL
    hb = displayio.Bitmap(WIDTH, 16, 1)
    hb.fill(0)
    g.append(make_tilegrid(hb, hp, x=0, y=0))
    ap = displayio.Palette(1)
    ap[0] = C_ACCENT
    ab = displayio.Bitmap(10, 2, 1)
    ab.fill(0)
    acc = make_tilegrid(ab, ap, x=2, y=16)
    g.append(acc)
    g.append(make_label("//SPRIGWARE", 2, 11, C_ACCENT))
    clock = make_label("00:00", 96, 11, C_TEXT)
    g.append(clock)
    fps = make_label("", 126, 11, C_DIM)
    g.append(fps)
    hb2 = make_label("_", 152, 11, C_ON)
    g.append(hb2)
    fp = displayio.Palette(2)
    fp[0] = C_BG
    fp[1] = C_ACCENT
    try:
        fp.transparent_index = 0
    except Exception:
        pass
    fb = displayio.Bitmap(BIG + 4, BIG + 4, 2)
    fb.fill(0)
    for x in range(BIG + 4):
        fb[x, 0] = 1
        fb[x, 1] = 1
        fb[x, BIG + 2] = 1
        fb[x, BIG + 3] = 1
    for y in range(BIG + 4):
        fb[0, y] = 1
        fb[1, y] = 1
        fb[BIG + 2, y] = 1
        fb[BIG + 3, y] = 1
    frame = make_tilegrid(fb, fp, x=(WIDTH - BIG) // 2 - 2, y=20)
    g.append(frame)
    big_pal = displayio.Palette(2)
    big_pal[0] = C_PANEL
    big_pal[1] = C_ACCENT
    big_bmp = displayio.Bitmap(BIG, BIG, 2)
    big_bmp.fill(0)
    big = make_tilegrid(big_bmp, big_pal, x=(WIDTH - BIG) // 2, y=22)
    g.append(big)
    name_lb = make_label("", 20, 74, C_ACCENT, scale=2)
    g.append(name_lb)
    desc = make_label("", 2, 92, C_DIM)
    g.append(desc)
    hint = make_label("A/D blaettern  I start  K liste", 2, HEIGHT - 8, C_DIM)
    g.append(hint)
    big_bmps = {}
    for name in names:
        b = displayio.Bitmap(BIG, BIG, 2)
        b.fill(0)
        draw_icon(b, name, scale=3)
        big_bmps[name] = b
    minis = []
    for i, name in enumerate(names):
        mp = displayio.Palette(2)
        mp[0] = C_PANEL
        mp[1] = C_DIM
        mb = displayio.Bitmap(MINI, MINI, 2)
        mb.fill(0)
        draw_icon(mb, name, scale=1, ox=2, oy=2)
        tg = make_tilegrid(mb, mp, x=70 + i * MINI_GAP, y=102)
        g.append(tg)
        minis.append(tg)
    sc = make_scanlines()
    if sc is not None:
        g.append(sc)
    S.clear()
    S.update({
        "group": g, "names": names, "pos": float(sel), "big_idx": -1,
        "minis": minis, "big_tg": big, "big_pal": big_pal, "big_bmps": big_bmps,
        "name_lb": name_lb, "desc": desc, "hint": hint,
        "acc": acc, "fps": fps, "hb": hb2, "clock": clock, "mode": "carousel",
        "list_rows": None, "list_bar": None, "list_sel": 0, "list_off": 0,
        "t0": time.monotonic(), "anim": None,
    })
    paint(float(sel))
    display.root_group = g
    screen_refresh(display)


def paint(pos):
    names = S["names"]
    n = len(names)
    if not n:
        return
    sel = int(round(pos)) % n
    blink = int(time.monotonic() * 4) % 2 == 0
    for i, tg in enumerate(S["minis"]):
        off = (i - pos) % n
        if off > n / 2:
            off -= n
        on = abs(off) < 0.5
        tg.pixel_shader[0] = C_SEL if on else C_PANEL
        tg.pixel_shader[1] = (C_ON if blink else C_ACCENT) if on else C_DIM
        tg.x = int(70 + off * MINI_GAP)
        tg.y = 102
    if S["big_idx"] != sel:
        S["big_idx"] = sel
        name = names[sel]
        g = S["group"]
        try:
            g.remove(S["big_tg"])
        except Exception:
            pass
        tg = make_tilegrid(S["big_bmps"][name], S["big_pal"], x=(WIDTH - BIG) // 2, y=22)
        g.append(tg)
        S["big_tg"] = tg
    S["big_tg"].x = (WIDTH - BIG) // 2 + int((pos - round(pos)) * MINI_GAP * 0.5)
    title, d = app_info(names[sel])
    S["name_lb"].text = title[:12].upper()
    S["name_lb"].x = max(2, (WIDTH - 12 * len(S["name_lb"].text)) // 2)
    S["desc"].text = ""


def build_list(names, sel):
    import displayio

    g = displayio.Group()
    pal = displayio.Palette(1)
    pal[0] = C_BG
    bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
    bmp.fill(0)
    g.append(make_tilegrid(bmp, pal))
    hp = displayio.Palette(1)
    hp[0] = C_PANEL
    hb = displayio.Bitmap(WIDTH, 16, 1)
    hb.fill(0)
    g.append(make_tilegrid(hb, hp, x=0, y=0))
    g.append(make_label("// APPS", 2, 11, C_ACCENT))
    page = make_label("", 128, 11, C_DIM)
    g.append(page)
    bp = displayio.Palette(1)
    bp[0] = C_SEL
    bb = displayio.Bitmap(WIDTH - 4, 14, 1)
    bb.fill(0)
    bar = make_tilegrid(bb, bp, x=2, y=20)
    g.append(bar)
    rows = []
    for i in range(6):
        lb = make_label("", 6, 38 + i * 14, C_TEXT)
        rows.append(lb)
        g.append(lb)
    sc = make_scanlines()
    if sc is not None:
        g.append(sc)
    S["mode"] = "list"
    S["group"] = g
    S["list_rows"] = rows
    S["list_bar"] = bar
    S["list_sel"] = sel % max(1, len(names))
    S["list_off"] = 0
    S["page"] = page
    paint_list()
    display.root_group = g
    screen_refresh(display)


LIST_ROWS = 6
LIST_Y0 = 20
LIST_RH = 14


def paint_list():
    names = S["names"]
    rows = S["list_rows"]
    sel = S["list_sel"]
    n = len(names)
    off = S.get("list_off", 0)
    if sel < off:
        off = sel
    if sel >= off + LIST_ROWS:
        off = sel - LIST_ROWS + 1
    off = max(0, min(off, max(0, n - LIST_ROWS)))
    S["list_off"] = off
    for i, lb in enumerate(rows):
        j = off + i
        if j < n:
            on = j == sel
            t, d = app_info(names[j])
            lb.text = ("> " if on else "  ") + ("%s" % t)[:24]
            lb.color = C_ACCENT if on else C_TEXT
        else:
            lb.text = ""
    S["list_bar"].y = LIST_Y0 + (sel - off) * LIST_RH
    pg = S.get("page")
    if pg is not None:
        pg.text = "%d/%d" % (sel + 1, n)


def show_error(msg):
    if display is None:
        return
    try:
        import displayio

        g = displayio.Group()
        pal = displayio.Palette(1)
        pal[0] = 0x300800
        bmp = displayio.Bitmap(WIDTH, 20, 1)
        bmp.fill(0)
        g.append(make_tilegrid(bmp, pal, x=0, y=50))
        g.append(make_label(msg[:24], 4, 63, C_BAD))
        display.root_group = g
        screen_refresh(display)
    except Exception:
        pass


def launch_fx():
    pal = S["big_pal"]
    old0 = pal[0]
    pal[0] = C_ACCENT
    try:
        pal[1] = C_BG
    except Exception:
        pass
    screen_refresh(display)
    time.sleep(0.08)
    pal[0] = old0
    try:
        pal[1] = C_ACCENT
    except Exception:
        pass
    screen_refresh(display)
    time.sleep(0.03)
    pal[0] = C_ON
    screen_refresh(display)
    time.sleep(0.04)
    pal[0] = old0
    screen_refresh(display)
    sweep(S["group"])


def boot():
    steps = (load_settings, init_display, init_inputs, init_audio)
    total = len(steps)
    for i, step in enumerate(steps):
        draw_progress(i, total)
        boot_msg(step.__name__)
        try:
            step()
            boot_msg(step.__name__ + " ok")
        except Exception:
            print_exc_safe()
            boot_msg(step.__name__ + " FAIL")
    draw_progress(total, total)
    if display is not None:
        for _ in range(3):
            screen_refresh(display)
            time.sleep(0.05)
    gc.collect()
    boot_msg("READY")
    print("boot done, display:", display is not None)


ctx = {}


def menu_loop():
    names = list_apps()
    if not names:
        show_error("no apps/ found")
    sel = 0
    pad = Pad(buttons)
    first = True
    try:
        splash()
        wait_release()
        build_carousel(names, sel)
    except Exception:
        print_exc_safe()
        if "names" not in S:
            show_error("menu build failed - see REPL")
    while True:
        try:
            now, edges, t, exit_req = pad.poll()
            n = len(names)
            if n and S["mode"] == "carousel":
                if "A" in edges or "W" in edges:
                    S["anim"] = {"from": S["pos"], "to": S["pos"] - 1, "t0": t}
                elif "D" in edges or "S" in edges:
                    S["anim"] = {"from": S["pos"], "to": S["pos"] + 1, "t0": t}
                if "I" in edges:
                    if led_r is not None:
                        led_r.duty_cycle = 65535
                    launch_fx()
                    name = names[int(round(S["pos"])) % n]
                    print("start app:", name)
                    try:
                        display.root_group = None  # Karussell-Bitmaps freigeben
                    except Exception:
                        pass
                    gc.collect()
                    try:
                        load_app(name).run(ctx)
                        print("app exited:", name)
                    except Exception as e:
                        print("app crashed:", name, repr(e))
                        print_exc_safe()
                        show_error("APP ERROR - see REPL")
                        t0 = time.monotonic()
                        while time.monotonic() - t0 < 1.5:
                            screen_refresh(display)
                            time.sleep(0.05)
                    audio_stop()
                    try:
                        display.root_group = None  # App-Bitmaps freigeben
                    except Exception:
                        pass
                    gc.collect()
                    if led_r is not None:
                        led_r.duty_cycle = 1200
                    build_carousel(names, int(round(S["pos"])) % n)
                    if not first:
                        sweep(S["group"], color=C_SEL, h=8, step=22, delay=0.01)
                    first = False
                    pad = Pad(buttons)
                    wait_release(0.5)
                    continue
                if "K" in edges:
                    build_list(names, int(round(S["pos"])) % n)
                    continue
            elif n and S["mode"] == "list":
                if "W" in edges or "A" in edges:
                    S["list_sel"] = (S["list_sel"] - 1) % n
                    paint_list()
                if "S" in edges or "D" in edges:
                    S["list_sel"] = (S["list_sel"] + 1) % n
                    paint_list()
                if "L" in edges:
                    build_carousel(names, S["list_sel"])
                    continue
                if "I" in edges:
                    if led_r is not None:
                        led_r.duty_cycle = 65535
                    sweep(S["group"])
                    name = names[S["list_sel"] % n]
                    print("start app:", name)
                    try:
                        display.root_group = None
                    except Exception:
                        pass
                    gc.collect()
                    try:
                        load_app(name).run(ctx)
                        print("app exited:", name)
                    except Exception as e:
                        print("app crashed:", name, repr(e))
                        print_exc_safe()
                        show_error("APP ERROR - see REPL")
                        t0 = time.monotonic()
                        while time.monotonic() - t0 < 1.5:
                            screen_refresh(display)
                            time.sleep(0.05)
                    audio_stop()
                    try:
                        display.root_group = None
                    except Exception:
                        pass
                    gc.collect()
                    if led_r is not None:
                        led_r.duty_cycle = 1200
                    build_carousel(names, S["list_sel"])
                    sweep(S["group"], color=C_SEL, h=8, step=22, delay=0.01)
                    pad = Pad(buttons)
                    wait_release(0.5)
                    continue
                if "K" in edges:
                    build_carousel(names, S["list_sel"])
                    continue
            anim = S.get("anim")
            if anim is not None:
                p = (t - anim["t0"]) / 0.15
                if p >= 1.0:
                    S["pos"] = float(anim["to"])
                    S.pop("anim", None)
                else:
                    S["pos"] = anim["from"] + (anim["to"] - anim["from"]) * ease_out(p)
            if S["mode"] == "carousel" and (anim is not None or t - S.get("last_paint", 0.0) > 0.05):
                paint(S["pos"])
                S["last_paint"] = t
            btg = S.get("big_tg")
            if S["mode"] == "carousel" and btg is not None:
                btg.y = 22 + int(2 * math.sin(t * 2.5))
            acc = S.get("acc")
            if acc is not None:
                acc.x = 2 + int((t * 60) % (WIDTH - 12))
            clk = S.get("clock")
            if clk is not None:
                up = t - S["t0"]
                clk.text = "%02d:%02d" % (int(up // 60) % 100, int(up) % 60)
            if led_l is not None:
                led_l.duty_cycle = 3000
            S["frames"] = S.get("frames", 0) + 1
            fps_t0 = S.get("fps_t0")
            if fps_t0 is None or t - fps_t0 >= 1.0:
                if S.get("fps") is not None and fps_t0 is not None:
                    S["fps"].text = "%d" % int(S["frames"] / max(0.001, t - fps_t0))
                S["frames"] = 0
                S["fps_t0"] = t
            hb = S.get("hb")
            last_hb = S.get("last_hb", 0.0)
            if hb is not None and t - last_hb > 0.5:
                hb.text = "_" if int(t * 2) % 2 == 0 else " "
                S["last_hb"] = t
            screen_refresh(display)
        except Exception as e:
            print("menu error:", repr(e))
            try:
                gc.collect()
                if not S.get("group") or "names" not in S:
                    build_carousel(names, sel)
                    screen_refresh(display)
            except Exception:
                pass
        if t - S.get("gc_t0", 0.0) > 2.0:
            S["gc_t0"] = t
            gc.collect()
        time.sleep(0.002)


def _check_libs():
    problems = []
    for m in ("displayio", "fourwire", "terminalio", "adafruit_display_text"):
        try:
            __import__(m)
        except Exception as e:
            problems.append("%s (%r)" % (m, e))
    try:
        import adafruit_st7735r  # noqa: F401
    except Exception:
        try:
            import adafruit_st7735  # noqa: F401
        except Exception as e:
            problems.append("adafruit_st7735r/st7735 (%r)" % (e,))
    return problems


def _red_screen_solid():
    # rotes Vollbild als letztes Lebenszeichen - nie still schwarz stehen bleiben
    d = getattr(board, "DISPLAY", None)
    if d is not None:
        try:
            import displayio as _dio
            _g = _dio.Group()
            _pal = _dio.Palette(1)
            _pal[0] = 0xF800
            _bmp = _dio.Bitmap(WIDTH, HEIGHT, 1)
            _bmp.fill(0)
            _g.append(make_tilegrid(_bmp, _pal))
            d.root_group = _g
            for _ in range(5):
                d.refresh()
                time.sleep(0.05)
            return
        except Exception as e:
            print("_red_screen_solid displayio error:", repr(e))
    raw_solid(0xF800, 20000)


if getattr(board, "DISPLAY", None) is None:
    raw_solid(0xFC00, 250)   # orange Blitz nur auf generic UF2 = SPI+Backlight OK

_libs = _check_libs()
if _libs:
    print("MISSING LIBS in /lib:", _libs)
    print("-> circup install adafruit_st7735r adafruit_display_text")
    _red_screen_solid()
    while True:
        time.sleep(1)

try:
    boot()
    if display is None:
        raise RuntimeError("DISPLAY INIT failed (see BOOT logs in REPL)")
    ctx = {
        "display": display,
        "buttons": buttons,
        "led_r": led_r,
        "led_l": led_l,
        "audio": audio,
        "synth": synth,
        "mixer": mixer,
        "settings": settings,
        "save_settings": save_settings,
        "songs_dir": SONGS_DIR,
        "width": WIDTH,
        "height": HEIGHT,
        "audio_start": audio_start,
        "audio_stop": audio_stop,
        "apply_theme": apply_theme,
    }
    menu_loop()
except Exception as e:
    print_exc_safe()
    try:
        fatal_screen("ERROR:\n%s" % repr(e))
    except Exception:
        pass
    if display is None:
        _red_screen_solid()
    while True:
        time.sleep(1)