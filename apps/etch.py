import gc
import time

from apps._common import (
    C_ACCENT,
    C_DIM,
    C_TEXT,
    HEIGHT,
    WIDTH,
    Pad,
    make_label,
    make_screen,
    print_exc_safe,
    screen_refresh,
)

TITLE = "Etch"
DESC = "etch-a-sketch: W/A/S/D move, K pen/eraser, I clear, hold L = exit"

STEP = 3


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.pal[1] = C_ACCENT
        self.g.append(make_label("ETCH", 2, 12, C_ACCENT))
        self.info = make_label("", 2, HEIGHT - 8, C_DIM)
        self.g.append(self.info)
        self.cx = WIDTH // 2
        self.cy = HEIGHT // 2 + 10
        self.pen = True
        self.moves = 0
        self.refresh_info()
        screen_refresh(display)

    def refresh_info(self):
        self.info.text = ("%3d,%3d %s mv%d" % (self.cx, self.cy, "pen" if self.pen else "erase", self.moves))[:26]

    def plot(self, x, y):
        v = 1 if self.pen else 0
        for dy in range(2):
            yy = y + dy
            if yy < 0 or yy >= HEIGHT:
                continue
            for dx in range(2):
                xx = x + dx
                if 0 <= xx < WIDTH:
                    self.bmp[xx, yy] = v

    def line(self, x0, y0, x1, y1):
        n = max(abs(x1 - x0), abs(y1 - y0))
        if n == 0:
            self.plot(x0, y0)
            return
        for i in range(n + 1):
            self.plot(x0 + (x1 - x0) * i // n, y0 + (y1 - y0) * i // n)

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "I" in edges:
            self.bmp.fill(0)
            self.moves = 0
            self.refresh_info()
            screen_refresh(self.display)
        if "K" in edges:
            self.pen = not self.pen
            self.refresh_info()
        dx = (1 if "D" in now else 0) - (1 if "A" in now else 0)
        dy = (1 if "S" in now else 0) - (1 if "W" in now else 0)
        if dx or dy:
            nx = self.cx + dx * STEP
            ny = self.cy + dy * STEP
            nx = max(0, min(WIDTH - 2, nx))
            ny = max(16, min(HEIGHT - 2, ny))
            self.line(self.cx, self.cy, nx, ny)
            self.cx = nx
            self.cy = ny
            self.moves += 1
            self.refresh_info()
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("etch ended")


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
