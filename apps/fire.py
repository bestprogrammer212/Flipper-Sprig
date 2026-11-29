import array
import gc
import random
import time

import displayio

from apps._common import (
    C_ACCENT,
    C_BAD,
    C_BG,
    C_DIM,
    C_KEY_W_HIT,
    C_ON,
    C_TEXT,
    C_WARN,
    HEIGHT,
    WIDTH,
    Pad,
    lerp565,
    make_label,
    make_tilegrid,
    print_exc_safe,
    screen_refresh,
)

TITLE = "Fire"
DESC = "doom fire: W/S height, A/D cooling, K pause, I reset, hold L = exit"

NLEV = 16
SW = WIDTH // 2
SH = HEIGHT // 2


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.g = displayio.Group()
        display.root_group = self.g
        self.bmp = displayio.Bitmap(WIDTH, HEIGHT, 4)
        self.pal = displayio.Palette(NLEV)
        stops = [C_BG, C_BAD, C_WARN, C_TEXT, C_ACCENT, C_ON, C_KEY_W_HIT]
        for i in range(NLEV):
            t = i / (NLEV - 1.0) * (len(stops) - 1)
            s = min(len(stops) - 2, int(t))
            self.pal[i] = lerp565(stops[s], stops[s + 1], t - s)
        self.buf = array.array("B", bytes(SW * SH))
        self.bmp.fill(0)
        self.g.append(make_tilegrid(self.bmp, self.pal))
        self.g.append(make_label("FIRE", 2, 12, C_ACCENT))
        self.info = make_label("", 2, HEIGHT - 8, C_DIM)
        self.g.append(self.info)
        self.src_rows = 6
        self.cooling = 1
        self.paused = False
        self.last_draw = 0.0
        self.refresh_info()

    def refresh_info(self):
        self.info.text = ("h%d cool%d %s" % (self.src_rows, self.cooling, "PAUSE" if self.paused else "burn"))[:26]

    def step(self):
        buf = self.buf
        cool = self.cooling
        for y in range(SH - 2, -1, -1):
            row = y * SW
            below = row + SW
            for x in range(SW):
                sx = x + random.randint(-1, 1)
                if sx < 0:
                    sx = 0
                elif sx >= SW:
                    sx = SW - 1
                v = buf[below + sx]
                if v > cool:
                    v -= random.randint(0, cool)
                else:
                    v = 0
                buf[row + x] = v
        top = SH - self.src_rows
        if top < 0:
            top = 0
        for y in range(top, SH):
            row = y * SW
            for x in range(SW):
                buf[row + x] = NLEV - 1 if random.random() < 0.92 else NLEV - 3

    def render(self):
        buf = self.buf
        bmp = self.bmp
        i = 0
        for y in range(SH):
            for x in range(SW):
                v = buf[i]
                i += 1
                x2 = x * 2
                y2 = y * 2
                bmp[x2, y2] = v
                bmp[x2 + 1, y2] = v
                bmp[x2, y2 + 1] = v
                bmp[x2 + 1, y2 + 1] = v

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "W" in edges:
            self.src_rows = max(1, self.src_rows - 1)
            self.refresh_info()
        if "S" in edges:
            self.src_rows = min(16, self.src_rows + 1)
            self.refresh_info()
        if "A" in edges:
            self.cooling = max(0, self.cooling - 1)
            self.refresh_info()
        if "D" in edges:
            self.cooling = min(3, self.cooling + 1)
            self.refresh_info()
        if "I" in edges:
            self.buf = array.array("B", bytes(SW * SH))
        if "K" in edges:
            self.paused = not self.paused
            self.refresh_info()
        if not self.paused and t - self.last_draw > 0.06:
            self.last_draw = t
            self.step()
            self.render()
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("fire ended")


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
