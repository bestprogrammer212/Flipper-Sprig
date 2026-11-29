import gc
import random
import time

from apps._common import (
    C_ACCENT,
    C_DIM,
    C_ON,
    HEIGHT,
    WIDTH,
    Pad,
    make_label,
    make_screen,
    print_exc_safe,
    screen_refresh,
)

TITLE = "Life"
DESC = "game of life: I play/pause, J random, K clear, W/S speed, A/D density, hold L = exit"

CELL = 4
GW = WIDTH // CELL
GH = HEIGHT // CELL


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.pal[1] = C_ON
        self.g.append(make_label("LIFE", 2, 12, C_ACCENT))
        self.info = make_label("", 2, HEIGHT - 8, C_DIM)
        self.g.append(self.info)
        self.cur = bytearray(GW * GH)
        self.nxt = bytearray(GW * GH)
        self.running = False
        self.speed = 6
        self.density = 25
        self.gen = 0
        self.last_step = 0.0
        self.randomize()
        self.refresh_info()

    def refresh_info(self):
        alive = sum(1 for v in self.cur if v)
        self.info.text = ("gen%d n%d spd%d %s" % (self.gen, alive, self.speed, "run" if self.running else "hold"))[:26]

    def randomize(self):
        d = self.density / 100.0
        for i in range(GW * GH):
            self.cur[i] = 1 if random.random() < d else 0
        self.gen = 0
        self.render()

    def step(self):
        cur = self.cur
        nxt = self.nxt
        gw = GW
        gh = GH
        for y in range(gh):
            for x in range(gw):
                n = 0
                for dy in (-1, 0, 1):
                    yy = y + dy
                    if yy < 0 or yy >= gh:
                        continue
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        xx = x + dx
                        if 0 <= xx < gw:
                            n += cur[yy * gw + xx]
                i = y * gw + x
                if cur[i]:
                    nxt[i] = 1 if n in (2, 3) else 0
                else:
                    nxt[i] = 1 if n == 3 else 0
        self.cur, self.nxt = nxt, cur
        self.gen += 1

    def render(self):
        bmp = self.bmp
        cur = self.cur
        for cy in range(GH):
            y0 = cy * CELL
            row = cy * GW
            for cx in range(GW):
                v = 1 if cur[row + cx] else 0
                x0 = cx * CELL
                for dy in range(CELL):
                    yy = y0 + dy
                    bmp[x0, yy] = v
                    bmp[x0 + 1, yy] = v
                    bmp[x0 + 2, yy] = v
                    bmp[x0 + 3, yy] = v

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "I" in edges:
            self.running = not self.running
            self.refresh_info()
        if "J" in edges:
            self.randomize()
            self.refresh_info()
        if "K" in edges:
            self.cur = bytearray(GW * GH)
            self.gen = 0
            self.render()
            self.refresh_info()
        if "W" in edges:
            self.speed = max(1, self.speed - 1)
            self.refresh_info()
        if "S" in edges:
            self.speed = min(14, self.speed + 1)
            self.refresh_info()
        if "A" in edges:
            self.density = max(5, self.density - 5)
            self.refresh_info()
        if "D" in edges:
            self.density = min(50, self.density + 5)
            self.refresh_info()
        if self.running and t - self.last_step > 1.0 / self.speed:
            self.last_step = t
            self.step()
            self.render()
            self.refresh_info()
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("life ended")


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
