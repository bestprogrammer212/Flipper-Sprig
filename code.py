import gc
import os
import time
import traceback

import audiobusio
import audiomixer
import board
import busio
import digitalio
import displayio
import fourwire
import pwmio
import synthio
import terminalio
from adafruit_display_text import label
from adafruit_st7735r import ST7735R

WIDTH = 160
HEIGHT = 128
ROTATION = 270

PIN_SCK = board.GP18
PIN_MOSI = board.GP19
PIN_MISO = board.GP16
PIN_TFT_CS = board.GP20
PIN_TFT_DC = board.GP22
PIN_TFT_RST = board.GP26
PIN_BL = board.GP17
PIN_I2S_BCK = board.GP10
PIN_I2S_WS = board.GP11
PIN_I2S_DATA = board.GP9
PIN_LED_R = board.GP4
PIN_LED_L = board.GP28
PIN_SD_CS = board.GP27

BUTTON_PINS = {
    "W": board.GP5,
    "A": board.GP6,
    "S": board.GP7,
    "D": board.GP8,
    "I": board.GP12,
    "J": board.GP13,
    "K": board.GP14,
    "L": board.GP15,
}

C_BG = 0x101018
C_PANEL = 0x1C1C2E
C_TEXT = 0xE0E0FF
C_DIM = 0x8888AA
C_ACCENT = 0x7DF9FF
C_ON = 0x4ADE80
C_OFF = 0x555566
C_SEL = 0x3A3A66

APP_DIR = "apps"
SD_ENABLED = True

GRID_COLS = 4
TILE = 34
GAP = 4
GX = 6
GY = 26
ROW_H = 46


def tile_pos(i):
    col = i % GRID_COLS
    row = i // GRID_COLS
    return GX + col * (TILE + GAP), GY + row * ROW_H


display = None
spi = None
boot_label = None
boot_bar = None
boot_root = None
sd_done = False
audio = None
synth = None
mixer = None
led_r = None
led_l = None
buttons = {}
settings = {"waveform": 0, "octave": 4, "volume": 0.8}
SONGS_DIR = "songs"
app_mods = {}
menu_hb = None
menu_fps = None
menu_frame = None
menu_desc = None
menu_acc = None
menu_tiles = []
ref_err_shown = False
audio_playing = False
last_screen_ref = 0.0


def ease_out(p):
    p = max(0.0, min(1.0, p))
    return 1.0 - (1.0 - p) ** 3


def make_tilegrid(bitmap, pal, x=0, y=0):
    try:
        return displayio.TileGrid(bitmap, pal, x=x, y=y)
    except TypeError:
        pass
    try:
        return displayio.TileGrid(bitmap, pixel_shader=pal, x=x, y=y)
    except TypeError:
        pass
    return displayio.TileGrid(bitmap=bitmap, pixel_shader=pal, x=x, y=y)


def make_label(text, x, y, color=C_TEXT, scale=1):
    try:
        lb = label.Label(terminalio.FONT, text=text, color=color, scale=scale)
    except TypeError:
        lb = label.Label(terminalio.FONT, text=text, color=color)
    lb.x = x
    lb.y = y
    return lb


def screen_refresh():
    global ref_err_shown, last_screen_ref
    if display is None:
        return
    t = time.monotonic()
    if audio_playing and t - last_screen_ref < 0.1:
        return
    last_screen_ref = t
    try:
        display.refresh()
    except Exception as e:
        if not ref_err_shown:
            ref_err_shown = True
            print("display.refresh() Fehler:", repr(e))


def boot_msg(msg):
    print("BOOT:", msg)
    if boot_label is not None:
        boot_label.text = ("BOOT " + msg)[:24]
    screen_refresh()


def draw_progress(done, total):
    if boot_bar is None:
        return
    w = WIDTH - 20
    filled = w * done // max(1, total)
    for x in range(w):
        v = 1 if x < filled else 0
        for y in range(4):
            boot_bar[x, y] = v
    screen_refresh()


