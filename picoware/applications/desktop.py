import gc
import time

import displayio

from picoware.gui.menu import Menu
from picoware.system import audio as audio_mod
from picoware.system import storage as storage_mod
from picoware.system.colors import C_ACCENT, C_BG, C_DIM, C_ON, C_PANEL, C_SEL, C_TEXT, C_WARN, C_BAD
from picoware.system.display import HEIGHT, WIDTH, make_label, make_scanlines, make_tilegrid, screen_refresh
from picoware.system.input import Pad
from picoware.system.vector import ease_out

TITLE_TEXT = "SPRIGWARE"

MINI = 20
MINI_GAP = 24
BIG = 48
SD_DELAY = 2.0

ICONS = {
    "synth": [
        "................",
        "..############..",
        "..#.#..#..#.#.#.",
        "..#.#..#..#.#.#.",
        "..#.#..#..#.#.#.",
        "..#............#",
        "..#............#",
        "..#............#",
        "..#............#",
        "..#............#",
        "..#............#",
        "..#............#",
        "..############..",
        "................",
        "................",
        "................",
    ],
    "snake": [
        "................",
        ".....######.....",
        "....#......#....",
        "....#......#....",
        "....#..#####....",
        "....#.#.........",
        "....#.#.####....",
        "....#.#.#..#....",
        "....#...#..#....",
        "....#####..#....",
        "...........#....",
        "..##########....",
        "..#.............",
        "..#.............",
        "..##############",
        "................",
    ],
    "pong": [
        "#..............#",
        "#..............#",
        "#..............#",
        "#......##......#",
        "#..............#",
        "#..............#",
        "#..............#",
        "#..............#",
        "#..............#",
        "#..............#",
        "#......##......#",
        "#..............#",
        "#..............#",
        "#..............#",
        "#..............#",
        "................",
    ],
    "dice": [
        "................",
        "..############..",
        "..#..........#..",
        "..#..#....#..#..",
        "..#..........#..",
        "..#....##....#..",
        "..#..........#..",
        "..#..#....#..#..",
        "..#..........#..",
        "..############..",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
    ],
    "leds": [
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        ".###........###.",
        "................",
    ],
    "clock": [
        "....########....",
        "...#........#...",
        "..#..........#..",
        "..#....#.....#..",
        "..#...#......#..",
        ".#....#......#..",
        ".#....#..#...#..",
        "#............#..",
        "#............#..",
        ".#...........#..",
        ".#...........#..",
        "..#..........#..",
        "..#..........#..",
        "...#........#...",
        "....########....",
        "................",
    ],
    "selftest": [
        "................",
        "..############..",
        "..#..........#..",
        "..#.........##..",
        "..#..#.....#.#..",
        "..#...#...#..#..",
        "..#....#.#...#..",
        "..#.....##...#..",
        "..#..........#..",
        "..#..........#..",
        "..############..",
        "................",
        "................",
        "................",
        "................",
        "................",
    ],
    "settings": [
        "................",
        "...######.#.....",
        "................",
        "..#...######....",
        "................",
        "...######..#....",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
    ],
}

S = {}
_splashed = False


def any_pressed(buttons):
    return any(not d.value for d in buttons.values())


def wait_release(buttons, display, timeout=1.5):
    t0 = time.monotonic()
    while any_pressed(buttons):
        if time.monotonic() - t0 > timeout:
            break
        screen_refresh(display)
        time.sleep(0.02)


def sweep(display, group, color=C_ACCENT, h=10, step=18, delay=0.012):
    pal = displayio.Palette(1)
    pal[0] = color
    bmp = displayio.Bitmap(WIDTH, h, 1)
    bmp.fill(0)
    bar = make_tilegrid(bmp, pal)
    group.append(bar)
    y = -h
    while y < HEIGHT:
        bar.y = y
        screen_refresh(display)
        y += step
        time.sleep(delay)
    try:
        group.remove(bar)
    except Exception:
        pass
    _top(group)
    screen_refresh(display)


def _top(group):
    scan = S.get("scan")
    if scan is None:
        return
    try:
        group.remove(scan)
    except Exception:
        pass
    try:
        group.append(scan)
    except Exception:
        pass


