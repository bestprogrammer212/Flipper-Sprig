import gc
import os
import time
import traceback

import synthio

from apps._common import (
    print_exc_safe,
    C_ACCENT,
    C_BAD,
    C_DIM,
    C_ON,
    C_TEXT,
    HEIGHT,
    Pad,
    make_label,
    make_screen,
    mtof,
    screen_refresh,
)

TITLE = "Self test"
DESC = "display/buttons/audio check, I = beep, hold L = exit"


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.pad = Pad(ctx["buttons"])
        self.g, self.bmp, self.pal = make_screen(display, 4)
        self.g.append(make_label("SELFTEST", 2, 12, C_ACCENT))
        self.rows = []
        for i in range(6):
            r = make_label("", 2, 30 + i * 13, C_TEXT)
            self.rows.append(r)
            self.g.append(r)
        self.summary = make_label("", 2, HEIGHT - 8, C_ON)
        self.g.append(self.summary)
        self.audio_start = ctx.get("audio_start")
        self.audio_stop = ctx.get("audio_stop")
        self.last_draw = 0.0
        self.results = self.do_checks(False)

    def do_checks(self, beep):
        ctx = self.ctx
        results = []
        results.append(("Display", self.display is not None))
        results.append(("Buttons x8", len(ctx.get("buttons", {})) == 8))
        synth = ctx.get("synth")
        mixer = ctx.get("mixer")
        results.append(("Synth/Mixer", synth is not None and mixer is not None))
        ensure_sd = ctx.get("ensure_sd")
        sd = ensure_sd() if ensure_sd is not None else ctx.get("songs_dir", "")
        results.append(("SD card" if sd.startswith("/sd") else "Flash", True))
        try:
            os.listdir(sd)
            results.append(("SongsDir", True))
        except Exception:
            results.append(("SongsDir", False))
        ok_audio = False
        if beep and synth is not None and self.audio_start is not None:
            try:
                self.audio_start()
                n = synthio.Note(
                    frequency=mtof(81),
                    envelope=synthio.Envelope(attack_time=0.01, decay_time=0.2, sustain_level=0.6, release_time=0.2),
                    waveform=None,
                    amplitude=0.5,
                )
                synth.press(n)
                time.sleep(0.25)
                synth.release(n)
                if self.audio_stop is not None:
                    self.audio_stop()
                ok_audio = True
            except Exception as e:
                print("beep error:", repr(e))
        results.append(("Audio beep", ok_audio if beep else None))
        return results

    def frame(self):
        now, edges, t, exit_req = self.pad.poll()
        if exit_req:
            return True
        if "I" in edges:
            self.results = self.do_checks(True)
        if t - self.last_draw > 0.1:
            self.last_draw = t
            self.bmp.fill(0)
            fails = 0
            for i, (name, ok) in enumerate(self.results):
                if i >= len(self.rows):
                    break
                if ok is None:
                    self.rows[i].text = "%-10s --" % name
                    self.rows[i].color = C_DIM
                elif ok:
                    self.rows[i].text = "%-10s OK" % name
                    self.rows[i].color = C_ON
                else:
                    self.rows[i].text = "%-10s FAIL" % name
                    self.rows[i].color = C_BAD
                    fails += 1
            self.summary.text = "ALLES OK" if fails == 0 else "%d ERRORS - see REPL" % fails
            self.summary.color = C_ON if fails == 0 else C_BAD
            screen_refresh(self.display)
        return False

    def cleanup(self):
        print("selftest ended")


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
