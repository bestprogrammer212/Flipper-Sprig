import gc
import random
import time

from apps._common import (
    C_ACCENT,
    C_BAD,
    C_DIM,
    C_ON,
    C_TEXT,
    C_WARN,
    HEIGHT,
    WIDTH,
    Pad,
    make_label,
    make_screen,
    print_exc_safe,
    screen_refresh,
)

TITLE = "Reaktion"
DESC = "I = start, dann so schnell wie moeglich I druecken, hold L = exit"

IDLE, WAIT, GO, RESULT, EARLY = 0, 1, 2, 3, 4


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.g.append(make_label("REAKTION", 2, 12, C_ACCENT))
        self.big = make_label("PRESS I", 20, 56, C_TEXT, scale=3)
        self.g.append(self.big)
        self.info = make_label("", 2, HEIGHT - 8, C_DIM)
        self.g.append(self.info)
        self.state = IDLE
        self.wait_until = 0.0
        self.go_t = 0.0
        self.best = None
        self.refresh_info()
        screen_refresh(display)

    def refresh_info(self):
        if self.best is None:
            self.info.text = "no record yet"
        else:
            self.info.text = "best: %d ms" % self.best

    def set_state(self, s, t):
        self.state = s
        if s == WAIT:
            self.wait_until = t + random.uniform(1.0, 4.0)
            self.big.text = "WAIT..."
            self.big.color = C_WARN
        elif s == GO:
            self.go_t = t
            self.big.text = "JETZT!"
            self.big.color = C_ON
        elif s == IDLE:
            self.big.text = "PRESS I"
            self.big.color = C_TEXT
        elif s == EARLY:
            self.big.text = "ZU FRUEH!"
            self.big.color = C_BAD
        screen_refresh(self.display)

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "I" in edges:
            if self.state == IDLE or self.state == RESULT or self.state == EARLY:
                self.set_state(WAIT, t)
            elif self.state == WAIT:
                self.set_state(EARLY, t)
            elif self.state == GO:
                ms = int((t - self.go_t) * 1000)
                if self.best is None or ms < self.best:
                    self.best = ms
                self.big.text = "%d ms" % ms
                self.big.color = C_ACCENT
                self.state = RESULT
                self.refresh_info()
                screen_refresh(self.display)
        if self.state == WAIT and t >= self.wait_until:
            self.set_state(GO, t)
        return False

    def cleanup(self):
        print("reaction ended")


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
