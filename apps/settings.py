import gc
import time

from apps._common import (
    C_ACCENT,
    C_DIM,
    C_ON,
    C_TEXT,
    HEIGHT,
    Pad,
    THEME_NAMES,
    make_label,
    make_screen,
    print_exc_safe,
    screen_refresh,
)

TITLE = "Settings"
DESC = "W/S Reihe, A/D Wert, hold L = exit"

ROWS = ["Scanlines", "Theme"]
ROW_Y = [36, 54]


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.settings = ctx["settings"]
        self.save = ctx["save_settings"]
        self.apply_theme = ctx.get("apply_theme")
        self.scan = bool(self.settings.get("scanlines", 0))
        self.theme = self.settings.get("theme", "amber")
        if self.theme not in THEME_NAMES:
            self.theme = "amber"
        self.sel = 0
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.g.append(make_label("SETTINGS", 2, 12, C_ACCENT))
        self.row_labels = []
        self.val_labels = []
        for i in range(len(ROWS)):
            rl = make_label("", 4, ROW_Y[i], C_TEXT)
            vl = make_label("", 100, ROW_Y[i], C_ACCENT)
            self.g.append(rl)
            self.g.append(vl)
            self.row_labels.append(rl)
            self.val_labels.append(vl)
        self.msg = make_label("", 2, HEIGHT - 8, C_ON)
        self.g.append(self.msg)
        self.row_paint()
        screen_refresh(display)

    def row_paint(self):
        for i in range(len(ROWS)):
            on = i == self.sel
            self.row_labels[i].color = C_ACCENT if on else C_TEXT
            self.row_labels[i].text = ("> " if on else "  ") + ROWS[i]
        self.val_labels[0].text = "on" if self.scan else "off"
        self.val_labels[1].text = self.theme

    def change(self):
        if self.sel == 0:
            self.scan = not self.scan
            self.settings["scanlines"] = 1 if self.scan else 0
            try:
                import apps._common as _ac

                _ac.SCANLINES = self.scan
            except Exception:
                pass
        else:
            idx = THEME_NAMES.index(self.theme)
            self.theme = THEME_NAMES[(idx + 1) % len(THEME_NAMES)]
            self.settings["theme"] = self.theme
            if self.apply_theme is not None:
                try:
                    self.apply_theme(self.theme)
                except Exception:
                    print_exc_safe()
        self.save()
        self.msg.text = "saved!"
        self.msg.color = C_ON
        self.row_paint()
        screen_refresh(self.display)

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "W" in edges:
            self.sel = (self.sel - 1) % len(ROWS)
            self.row_paint()
        if "S" in edges:
            self.sel = (self.sel + 1) % len(ROWS)
            self.row_paint()
        if "A" in edges or "D" in edges:
            self.change()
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
