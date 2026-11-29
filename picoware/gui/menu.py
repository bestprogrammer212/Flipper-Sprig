import displayio

from picoware.system.colors import C_ACCENT, C_BG, C_DIM, C_PANEL, C_SEL, C_TEXT
from picoware.system.display import HEIGHT, WIDTH, make_label, make_scanlines, make_tilegrid

ROW_H = 14
MAX_ROWS = 6


class Menu:
    def __init__(self, display, title, items, y=18):
        self.display = display
        self._title = title
        self.items = list(items)
        self._sel = 0
        self.y = y
        self.group = displayio.Group()
        bg_pal = displayio.Palette(1)
        bg_pal[0] = C_BG
        bg_bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
        bg_bmp.fill(0)
        self.group.append(make_tilegrid(bg_bmp, bg_pal))
        head_pal = displayio.Palette(1)
        head_pal[0] = C_PANEL
        head_bmp = displayio.Bitmap(WIDTH, 16, 1)
        head_bmp.fill(0)
        self.group.append(make_tilegrid(head_bmp, head_pal, x=0, y=0))
        tw = 6 * len(title)
        self.group.append(make_label(title, max(2, (WIDTH - tw) // 2), 11, C_ACCENT))
        acc_pal = displayio.Palette(1)
        acc_pal[0] = C_ACCENT
        acc_bmp = displayio.Bitmap(min(tw, WIDTH - 8), 2, 1)
        acc_bmp.fill(0)
        self.group.append(make_tilegrid(acc_bmp, acc_pal, x=max(4, (WIDTH - tw) // 2), y=16))
        bar_pal = displayio.Palette(1)
        bar_pal[0] = C_SEL
        bar_bmp = displayio.Bitmap(WIDTH - 4, ROW_H, 1)
        bar_bmp.fill(0)
        self.bar = make_tilegrid(bar_bmp, bar_pal, x=2, y=y)
        self.bar_target = y
        self.group.append(self.bar)
        self.row_labels = []
        for i in range(MAX_ROWS):
            lb = make_label("", 6, y + 10 + i * ROW_H, C_TEXT)
            self.row_labels.append(lb)
            self.group.append(lb)
        _sc = make_scanlines()
        if _sc is not None:
            self.group.append(_sc)
        self.render()

    def attach(self):
        if self.display is not None:
            self.display.root_group = self.group

    @property
    def selected_index(self):
        return self._sel

    @selected_index.setter
    def selected_index(self, v):
        if self.items:
            self._sel = v % len(self.items)
        else:
            self._sel = 0
        self.render()

    @property
    def current_item(self):
        return self.items[self._sel] if self.items else ""

    @property
    def item_count(self):
        return len(self.items)

    def set_items(self, items):
        self.items = list(items)
        if self._sel >= len(self.items):
            self._sel = max(0, len(self.items) - 1)
        self.render()

    def render(self):
        n = min(len(self.items), MAX_ROWS)
        for i in range(MAX_ROWS):
            lb = self.row_labels[i]
            if i < n:
                on = i == self._sel
                lb.text = ("> " if on else "  ") + str(self.items[i])[:26]
                lb.color = C_ACCENT if on else C_TEXT
            else:
                lb.text = ""
        if n:
            self.bar_target = self.y + self._sel * ROW_H
            self.bar.y = self.bar_target

    def update(self):
        if self.bar.y != self.bar_target:
            diff = self.bar_target - self.bar.y
            step = max(1, abs(diff) // 3) * (1 if diff > 0 else -1)
            self.bar.y += step
            if abs(self.bar_target - self.bar.y) <= 1:
                self.bar.y = self.bar_target