def init_display():
    global display, spi, boot_label, boot_bar, boot_root
    displayio.release_displays()
    bl = digitalio.DigitalInOut(PIN_BL)
    bl.direction = digitalio.Direction.OUTPUT
    bl.value = True
    spi = busio.SPI(PIN_SCK, MOSI=PIN_MOSI, MISO=PIN_MISO)
    bus = fourwire.FourWire(spi, command=PIN_TFT_DC, chip_select=PIN_TFT_CS, reset=PIN_TFT_RST)
    display = ST7735R(bus, width=WIDTH, height=HEIGHT, rotation=ROTATION, bgr=True)
    root = displayio.Group()
    display.root_group = root
    boot_root = root
    try:
        display.auto_refresh = True
    except Exception:
        pass
    pal = displayio.Palette(1)
    pal[0] = C_BG
    bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
    bmp.fill(0)
    root.append(make_tilegrid(bmp, pal))
    root.append(make_label("SPRIG-OS", 2, 9, C_ACCENT, scale=2))
    boot_label = make_label("BOOT...", 2, 44, C_ON)
    root.append(boot_label)
    bar_pal = displayio.Palette(2)
    bar_pal[0] = C_PANEL
    bar_pal[1] = C_ACCENT
    boot_bar = displayio.Bitmap(WIDTH - 20, 4, 2)
    boot_bar.fill(0)
    root.append(make_tilegrid(boot_bar, bar_pal, x=10, y=112))
    screen_refresh()


def load_settings():
    try:
        import json

        with open("settings.json") as f:
            settings.update(json.load(f))
    except Exception:
        pass


def save_settings():
    try:
        import json

        with open("settings.json", "w") as f:
            json.dump(settings, f)
    except Exception:
        pass


def init_inputs():
    global led_r, led_l
    led_r = pwmio.PWMOut(PIN_LED_R, frequency=1000, duty_cycle=0)
    led_l = pwmio.PWMOut(PIN_LED_L, frequency=1000, duty_cycle=0)
    for name, pin in BUTTON_PINS.items():
        d = digitalio.DigitalInOut(pin)
        d.direction = digitalio.Direction.INPUT
        d.pull = digitalio.Pull.UP
        buttons[name] = d


def init_audio():
    global synth, mixer
    synth_cls = getattr(synthio, "Synthesizer", None) or getattr(synthio, "Synth", None)
    if synth_cls is None:
        raise AttributeError("synthio hat weder Synthesizer noch Synth")
    synth = synth_cls(sample_rate=22050, channel_count=1)
    mixer = audiomixer.Mixer(sample_rate=22050, channel_count=1, buffer_size=8192)
    mixer.voice[0].play(synth)
    mixer.voice[0].level = float(settings.get("volume", 0.8))
    mixer.voice[1].level = float(settings.get("volume", 0.8))


def audio_start():
    global audio, audio_playing
    if audio_playing or mixer is None:
        return
    try:
        if audio is None:
            audio = audiobusio.I2SOut(bit_clock=PIN_I2S_BCK, word_select=PIN_I2S_WS, data=PIN_I2S_DATA)
        audio.play(mixer)
        audio_playing = True
        print("audio gestartet")
    except Exception:
        traceback.print_exc()


def audio_stop():
    global audio_playing
    if not audio_playing or audio is None:
        return
    try:
        audio.pause()
    except Exception:
        pass
    audio_playing = False
    print("audio pausiert")


def init_storage():
    global SONGS_DIR, sd_done
    sd_done = True
    if not SD_ENABLED or spi is None:
        return
    try:
        import sdcardio
        import storage

        sd = sdcardio.SDCard(spi, PIN_SD_CS)
        vfs = storage.VfsFat(sd)
        storage.mount(vfs, "/sd")
        SONGS_DIR = "/sd/songs"
        print("SD gemountet:", SONGS_DIR)
    except Exception as e:
        print("SD nicht erkannt, nutze internen Flash:", e)
    try:
        os.mkdir(SONGS_DIR)
    except Exception:
        pass


def ensure_sd():
    if not sd_done:
        init_storage()
    return SONGS_DIR


