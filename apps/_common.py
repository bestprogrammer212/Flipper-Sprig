import array
import math
import os
import random

import displayio
import synthio
import terminalio
from adafruit_display_text import label

WIDTH = 160
HEIGHT = 128

C_BG = 0x101018
C_PANEL = 0x1C1C2E
C_TEXT = 0xE0E0FF
C_DIM = 0x8888AA
C_ACCENT = 0x7DF9FF
C_WAVE = 0x76FF7A
C_KEY_W = 0xE8E8F0
C_KEY_W_HIT = 0xFFD166
C_KEY_B = 0x202028
C_KEY_B_HIT = 0xFF6B6B
C_ON = 0x4ADE80
C_OFF = 0x555566
C_SEL = 0x2E2E4A

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SCALE = [0, 1, 2, 3, 4, 5, 6]
WHITE_NAMES = "CDEFGAB"


def mtof(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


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


def make_label(text, x, y, color=C_TEXT):
    lb = label.Label(terminalio.FONT, text=text, color=color)
    lb.x = x
    lb.y = y
    return lb


def list_songs(d):
    try:
        return sorted(n for n in os.listdir(d) if n.lower().endswith(".wav"))
    except Exception:
        return []
