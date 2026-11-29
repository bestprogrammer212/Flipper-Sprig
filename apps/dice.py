import gc
import random
import time
import traceback

from apps._common import (
    print_exc_safe,
    C_ACCENT,
    C_DIM,
    C_TEXT,
    HEIGHT,
    WIDTH,
    Pad,
    make_label,
    make_screen,
    screen_refresh,
)

TITLE = "Dice"
DESC = "I = roll, hold L = exit"

FACES = {
    1: [(1, 1)],
    2: [(0, 0), (2, 2)],
    3: [(0, 0), (1, 1), (2, 2)],
    4: [(0, 0), (2, 0), (0, 2), (2, 2)],
    5: [(0, 0), (2, 0), (1, 1), (0, 2), (2, 2)],
    6: [(0, 0), (2, 0), (0, 1), (2, 1), (0, 2), (2, 2)],
}

DOT = 14
GRID = 3
SIZE = DOT * GRID + 8
OX = (WIDTH - SIZE) // 2
OY = 24


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.g.append(make_label("WUERFEL", 2, 12, C_ACCENT))
        self.hist_label = make_label("", 2, HEIGHT - 8, C_DIM)
        self.val_label = make_label("I = roll", 30, 100, C_TEXT)
        self.g.append(self.hist_label)
        self.g.append(self.val_label)
        self.history = []
        self.last_draw = 0.0
        self.value = 0
        self.pending = 0
        self.rolling_until = 0.0
        self.committed = True

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if any(b in edges for b in ("I", "W", "A", "S", "D", "J", "K")):
            self.pending = random.randint(1, 6)
            self.rolling_until = t + 0.4
            self.committed = False
        if t - self.last_draw > 0.05:
            self.last_draw = t
            self.bmp.fill(0)
            if t < self.rolling_until:
                self.value = random.randint(1, 6)
            elif not self.committed:
                self.value = self.pending
                self.history.insert(0, self.value)
                self.history = self.history[:8]
                self.committed = True
            if self.value:
                for gx, gy in FACES[self.value]:
                    cx = OX + 4 + gx * DOT + DOT // 2
                    cy = OY + 4 + gy * DOT + DOT // 2
                    for x in range(DOT - 4):
                        for y in range(DOT - 4):
                            self.bmp[cx - (DOT - 4) // 2 + x, cy - (DOT - 4) // 2 + y] = 1
                self.val_label.text = ""
            else:
                self.val_label.text = "I = roll"
            self.hist_label.text = ("last: " + " ".join(str(v) for v in self.history))[:26]
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("dice ended")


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
