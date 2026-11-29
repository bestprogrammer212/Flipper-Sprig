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

TITLE = "Snake"
DESC = "W/A/S/D steer, I pause, hold L = exit"

CELL = 8
COLS = WIDTH // CELL
ROWS = (HEIGHT - 16) // CELL
TOP = 16


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.score_label = make_label("", 2, 10, C_TEXT)
        self.msg_label = make_label("", 24, 70, C_WARN)
        self.g.append(self.score_label)
        self.g.append(self.msg_label)
        self.snake, self.direction, self.food, self.score, self.over, self.paused, self.step = self.reset()
        self.food = self.place_food()
        self.last = 0.0
        self.last_draw = 0.0

    def reset(self):
        return [(COLS // 2, ROWS // 2)], (1, 0), None, 0, False, False, 0.15

    def place_food(self):
        while True:
            f = (random.randrange(COLS), random.randrange(ROWS))
            if f not in self.snake:
                return f

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "I" in edges:
            if self.over:
                self.snake, self.direction, self.food, self.score, self.over, self.paused, self.step = self.reset()
                self.food = self.place_food()
            else:
                self.paused = not self.paused
        if not self.over and not self.paused:
            d = self.direction
            if "W" in edges:
                d = (0, -1)
            elif "S" in edges:
                d = (0, 1)
            elif "A" in edges:
                d = (-1, 0)
            elif "D" in edges:
                d = (1, 0)
            if d != (-self.direction[0], -self.direction[1]):
                self.direction = d
            if t - self.last > self.step:
                self.last = t
                head = (self.snake[0][0] + self.direction[0], self.snake[0][1] + self.direction[1])
                if head[0] < 0 or head[0] >= COLS or head[1] < 0 or head[1] >= ROWS or head in self.snake:
                    self.over = True
                else:
                    self.snake.insert(0, head)
                    if head == self.food:
                        self.score += 1
                        self.step = max(0.06, self.step - 0.005)
                        self.food = self.place_food()
                    else:
                        self.snake.pop()
        if t - self.last_draw > 0.05:
            self.last_draw = t
            self.bmp.fill(0)
            fx, fy = self.food
            for x in range(CELL):
                for y in range(CELL):
                    self.bmp[fx * CELL + x, TOP + fy * CELL + y] = 2
            for cx, cy in self.snake:
                for x in range(CELL - 1):
                    for y in range(CELL - 1):
                        self.bmp[cx * CELL + x, TOP + cy * CELL + y] = 1
            self.score_label.text = "Score: %d" % self.score
            if self.over:
                self.msg_label.text = "GAME OVER - I = retry"
            elif self.paused:
                self.msg_label.text = "PAUSE"
            else:
                self.msg_label.text = ""
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("snake ended, score", self.score)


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
