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

THEMES = {
    "amber": {
        "C_BG": 0x1A0600, "C_PANEL": 0x3D1500, "C_TEXT": 0xFF7A00, "C_DIM": 0xA85400,
        "C_ACCENT": 0xFFA028, "C_WAVE": 0xFF7A00, "C_KEY_W": 0xFF9040, "C_KEY_W_HIT": 0xFFFFFF,
        "C_KEY_B": 0x3D1500, "C_KEY_B_HIT": 0xFF4000, "C_ON": 0xFFB040, "C_OFF": 0x552800,
        "C_SEL": 0x7A3A00, "C_WARN": 0xFF5000, "C_BAD": 0xFF2020,
    },
    "green": {
        "C_BG": 0x001400, "C_PANEL": 0x002E00, "C_TEXT": 0x00E838, "C_DIM": 0x008C20,
        "C_ACCENT": 0x33FF66, "C_WAVE": 0x00E838, "C_KEY_W": 0x19D94A, "C_KEY_W_HIT": 0xE8FFE8,
        "C_KEY_B": 0x002E00, "C_KEY_B_HIT": 0x00FF41, "C_ON": 0x99FFB3, "C_OFF": 0x004D14,
        "C_SEL": 0x005A1E, "C_WARN": 0xFFAA00, "C_BAD": 0xFF2020,
    },
    "cyan": {
        "C_BG": 0x00131C, "C_PANEL": 0x00303F, "C_TEXT": 0x00D5FF, "C_DIM": 0x007A99,
        "C_ACCENT": 0x4DF3FF, "C_WAVE": 0x00D5FF, "C_KEY_W": 0x29B8E5, "C_KEY_W_HIT": 0xFFFFFF,
        "C_KEY_B": 0x00303F, "C_KEY_B_HIT": 0x00AEEF, "C_ON": 0xB3F6FF, "C_OFF": 0x004659,
        "C_SEL": 0x005C7A, "C_WARN": 0xFFB000, "C_BAD": 0xFF2020,
    },
    "ice": {
        "C_BG": 0x060B16, "C_PANEL": 0x152238, "C_TEXT": 0x9CC8FF, "C_DIM": 0x5878A8,
        "C_ACCENT": 0xCFE6FF, "C_WAVE": 0x9CC8FF, "C_KEY_W": 0x6FA8DC, "C_KEY_W_HIT": 0xFFFFFF,
        "C_KEY_B": 0x152238, "C_KEY_B_HIT": 0x5CA8FF, "C_ON": 0xFFFFFF, "C_OFF": 0x2A3A55,
        "C_SEL": 0x24405F, "C_WARN": 0xFFC040, "C_BAD": 0xFF3030,
    },
    "magma": {
        "C_BG": 0x140300, "C_PANEL": 0x3A0B00, "C_TEXT": 0xFF5030, "C_DIM": 0xA82818,
        "C_ACCENT": 0xFF8A50, "C_WAVE": 0xFF5030, "C_KEY_W": 0xFF6A40, "C_KEY_W_HIT": 0xFFF0E0,
        "C_KEY_B": 0x3A0B00, "C_KEY_B_HIT": 0xFFD000, "C_ON": 0xFFC090, "C_OFF": 0x55180A,
        "C_SEL": 0x611408, "C_WARN": 0xFFFF00, "C_BAD": 0xFF2020,
    },
    "mono": {
        "C_BG": 0x000000, "C_PANEL": 0x1A1A1A, "C_TEXT": 0xE8E8E8, "C_DIM": 0x707070,
        "C_ACCENT": 0xFFFFFF, "C_WAVE": 0xE8E8E8, "C_KEY_W": 0xCCCCCC, "C_KEY_W_HIT": 0xFFFFFF,
        "C_KEY_B": 0x1A1A1A, "C_KEY_B_HIT": 0xFFFFFF, "C_ON": 0xFFFFFF, "C_OFF": 0x333333,
        "C_SEL": 0x4A4A4A, "C_WARN": 0xFFAA00, "C_BAD": 0xFF2020,
    },
}
THEME_NAMES = list(THEMES.keys())


def apply_theme(name):
    th = THEMES.get(name)
    if th is None:
        name = "amber"
        th = THEMES[name]
    g = globals()
    for k, v in th.items():
        g[k] = v
    return name


def lerp565(c1, c2, t):
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = (c1 >> 11) & 31, (c1 >> 5) & 63, c1 & 31
    r2, g2, b2 = (c2 >> 11) & 31, (c2 >> 5) & 63, c2 & 31
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return (r << 11) | (g << 5) | b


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