def list_apps():
    out = []
    try:
        for f in os.listdir(APP_DIR):
            if f.endswith(".py") and not f.startswith("_"):
                out.append(f[:-3])
    except Exception as e:
        print("apps-list Fehler:", e)
    return sorted(out)


def load_app(name):
    if name in app_mods:
        return app_mods[name]
    pkg = __import__("apps." + name)
    mod = getattr(pkg, name)
    app_mods[name] = mod
    return mod


def app_info(name):
    try:
        mod = load_app(name)
        return getattr(mod, "TITLE", name), getattr(mod, "DESC", "")
    except Exception:
        traceback.print_exc()
        return name, "(ladefehler)"


def build_menu(names, sel):
    global menu_frame, menu_desc, menu_acc, menu_hb, menu_fps, menu_tiles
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
    menu_acc = make_tilegrid(acc_bmp, acc_pal, x=2, y=16)
    g.append(menu_acc)
    g.append(make_label("SPRIG-OS", 2, 11, C_ACCENT))
    src = "SD" if SONGS_DIR.startswith("/sd") else "FLASH"
    g.append(make_label("%d Apps %s" % (len(names), src), 84, 11, C_DIM))
    menu_fps = make_label("", 128, 11, C_DIM)
    g.append(menu_fps)
    menu_hb = make_label("*", 152, 11, C_ON)
    g.append(menu_hb)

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
    fx, fy = tile_pos(sel % max(1, len(names)))
    menu_frame = make_tilegrid(frame_bmp, frame_pal, x=fx, y=fy)
    g.append(menu_frame)

    menu_tiles = []
    max_tiles = GRID_COLS * 2
    for i, name in enumerate(names[:max_tiles]):
        tx, ty = tile_pos(i)
        pal = displayio.Palette(1)
        pal[0] = C_SEL if i == sel else C_PANEL
        bmp = displayio.Bitmap(TILE, TILE, 1)
        bmp.fill(0)
        g.append(make_tilegrid(bmp, pal, x=tx, y=ty))
        title, _ = app_info(name)
        letter = (title[:1] or "?").upper()
        glyph = make_label(letter, tx + 13, ty + 26, C_ACCENT if i == sel else C_TEXT, scale=2)
        g.append(glyph)
        nm = make_label(name[:6], tx + 2, ty + TILE + 9, C_ACCENT if i == sel else C_DIM)
        g.append(nm)
        menu_tiles.append((pal, glyph, nm))

    if names:
        title, desc = app_info(names[sel % len(names)])
        menu_desc = make_label((title + ": " + desc)[:30], 2, 116, C_DIM)
        g.append(menu_desc)
    g.append(make_label("WASD nav  I start", 40, HEIGHT - 6, C_DIM))
    return g


def paint_selection(names, sel):
    for i, (pal, glyph, nm) in enumerate(menu_tiles):
        on = i == sel
        pal[0] = C_SEL if on else C_PANEL
        glyph.color = C_ACCENT if on else C_TEXT
        nm.color = C_ACCENT if on else C_DIM
    if menu_desc is not None and names:
        title, desc = app_info(names[sel % len(names)])
        menu_desc.text = (title + ": " + desc)[:30]


def show_error(msg):
    if display is None:
        return
    try:
        g = displayio.Group()
        pal = displayio.Palette(1)
        pal[0] = 0x330000
        bmp = displayio.Bitmap(WIDTH, 20, 1)
        bmp.fill(0)
        g.append(make_tilegrid(bmp, pal, x=0, y=50))
        g.append(make_label(msg[:24], 4, 63, 0xFF6B6B))
        display.root_group = g
        screen_refresh()
    except Exception:
        pass


