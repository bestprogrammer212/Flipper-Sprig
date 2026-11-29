import gc
import time
import traceback

import displayio

from picoware.applications import desktop
from picoware.system import audio as audio_mod
from picoware.system import storage as storage_mod
from picoware.system.colors import C_ACCENT, C_BG, C_ON, C_PANEL
from picoware.system.display import HEIGHT, WIDTH, SprigDisplay, make_label, make_scanlines, make_tilegrid
from picoware.system.input import Input, init_buttons, init_leds
from picoware.system.view import View
from picoware.system.view_manager import ViewManager

screen = SprigDisplay()
boot_label = None
boot_bar = None
boot_root = None


def boot_msg(msg):
    print("BOOT:", msg)
    if boot_label is not None:
        boot_label.text = ("BOOT " + msg)[:24]
    screen.refresh()


def draw_progress(done, total):
    if boot_bar is None:
        return
    w = WIDTH - 20
    filled = w * done // max(1, total)
    for x in range(w):
        v = 1 if x < filled else 0
        for y in range(4):
            boot_bar[x, y] = v
    screen.refresh()


def init_display():
    global boot_label, boot_bar, boot_root
    screen.init()
    boot_root = displayio.Group()
    screen.raw.root_group = boot_root
    pal = displayio.Palette(1)
    pal[0] = C_BG
    bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
    bmp.fill(0)
    boot_root.append(make_tilegrid(bmp, pal))
    boot_root.append(make_label("SPRIGWARE", 2, 9, C_ACCENT, scale=2))
    boot_label = make_label("BOOT...", 2, 44, C_ON)
    boot_root.append(boot_label)
    bar_pal = displayio.Palette(2)
    bar_pal[0] = C_PANEL
    bar_pal[1] = C_ACCENT
    boot_bar = displayio.Bitmap(WIDTH - 20, 4, 2)
    boot_bar.fill(0)
    boot_root.append(make_tilegrid(boot_bar, bar_pal, x=10, y=112))
    boot_root.append(make_scanlines())
    screen.refresh()


def load_settings():
    storage_mod.load_settings()


def init_inputs():
    global buttons, led_r, led_l, inp
    buttons = init_buttons()
    led_r, led_l = init_leds()
    inp = Input(buttons)


def init_audio():
    audio_mod.init_audio(storage_mod.settings)
    storage_mod.set_spi(screen.spi)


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
    if screen.raw is not None:
        for _ in range(3):
            screen.refresh()
            time.sleep(0.05)
    gc.collect()
    boot_msg("READY")
    print("boot fertig, display ok:", screen.raw is not None)


buttons = {}
led_r = None
led_l = None
inp = None

boot()

vm = ViewManager(screen, buttons, led_r, led_l, inp)
vm.add(View("desktop_view", desktop.run, desktop.start, desktop.stop))
vm.switch_to("desktop_view")

while True:
    try:
        vm.run()
    except Exception as e:
        print("loop error:", repr(e))
        time.sleep(0.05)
