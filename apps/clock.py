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

TITLE = "Clock"
DESC = "Uptime-Uhr, L halten = Ende"


def run(ctx):
    display = ctx["display"]
    if display is None:
        return
    pad = Pad(ctx["buttons"])
    g, bmp, pal = make_screen(display, 4)
    g.append(make_label("CLOCK", 2, 12, C_ACCENT))
    time_label = make_label("00:00:00", 8, 60, C_TEXT, scale=3)
    sub_label = make_label("", 2, 96, C_DIM)
    g.append(time_label)
    g.append(sub_label)
    t0 = time.monotonic()
    last_draw = 0.0
    while True:
        now, edges, t, exit_req = pad.poll()
        if exit_req:
            break
        if t - last_draw > 0.1:
            last_draw = t
            up = t - t0
            hh = int(up // 3600)
            mm = int((up % 3600) // 60)
            ss = int(up % 60)
            blink = int(t * 2) % 2 == 0
            time_label.text = "%02d%s%02d%s%02d" % (hh, ":" if blink else " ", mm, ":" if blink else " ", ss)
            sub_label.text = "uptime %.1fs" % up
            bmp.fill(0)
            frac = (up % 60) / 60.0
            for x in range(WIDTH - 20):
                if x < (WIDTH - 20) * frac:
                    bmp[10 + x, HEIGHT - 8] = 1
            screen_refresh(display)
        time.sleep(0.002)
    print("clock beendet")
