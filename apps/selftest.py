import os
import time

import synthio

from apps._common import (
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

TITLE = "Selftest"
DESC = "prueft Display/Tasten/Audio/SD, I = Piep, L halten = Ende"


def run(ctx):
    display = ctx["display"]
    if display is None:
        print("selftest: kein Display")
        return
    pad = Pad(ctx["buttons"])
    g, bmp, pal = make_screen(display, 8)
    title = make_label("SELFTEST", 2, 12, C_ACCENT)
    rows = []
    for i in range(6):
        rows.append(make_label("", 2, 30 + i * 13, C_TEXT))
    summary = make_label("", 2, HEIGHT - 8, C_ON)
    g.append(title)
    for r in rows:
        g.append(r)
    g.append(summary)

    audio_start = ctx.get("audio_start")
    audio_stop = ctx.get("audio_stop")

    def do_checks(beep):
        results = []
        results.append(("Display", display is not None))
        results.append(("Tasten x8", len(ctx.get("buttons", {})) == 8))
        synth = ctx.get("synth")
        mixer = ctx.get("mixer")
        results.append(("Synth/Mixer", synth is not None and mixer is not None))
        ensure_sd = ctx.get("ensure_sd")
        sd = ensure_sd() if ensure_sd is not None else ctx.get("songs_dir", "")
        results.append(("SD-Karte" if sd.startswith("/sd") else "Flash", True))
        try:
            os.listdir(sd)
            results.append(("SongsDir", True))
        except Exception:
            results.append(("SongsDir", False))
        ok_audio = False
        if beep and synth is not None and audio_start is not None:
            try:
                audio_start()
                n = synthio.Note(
                    frequency=mtof(81),
                    envelope=synthio.Envelope(attack_time=0.01, decay_time=0.2, sustain_level=0.6, release_time=0.2),
                    waveform=None,
                    amplitude=0.5,
                )
                synth.press(n)
                time.sleep(0.25)
                synth.release(n)
                if audio_stop is not None:
                    audio_stop()
                ok_audio = True
            except Exception as e:
                print("beep Fehler:", repr(e))
        results.append(("Audio-Piep", ok_audio if beep else None))
        return results

    last_draw = 0.0
    results = do_checks(False)
    while True:
        now, edges, t, exit_req = pad.poll()
        if exit_req:
            break
        if "I" in edges:
            results = do_checks(True)
        if t - last_draw > 0.1:
            last_draw = t
            bmp.fill(0)
            fails = 0
            for i, (name, ok) in enumerate(results):
                if i >= len(rows):
                    break
                if ok is None:
                    rows[i].text = "%-10s --" % name
                    rows[i].color = C_DIM
                elif ok:
                    rows[i].text = "%-10s OK" % name
                    rows[i].color = C_ON
                else:
                    rows[i].text = "%-10s FAIL" % name
                    rows[i].color = C_BAD
                    fails += 1
            summary.text = "ALLES OK" if fails == 0 else "%d FEHLER - siehe REPL" % fails
            summary.color = C_ON if fails == 0 else C_BAD
            screen_refresh(display)
        time.sleep(0.002)
    print("selftest beendet")
