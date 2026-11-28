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

TITLE = "Snake"
DESC = "W/A/S/D lenken, I pause, L halten = Ende"

CELL = 8
COLS = WIDTH // CELL
ROWS = (HEIGHT - 16) // CELL
TOP = 16


def run(ctx):
    display = ctx["display"]
    if display is None:
        return
    pad = Pad(ctx["buttons"])
    g, bmp, pal = make_screen(display, 4)
    score_label = make_label("", 2, 10, C_TEXT)
    msg_label = make_label("", 24, 70, C_WARN)
    g.append(score_label)
    g.append(msg_label)

    def reset():
        return [(COLS // 2, ROWS // 2)], (1, 0), None, 0, False, False, 0.15

    snake, direction, food, score, over, paused, step = reset()

    def place_food():
        while True:
            f = (random.randrange(COLS), random.randrange(ROWS))
            if f not in snake:
                return f

    food = place_food()
    last = 0.0
    last_draw = 0.0
    while True:
        now, edges, t, exit_req = pad.poll()
        if exit_req:
            break
        if "I" in edges:
            if over:
                snake, direction, food, score, over, paused, step = reset()
                food = place_food()
            else:
                paused = not paused
        if not over and not paused:
            d = direction
            if "W" in edges:
                d = (0, -1)
            elif "S" in edges:
                d = (0, 1)
            elif "A" in edges:
                d = (-1, 0)
            elif "D" in edges:
                d = (1, 0)
            if d != (-direction[0], -direction[1]):
                direction = d
            if t - last > step:
                last = t
                head = (snake[0][0] + direction[0], snake[0][1] + direction[1])
                if head[0] < 0 or head[0] >= COLS or head[1] < 0 or head[1] >= ROWS or head in snake:
                    over = True
                else:
                    snake.insert(0, head)
                    if head == food:
                        score += 1
                        step = max(0.06, step - 0.005)
                        food = place_food()
                    else:
                        snake.pop()
        if t - last_draw > 0.05:
            last_draw = t
            bmp.fill(0)
            fx, fy = food
            for x in range(CELL):
                for y in range(CELL):
                    bmp[fx * CELL + x, TOP + fy * CELL + y] = 2
            for cx, cy in snake:
                for x in range(CELL - 1):
                    for y in range(CELL - 1):
                        bmp[cx * CELL + x, TOP + cy * CELL + y] = 1
            score_label.text = "Score: %d" % score
            if over:
                msg_label.text = "GAME OVER - I = neu"
            elif paused:
                msg_label.text = "PAUSE"
            else:
                msg_label.text = ""
            screen_refresh(display)
        time.sleep(0.002)
    print("snake beendet, score", score)
