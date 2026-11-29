import time

import board
import digitalio

WIDTH = 160
HEIGHT = 128


def _pin(name, fallback):
    return getattr(board, name, fallback)


PIN_BL = _pin("TFT_BACKLIGHT", board.GP17)
PIN_SCK = _pin("SCK", board.GP18)
PIN_MOSI = _pin("MOSI", board.GP19)
PIN_MISO = _pin("MISO", board.GP16)
PIN_TFT_CS = _pin("TFT_CS", board.GP20)
PIN_TFT_DC = _pin("TFT_DC", board.GP22)
PIN_TFT_RST = _pin("TFT_RESET", board.GP26)

ST7735_INIT = [
    0x01, 0x80, 0x96, 0x11, 0x80, 0xFF,
    0xB1, 0x03, 0x01, 0x2C, 0x2D, 0xB2, 0x03, 0x01, 0x2C, 0x2D,
    0xB3, 0x06, 0x01, 0x2C, 0x2D, 0x01, 0x2C, 0x2D, 0xB4, 0x01, 0x07,
    0xC0, 0x03, 0xA2, 0x02, 0x84, 0xC1, 0x01, 0xC5,
    0xC2, 0x02, 0x0A, 0x00, 0xC3, 0x02, 0x8A, 0x2A, 0xC4, 0x02, 0x8A, 0xEE,
    0xC5, 0x01, 0x0E, 0x20, 0x00,
    0x36, 0x01, 0xC0, 0x3A, 0x01, 0x05,
    0xE0, 0x10, 0x02, 0x1C, 0x07, 0x12, 0x37, 0x32, 0x29, 0x2D, 0x29, 0x25, 0x2B, 0x39, 0x00, 0x01, 0x03, 0x10,
    0xE1, 0x10, 0x03, 0x1D, 0x07, 0x06, 0x2E, 0x2C, 0x29, 0x2D, 0x2E, 0x2E, 0x37, 0x3F, 0x00, 0x00, 0x02, 0x10,
    0x13, 0x80, 0x0A, 0x29, 0x80, 0x64,
]


def raw_solid(color565, ms=800):
    spi = None
    cs = dc = rst = None
    try:
        import busio

        spi = busio.SPI(PIN_SCK, MOSI=PIN_MOSI, MISO=PIN_MISO)
        cs = digitalio.DigitalInOut(PIN_TFT_CS)
        cs.direction = digitalio.Direction.OUTPUT
        cs.value = True
        dc = digitalio.DigitalInOut(PIN_TFT_DC)
        dc.direction = digitalio.Direction.OUTPUT
        dc.value = False
        rst = digitalio.DigitalInOut(PIN_TFT_RST)
        rst.direction = digitalio.Direction.OUTPUT
        rst.value = False
        time.sleep(0.01)
        rst.value = True
        time.sleep(0.05)
        while not spi.try_lock():
            time.sleep(0.001)
        spi.configure(baudrate=30000000, polarity=0, phase=0)
        i = 0
        while i < len(ST7735_INIT):
            c = ST7735_INIT[i]
            n = ST7735_INIT[i + 1]
            i += 2
            delayed = False
            if n & 0x80:
                delayed = True
                n &= 0x7F
            data = bytes(ST7735_INIT[i:i + n])
            i += n
            dc.value = False
            cs.value = False
            spi.write(bytes([c]))
            if data:
                dc.value = True
                spi.write(data)
            cs.value = True
            if delayed and i < len(ST7735_INIT):
                time.sleep(ST7735_INIT[i] / 1000.0)
                i += 1
        dc.value = False
        cs.value = False
        spi.write(bytes([0x2A]))
        cs.value = True
        dc.value = True
        cs.value = False
        spi.write(bytes([0, 0, 0, 131]))
        cs.value = True
        dc.value = False
        cs.value = False
        spi.write(bytes([0x2B]))
        cs.value = True
        dc.value = True
        cs.value = False
        spi.write(bytes([0, 0, 0, 161]))
        cs.value = True
        dc.value = False
        cs.value = False
        spi.write(bytes([0x2C]))
        cs.value = True
        dc.value = True
        px = bytes([color565 >> 8, color565 & 0xFF])
        chunk = px * 512
        for _ in range((132 * 162 * 2) // 1024):
            spi.write(chunk)
        cs.value = True
        spi.unlock()
        time.sleep(ms / 1000.0)
        return True
    except Exception as e:
        print("raw_solid Fehler:", repr(e))
        return False
    finally:
        try:
            if spi is not None:
                spi.deinit()
        except Exception:
            pass
        for p in (cs, dc, rst):
            try:
                if p is not None:
                    p.deinit()
            except Exception:
                pass


def main():
    print("display_test: start")
    bl = digitalio.DigitalInOut(PIN_BL)
    bl.direction = digitalio.Direction.OUTPUT
    bl.value = True
    print("display_test: backlight an (GP17)")
    if getattr(board, "DISPLAY", None) is None:
        print("display_test: generic build -> Roh-SPI-Test (orange/gruen/blau je 0.8s)")
        for c in (0xFC00, 0x07E0, 0x001F):
            ok = raw_solid(c, 800)
            print("display_test: raw fill", hex(c), "ok" if ok else "FEHLER")
            if not ok:
                print("display_test: PANEL/SPI defekt oder falsche Pins")
                return
    else:
        print("display_test: board.DISPLAY vorhanden (offizieller Sprig-UF2)")
    try:
        import displayio
        import terminalio
        from adafruit_display_text import label

        d = getattr(board, "DISPLAY", None)
        if d is None:
            import busio
            import fourwire
            from adafruit_st7735r import ST7735R

            displayio.release_displays()
            try:
                spi = board.SPI()
            except Exception:
                spi = busio.SPI(PIN_SCK, MOSI=PIN_MOSI, MISO=PIN_MISO)
            bus = fourwire.FourWire(spi, command=PIN_TFT_DC, chip_select=PIN_TFT_CS, reset=PIN_TFT_RST)
            d = ST7735R(bus, width=WIDTH, height=HEIGHT, rotation=270, bgr=True)
        g = displayio.Group()
        pal = displayio.Palette(1)
        pal[0] = 0x120400
        bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
        bmp.fill(0)
        g.append(displayio.TileGrid(bitmap=bmp, pixel_shader=pal))
        lb = label.Label(terminalio.FONT, text="DISPLAY OK 160x128", color=0xFF8000, scale=2)
        lb.x = 4
        lb.y = 30
        g.append(lb)
        lb2 = label.Label(terminalio.FONT, text="", color=0xFF8000)
        lb2.x = 4
        lb2.y = 60
        g.append(lb2)
        d.root_group = g
        for i in range(60):
            lb2.text = "frame %d" % i
            try:
                d.refresh()
            except Exception:
                pass
            time.sleep(0.05)
        print("display_test: displayio OK - Text + Animation liefen 3s")
    except Exception as e:
        import traceback

        traceback.print_exc()
        print("display_test: displayio/lib FEHLER -> circup install adafruit_st7735r adafruit_display_text")
    print("display_test: fertig")


main()
