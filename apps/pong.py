import random
import time

from apps._common import (
    C_ACCENT,
    C_TEXT,
    C_WARN,
    HEIGHT,
    WIDTH,
    Pad,
    make_label,
    make_screen,
    screen_refresh,
)

TITLE = "Pong"
DESC = "W/S bewegen, I serviert/pause, L halten = Ende"

PADDLE_W = 4
PADDLE_H = 26
BALL = 5


def run(ctx):
    display = ctx["display"]
    if display is None:
        return
    pad = Pad(ctx["buttons"])
    g, bmp, pal = make_screen(display, 4)
    score_label = make_label("", 2, 10, C_TEXT)
    msg_label = make_label("", 16, 70, C_WARN)
    g.append(score_label)
    g.append(msg_label)

    def reset():
        return 60, HEIGHT // 2 - PADDLE_H // 2, HEIGHT // 2, 60, 0, 0, True, 2.2

    py, ay, bx, by, ps, as_, served, speed = reset()
    vx, vy = 0.0, 0.0

    def serve():
        nonlocal bx, by, vx, vy, served
        bx, by = WIDTH // 2, HEIGHT // 2
        a = random.uniform(-0.6, 0.6)
        vx = speed * (1 if random.random() < 0.5 else -1)
        vy = speed * a
        served = True

    last = 0.0
    last_draw = 0.0
    while True:
        now, edges, t, exit_req = pad.poll()
        if exit_req:
            break
        if "I" in edges:
            if not served:
                serve()
            else:
                served = False
                msg_label.text = "PAUSE - I = weiter"
        if served:
            if "W" in now and py > 0:
                py -= 3
            if "S" in now and py + PADDLE_H < HEIGHT:
                py += 3
            if t - last > 0.016:
                last = t
                bx += vx
                by += vy
                if by < 0 or by + BALL > HEIGHT:
                    vy = -vy
                    by = max(0, min(HEIGHT - BALL, by))
                ay += max(-2.2, min(2.2, (by + BALL / 2) - (ay + PADDLE_H / 2)))
                ay = max(0, min(HEIGHT - PADDLE_H, ay))
                if vx < 0 and bx <= PADDLE_W + 2 and py <= by + BALL and by <= py + PADDLE_H:
                    vx = -vx
                    vy += random.uniform(-0.8, 0.8)
                    speed = min(5.0, speed + 0.15)
                if vx > 0 and bx + BALL >= WIDTH - PADDLE_W - 2 and ay <= by + BALL and by <= ay + PADDLE_H:
                    vx = -vx
                    vy += random.uniform(-0.8, 0.8)
                    speed = min(5.0, speed + 0.15)
                if bx < 0:
                    as_ += 1
                    served = False
                elif bx > WIDTH:
                    ps += 1
                    served = False
        if t - last_draw > 0.04:
            last_draw = t
            bmp.fill(0)
            for y in range(PADDLE_H):
                for x in range(PADDLE_W):
                    bmp[2 + x, py + y] = 1
                    bmp[WIDTH - PADDLE_W - 2 + x, ay + y] = 1
            if served:
                for y in range(BALL):
                    for x in range(BALL):
                        bmp[int(bx) + x, int(by) + y] = 3
            score_label.text = "Du %d : %d CPU" % (ps, as_)
            if not served and (ps < 5 and as_ < 5):
                msg_label.text = "I = Aufschlag"
            elif ps >= 5 or as_ >= 5:
                msg_label.text = "SIEG!" if ps >= 5 else "VERLOREN - I neu"
                if "I" in edges:
                    py, ay, bx, by, ps, as_, served, speed = reset()
            else:
                msg_label.text = ""
            screen_refresh(display)
        time.sleep(0.002)
    print("pong beendet %d:%d" % (ps, as_))