def splash(display, buttons):
    global _splashed
    if _splashed or display is None:
        return
    _splashed = True
    if any_pressed(buttons):
        return
    letters = []
    g = displayio.Group()
    bg_pal = displayio.Palette(1)
    bg_pal[0] = C_BG
    bg_bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
    bg_bmp.fill(0)
    g.append(make_tilegrid(bg_bmp, bg_pal))
    cw = 13
    total = len(TITLE_TEXT) * cw
    start_x = (WIDTH - total) // 2
    target_y = HEIGHT // 2 - 6
    for i, ch in enumerate(TITLE_TEXT):
        lb = make_label(ch, start_x + i * cw, -20, C_ACCENT if i % 2 == 0 else C_TEXT, scale=2)
        g.append(lb)
        letters.append({"lb": lb, "tx": start_x + i * cw, "ty": target_y, "cy": -20 - i * 8, "delay": i * 0.05})
    _sc = make_scanlines()
    if _sc is not None:
        g.append(_sc)
    try:
        display.root_group = g
    except Exception:
        pass
    t0 = time.monotonic()
    while True:
        t = time.monotonic()
        if any_pressed(buttons):
            break
        done = True
        for L in letters:
            if t - t0 < L["delay"]:
                done = False
                continue
            if L["cy"] < L["ty"]:
                diff = L["ty"] - L["cy"]
                L["cy"] += max(1, diff // 4)
                if L["cy"] > L["ty"]:
                    L["cy"] = L["ty"]
                done = False
            L["lb"].y = int(L["cy"])
        screen_refresh(display)
        if done or t - t0 > 1.6:
            break
        time.sleep(0.02)
    if not any_pressed(buttons):
        upal = displayio.Palette(1)
        upal[0] = C_ACCENT
        ubmp = displayio.Bitmap(2, 3, 1)
        ubmp.fill(0)
        ubar = make_tilegrid(ubmp, upal, x=start_x, y=target_y + 18)
        g.append(ubar)
        w = 2
        while w < total:
            ubmp = displayio.Bitmap(w, 3, 1)
            ubmp.fill(0)
            try:
                g.remove(ubar)
            except Exception:
                pass
            ubar = make_tilegrid(ubmp, upal, x=start_x, y=target_y + 18)
            g.append(ubar)
            w += 8
            screen_refresh(display)
            time.sleep(0.015)
        time.sleep(0.3)
        screen_refresh(display)


def draw_icon(bmp, name, scale=1, ox=0, oy=0):
    rows = ICONS.get(name)
    if rows is None:
        return False
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "#":
                for dy in range(scale):
                    for dx in range(scale):
                        bmp[ox + x * scale + dx, oy + y * scale + dy] = 1
    return True


def build_carousel(vm):
    display = vm.display
    names = vm.app_loader.list_apps()
    g = displayio.Group()
    bg_pal = displayio.Palette(1)
    bg_pal[0] = C_BG
    bg_bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
    bg_bmp.fill(0)
    g.append(make_tilegrid(bg_bmp, bg_pal))
    head_pal = displayio.Palette(1)
    head_pal[0] = C_PANEL
    head_bmp = displayio.Bitmap(WIDTH, 16, 1)
    head_bmp.fill(0)
    g.append(make_tilegrid(head_bmp, head_pal, x=0, y=0))
    acc_pal = displayio.Palette(1)
    acc_pal[0] = C_ACCENT
    acc_bmp = displayio.Bitmap(10, 2, 1)
    acc_bmp.fill(0)
    acc = make_tilegrid(acc_bmp, acc_pal, x=2, y=16)
    g.append(acc)
    g.append(make_label("//" + TITLE_TEXT, 2, 11, C_ACCENT))
    clock = make_label("00:00", 96, 11, C_TEXT)
    g.append(clock)
    fps = make_label("", 126, 11, C_DIM)
    g.append(fps)
    hb = make_label("_", 152, 11, C_ON)
    g.append(hb)

    frame_pal = displayio.Palette(2)
    frame_pal[0] = C_BG
    frame_pal[1] = C_ACCENT
    try:
        frame_pal.transparent_index = 0
    except Exception:
        pass
    fb = displayio.Bitmap(BIG + 4, BIG + 4, 2)
    fb.fill(0)
    for x in range(BIG + 4):
        fb[x, 0] = 1
        fb[x, 1] = 1
        fb[x, BIG + 2] = 1
        fb[x, BIG + 3] = 1
    for y in range(BIG + 4):
        fb[0, y] = 1
        fb[1, y] = 1
        fb[BIG + 2, y] = 1
        fb[BIG + 3, y] = 1
    frame = make_tilegrid(fb, frame_pal, x=(WIDTH - BIG) // 2 - 2, y=20)
    g.append(frame)

    big_pal = displayio.Palette(2)
    big_pal[0] = C_PANEL
    big_pal[1] = C_ACCENT
    big_bmp = displayio.Bitmap(BIG, BIG, 2)
    big_bmp.fill(0)
    big = make_tilegrid(big_bmp, big_pal, x=(WIDTH - BIG) // 2, y=22)
    g.append(big)

    name_lb = make_label("", (WIDTH - 6 * 12) // 2, 76, C_ACCENT, scale=2)
    g.append(name_lb)
    desc = make_label("", 2, 92, C_DIM)
    g.append(desc)
    g.append(make_label("A/D blaettern  I start  K Liste", 8, HEIGHT - 7, C_DIM))

    minis = []
    for i, name in enumerate(names):
        pal = displayio.Palette(2)
        pal[0] = C_PANEL
        pal[1] = C_DIM
        bmp = displayio.Bitmap(MINI, MINI, 2)
        bmp.fill(0)
        draw_icon(bmp, name, scale=1, ox=2, oy=2)
        tg = make_tilegrid(bmp, pal, x=70 + i * MINI_GAP, y=102)
        g.append(tg)
        minis.append(tg)

    scan = make_scanlines()
    if scan is not None:
        g.append(scan)
    src = "SD" if storage_mod.SONGS_DIR.startswith("/sd") else "FLASH"
    S.update({
        "group": g, "names": names, "sel": 0, "sel_float": 0.0, "big_idx": -1,
        "minis": minis, "big_tg": big, "big_pal": big_pal,
        "frame": frame, "name_lb": name_lb, "desc": desc, "acc": acc,
        "fps": fps, "hb": hb, "clock": clock, "scan": scan,
        "mode": "carousel", "menu": None, "t0": time.monotonic(), "src": src,
        "anim": None, "sd_tried": False,
    })
    _paint(vm, 0.0)
    try:
        display.root_group = g
    except Exception:
        pass
    screen_refresh(display)


def _paint(vm, sel_float):
    names = S["names"]
    n = len(names)
    if not n:
        return
    sel = int(round(sel_float)) % n
    for i, tg in enumerate(S["minis"]):
        off = abs(i - sel_float)
        on = off < 0.5
        tg.pixel_shader[0] = C_SEL if on else C_PANEL
        tg.pixel_shader[1] = C_ACCENT if on else C_DIM
        tg.x = 70 + (i - sel_float) * MINI_GAP
        tg.y = 102
    big_idx = sel
    if S.get("big_idx") != big_idx:
        S["big_idx"] = big_idx
        name = names[big_idx]
        bmp = displayio.Bitmap(BIG, BIG, 2)
        bmp.fill(0)
        draw_icon(bmp, name, scale=3)
        g = S["group"]
        try:
            g.remove(S["big_tg"])
        except Exception:
            pass
        tg = make_tilegrid(bmp, S["big_pal"], x=(WIDTH - BIG) // 2, y=22)
        g.append(tg)
        S["big_tg"] = tg
        _top(g)
    title, d = vm.app_loader.app_info(names[big_idx])
    S["name_lb"].text = title[:12].upper()
    S["name_lb"].x = max(2, (WIDTH - 12 * len(S["name_lb"].text)) // 2)
    src = "SD" if storage_mod.SONGS_DIR.startswith("/sd") else "FLASH"
    S["src"] = src
    S["desc"].text = ("%d Apps %s | %s" % (n, src, d))[:30]


def build_list(vm):
    names = vm.app_loader.list_apps()
    items = []
    for n in names:
        t, d = vm.app_loader.app_info(n)
        items.append("%s - %s" % (t, d)[:26])
    m = Menu(vm.display, "// APPS", items, y=22)
    m.attach()
    S["mode"] = "list"
    S["menu"] = m
    S["names"] = names
    S["sel"] = int(round(S.get("sel_float", 0.0)))
    screen_refresh(vm.display)


def launch_fx(display, group, pal):
    old0 = pal[0]
    pal[0] = C_ACCENT
    try:
        pal[1] = C_BG
    except Exception:
        pass
    screen_refresh(display)
    time.sleep(0.08)
    pal[0] = old0
    try:
        pal[1] = C_ACCENT
    except Exception:
        pass
    sweep(display, group)


def start(vm):
    global _splashed
    first = not _splashed
    splash(vm.display, vm.buttons)
    wait_release(vm.buttons, vm.display)
    S.clear()
    build_carousel(vm)
    if not first:
        sweep(vm.display, S["group"], color=C_SEL, h=8, step=22, delay=0.01)
    return True


def run(vm):
    display = vm.display
    if display is None:
        return
    if "names" not in S:
        build_carousel(vm)
        return
    pad = S.get("pad")
    if pad is None:
        pad = Pad(vm.buttons)
        S["pad"] = pad
    now, edges, t, exit_req = pad.poll()
    names = S["names"]
    if not names:
        screen_refresh(display)
        return
    n = len(names)
    if not S.get("sd_tried") and t - S["t0"] > SD_DELAY:
        S["sd_tried"] = True
        try:
            storage_mod.ensure_sd()
        except Exception as e:
            print("SD mount Fehler:", repr(e))
    if S["mode"] == "carousel":
        if "A" in edges or "W" in edges:
            S["sel"] = (S["sel"] - 1) % n
            S["anim"] = {"from": S.get("sel_float", float(S["sel"] - 1)), "to": S["sel"], "t0": t}
        elif "D" in edges or "S" in edges:
            S["sel"] = (S["sel"] + 1) % n
            S["anim"] = {"from": S.get("sel_float", float(S["sel"] + 1)), "to": S["sel"], "t0": t}
        if "I" in edges:
            if vm.led_r is not None:
                vm.led_r.duty_cycle = 65535
            launch_fx(display, S["group"], S["big_pal"])
            vm.app_loader.open(names[int(round(S["sel_float"])) % n])
            if vm.led_r is not None:
                vm.led_r.duty_cycle = 1200
            return
        if "K" in edges:
            build_list(vm)
            return
    else:
        m = S["menu"]
        if m is not None:
            if "W" in edges or "A" in edges:
                m.selected_index = m.selected_index - 1
            if "S" in edges or "D" in edges:
                m.selected_index = m.selected_index + 1
            S["sel"] = m.selected_index
            m.update()
            if "I" in edges:
                if vm.led_r is not None:
                    vm.led_r.duty_cycle = 65535
                launch_fx(display, m.group, m.bar.pixel_shader)
                vm.app_loader.open(names[S["sel"] % n])
                if vm.led_r is not None:
                    vm.led_r.duty_cycle = 1200
                return
        if "K" in edges:
            S["mode"] = "carousel"
            S["sel_float"] = float(S["sel"])
            build_carousel(vm)
            return
    anim = S.get("anim")
    if anim is not None:
        p = (t - anim["t0"]) / 0.15
        if p >= 1.0:
            S["sel_float"] = float(anim["to"])
            S.pop("anim", None)
        else:
            S["sel_float"] = anim["from"] + (anim["to"] - anim["from"]) * ease_out(p)
    _paint(vm, S["sel_float"])
    acc = S.get("acc")
    if acc is not None:
        acc.x = 2 + int((t * 60) % (WIDTH - 12))
    clk = S.get("clock")
    t0 = S.get("t0", t)
    if clk is not None:
        up = t - t0
        clk.text = "%02d:%02d" % (int(up // 60) % 100, int(up) % 60)
    if vm.led_l is not None:
        vm.led_l.duty_cycle = 3000
    S["frames"] = S.get("frames", 0) + 1
    fps_t0 = S.get("fps_t0")
    if fps_t0 is None or t - fps_t0 >= 1.0:
        if S.get("fps") is not None and fps_t0 is not None:
            S["fps"].text = "%d" % int(S["frames"] / max(0.001, t - fps_t0))
        S["frames"] = 0
        S["fps_t0"] = t
    hb = S.get("hb")
    last_hb = S.get("last_hb", 0.0)
    if hb is not None and t - last_hb > 0.5:
        hb.text = "_" if int(t * 2) % 2 == 0 else " "
        S["last_hb"] = t
    screen_refresh(display)


def stop(vm):
    audio_mod.audio_stop()
    S.clear()
    gc.collect()
