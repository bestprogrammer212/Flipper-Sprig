import gc
import time

from apps._common import (
    C_ACCENT,
    C_ON,
    C_TEXT,
    HEIGHT,
    Pad,
    make_label,
    make_screen,
    print_exc_safe,
    screen_refresh,
)

TITLE = "Settings"
DESC = "display settings (scanlines), hold L = exit"

ROWS = ["Scanlines"]


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.settings = ctx["settings"]
        self.save = ctx["save_settings"]
        self.scan = bool(self.settings.get("scanlines", 0))
        self.sel = 0
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.g.append(make_label("SETTINGS", 2, 12, C_ACCENT))
        self.row_label = make_label("", 4, 40, C_TEXT)
        self.val_label = make_label("", 100, 40, C_ACCENT)
        self.g.append(self.row_label)
        self.g.append(self.val_label)
        self.msg = make_label("", 2, HEIGHT - 8, C_ON)
        self.g.append(self.msg)
        self.row_paint()
        screen_refresh(display)
        self.last_draw = 0.0

    def row_paint(self):
        on = self.sel == 0
        self.row_label.color = C_ACCENT if on else C_TEXT
        self.row_label.text = ("> " if on else "  ") + ROWS[self.sel]
        self.val_label.text = "on" if self.scan else "off"

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "A" in edges or "D" in edges:
            self.scan = not self.scan
            self.settings["scanlines"] = 1 if self.scan else 0
            self.save()
            try:
                import apps._common as _ac

                _ac.SCANLINES = self.scan
            except Exception:
                pass
            self.msg.text = "saved!"
            self.msg.color = C_ON
            self.row_paint()
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("settings ended")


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
