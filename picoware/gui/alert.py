import time

import displayio

from picoware.system.colors import C_BAD, C_BG, C_ERR_BG, C_TEXT
from picoware.system.display import HEIGHT, WIDTH, make_label, make_scanlines, make_tilegrid, screen_refresh
from picoware.system.input import Pad


def wrap_text(text, width):
    lines = []
    for para in str(text).split("\n"):
        while len(para) > width:
            cut = para.rfind(" ", 0, width)
            if cut <= 0:
                cut = width
            lines.append(para[:cut])
            para = para[cut:].lstrip()
        lines.append(para)
    return lines


class Alert:
    def __init__(self, display, buttons, text_color=C_TEXT, background_color=C_BG):
        self.display = display
        self.buttons = buttons
        self.text_color = text_color
        self.background_color = background_color

    def show(self, title, message):
        if self.display is None:
            return
        g = displayio.Group()
        bg_pal = displayio.Palette(1)
        bg_pal[0] = self.background_color
        bg_bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
        bg_bmp.fill(0)
        g.append(make_tilegrid(bg_bmp, bg_pal))
        panel_pal = displayio.Palette(1)
        panel_pal[0] = C_ERR_BG
        panel_bmp = displayio.Bitmap(WIDTH - 8, HEIGHT - 24, 1)
        panel_bmp.fill(0)
        g.append(make_tilegrid(panel_bmp, panel_pal, x=4, y=10))
        g.append(make_label(title[:24], 8, 20, C_BAD))
        lines = wrap_text(message, 26)[:8]
        for i, ln in enumerate(lines):
            g.append(make_label(ln, 8, 36 + i * 10, self.text_color))
        g.append(make_label("L = ok", 8, HEIGHT - 10, C_BAD))
        _sc = make_scanlines()
        if _sc is not None:
            g.append(_sc)
        try:
            self.display.root_group = g
        except Exception:
            pass
        screen_refresh(self.display)
        pad = Pad(self.buttons)
        while True:
            now, edges, t, exit_req = pad.poll()
            if "L" in edges or "I" in edges:
                break
            screen_refresh(self.display)
            time.sleep(0.02)
