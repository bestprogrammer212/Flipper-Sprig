import array
import math
import os
import random

from picoware.system import audio as audio_mod
from picoware.system.colors import (
    C_ACCENT,
    C_BAD,
    C_BG,
    C_DIM,
    C_KEY_B,
    C_KEY_B_HIT,
    C_KEY_W,
    C_KEY_W_HIT,
    C_OFF,
    C_ON,
    C_PANEL,
    C_SEL,
    C_TEXT,
    C_WARN,
    C_WAVE,
)
from picoware.system.display import HEIGHT, WIDTH, make_label, make_scanlines, make_tilegrid, screen_refresh
from picoware.system.input import Pad
from picoware.system.vector import ease_out

import displayio
import synthio

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SCALE = [0, 1, 2, 3, 4, 5, 6]
WHITE_NAMES = "CDEFGAB"


def ctx_of(vm):
    return {
        "display": vm.display,
        "buttons": vm.buttons,
        "led_r": vm.led_r,
        "led_l": vm.led_l,
        "audio": audio_mod.audio,
        "synth": vm.synth,
        "mixer": vm.mixer,
        "settings": vm.settings,
        "save_settings": vm.save_settings,
        "songs_dir": vm.songs_dir,
        "ensure_sd": vm.ensure_sd,
        "width": vm.width,
        "height": vm.height,
        "audio_start": vm.audio_start,
        "audio_stop": vm.audio_stop,
    }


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
    _sc = make_scanlines()
    if _sc is not None:
        g.append(_sc)
    return g, bmp, pal
