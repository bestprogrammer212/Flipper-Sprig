import traceback

import audiobusio
import audiomixer
import synthio

from .display import PIN_I2S_BCK, PIN_I2S_DATA, PIN_I2S_WS

SAMPLE_RATE = 22050

synth = None
mixer = None
audio = None
audio_playing = False


def init_audio(settings=None):
    global synth, mixer
    synth_cls = getattr(synthio, "Synthesizer", None) or getattr(synthio, "Synth", None)
    if synth_cls is None:
        raise AttributeError("synthio hat weder Synthesizer noch Synth")
    synth = synth_cls(sample_rate=SAMPLE_RATE, channel_count=1)
    mixer = audiomixer.Mixer(sample_rate=SAMPLE_RATE, channel_count=1, buffer_size=8192)
    mixer.voice[0].play(synth)
    vol = float((settings or {}).get("volume", 0.8))
    mixer.voice[0].level = vol
    mixer.voice[1].level = vol


def set_volume(vol):
    global mixer
    if mixer is None:
        return
    try:
        mixer.voice[0].level = float(vol)
        mixer.voice[1].level = float(vol)
    except Exception:
        pass


def audio_start():
    global audio, audio_playing
    if audio_playing or mixer is None:
        return
    try:
        if audio is None:
            audio = audiobusio.I2SOut(bit_clock=PIN_I2S_BCK, word_select=PIN_I2S_WS, data=PIN_I2S_DATA)
        audio.play(mixer)
        audio_playing = True
        print("audio gestartet")
    except Exception:
        traceback.print_exc()


def audio_stop():
    global audio_playing
    if not audio_playing or audio is None:
        return
    try:
        audio.pause()
    except Exception:
        pass
    audio_playing = False
    print("audio pausiert")
