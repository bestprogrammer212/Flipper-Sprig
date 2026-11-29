import time

import digitalio
import pwmio

from .buttons import BUTTON_NONE, BUTTON_PINS, NAME_TO_CODE
from .display import PIN_LED_L, PIN_LED_R


def init_buttons():
    buttons = {}
    for name, pin in BUTTON_PINS.items():
        d = digitalio.DigitalInOut(pin)
        d.direction = digitalio.Direction.INPUT
        d.pull = digitalio.Pull.UP
        buttons[name] = d
    return buttons


def init_leds():
    led_r = pwmio.PWMOut(PIN_LED_R, frequency=1000, duty_cycle=0)
    led_l = pwmio.PWMOut(PIN_LED_L, frequency=1000, duty_cycle=0)
    return led_r, led_l


class Pad:
    def __init__(self, buttons):
        self.buttons = buttons
        self.prev = {n for n, d in buttons.items() if not d.value}
        self.last = {}
        self.l_down = -1.0

    def poll(self):
        now = {n for n, d in self.buttons.items() if not d.value}
        t = time.monotonic()
        edges = set()
        for n in now - self.prev:
            if t - self.last.get(n, -1) > 0.04:
                edges.add(n)
                self.last[n] = t
        if "L" in edges:
            self.l_down = t
        exit_req = False
        if "L" not in now and self.l_down >= 0.0:
            if t - self.l_down >= 1.0:
                exit_req = True
            self.l_down = -1.0
        self.prev = now
        return now, edges, t, exit_req


class Input:
    def __init__(self, buttons):
        self.buttons = buttons
        self.pad = Pad(buttons)
        self._button = BUTTON_NONE
        self.edges = set()

    def poll(self):
        now, edges, t, exit_req = self.pad.poll()
        self.edges = edges
        self._button = NAME_TO_CODE.get(sorted(edges)[0]) if edges else BUTTON_NONE
        return now, edges, t, exit_req

    @property
    def button(self):
        return self._button

    def reset(self):
        self._button = BUTTON_NONE

    def held(self, name):
        if name in self.pad.prev:
            return time.monotonic() - self.pad.last.get(name, time.monotonic())
        return 0.0
