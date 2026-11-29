import gc
import time
import traceback

from apps._common import (
    C_ACCENT,
    C_DIM,
    C_TEXT,
    HEIGHT,
    Pad,
    ctx_of,
    make_label,
    make_screen,
    screen_refresh,
)

TITLE = "Clock"
DESC = "Uptime-Uhr, L halten = Ende"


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
        print("clock beendet")


_app = {}


def start(vm):
    try:
        _app["a"] = App(ctx_of(vm))
        return True
    except Exception:
        traceback.print_exc()
        return False


def run(vm):
    a = _app.get("a")
    if a is not None and a.frame():
        vm.back()


def stop(vm):
    a = _app.pop("a", None)
    if a is not None:
        try:
            a.cleanup()
        except Exception:
            traceback.print_exc()
    gc.collect()
