import time

from apps._common import (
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
DESC = "W/S links, A/D rechts, K Blink, I aus, L halten = Ende"

STEP = 4096


def run(ctx):
    display = ctx["display"]
    if display is None:
        return
    led_r = ctx["led_r"]
    led_l = ctx["led_l"]
    pad = Pad(ctx["buttons"])
    g, bmp, pal = make_screen(display, 8)
    title = make_label("LED-STEUERUNG", 2, 12, C_ACCENT)
    lr_label = make_label("", 2, 50, C_TEXT)
    ll_label = make_label("", 2, 90, C_TEXT)
    hint = make_label("W/S links  A/D rechts  K Blink  I aus", 2, HEIGHT - 8, C_DIM)
    g.append(title)
    g.append(lr_label)
    g.append(ll_label)
    g.append(hint)

    duty_r = 0
    duty_l = 0
    blink = False
    last_draw = 0.0
    while True:
        now, edges, t, exit_req = pad.poll()
        if exit_req:
            break
        if "W" in now and duty_l > 0:
            duty_l -= STEP
        if "S" in now and duty_l < 65535:
            duty_l += STEP
        if "A" in now and duty_r > 0:
            duty_r -= STEP
        if "D" in now and duty_r < 65535:
            duty_r += STEP
        if "K" in edges:
            blink = not blink
        if "I" in edges:
            duty_r = 0
            duty_l = 0
            blink = False
        if blink:
            duty_r = 65535 if int(t * 4) % 2 == 0 else 0
            duty_l = 0 if int(t * 4) % 2 == 0 else 65535
        if led_r is not None:
            led_r.duty_cycle = duty_r
        if led_l is not None:
            led_l.duty_cycle = duty_l
        if t - last_draw > 0.08:
            last_draw = t
            bmp.fill(0)
            for x in range(WIDTH - 20):
                if x < (WIDTH - 20) * duty_r // 65535:
                    bmp[10 + x, 60] = 2
                if x < (WIDTH - 20) * duty_l // 65535:
                    bmp[10 + x, 100] = 6
            lr_label.text = "rechts (A/D): %3d%% %s" % (duty_r * 100 // 65535, "BLINK" if blink else "")
            ll_label.text = "links  (W/S): %3d%%" % (duty_l * 100 // 65535)
            screen_refresh(display)
        time.sleep(0.002)
    if led_r is not None:
        led_r.duty_cycle = 0
    if led_l is not None:
        led_l.duty_cycle = 0
    print("leds beendet")
