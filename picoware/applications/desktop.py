import gc
import time

import displayio

from picoware.gui.menu import Menu
from picoware.system import audio as audio_mod
from picoware.system import storage as storage_mod
from picoware.system.colors import C_ACCENT, C_BG, C_DIM, C_ON, C_PANEL, C_SEL, C_TEXT, C_WARN, C_BAD
from picoware.system.display import HEIGHT, WIDTH, make_label, make_tilegrid, screen_refresh
from picoware.system.input import Pad
from picoware.system.vector import ease_out

GRID_COLS = 4
TILE = 34
GAP = 4
GX = 6
GY = 26
ROW_H = 46
MAX_TILES = GRID_COLS * 2

TITLE_TEXT = "SPRIGWARE"

S = {}
_splashed = False


def tile_pos(i):
    col = i % GRID_COLS
    row = i // GRID_COLS
    return GX + col * (TILE + GAP), GY + row * ROW_H


def splash(display):
    global _splashed
    if _splashed or display is None:
        return
    _splashed = True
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
    target_y = HEIGHT // 2 + 4
    palette_colors = [C_ACCENT, C_ON, C_WARN, C_BAD, C_ACCENT, C_ON, C_WARN, C_BAD, C_ACCENT]
    for i, ch in enumerate(TITLE_TEXT):
        lb = make_label(ch, start_x + i * cw, -20, palette_colors[i % len(palette_colors)], scale=2)
        g.append(lb)
        letters.append({"lb": lb, "tx": start_x + i * cw, "ty": target_y, "cy": -20 - i * 8, "delay": i * 0.05})
    try:
        display.root_group = g
    except Exception:
        pass
    t0 = time.monotonic()
    while True:
        t = time.monotonic()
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
    time.sleep(0.25)
    screen_refresh(display)


def build_grid(vm):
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
    g.append(make_label(TITLE_TEXT, 2, 11, C_ACCENT))
    src = "SD" if storage_mod.SONGS_DIR.startswith("/sd") else "FLASH"
    g.append(make_label("%d Apps %s" % (len(names), src), 84, 11, C_DIM))
    fps = make_label("", 122, 11, C_DIM)
    g.append(fps)
    hb = make_label("*", 152, 11, C_ON)
    g.append(hb)
    frame_pal = displayio.Palette(2)
    frame_pal[0] = C_BG
    frame_pal[1] = C_ACCENT
    try:
        frame_pal.transparent_index = 0
    except Exception:
        pass
    frame_bmp = displayio.Bitmap(TILE, TILE, 2)
    frame_bmp.fill(0)
    for x in range(TILE):
        frame_bmp[x, 0] = 1
        frame_bmp[x, 1] = 1
        frame_bmp[x, TILE - 1] = 1
        frame_bmp[x, TILE - 2] = 1
    for y in range(TILE):
        frame_bmp[0, y] = 1
        frame_bmp[1, y] = 1
        frame_bmp[TILE - 1, y] = 1
        frame_bmp[TILE - 2, y] = 1
    fx, fy = tile_pos(0)
    frame = make_tilegrid(frame_bmp, frame_pal, x=fx, y=fy)
    g.append(frame)
    tiles = []
    for i, name in enumerate(names[:MAX_TILES]):
        tx, ty = tile_pos(i)
        pal = displayio.Palette(1)
        pal[0] = C_SEL if i == 0 else C_PANEL
        bmp = displayio.Bitmap(TILE, TILE, 1)
        bmp.fill(0)
        g.append(make_tilegrid(bmp, pal, x=tx, y=ty))
        title, _ = vm.app_loader.app_info(name)
        letter = (title[:1] or "?").upper()
        glyph = make_label(letter, tx + 13, ty + 26, C_ACCENT if i == 0 else C_TEXT, scale=2)
        g.append(glyph)
        nm = make_label(name[:6], tx + 2, ty + TILE + 9, C_ACCENT if i == 0 else C_DIM)
        g.append(nm)
        tiles.append((pal, glyph, nm))
    desc = make_label("", 2, 116, C_DIM)
    g.append(desc)
    g.append(make_label("WASD nav  I start  K Liste", 22, HEIGHT - 6, C_DIM))
    S.update({
        "group": g, "names": names, "sel": 0, "frame": frame, "tiles": tiles,
        "desc": desc, "acc": acc, "fps": fps, "hb": hb, "mode": "grid", "menu": None,
    })
    if names:
        title, d = vm.app_loader.app_info(names[0])
        desc.text = (title + ": " + d)[:30]
    try:
        display.root_group = g
    except Exception:
        pass
    screen_refresh(display)


