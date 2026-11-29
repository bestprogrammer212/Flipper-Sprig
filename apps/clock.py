import gc
import time
import traceback

from apps._common import (
    print_exc_safe,
    C_ACCENT,
    C_DIM,
    C_TEXT,
    HEIGHT,
    Pad,
    make_label,
    make_screen,
    screen_refresh,
)

TITLE = "Clock"
DESC = "Uptime clock, hold L = exit"


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.g.append(make_label("CLOCK", 2, 12, C_ACCENT))
        self.time_label = make_label("00:00:00", 8, 60, C_TEXT, scale=3)
        self.sub_label = make_label("", 2, 96, C_DIM)
        self.g.append(self.time_label)
        self.g.append(self.sub_label)
        self.t0 = time.monotonic()
        self.last_draw = 0.0

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if t - self.last_draw > 0.1:
            self.last_draw = t
            up = t - self.t0
            hh = int(up // 3600)
            mm = int((up % 3600) // 60)
            ss = int(up % 60)
            blink = int(t * 2) % 2 == 0
            self.time_label.text = "%02d%s%02d%s%02d" % (hh, ":" if blink else " ", mm, ":" if blink else " ", ss)
            self.sub_label.text = "uptime %.1fs" % up
            self.bmp.fill(0)
            frac = (up % 60) / 60.0
            for x in range(self.ctx["width"] - 20):
                if x < (self.ctx["width"] - 20) * frac:
                    self.bmp[10 + x, HEIGHT - 8] = 1
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("clock ended")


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
