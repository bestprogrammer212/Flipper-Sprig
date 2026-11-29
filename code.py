import gc
import time
import traceback

import board
import digitalio

PIN_BL = board.GP17


def backlight_on():
    try:
        bl = digitalio.DigitalInOut(PIN_BL)
        bl.direction = digitalio.Direction.OUTPUT
        bl.value = True
    except Exception as e:
        print("backlight Fehler:", repr(e))


backlight_on()


def fatal_screen(msg):
    try:
        import busio
        import displayio
        import fourwire
        import terminalio
        from adafruit_display_text import label
        from adafruit_st7735r import ST7735R

        displayio.release_displays()
        spi = busio.SPI(board.GP18, MOSI=board.GP19, MISO=board.GP16)
        bus = fourwire.FourWire(spi, command=board.GP22, chip_select=board.GP20, reset=board.GP26)
        disp = ST7735R(bus, width=160, height=128, rotation=270, bgr=True)
        g = displayio.Group()
        pal = displayio.Palette(1)
        pal[0] = 0x0C0500
        bmp = displayio.Bitmap(160, 128, 1)
        bmp.fill(0)
        g.append(displayio.TileGrid(bitmap=bmp, pixel_shader=pal))
        lb = label.Label(terminalio.FONT, text="!! BOOT FEHLER !!", color=0xFFB000)
        lb.x = 2
        lb.y = 12
        g.append(lb)
        for i, line in enumerate(str(msg).split("\n")[:10]):
            l2 = label.Label(terminalio.FONT, text=line[:26], color=0xFF8020)
            l2.x = 2
            l2.y = 28 + i * 10
            g.append(l2)
        disp.root_group = g
        for _ in range(5):
            disp.refresh()
            time.sleep(0.05)
    except Exception as e:
        print("fatal_screen Fehler:", repr(e))


try:
    import displayio

    from picoware.applications import desktop
    from picoware.system import audio as audio_mod
    from picoware.system import storage as storage_mod
    from picoware.system.colors import C_ACCENT, C_BG, C_ON, C_PANEL
    from picoware.system.display import HEIGHT, WIDTH, SprigDisplay, make_label, make_scanlines, make_tilegrid
    from picoware.system.input import Input, init_buttons, init_leds
    from picoware.system.view import View
    from picoware.system.view_manager import ViewManager

    _imports_ok = True
except Exception as e:
    traceback.print_exc()
    _imports_ok = False
    fatal_screen("IMPORT FEHLER:\n%s\nALLE DATEIEN\nkopieren!" % repr(e))

screen = SprigDisplay() if _imports_ok else None
boot_label = None
boot_bar = None
boot_root = None
buttons = {}
led_r = None
led_l = None
inp = None


def boot_msg(msg):
    print("BOOT:", msg)
    if boot_label is not None:
        boot_label.text = ("BOOT " + msg)[:24]
    if screen is not None:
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
    if screen is not None:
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
    boot_root.append(make_label("//SPRIGWARE", 2, 9, C_ACCENT, scale=2))
    boot_label = make_label("BOOT...", 2, 44, C_ON)
    boot_root.append(boot_label)
    bar_pal = displayio.Palette(2)
    bar_pal[0] = C_PANEL
    bar_pal[1] = C_ACCENT
    boot_bar = displayio.Bitmap(WIDTH - 20, 4, 2)
    boot_bar.fill(0)
    boot_root.append(make_tilegrid(boot_bar, bar_pal, x=10, y=112))
    _sc = make_scanlines()
    if _sc is not None:
        boot_root.append(_sc)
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
    global boot_root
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
    boot_root = None
    gc.collect()
    boot_msg("READY")
    print("boot fertig, display ok:", screen.raw is not None)


if not _imports_ok:
    while True:
        time.sleep(1)
else:
    try:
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
    except Exception as e:
        traceback.print_exc()
        fatal_screen("FEHLER:\n%s" % repr(e))
        while True:
            time.sleep(1)
