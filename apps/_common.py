import array
import math
import os
import random
import time

import displayio
import synthio
import terminalio
from adafruit_display_text import label

WIDTH = 160
HEIGHT = 128

C_BG = 0x1A0600
C_PANEL = 0x3D1500
C_TEXT = 0xFF7A00
C_DIM = 0xA85400
C_ACCENT = 0xFFA028
C_WAVE = 0xFF7A00
C_KEY_W = 0xFF9040
C_KEY_W_HIT = 0xFFFFFF
C_KEY_B = 0x3D1500
C_KEY_B_HIT = 0xFF4000
C_ON = 0xFFB040
C_OFF = 0x552800
C_SEL = 0x7A3A00
C_WARN = 0xFF5000
C_BAD = 0xFF2020

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
CHORD_NAMES = ["Maj", "Min", "Dim", "Pwr"]
CHORD_INTERVALS = [[0, 4, 7], [0, 3, 7], [0, 3, 6], [0, 7]]
SCALE = [0, 1, 2, 3, 4, 5, 6]
WHITE_NAMES = "CDEFGAB"


def mtof(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def ease_out(p):
    p = max(0.0, min(1.0, p))
    return 1.0 - (1.0 - p) ** 3


def screen_refresh(display):
    if display is None:
        return
    try:
        display.refresh()
    except Exception:
        pass


def make_tilegrid(bitmap, pal, x=0, y=0):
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
    try:
        lb = label.Label(terminalio.FONT, text=text, color=color, scale=scale)
    except TypeError:
        lb = label.Label(terminalio.FONT, text=text, color=color)
    lb.x = x
    lb.y = y
    return lb


_scan_bmp = None
_scan_pal = None
SCANLINES = False  # default aus; code.py setzt es aus settings.json


def print_exc_safe():
    # alte CircuitPython-Versionen haben kein traceback.print_exc()
    import sys
    import traceback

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


def make_scanlines():
    global _scan_bmp, _scan_pal
    try:
        if not SCANLINES:
            return None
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
            _scan_bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)  # 1 bit = 2560 B, einmalig gecached
            _scan_bmp.fill(0)
            for y in range(0, HEIGHT, 2):
                for x in range(WIDTH):
                    _scan_bmp[x, y] = 1
        return make_tilegrid(_scan_bmp, _scan_pal)
    except Exception:
        return None


class Pad:
    def __init__(self, buttons):
        self.buttons = buttons
        self.prev = {n for n, d in buttons.items() if not d.value}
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


def make_waveform(kind):
    wave_cls = getattr(synthio, "Waveform", None)
    builtin = getattr(wave_cls, kind, None) if wave_cls is not None else None
    if builtin is not None:
        return builtin
    if kind == "sine":
        f = lambda i: math.sin(2 * math.pi * i / 256)
    elif kind == "square":
        f = lambda i: 1.0 if i < 128 else -1.0
    elif kind == "sawtooth":
        f = lambda i: 2.0 * i / 256 - 1.0
    elif kind == "triangle":
        f = lambda i: 1.0 - 4.0 * abs(i / 256 - 0.5)
    else:
        f = lambda i: random.uniform(-1.0, 1.0)
    return array.array("h", [int(32000 * f(i)) for i in range(256)])


WAVEFORMS = [
    ("SAW", make_waveform("sawtooth")),
    ("SQR", make_waveform("square")),
    ("SIN", make_waveform("sine")),
    ("TRI", make_waveform("triangle")),
    ("NOI", make_waveform("noise")),
]


def wf_sample(idx, p):
    p = p % 1.0
    if idx == 0:
        return 2.0 * p - 1.0
    if idx == 1:
        return 1.0 if p < 0.5 else -1.0
    if idx == 2:
        return math.sin(2 * math.pi * p)
    if idx == 3:
        return 1.0 - 4.0 * abs(p - 0.5)
    return random.uniform(-1.0, 1.0)


def list_songs(d):
    try:
        return sorted(n for n in os.listdir(d) if n.lower().endswith(".wav"))
    except Exception:
        return []


def make_screen(display, depth=4):
    g = displayio.Group()
    display.root_group = g
    bmp = displayio.Bitmap(WIDTH, HEIGHT, depth)
    pal = displayio.Palette(depth)
    pal[0] = C_BG
    pal[1] = C_ACCENT
    pal[2] = C_BAD
    pal[3] = C_TEXT
    if depth > 4:
        pal[4] = C_WARN
        pal[5] = C_PANEL
        pal[6] = C_ON
    bmp.fill(0)
    g.append(make_tilegrid(bmp, pal))
    sc = make_scanlines()
    if sc is not None:
        g.append(sc)
    return g, bmp, pal
