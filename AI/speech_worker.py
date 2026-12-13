"""Generate a mono WAV with the packaged eSpeak NG library in an isolated process."""
import ctypes as ct
import os
from pathlib import Path
import sys
import wave

from espeakng_loader import get_data_path, get_library_path


def main():
    lib = ct.CDLL(get_library_path())
    callback_type = ct.CFUNCTYPE(ct.c_int, ct.POINTER(ct.c_short), ct.c_int, ct.c_void_p)
    lib.espeak_Initialize.argtypes = [ct.c_int, ct.c_int, ct.c_char_p, ct.c_int]
    lib.espeak_SetSynthCallback.argtypes = [callback_type]
    lib.espeak_SetVoiceByName.argtypes = [ct.c_char_p]
    lib.espeak_SetParameter.argtypes = [ct.c_int, ct.c_int, ct.c_int]
    lib.espeak_Synth.argtypes = [
        ct.c_char_p, ct.c_size_t, ct.c_uint, ct.c_int, ct.c_uint, ct.c_uint,
        ct.POINTER(ct.c_uint), ct.c_void_p,
    ]
    # AUDIO_OUTPUT_SYNCHRONOUS delivers every sample before espeak_Synth returns.
    rate = lib.espeak_Initialize(2, 0, os.fsencode(Path(get_data_path()).parent), 0)
    lang = os.environ.get("NVIP_SPEECH_LANG", "en").encode("ascii", "ignore") or b"en"
    if rate <= 0 or lib.espeak_SetVoiceByName(lang) != 0:
        raise RuntimeError(f"Speech data could not be loaded for language {lang!r}")
    try:
        wpm = max(105, min(230, int(os.environ.get("NVIP_SPEECH_WPM", "162"))))
    except ValueError:
        wpm = 162
    lib.espeak_SetParameter(1, wpm, 0)  # espeakRATE = 1
    samples = bytearray()

    @callback_type
    def collect(buffer, count, events):
        if buffer and count:
            samples.extend(ct.string_at(buffer, count * ct.sizeof(ct.c_short)))
        return 0

    lib.espeak_SetSynthCallback(collect)
    message = sys.stdin.buffer.read().rstrip(b"\0") + b"\0"
    if lib.espeak_Synth(message, len(message), 0, 1, 0, 1, None, None) != 0 or not samples:
        raise RuntimeError("No speech samples produced")
    with wave.open(sys.stdout.buffer, "wb") as output:
        output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        output.writeframes(samples)


if __name__ == "__main__":
    main()