def paint_selection(vm):
    names = S["names"]
    sel = S["sel"]
    for i, (pal, glyph, nm) in enumerate(S["tiles"]):
        on = i == sel
        pal[0] = C_SEL if on else C_PANEL
        glyph.color = C_ACCENT if on else C_TEXT
        nm.color = C_ACCENT if on else C_DIM
    if names and S.get("desc") is not None:
        title, d = vm.app_loader.app_info(names[sel % len(names)])
        S["desc"].text = (title + ": " + d)[:30]


def build_list(vm):
    names = vm.app_loader.list_apps()
    items = []
    for n in names:
        t, d = vm.app_loader.app_info(n)
        items.append("%s - %s" % (t, d)[:26])
    m = Menu(vm.display, "APPS", items, y=22)
    m.attach()
    S["mode"] = "list"
    S["menu"] = m
    S["names"] = names
    S["sel"] = 0
    screen_refresh(vm.display)


def start(vm):
    global _splashed
    splash(vm.display)
    S.clear()
    build_grid(vm)
    return True


def run(vm):
    display = vm.display
    if display is None:
        return
    if "names" not in S:
        build_grid(vm)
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
    if S["mode"] == "grid":
        new = None
        if "W" in edges:
            new = (S["sel"] - GRID_COLS) % n
        elif "S" in edges:
            new = (S["sel"] + GRID_COLS) % n
        elif "A" in edges:
            new = (S["sel"] - 1) % n
        elif "D" in edges:
            new = (S["sel"] + 1) % n
        if new is not None and new != S["sel"]:
            frame = S["frame"]
            if frame is not None:
                S["anim"] = {"fx": frame.x, "fy": frame.y,
                             "tx": tile_pos(new)[0], "ty": tile_pos(new)[1], "t0": t}
            S["sel"] = new
            paint_selection(vm)
        if "I" in edges:
            if vm.led_r is not None:
                vm.led_r.duty_cycle = 65535
            vm.app_loader.open(names[S["sel"] % n])
            if vm.led_r is not None:
                vm.led_r.duty_cycle = 1200
            return
        if "K" in edges:
            build_list(vm)
            return
    else:
        m = S["menu"]
        if m is not None:
            if "W" in edges:
                m.selected_index = m.selected_index - 1
            if "S" in edges:
                m.selected_index = m.selected_index + 1
            if "A" in edges or "D" in edges:
                m.selected_index = m.selected_index + (1 if "D" in edges else -1)
            S["sel"] = m.selected_index
            if "I" in edges:
                if vm.led_r is not None:
                    vm.led_r.duty_cycle = 65535
                vm.app_loader.open(names[S["sel"] % n])
                if vm.led_r is not None:
                    vm.led_r.duty_cycle = 1200
                return
        if "K" in edges:
            S["mode"] = "grid"
            build_grid(vm)
            return
    anim = S.get("anim")
    frame = S.get("frame")
    if anim and frame is not None:
        p = (t - anim["t0"]) / 0.12
        if p >= 1.0:
            frame.x = anim["tx"]
            frame.y = anim["ty"]
            S.pop("anim", None)
        else:
            e = ease_out(p)
            frame.x = int(anim["fx"] + (anim["tx"] - anim["fx"]) * e)
            frame.y = int(anim["fy"] + (anim["ty"] - anim["fy"]) * e)
    acc = S.get("acc")
    if acc is not None:
        acc.x = 2 + int((t * 60) % (WIDTH - 12))
    if vm.led_l is not None:
        vm.led_l.duty_cycle = 3000
    S["frames"] = S.get("frames", 0) + 1
    fps_t0 = S.get("fps_t0")
    if fps_t0 is None or t - fps_t0 >= 1.0:
        if S.get("fps") is not None:
            S["fps"].text = "%d fps" % int(S["frames"] / max(0.001, t - fps_t0)) if fps_t0 is not None else ""
        S["frames"] = 0
        S["fps_t0"] = t
    hb = S.get("hb")
    last_hb = S.get("last_hb", 0.0)
    if hb is not None and t - last_hb > 0.5:
        hb.text = "*" if int(t * 2) % 2 == 0 else " "
        S["last_hb"] = t
    screen_refresh(display)


def stop(vm):
    audio_mod.audio_stop()
    S.clear()
    gc.collect()
