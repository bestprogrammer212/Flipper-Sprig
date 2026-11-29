import time

import board
import busio
import digitalio
import displayio
import fourwire
import terminalio
from adafruit_display_text import label
from adafruit_st7735r import ST7735R

from .colors import C_BG, C_TEXT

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


def screen_refresh(display):
    if display is None:
        return
    try:
        display.refresh()
    except Exception:
        pass


def make_scanlines():
    try:
        pal = displayio.Palette(2)
        pal[0] = 0x000000
        pal[1] = 0x000000
        pal.transparent_index = 0
        bmp = displayio.Bitmap(WIDTH, HEIGHT, 2)
        bmp.fill(0)
        for y in range(0, HEIGHT, 2):
            for x in range(WIDTH):
                bmp[x, y] = 1
        return make_tilegrid(bmp, pal)
    except Exception as e:
        print("scanlines uebersprungen:", repr(e))
        return None


class SprigDisplay:
    def __init__(self):
        self.raw = None
        self.spi = None
        self.ref_err_shown = False
        self.last_ref = 0.0

    def init(self):
        displayio.release_displays()
        bl = digitalio.DigitalInOut(PIN_BL)
        bl.direction = digitalio.Direction.OUTPUT
        bl.value = True
        self.spi = busio.SPI(PIN_SCK, MOSI=PIN_MOSI, MISO=PIN_MISO)
        bus = fourwire.FourWire(self.spi, command=PIN_TFT_DC, chip_select=PIN_TFT_CS, reset=PIN_TFT_RST)
        self.raw = ST7735R(bus, width=WIDTH, height=HEIGHT, rotation=ROTATION, bgr=True)
        self.raw.root_group = displayio.Group()
        try:
            self.raw.auto_refresh = True
        except Exception:
            pass
        pal = displayio.Palette(1)
        pal[0] = C_BG
        bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
        bmp.fill(0)
        self.raw.root_group.append(make_tilegrid(bmp, pal))
        self.refresh()
        return self.raw

    @property
    def width(self):
        return WIDTH

    @property
    def height(self):
        return HEIGHT

    def refresh(self):
        if self.raw is None:
            return
        from . import audio

        t = time.monotonic()
        if audio.audio_playing and t - self.last_ref < 0.1:
            return
        self.last_ref = t
        try:
            self.raw.refresh()
        except Exception as e:
            if not self.ref_err_shown:
                self.ref_err_shown = True
                print("display.refresh() Fehler:", repr(e))