def menu_loop(ctx):
    names = list_apps()
    sel = 0
    menu_root = None
    try:
        menu_root = build_menu(names, sel)
        if display is not None:
            display.root_group = menu_root
        screen_refresh()
    except Exception:
        traceback.print_exc()
    pressed_prev = set()
    last_edge = {}
    last_hb = 0.0
    anim_fx = 0.0
    anim_fy = 0.0
    anim_tx = 0.0
    anim_ty = 0.0
    anim_t0 = 0.0
    animating = False
    frames = 0
    fps_t0 = time.monotonic()
    while True:
        try:
            now_pressed = {n for n, d in buttons.items() if not d.value}
            t = time.monotonic()
            edges = set()
            for n in now_pressed - pressed_prev:
                if t - last_edge.get(n, -1) > 0.04:
                    edges.add(n)
                    last_edge[n] = t
            pressed_prev = now_pressed
            if names and display is not None:
                n = len(names)
                if "W" in edges:
                    new = (sel - GRID_COLS) % n
                elif "S" in edges:
                    new = (sel + GRID_COLS) % n
                elif "A" in edges:
                    new = (sel - 1) % n
                elif "D" in edges:
                    new = (sel + 1) % n
                else:
                    new = None
                if new is not None and new != sel:
                    if menu_frame is not None:
                        anim_fx, anim_fy = menu_frame.x, menu_frame.y
                        anim_tx, anim_ty = tile_pos(new % (GRID_COLS * 2))
                        anim_t0 = t
                        animating = True
                    sel = new
                    paint_selection(names, sel)
                elif "I" in edges:
                    name = names[sel % n]
                    print("starte App:", name)
                    try:
                        if led_r is not None:
                            led_r.duty_cycle = 65535
                        mod = load_app(name)
                        mod.run(ctx)
                    except Exception:
                        traceback.print_exc()
                        show_error("APP-FEHLER s. REPL")
                        t0 = time.monotonic()
                        while time.monotonic() - t0 < 1.5:
                            time.sleep(0.05)
                    audio_stop()
                    gc.collect()
                    try:
                        menu_root = build_menu(names, sel)
                        display.root_group = menu_root
                        screen_refresh()
                    except Exception:
                        traceback.print_exc()
                    if led_r is not None:
                        led_r.duty_cycle = 1200
            if animating and menu_frame is not None:
                p = (t - anim_t0) / 0.12
                if p >= 1.0:
                    menu_frame.x = int(anim_tx)
                    menu_frame.y = int(anim_ty)
                    animating = False
                else:
                    e = ease_out(p)
                    menu_frame.x = int(anim_fx + (anim_tx - anim_fx) * e)
                    menu_frame.y = int(anim_fy + (anim_ty - anim_fy) * e)
            if menu_acc is not None:
                menu_acc.x = 2 + int((t * 60) % (WIDTH - 12))
            if led_l is not None:
                led_l.duty_cycle = 3000
            if display is not None:
                screen_refresh()
                frames += 1
                if t - fps_t0 >= 1.0:
                    if menu_fps is not None:
                        menu_fps.text = "%d fps" % int(frames / (t - fps_t0))
                    frames = 0
                    fps_t0 = t
                if menu_hb is not None and t - last_hb > 0.5:
                    menu_hb.text = "*" if int(t * 2) % 2 == 0 else " "
                    last_hb = t
        except Exception as e:
            print("menu error:", repr(e))
        time.sleep(0.002)


def boot():
    steps = (init_display, load_settings, init_inputs, init_audio)
    total = len(steps)
    for i, step in enumerate(steps):
        draw_progress(i, total)
        boot_msg(step.__name__)
        try:
            step()
            boot_msg(step.__name__ + " ok")
        except Exception:
            traceback.print_exc()
            boot_msg(step.__name__ + " FEHLER")
    draw_progress(total, total)
    if display is not None and boot_root is not None:
        try:
            display.root_group = boot_root
        except Exception:
            pass
        for _ in range(3):
            screen_refresh()
            time.sleep(0.05)
    gc.collect()
    boot_msg("READY")
    print("boot fertig, display ok:", display is not None)


boot()

ctx = {
    "display": display,
    "buttons": buttons,
    "led_r": led_r,
    "led_l": led_l,
    "audio": audio,
    "synth": synth,
    "mixer": mixer,
    "settings": settings,
    "save_settings": save_settings,
    "songs_dir": SONGS_DIR,
    "ensure_sd": ensure_sd,
    "width": WIDTH,
    "height": HEIGHT,
    "audio_start": audio_start,
    "audio_stop": audio_stop,
}

menu_loop(ctx)
