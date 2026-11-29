import time

from apps._common import (
    C_ACCENT,
    C_DIM,
    C_ON,
    C_SEL,
    C_TEXT,
    HEIGHT,
    Pad,
    WAVEFORMS,
    make_label,
    make_screen,
    screen_refresh,
)

TITLE = "Settings"
DESC = "W/S Reihe, A/D wert, I speichern, L halten Ende"

ROWS = ["Waveform", "Oktave", "Volume"]


def run(ctx):
    display = ctx["display"]
    if display is None:
        return
    pad = Pad(ctx["buttons"])
    settings = ctx["settings"]
    save = ctx["save_settings"]
    audio_start = ctx.get("audio_start")
    audio_stop = ctx.get("audio_stop")

    wf = int(settings.get("waveform", 0)) % len(WAVEFORMS)
    octave = int(settings.get("octave", 4))
    vol = float(settings.get("volume", 0.8))
    sel = 0

    g, bmp, pal = make_screen(display, 8)
    g.append(make_label("SETTINGS", 2, 12, C_ACCENT))
    row_labels = []
    val_labels = []
    for i, name in enumerate(ROWS):
        y = 34 + i * 22
        row_labels.append(make_label(name, 4, y, C_TEXT))
        val_labels.append(make_label("", 100, y, C_ACCENT))
        g.append(row_labels[-1])
        g.append(val_labels[-1])
    msg = make_label("", 2, HEIGHT - 8, C_ON)
    g.append(msg)

    def row_paint():
        for i in range(len(ROWS)):
            on = i == sel
            row_labels[i].color = C_ACCENT if on else C_TEXT
            row_labels[i].text = ("> " if on else "  ") + ROWS[i]

    def val_text():
        val_labels[0].text = WAVEFORMS[wf][0]
        val_labels[1].text = "OCT%d" % octave
        val_labels[2].text = "%d%%" % int(vol * 100)

    row_paint()
    val_text()
    screen_refresh(display)
    last_draw = 0.0
    while True:
        now, edges, t, exit_req = pad.poll()
        if exit_req:
            break
        changed = False
        if "W" in edges:
            sel = (sel - 1) % len(ROWS)
            changed = True
        if "S" in edges:
            sel = (sel + 1) % len(ROWS)
            changed = True
        if "A" in edges or "D" in edges:
            d = 1 if "D" in edges else -1
            if sel == 0:
                wf = (wf + d) % len(WAVEFORMS)
            elif sel == 1:
                octave = max(1, min(7, octave + d))
            else:
                vol = max(0.0, min(1.0, round(vol + d * 0.05, 2)))
            changed = True
        if "I" in edges:
            settings["waveform"] = wf
            settings["octave"] = octave
            settings["volume"] = vol
            save()
            msg.text = "gespeichert!"
            msg.color = C_ON
            if ctx.get("mixer") is not None:
                ctx["mixer"].voice[0].level = vol
                ctx["mixer"].voice[1].level = vol
            if audio_start is not None and ctx.get("synth") is not None:
                import synthio

                audio_start()
                n = synthio.Note(frequency=880.0, amplitude=0.4, envelope=synthio.Envelope(attack_time=0.01, decay_time=0.2, sustain_level=0.6, release_time=0.2))
                ctx["synth"].press(n)
                time.sleep(0.15)
                ctx["synth"].release(n)
                if audio_stop is not None:
                    audio_stop()
            changed = True
        if changed:
            row_paint()
            val_text()
            if "I" not in edges:
                msg.text = ""
        if changed or t - last_draw > 0.2:
            last_draw = t
            screen_refresh(display)
        time.sleep(0.002)
    print("settings beendet")
