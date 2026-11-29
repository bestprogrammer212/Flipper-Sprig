import gc
import time
import traceback

from apps._common import (
    print_exc_safe,
    C_ACCENT,
    C_DIM,
    C_ON,
    C_TEXT,
    HEIGHT,
    WIDTH,
    Pad,
    make_label,
    make_screen,
    screen_refresh,
)

TITLE = "LEDs"
DESC = "W/S left, A/D right, K blink, I off, hold L = exit"

STEP = 4096


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.led_r = ctx["led_r"]
        self.led_l = ctx["led_l"]
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.g.append(make_label("LED-STEUERUNG", 2, 12, C_ACCENT))
        self.lr_label = make_label("", 2, 50, C_TEXT)
        self.ll_label = make_label("", 2, 90, C_TEXT)
        self.g.append(make_label("W/S=A/D K=blink I=off", 2, HEIGHT - 8, C_DIM))
        self.g.append(self.lr_label)
        self.g.append(self.ll_label)
        self.duty_r = 0
        self.duty_l = 0
        self.blink = False
        self.last_draw = 0.0

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "W" in now and self.duty_l > 0:
            self.duty_l -= STEP
        if "S" in now and self.duty_l < 65535:
            self.duty_l += STEP
        if "A" in now and self.duty_r > 0:
            self.duty_r -= STEP
        if "D" in now and self.duty_r < 65535:
            self.duty_r += STEP
        if "K" in edges:
            self.blink = not self.blink
        if "I" in edges:
            self.duty_r = 0
            self.duty_l = 0
            self.blink = False
        if self.blink:
            self.duty_r = 65535 if int(t * 4) % 2 == 0 else 0
            self.duty_l = 0 if int(t * 4) % 2 == 0 else 65535
        if self.led_r is not None:
            self.led_r.duty_cycle = self.duty_r
        if self.led_l is not None:
            self.led_l.duty_cycle = self.duty_l
        if t - self.last_draw > 0.08:
            self.last_draw = t
            self.bmp.fill(0)
            for x in range(WIDTH - 20):
                if x < (WIDTH - 20) * self.duty_r // 65535:
                    self.bmp[10 + x, 60] = 1
                if x < (WIDTH - 20) * self.duty_l // 65535:
                    self.bmp[10 + x, 100] = 3
            self.lr_label.text = "right (A/D): %3d%% %s" % (self.duty_r * 100 // 65535, "BLINK" if self.blink else "")
            self.ll_label.text = "left  (W/S): %3d%%" % (self.duty_l * 100 // 65535)
            screen_refresh(self.display)
        return False

    def cleanup(self):
        if self.led_r is not None:
            self.led_r.duty_cycle = 0
        if self.led_l is not None:
            self.led_l.duty_cycle = 0
        print("leds ended")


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
