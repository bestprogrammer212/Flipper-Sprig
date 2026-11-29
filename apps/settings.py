import gc
import time
import traceback

from apps._common import (
    print_exc_safe,
    C_ACCENT,
    C_DIM,
    C_ON,
    C_TEXT,
    HEIGHT,
    Pad,
    WAVEFORMS,
    make_label,
    make_screen,
    screen_refresh,
)
from apps._common import CHORD_NAMES

TITLE = "Settings"
DESC = "W/S row, A/D value, I save, hold L = exit"

ROWS = ["Waveform", "Oktave", "Volume", "Scanlines", "Chorus", "Chord"]


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.settings = ctx["settings"]
        self.save = ctx["save_settings"]
        self.audio_start = ctx.get("audio_start")
        self.audio_stop = ctx.get("audio_stop")
        self.wf = int(self.settings.get("waveform", 0)) % len(WAVEFORMS)
        self.octave = int(self.settings.get("octave", 4))
        self.vol = float(self.settings.get("volume", 0.8))
        self.scan = bool(self.settings.get("scanlines", 1))
        self.chorus = bool(self.settings.get("chorus", 1))
        self.chord = int(self.settings.get("chord", 0)) % len(CHORD_NAMES)
        self.sel = 0
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.g.append(make_label("SETTINGS", 2, 12, C_ACCENT))
        self.row_labels = []
        self.val_labels = []
        for i, name in enumerate(ROWS):
            y = 30 + i * 15
            rl = make_label(name, 4, y, C_TEXT)
            vl = make_label("", 100, y, C_ACCENT)
            self.row_labels.append(rl)
            self.val_labels.append(vl)
            self.g.append(rl)
            self.g.append(vl)
        self.msg = make_label("", 2, HEIGHT - 8, C_ON)
        self.g.append(self.msg)
        self.row_paint()
        self.val_text()
        screen_refresh(display)
        self.last_draw = 0.0

    def row_paint(self):
        for i in range(len(ROWS)):
            on = i == self.sel
            self.row_labels[i].color = C_ACCENT if on else C_TEXT
            self.row_labels[i].text = ("> " if on else "  ") + ROWS[i]

    def val_text(self):
        self.val_labels[0].text = WAVEFORMS[self.wf][0]
        self.val_labels[1].text = "OCT%d" % self.octave
        self.val_labels[2].text = "%d%%" % int(self.vol * 100)
        self.val_labels[3].text = "on" if self.scan else "off"
        self.val_labels[4].text = "on" if self.chorus else "off"
        self.val_labels[5].text = CHORD_NAMES[self.chord]

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        changed = False
        if "W" in edges:
            self.sel = (self.sel - 1) % len(ROWS)
            changed = True
        if "S" in edges:
            self.sel = (self.sel + 1) % len(ROWS)
            changed = True
        if "A" in edges or "D" in edges:
            d = 1 if "D" in edges else -1
            if self.sel == 0:
                self.wf = (self.wf + d) % len(WAVEFORMS)
            elif self.sel == 1:
                self.octave = max(1, min(7, self.octave + d))
            elif self.sel == 2:
                self.vol = max(0.0, min(1.0, round(self.vol + d * 0.05, 2)))
            elif self.sel == 3:
                self.scan = not self.scan
            elif self.sel == 4:
                self.chorus = not self.chorus
            else:
                self.chord = (self.chord + d) % len(CHORD_NAMES)
            changed = True
        if "I" in edges:
            self.settings["waveform"] = self.wf
            self.settings["octave"] = self.octave
            self.settings["volume"] = self.vol
            self.settings["scanlines"] = 1 if self.scan else 0
            self.settings["chorus"] = 1 if self.chorus else 0
            self.settings["chord"] = self.chord
            self.save()
            try:
                import apps._common as _ac

                _ac.SCANLINES = self.scan
            except Exception:
                pass
            self.msg.text = "saved!"
            self.msg.color = C_ON
            if self.ctx.get("mixer") is not None:
                self.ctx["mixer"].voice[0].level = self.vol
                self.ctx["mixer"].voice[1].level = self.vol
            if self.audio_start is not None and self.ctx.get("synth") is not None:
                import synthio

                self.audio_start()
                n = synthio.Note(frequency=880.0, amplitude=0.4, envelope=synthio.Envelope(attack_time=0.01, decay_time=0.2, sustain_level=0.6, release_time=0.2))
                self.ctx["synth"].press(n)
                time.sleep(0.15)
                self.ctx["synth"].release(n)
                if self.audio_stop is not None:
                    self.audio_stop()
            changed = True
        if changed:
            self.row_paint()
            self.val_text()
            if "I" not in edges:
                self.msg.text = ""
        if changed or t - self.last_draw > 0.2:
            self.last_draw = t
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("settings ended")


def run(ctx):
    try:
        a = App(ctx)
    except Exception:
        print_exc_safe()
        print("app init failed")
        return
    errs = 0
    while True:
        try:
            if a.frame():
                break
            errs = 0
        except Exception:
            print_exc_safe()
            errs += 1
            if errs > 50:
                print("too many errors, exiting app")
                break
            time.sleep(0.05)
        time.sleep(0.002)
    try:
        a.cleanup()
    except Exception:
        print_exc_safe()
    gc.collect()
