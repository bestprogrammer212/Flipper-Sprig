import gc
import math
import random
import time

import displayio

from apps._common import (
    C_ACCENT,
    C_DIM,
    HEIGHT,
    WIDTH,
    Pad,
    make_label,
    make_tilegrid,
    print_exc_safe,
    screen_refresh,
)

TITLE = "Rainbow"
DESC = "color patterns: W/S pattern, A/D speed, K hue, I random, hold L = exit"

PATTERNS = ["diagonal", "plasma", "waves", "noise"]


def hsv(h, s, v):
    # h: 0..255 -> RGB565
    i = (h // 43) % 6
    f = (h % 43) / 43.0
    p = v * (1 - s)
    q = v * (1 - s * f)
    t = v * (1 - s * (1 - f))
    r, g, b = [
        (v, t, p),
        (q, v, p),
        (p, v, t),
        (p, q, v),
        (t, p, v),
        (v, p, q),
    ][i]
    return ((int(r * 31) & 0xF8) << 8) | ((int(g * 63) & 0xFC) << 3) | (int(b * 31) >> 3)


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        # eigener Screen: 8-bit Bitmap (20 KB) + 256 Farben; Fallback auf 16 Farben bei MemoryError
        self.g = displayio.Group()
        display.root_group = self.g
        try:
            self.bmp = displayio.Bitmap(WIDTH, HEIGHT, 8)
            self.pal = displayio.Palette(256)
            ncol = 256
        except MemoryError:
            print("rainbow: fallback to 16 colors")
            self.bmp = displayio.Bitmap(WIDTH, HEIGHT, 4)
            self.pal = displayio.Palette(16)
            ncol = 16
        for i in range(ncol):
            self.pal[i] = hsv(i * 255 // max(1, ncol - 1), 1.0, 1.0)
        self.mask = ncol - 1
        self.g.append(make_tilegrid(self.bmp, self.pal))
        self.g.append(make_label("RAINBOW", 2, 12, C_ACCENT))
        self.info = make_label("", 2, HEIGHT - 8, C_DIM)
        self.g.append(self.info)
        self.pattern = 0
        self.speed = 2
        self.hue = 0
        self.t = 0
        self.last_draw = 0.0
        self.refresh_info()

    def refresh_info(self):
        self.info.text = ("%s spd%d hue%d %dc" % (PATTERNS[self.pattern], self.speed, self.hue, self.mask + 1))[:26]

    def draw(self):
        bmp = self.bmp
        t = self.t
        hue = self.hue
        p = self.pattern
        if p == 0:  # diagonale Regenbogen-Streifen
            for y in range(HEIGHT):
                base = (y * 2 + t + hue) & self.mask
                row = base
                for x in range(WIDTH):
                    bmp[x, y] = (row + x) & self.mask
        elif p == 1:  # Plasma
            for y in range(0, HEIGHT, 2):
                for x in range(0, WIDTH, 2):
                    v = int(128 + 100 * math.sin((x + t + hue) * 0.09) * math.cos((y - t) * 0.11))
                    c = v & self.mask
                    bmp[x, y] = c
                    if x + 1 < WIDTH:
                        bmp[x + 1, y] = c
                    if y + 1 < HEIGHT:
                        bmp[x, y + 1] = c
                        if x + 1 < WIDTH:
                            bmp[x + 1, y + 1] = c
        elif p == 2:  # Wellen-Schachbrett
            for y in range(HEIGHT):
                for x in range(WIDTH):
                    v = ((x // 8) + (y // 8) + (t // 4) + (hue // 16)) % (self.mask + 1)
                    bmp[x, y] = (v * (255 // self.mask)) & self.mask
        else:  # Noise
            for y in range(HEIGHT):
                for x in range(WIDTH):
                    bmp[x, y] = random.randrange(self.mask + 1)

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "W" in edges:
            self.pattern = (self.pattern - 1) % len(PATTERNS)
            self.refresh_info()
        if "S" in edges:
            self.pattern = (self.pattern + 1) % len(PATTERNS)
            self.refresh_info()
        if "A" in edges:
            self.speed = max(1, self.speed - 1)
            self.refresh_info()
        if "D" in edges:
            self.speed = min(16, self.speed + 1)
            self.refresh_info()
        if "K" in edges:
            self.hue = (self.hue + 32) & self.mask
            self.refresh_info()
        if "I" in edges:
            self.pattern = random.randrange(len(PATTERNS))
            self.hue = random.randrange(self.mask + 1)
            self.refresh_info()
        if t - self.last_draw > 0.04:
            self.last_draw = t
            self.t = (self.t + self.speed) & self.mask
            self.draw()
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("rainbow ended")


def run(ctx):
    try:
        a = App(ctx)
    except Exception:
        print_exc_safe()
        print("app init failed")
        return
    errs = 0
    while True:
        try:
            if a.frame():
                break
            errs = 0
        except Exception:
            print_exc_safe()
            errs += 1
            if errs > 50:
                print("too many errors, exiting app")
                break
            time.sleep(0.05)
        time.sleep(0.002)
    try:
        a.cleanup()
    except Exception:
        print_exc_safe()
    gc.collect()
