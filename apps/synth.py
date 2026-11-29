import time

import audiocore
import displayio
import synthio

from apps._common import (
    C_ACCENT,
    C_BG,
    C_DIM,
    C_KEY_B,
    C_KEY_B_HIT,
    C_KEY_W,
    C_KEY_W_HIT,
    C_ON,
    C_PANEL,
    C_TEXT,
    C_WAVE,
    HEIGHT,
    NOTE_NAMES,
    SCALE,
    WAVEFORMS,
    WHITE_NAMES,
    WIDTH,
    list_songs,
    make_label,
    make_tilegrid,
    mtof,
    wf_sample,
)

LEFT_BUTTONS = ["W", "A", "S", "D"]
RIGHT_BUTTONS = ["I", "J", "K"]

TITLE = "Synth"
DESC = "12 Tasten: links+rechts komb., L kurz EDIT, L 1s Ende"
SC_W, SC_H = 156, 30
SC_X, SC_Y = 2, 38
KEY_Y = 86
KEY_H = 42
WHITE_W = 10
KEY_X0 = 5


def run(ctx):
    display = ctx["display"]
    buttons = ctx["buttons"]
    synth = ctx["synth"]
    mixer = ctx["mixer"]
    settings = ctx["settings"]
    save_settings = ctx["save_settings"]
    ensure_sd = ctx.get("ensure_sd")
    songs_dir = ensure_sd() if ensure_sd is not None else ctx["songs_dir"]
    audio_start = ctx.get("audio_start")
    audio_stop = ctx.get("audio_stop")

    if display is None:
        print("synth: kein Display")
        return

    wf_idx = int(settings.get("waveform", 0)) % len(WAVEFORMS)
    octave = int(settings.get("octave", 4))
    volume = float(settings.get("volume", 0.8))

    g = displayio.Group()
    display.root_group = g

    bg_pal = displayio.Palette(1)
    bg_pal[0] = C_BG
    bg_bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
    bg_bmp.fill(0)
    g.append(make_tilegrid(bg_bmp, bg_pal))

    head_pal = displayio.Palette(1)
    head_pal[0] = C_PANEL
    head_bmp = displayio.Bitmap(WIDTH, 15, 1)
    head_bmp.fill(0)
    g.append(make_tilegrid(head_bmp, head_pal, x=0, y=0))

    g.append(make_label("SYNTH", 2, 9, C_ACCENT))
    status_label = make_label("", 68, 9, C_DIM)
    g.append(status_label)
    info_label = make_label("", 2, 24, C_TEXT)
    g.append(info_label)
    notes_label = make_label("", 2, 76, C_DIM)
    g.append(notes_label)

    scope_bmp = displayio.Bitmap(SC_W, SC_H, 2)
    scope_pal = displayio.Palette(2)
    scope_pal[0] = C_PANEL
    scope_pal[1] = C_WAVE
    g.append(make_tilegrid(scope_bmp, scope_pal, x=SC_X, y=SC_Y))

    key_sprites = {}

    def base_midi():
        return 12 * (octave + 1)

    def build_piano(base):
        for entry in key_sprites.values():
            try:
                g.remove(entry[0])
            except Exception:
                pass
        key_sprites.clear()
        whites = []
        blacks = []
        wi = 0
        for m in range(base, base + 25):
            if NOTE_NAMES[m % 12] in WHITE_NAMES:
                pal = displayio.Palette(1)
                pal[0] = C_KEY_W
                bmp = displayio.Bitmap(WHITE_W, KEY_H, 1)
                bmp.fill(0)
                tg = make_tilegrid(bmp, pal, x=KEY_X0 + wi * WHITE_W, y=KEY_Y)
                whites.append(tg)
                key_sprites[m] = [tg, pal, C_KEY_W, C_KEY_W_HIT]
                wi += 1
            else:
                pal = displayio.Palette(1)
                pal[0] = C_KEY_B
                bmp = displayio.Bitmap(6, 24, 1)
                bmp.fill(0)
                tg = make_tilegrid(bmp, pal, x=KEY_X0 + wi * WHITE_W - 3, y=KEY_Y)
                blacks.append(tg)
                key_sprites[m] = [tg, pal, C_KEY_B, C_KEY_B_HIT]
        for tg in whites + blacks:
            g.append(tg)

    def highlight(midi, on):
        entry = key_sprites.get(midi)
        if entry is not None:
            entry[1][0] = entry[3] if on else entry[2]

    def make_envelope():
        return synthio.Envelope(attack_time=0.01, decay_time=0.12, sustain_level=0.65, release_time=0.35)

    active = {}
    btn_note = {}
    mode_play = True
    songs = list_songs(songs_dir)
    song_idx = 0
    song_wave = None
    song_name = ""

    def refresh_info():
        mode_txt = "PLAY" if mode_play else "EDIT"
        song_txt = (" " + song_name) if song_name else ""
        info_label.text = ("%s OCT%d %s%s" % (WAVEFORMS[wf_idx][0], octave, mode_txt, song_txt))[:26]

    def refresh_status():
        src = "SD" if songs_dir.startswith("/sd") else "FLASH"
        song_txt = songs[song_idx] if songs and not song_name else (song_name or "-")
        status_label.text = ("%s %d/%d %s" % (src, song_idx + 1 if songs else 0, len(songs), song_txt))[:20]

    def refresh_notes():
        notes_label.text = " ".join(
            "%s%d" % (NOTE_NAMES[m % 12], m // 12 - 1) for m in sorted(active)
        )[:24]

    def draw_scope(phase):
        mid = SC_H // 2
        for x in range(SC_W):
            v = wf_sample(wf_idx, x / SC_W * 2.0 + phase)
            y = mid - int(v * (mid - 2))
            for yy in range(SC_H):
                scope_bmp[x, yy] = 1 if yy == y else 0

    def note_on(midi, vel=100, source=None):
        midi = int(midi) % 128
        if midi in active:
            note_off(midi)
        if synth is None:
            highlight(midi, True)
            return
        if audio_start is not None:
            audio_start()
        amp = max(0.05, vel / 127.0) * 0.6
        notes = []
        for detune in (0.0, 0.004):
            n = synthio.Note(
                frequency=mtof(midi) * (2.0 ** (detune / 12.0)),
                envelope=make_envelope(),
                waveform=WAVEFORMS[wf_idx][1],
                amplitude=amp,
            )
            synth.press(n)
            notes.append(n)
        active[midi] = notes
        if source is not None:
            btn_note[midi] = source
        highlight(midi, True)

    def note_off(midi):
        midi = int(midi) % 128
        notes = active.pop(midi, None)
        if notes is not None and synth is not None:
            for n in notes:
                synth.release(n)
        btn_note.pop(midi, None)
        highlight(midi, False)

    def play_song(name):
        nonlocal song_wave, song_name
        stop_song()
        if mixer is None:
            song_name = name
            return
        if audio_start is not None:
            audio_start()
        song_wave = audiocore.WaveFile(open(songs_dir + "/" + name, "rb"))
        mixer.voice[1].play(song_wave)
        song_name = name

    def stop_song():
        nonlocal song_wave, song_name
        try:
            mixer.voice[1].stop()
        except Exception:
            pass
        song_wave = None
        song_name = ""

    def save():
        settings["waveform"] = wf_idx
        settings["octave"] = octave
        settings["volume"] = volume
        save_settings()

    build_piano(base_midi())
    refresh_info()
    refresh_status()
    try:
        display.refresh()
    except Exception:
        pass

    pressed_prev = set()
    last_edge = {}
    l_down = -1.0
    phase = 0.0
    last_scope = 0.0
    last_status = 0.0
    running = True

    while running:
        now_pressed = {n for n, d in buttons.items() if not d.value}
        t = time.monotonic()
        edges = set()
        for n in now_pressed - pressed_prev:
            if t - last_edge.get(n, -1) > 0.04:
                edges.add(n)
                last_edge[n] = t
        if "L" in edges:
            l_down = t
        if "L" not in now_pressed and l_down >= 0.0:
            if t - l_down >= 1.0:
                running = False
            else:
                mode_play = not mode_play
                refresh_info()
            l_down = -1.0
        pressed_prev = now_pressed

        if running:
            if mode_play:
                base = base_midi()
                want = {}
                for ri, rb in enumerate(RIGHT_BUTTONS):
                    if rb in now_pressed:
                        want[base + ri] = rb
                for li, lb in enumerate(LEFT_BUTTONS):
                    if lb in now_pressed:
                        combo = any(rb in now_pressed for rb in RIGHT_BUTTONS)
                        if combo:
                            for ri, rb in enumerate(RIGHT_BUTTONS):
                                if rb in now_pressed:
                                    want[base + li * 3 + ri] = lb + "+" + rb
                        else:
                            want[base + 4 + li] = lb
                for midi, src in want.items():
                    if midi not in active:
                        note_on(midi, 110, source=src)
                    else:
                        btn_note[midi] = src
                for midi in list(active):
                    if midi not in want and btn_note.get(midi) is not None:
                        note_off(midi)
            else:
                if "W" in edges:
                    octave = max(1, octave - 1)
                    build_piano(base_midi())
                    save()
                if "S" in edges:
                    octave = min(7, octave + 1)
                    build_piano(base_midi())
                    save()
                if "A" in edges:
                    wf_idx = (wf_idx - 1) % len(WAVEFORMS)
                    save()
                if "D" in edges:
                    wf_idx = (wf_idx + 1) % len(WAVEFORMS)
                    save()
                if songs:
                    if "I" in edges:
                        song_idx = (song_idx - 1) % len(songs)
                    if "J" in edges:
                        song_idx = (song_idx + 1) % len(songs)
                    if "K" in edges:
                        if song_name:
                            stop_song()
                        else:
                            play_song(songs[song_idx])
                refresh_info()
                refresh_status()

        if audio_stop is not None and not active and not song_name:
            audio_stop()
        if t - last_status > 0.5:
            refresh_status()
            last_status = t
        if t - last_scope > 0.12:
            draw_scope(phase)
            phase += 0.07
            last_scope = t
            try:
                display.refresh()
            except Exception:
                pass
        refresh_notes()
        time.sleep(0.002)

    for m in list(active):
        note_off(m)
    stop_song()
    if audio_stop is not None:
        audio_stop()
    print("synth beendet")
