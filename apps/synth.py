import gc
import time
import traceback

import audiocore
import displayio
import synthio

from apps._common import (
    print_exc_safe,
    C_ACCENT,
    C_BG,
    C_DIM,
    C_KEY_B,
    C_KEY_B_HIT,
    C_KEY_W,
    C_KEY_W_HIT,
    C_PANEL,
    C_TEXT,
    C_WAVE,
    HEIGHT,
    NOTE_NAMES,
    WAVEFORMS,
    WHITE_NAMES,
    WIDTH,
    list_songs,
    make_label,
    make_tilegrid,
    mtof,
    screen_refresh,
    wf_sample,
)
from apps._common import CHORD_INTERVALS, CHORD_NAMES

LEFT_BUTTONS = ["W", "A", "S", "D"]   # left: C C# D D#
RIGHT_BUTTONS = ["I", "J", "K"]       # I: +4 (E F F# G)  K: +8 (G# A A# H)  J: chords

TITLE = "Synth"
DESC = "WASD: C C# D D# | I:+4 | K:+8 | J: chord | tap L=EDIT (OCT/WAVE/CHORD/VOL), hold L=exit"
SC_W, SC_H = 156, 30
SC_X, SC_Y = 2, 38
KEY_Y = 86
KEY_H = 42
WHITE_W = 10
KEY_X0 = 5


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        display = ctx["display"]
        self.display = display
        self.buttons = ctx["buttons"]
        self.synth = ctx["synth"]
        self.mixer = ctx["mixer"]
        self.settings = ctx["settings"]
        self.save_settings = ctx["save_settings"]
        ensure_sd = ctx.get("ensure_sd")
        self.songs_dir = ensure_sd() if ensure_sd is not None else ctx["songs_dir"]
        self.audio_start = ctx.get("audio_start")
        self.audio_stop = ctx.get("audio_stop")
        self.wf_idx = int(self.settings.get("waveform", 0)) % len(WAVEFORMS)
        self.octave = int(self.settings.get("octave", 4))
        self.volume = float(self.settings.get("volume", 0.8))
        self.chorus = bool(self.settings.get("chorus", 1))
        self.chord_idx = int(self.settings.get("chord", 0)) % len(CHORD_INTERVALS)
        self.chord_iv = CHORD_INTERVALS[self.chord_idx]
        self.edit_sel = 0
        self.g = displayio.Group()
        display.root_group = self.g
        bg_pal = displayio.Palette(1)
        bg_pal[0] = C_BG
        bg_bmp = displayio.Bitmap(WIDTH, HEIGHT, 1)
        bg_bmp.fill(0)
        self.g.append(make_tilegrid(bg_bmp, bg_pal))
        head_pal = displayio.Palette(1)
        head_pal[0] = C_PANEL
        head_bmp = displayio.Bitmap(WIDTH, 15, 1)
        head_bmp.fill(0)
        self.g.append(make_tilegrid(head_bmp, head_pal, x=0, y=0))
        self.g.append(make_label("SYNTH", 2, 9, C_ACCENT))
        self.status_label = make_label("", 68, 9, C_DIM)
        self.g.append(self.status_label)
        self.info_label = make_label("", 2, 24, C_TEXT)
        self.g.append(self.info_label)
        self.notes_label = make_label("", 2, 76, C_DIM)
        self.g.append(self.notes_label)
        self.scope_bmp = displayio.Bitmap(SC_W, SC_H, 2)
        scope_pal = displayio.Palette(2)
        scope_pal[0] = C_PANEL
        scope_pal[1] = C_WAVE
        self.g.append(make_tilegrid(self.scope_bmp, scope_pal, x=SC_X, y=SC_Y))
        self.key_sprites = {}
        self.active = {}
        self.btn_note = {}
        self.mode_play = True
        self.songs = list_songs(self.songs_dir)
        self.song_idx = 0
        self.song_wave = None
        self.song_name = ""
        self.pressed_prev = set()
        self.last_edge = {}
        self.l_down = -1.0
        self.phase = 0.0
        self.last_scope = 0.0
        self.last_status = 0.0
        self.build_piano(self.base_midi())
        self.refresh_info()
        self.refresh_status()
        screen_refresh(display)

    def base_midi(self):
        return 12 * (self.octave + 1)

    def build_piano(self, base):
        for entry in self.key_sprites.values():
            try:
                self.g.remove(entry[0])
            except Exception:
                pass
        self.key_sprites.clear()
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
                self.key_sprites[m] = [tg, pal, C_KEY_W, C_KEY_W_HIT]
                wi += 1
            else:
                pal = displayio.Palette(1)
                pal[0] = C_KEY_B
                bmp = displayio.Bitmap(6, 24, 1)
                bmp.fill(0)
                tg = make_tilegrid(bmp, pal, x=KEY_X0 + wi * WHITE_W - 3, y=KEY_Y)
                blacks.append(tg)
                self.key_sprites[m] = [tg, pal, C_KEY_B, C_KEY_B_HIT]
        for tg in whites + blacks:
            self.g.append(tg)

    def highlight(self, midi, on):
        entry = self.key_sprites.get(midi)
        if entry is not None:
            entry[1][0] = entry[3] if on else entry[2]

    def make_envelope(self):
        return synthio.Envelope(attack_time=0.01, decay_time=0.12, sustain_level=0.65, release_time=0.35)

    def refresh_info(self):
        song_txt = (" " + self.song_name) if self.song_name else ""
        if self.mode_play:
            txt = "%s OCT%d PLAY %s" % (WAVEFORMS[self.wf_idx][0], self.octave, CHORD_NAMES[self.chord_idx])
        else:
            rows = ("OCT", "WAVE", "CHORD", "VOL")
            vals = ("%d" % self.octave, WAVEFORMS[self.wf_idx][0], CHORD_NAMES[self.chord_idx], "%d%%" % int(self.volume * 100))
            txt = "EDIT %s=%s" % (rows[self.edit_sel], vals[self.edit_sel])
        self.info_label.text = (txt + song_txt)[:26]

    def refresh_status(self):
        src = "SD" if self.songs_dir.startswith("/sd") else "FLASH"
        song_txt = self.songs[self.song_idx] if self.songs and not self.song_name else (self.song_name or "-")
        self.status_label.text = ("%s %d/%d %s" % (src, self.song_idx + 1 if self.songs else 0, len(self.songs), song_txt))[:14]

    def refresh_notes(self):
        self.notes_label.text = " ".join(
            "%s%d" % (NOTE_NAMES[m % 12], m // 12 - 1) for m in sorted(self.active)
        )[:24]

    def draw_scope(self, phase):
        mid = SC_H // 2
        for x in range(SC_W):
            v = wf_sample(self.wf_idx, x / SC_W * 2.0 + phase)
            y = mid - int(v * (mid - 2))
            for yy in range(SC_H):
                self.scope_bmp[x, yy] = 1 if yy == y else 0

    def note_on(self, midi, vel=100, source=None):
        midi = int(midi) % 128
        if midi in self.active:
            self.note_off(midi)
        notes = []
        if self.synth is not None:
            try:
                if self.audio_start is not None:
                    self.audio_start()
                amp = max(0.05, vel / 127.0) * 0.6 * self.volume
                detunes = (0.0, 0.004) if self.chorus else (0.0,)
                for detune in detunes:
                    n = synthio.Note(
                        frequency=mtof(midi) * (2.0 ** (detune / 12.0)),
                        envelope=self.make_envelope(),
                        waveform=WAVEFORMS[self.wf_idx][1],
                        amplitude=amp,
                    )
                    self.synth.press(n)
                    notes.append(n)
            except Exception:
                print_exc_safe()
                print("note_on error at midi", midi)
        self.active[midi] = notes
        if source is not None:
            self.btn_note[midi] = source
        self.highlight(midi, True)

    def note_off(self, midi):
        midi = int(midi) % 128
        notes = self.active.pop(midi, None)
        if notes is not None and self.synth is not None:
            for n in notes:
                self.synth.release(n)
        self.btn_note.pop(midi, None)
        self.highlight(midi, False)

    def play_song(self, name):
        self.stop_song()
        if self.mixer is None:
            self.song_name = name
            return
        try:
            if self.audio_start is not None:
                self.audio_start()
            self.song_wave = audiocore.WaveFile(open(self.songs_dir + "/" + name, "rb"))
            self.mixer.voice[1].play(self.song_wave)
            self.song_name = name
        except Exception as e:
            print("play_song error:", repr(e))
            self.song_wave = None
            self.song_name = ""

    def stop_song(self):
        try:
            self.mixer.voice[1].stop()
        except Exception:
            pass
        self.song_wave = None
        self.song_name = ""

    def save(self):
        self.settings["waveform"] = self.wf_idx
        self.settings["octave"] = self.octave
        self.settings["volume"] = self.volume
        self.save_settings()

    def frame(self):
        now_pressed = {n for n, d in self.buttons.items() if not d.value}
        t = time.monotonic()
        edges = set()
        for n in now_pressed - self.pressed_prev:
            if t - self.last_edge.get(n, -1) > 0.04:
                edges.add(n)
                self.last_edge[n] = t
        if "L" in edges:
            self.l_down = t
        if self.l_down >= 0.0 and t - self.l_down >= 1.0:
            return True
        if "L" not in now_pressed and self.l_down >= 0.0:
            self.mode_play = not self.mode_play
            self.refresh_info()
            self.l_down = -1.0
        self.pressed_prev = now_pressed
        if self.mode_play:
            base = self.base_midi()
            want = {}
            left = [b for b in LEFT_BUTTONS if b in now_pressed]
            if left:
                shift = 4 if "I" in now_pressed else (8 if "K" in now_pressed else 0)
                if "J" in now_pressed:
                    # J + Taste = Akkord auf dem Grundton (root + shift), Typ aus Settings
                    for i, b in enumerate(LEFT_BUTTONS):
                        if b in left:
                            root = base + shift + i
                            for iv in self.chord_iv:
                                midi = root + iv
                                if 0 <= midi < 128:
                                    want[midi] = b + "+J"
                else:
                    for i, b in enumerate(LEFT_BUTTONS):
                        if b in left:
                            midi = base + shift + i
                            if 0 <= midi < 128:
                                want[midi] = b
            for midi, src in want.items():
                if midi not in self.active:
                    self.note_on(midi, 110, source=src)
                else:
                    self.btn_note[midi] = src
            for midi in list(self.active):
                if midi not in want and self.btn_note.get(midi) is not None:
                    self.note_off(midi)
        else:
            # EDIT: alle Synth-Einstellungen hier (nicht in Settings-App)
            if "W" in edges:
                self.edit_sel = (self.edit_sel - 1) % 4
            if "S" in edges:
                self.edit_sel = (self.edit_sel + 1) % 4
            if "A" in edges or "D" in edges:
                d = 1 if "D" in edges else -1
                if self.edit_sel == 0:
                    self.octave = max(1, min(7, self.octave + d))
                    self.build_piano(self.base_midi())
                elif self.edit_sel == 1:
                    self.wf_idx = (self.wf_idx + d) % len(WAVEFORMS)
                elif self.edit_sel == 2:
                    self.chord_idx = (self.chord_idx + d) % len(CHORD_INTERVALS)
                    self.chord_iv = CHORD_INTERVALS[self.chord_idx]
                else:
                    self.volume = max(0.0, min(1.0, round(self.volume + d * 0.05, 2)))
                    if self.mixer is not None:
                        self.mixer.voice[0].level = self.volume
                self.save()
            if self.songs:
                if "I" in edges:
                    self.song_idx = (self.song_idx - 1) % len(self.songs)
                if "J" in edges:
                    self.song_idx = (self.song_idx + 1) % len(self.songs)
                if "K" in edges:
                    if self.song_name:
                        self.stop_song()
                    else:
                        self.play_song(self.songs[self.song_idx])
            self.refresh_info()
            self.refresh_status()
        # audio laeuft durchgehend (kein audio_stop nach jeder Note -> kein Knallen)
        if t - self.last_status > 0.5:
            self.refresh_status()
            self.last_status = t
        if t - self.last_scope > 0.12:
            self.draw_scope(self.phase)
            self.phase += 0.07
            self.last_scope = t
            screen_refresh(self.display)
        self.refresh_notes()
        return False

    def cleanup(self):
        for m in list(self.active):
            self.note_off(m)
        self.stop_song()
        if self.audio_stop is not None:
            self.audio_stop()
        print("synth ended")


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
