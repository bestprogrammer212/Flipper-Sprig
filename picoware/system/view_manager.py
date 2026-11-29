import gc
import time

from . import audio as audio_mod
from . import storage as storage_mod
from .app_loader import AppLoader


class ViewManager:
    MAX_VIEWS = 16
    MAX_STACK_SIZE = 8

    def __init__(self, screen, buttons, led_r, led_l, inp):
        from .colors import TFT_BLACK, TFT_BLUE, TFT_WHITE

        self.screen = screen
        self.display = screen.raw
        self.buttons = buttons
        self.led_r = led_r
        self.led_l = led_l
        self.input_manager = inp
        self._current_view = None
        self.views = []
        self.view_stack = []
        self._background_color = TFT_BLACK
        self._foreground_color = TFT_WHITE
        self._selected_color = TFT_BLUE
        self.app_loader = AppLoader(self)

    @property
    def width(self):
        return self.screen.width

    @property
    def height(self):
        return self.screen.height

    @property
    def background_color(self):
        return self._background_color

    @background_color.setter
    def background_color(self, color):
        self._background_color = color

    @property
    def foreground_color(self):
        return self._foreground_color

    @foreground_color.setter
    def foreground_color(self, color):
        self._foreground_color = color

    @property
    def selected_color(self):
        return self._selected_color

    @selected_color.setter
    def selected_color(self, color):
        self._selected_color = color

    @property
    def current_view(self):
        return self._current_view

    @property
    def synth(self):
        return audio_mod.synth

    @property
    def mixer(self):
        return audio_mod.mixer

    @property
    def audio_start(self):
        return audio_mod.audio_start

    @property
    def audio_stop(self):
        return audio_mod.audio_stop

    @property
    def settings(self):
        return storage_mod.settings

    @property
    def save_settings(self):
        return storage_mod.save_settings

    @property
    def ensure_sd(self):
        return storage_mod.ensure_sd

    @property
    def songs_dir(self):
        return storage_mod.SONGS_DIR

    def add(self, view):
        if len(self.views) >= self.MAX_VIEWS:
            return False
        self.views.append(view)
        return True

    def get_view(self, view_name):
        for v in self.views:
            if v is not None and v.name == view_name:
                return v
        return None

    def remove(self, view_name):
        for i, v in enumerate(self.views):
            if v is not None and v.name == view_name:
                if self._current_view is v:
                    self._current_view = None
                self.views.pop(i)
                self.view_stack = [x for x in self.view_stack if x is not v]
                return True
        return False

    def switch_to(self, view_name):
        v = self.get_view(view_name)
        if v is None:
            print("ViewManager: view nicht gefunden:", view_name)
            return False
        if self._current_view is not None and self._current_view is not v:
            if len(self.view_stack) < self.MAX_STACK_SIZE:
                self.view_stack.append(self._current_view)
        self._current_view = v
        if not v.start(self):
            self.back()
            return False
        return True

    def back(self):
        cur = self._current_view
        if cur is not None:
            try:
                cur.stop(self)
            except Exception as e:
                print("back stop Fehler:", repr(e))
            self.remove(cur.name)
        audio_mod.audio_stop()
        gc.collect()
        if self.view_stack:
            self._current_view = self.view_stack.pop()
            self._current_view.start(self)
        else:
            self._current_view = None
        try:
            self.screen.refresh()
        except Exception:
            pass

    def clear(self):
        if self.display is not None:
            self.screen.refresh()

    def alert(self, message, back=False):
        from picoware.gui.alert import Alert

        al = Alert(self.display, self.buttons)
        al.show("ALERT", message)
        if back:
            self.back()

    def run(self):
        try:
            self.input_manager.poll()
        except Exception as e:
            print("input Fehler:", repr(e))
        if self._current_view is None or not self._current_view.active:
            d = self.get_view("desktop_view")
            if d is not None and self._current_view is not d:
                self._current_view = d
                d.start(self)
        cur = self._current_view
        if cur is not None and cur.active:
            cur.run(self)
        if self.display is not None:
            self.screen.refresh()
        time.sleep(0.002)
