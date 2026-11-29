import random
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
    screen_refresh,
)

TITLE = "Wuerfel"
DESC = "I (oder Taste) = wuerfeln, L halten = Ende"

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


def run(ctx):
    display = ctx["display"]
    if display is None:
        return
    pad = Pad(ctx["buttons"])
    g, bmp, pal = make_screen(display, 4)
    title = make_label("WUERFEL", 2, 12, C_ACCENT)
    hist_label = make_label("", 2, HEIGHT - 8, C_DIM)
    val_label = make_label("I = wuerfeln", 30, 100, C_TEXT)
    g.append(title)
    g.append(hist_label)
    g.append(val_label)

    history = []
    last_draw = 0.0
    value = 0
    pending = 0
    rolling_until = 0.0
    committed = True
    while True:
        now, edges, t, exit_req = pad.poll()
        if exit_req:
            break
        if "I" in edges or "W" in edges or "A" in edges or "S" in edges or "D" in edges or "J" in edges or "K" in edges:
            pending = random.randint(1, 6)
            rolling_until = t + 0.4
            committed = False
        if t - last_draw > 0.05:
            last_draw = t
            bmp.fill(0)
            if t < rolling_until:
                value = random.randint(1, 6)
            elif not committed:
                value = pending
                history.insert(0, value)
                history = history[:8]
                committed = True
            if value:
                for gx, gy in FACES[value]:
                    cx = OX + 4 + gx * DOT + DOT // 2
                    cy = OY + 4 + gy * DOT + DOT // 2
                    for x in range(DOT - 4):
                        for y in range(DOT - 4):
                            bmp[cx - (DOT - 4) // 2 + x, cy - (DOT - 4) // 2 + y] = 1
                val_label.text = ""
            else:
                val_label.text = "I = wuerfeln"
            hist_label.text = "letzte: " + " ".join(str(v) for v in history)[:24]
            screen_refresh(display)
        time.sleep(0.002)
    print("wuerfel beendet")
