import gc
import random
import time
import traceback

from apps._common import (
    print_exc_safe,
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
DESC = "W/S move, I serve/pause, hold L = exit"

PADDLE_W = 4
PADDLE_H = 26
BALL = 5


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.score_label = make_label("", 2, 10, C_TEXT)
        self.msg_label = make_label("", 16, 70, C_WARN)
        self.g.append(self.score_label)
        self.g.append(self.msg_label)
        self.reset()
        self.vx, self.vy = 0.0, 0.0
        self.last = 0.0
        self.last_draw = 0.0

    def reset(self):
        self.py = 60
        self.ay = HEIGHT // 2 - PADDLE_H // 2
        self.bx = WIDTH // 2
        self.by = 60
        self.ps = 0
        self.as_ = 0
        self.served = True
        self.speed = 2.2

    def serve(self):
        self.bx, self.by = WIDTH // 2, HEIGHT // 2
        a = random.uniform(-0.6, 0.6)
        self.vx = self.speed * (1 if random.random() < 0.5 else -1)
        self.vy = self.speed * a
        self.served = True

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "I" in edges:
            if not self.served:
                self.serve()
            else:
                self.served = False
                self.msg_label.text = "PAUSE - I = resume"
        if self.served:
            if "W" in now and self.py > 0:
                self.py -= 3
            if "S" in now and self.py + PADDLE_H < HEIGHT:
                self.py += 3
            if t - self.last > 0.016:
                self.last = t
                self.bx += self.vx
                self.by += self.vy
                if self.by < 0 or self.by + BALL > HEIGHT:
                    self.vy = -self.vy
                    self.by = max(0, min(HEIGHT - BALL, self.by))
                self.ay += max(-2.2, min(2.2, (self.by + BALL / 2) - (self.ay + PADDLE_H / 2)))
                self.ay = max(0, min(HEIGHT - PADDLE_H, self.ay))
                if self.vx < 0 and self.bx <= PADDLE_W + 2 and self.py <= self.by + BALL and self.by <= self.py + PADDLE_H:
                    self.vx = -self.vx
                    self.vy += random.uniform(-0.8, 0.8)
                    self.speed = min(5.0, self.speed + 0.15)
                if self.vx > 0 and self.bx + BALL >= WIDTH - PADDLE_W - 2 and self.ay <= self.by + BALL and self.by <= self.ay + PADDLE_H:
                    self.vx = -self.vx
                    self.vy += random.uniform(-0.8, 0.8)
                    self.speed = min(5.0, self.speed + 0.15)
                if self.bx < 0:
                    self.as_ += 1
                    self.served = False
                elif self.bx > WIDTH:
                    self.ps += 1
                    self.served = False
        if t - self.last_draw > 0.04:
            self.last_draw = t
            self.bmp.fill(0)
            for y in range(PADDLE_H):
                for x in range(PADDLE_W):
                    self.bmp[2 + x, self.py + y] = 1
                    self.bmp[WIDTH - PADDLE_W - 2 + x, int(self.ay) + y] = 1
            if self.served:
                for y in range(BALL):
                    for x in range(BALL):
                        self.bmp[int(self.bx) + x, int(self.by) + y] = 3
            self.score_label.text = "You %d : %d CPU" % (self.ps, self.as_)
            if not self.served and (self.ps < 5 and self.as_ < 5):
                self.msg_label.text = "I = serve"
            elif self.ps >= 5 or self.as_ >= 5:
                self.msg_label.text = "WIN!" if self.ps >= 5 else "LOST - I = retry"
                if "I" in edges:
                    self.reset()
            else:
                self.msg_label.text = ""
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("pong ended %d:%d" % (self.ps, self.as_))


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
