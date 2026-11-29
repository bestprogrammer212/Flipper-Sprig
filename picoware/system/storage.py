import os

from .display import PIN_SD_CS

# SD aus: SD-Karte haengt an SPI0 (geteilt mit dem TFT) - ohne gesteckte Karte
# blockiert der sdcardio-Probe den Bus und der Display-Refresh haengt (schwarzer Screen).
# Zum Aktivieren: True setzen UND Karte stecken. Songs dann aus /sd/songs.
SD_ENABLED = False

settings = {"waveform": 0, "octave": 4, "volume": 0.8}
SONGS_DIR = "songs"
sd_done = False
spi = None


def set_spi(s):
    global spi
    spi = s


def load_settings():
    try:
        import json

        with open("settings.json") as f:
            settings.update(json.load(f))
    except Exception:
        pass


def save_settings():
    try:
        import json

        with open("settings.json", "w") as f:
            json.dump(settings, f)
    except Exception:
        pass


def init_storage():
    global SONGS_DIR, sd_done
    if sd_done:
        return SONGS_DIR
    if not SD_ENABLED or spi is None:
        sd_done = True
        return SONGS_DIR
    try:
        import sdcardio
        import storage as storage_mod

        sd = sdcardio.SDCard(spi, PIN_SD_CS)
        vfs = storage_mod.VfsFat(sd)
        storage_mod.mount(vfs, "/sd")
        SONGS_DIR = "/sd/songs"
        sd_done = True
        print("SD gemountet:", SONGS_DIR)
    except Exception as e:
        print("SD nicht erkannt, nutze internen Flash:", e)
    try:
        os.mkdir(SONGS_DIR)
    except Exception:
        pass
    return SONGS_DIR


def ensure_sd():
    return init_storage()
