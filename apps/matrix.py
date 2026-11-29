import gc
import random
import time

import displayio

from apps._common import (
    C_ACCENT,
    C_BG,
    C_DIM,
    C_KEY_W_HIT,
    C_ON,
    C_TEXT,
    HEIGHT,
    WIDTH,
    Pad,
    lerp565,
    make_label,
    make_tilegrid,
    print_exc_safe,
    screen_refresh,
)

TITLE = "Matrix"
DESC = "digital rain: W/S speed, A/D cols, K pause, I new rain, hold L = exit"

COL_W = 4
NCOL = WIDTH // COL_W
NLEV = 16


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
        stops = [C_BG, C_DIM, C_TEXT, C_ACCENT, C_ON, C_KEY_W_HIT]
        for i in range(NLEV):
            t = i / (NLEV - 1.0) * (len(stops) - 1)
            s = min(len(stops) - 2, int(t))
            self.pal[i] = lerp565(stops[s], stops[s + 1], t - s)
        self.bmp.fill(0)
        self.g.append(make_tilegrid(self.bmp, self.pal))
        self.g.append(make_label("MATRIX", 2, 12, C_ACCENT))
        self.info = make_label("", 2, HEIGHT - 8, C_DIM)
        self.g.append(self.info)
        self.cols = [bytearray(HEIGHT) for _ in range(NCOL)]
        self.head = [0] * NCOL
        self.cspeed = [1] * NCOL
        self.active = 28
        self.speed = 2
        self.paused = False
        self.last_draw = 0.0
        self.new_rain()
        self.refresh_info()

    def refresh_info(self):
        self.info.text = ("spd%d cols%d %s" % (self.speed, self.active, "PAUSE" if self.paused else "run"))[:26]

    def new_rain(self):
        for c in range(NCOL):
            self.cols[c] = bytearray(HEIGHT)
            self.head[c] = random.randrange(-HEIGHT, 0)
            self.cspeed[c] = random.randint(1, 3)
        self.bmp.fill(0)

    def step(self):
        for c in range(self.active):
            buf = self.cols[c]
            for y in range(HEIGHT - 1, 0, -1):
                v = buf[y - 1]
                buf[y] = v - 1 if v > 1 else 0
            buf[0] = 0
            h = self.head[c] + self.cspeed[c] * self.speed
            if h >= HEIGHT:
                self.cols[c] = bytearray(HEIGHT)
                self.head[c] = random.randrange(-24, 0)
                continue
            self.head[c] = h
            if h >= 0:
                buf[int(h)] = NLEV - 1

    def render(self):
        bmp = self.bmp
        for c in range(self.active):
            buf = self.cols[c]
            x0 = c * COL_W
            for y in range(HEIGHT):
                v = buf[y]
                bmp[x0, y] = v
                bmp[x0 + 1, y] = v
                bmp[x0 + 2, y] = v
                bmp[x0 + 3, y] = v

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "W" in edges:
            self.speed = max(1, self.speed - 1)
            self.refresh_info()
        if "S" in edges:
            self.speed = min(6, self.speed + 1)
            self.refresh_info()
        if "A" in edges:
            self.active = max(5, self.active - 4)
            self.refresh_info()
        if "D" in edges:
            self.active = min(NCOL, self.active + 4)
            self.refresh_info()
        if "I" in edges:
            self.new_rain()
        if "K" in edges:
            self.paused = not self.paused
            self.refresh_info()
        if not self.paused and t - self.last_draw > 0.05:
            self.last_draw = t
            self.step()
            self.render()
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("matrix ended")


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
