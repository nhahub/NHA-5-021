"""Privacy-preserving local speech synthesis with loudness normalization."""
from io import BytesIO
from importlib.util import find_spec
import os
from pathlib import Path
import sys
from shutil import which
import subprocess
import tempfile
from threading import BoundedSemaphore
import wave

import numpy as np

SPEECH_ROUTE = "/api/research/speak"
SPEECH_SLOT = BoundedSemaphore(1)
MAX_SPEECH_CHARS = 1500
_WINDOWS_SYNTH_TIMEOUT = 15

_WINDOWS_SAPI_SCRIPT = (
    "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; "
    "$text = [Console]::In.ReadToEnd(); "
    "if ([string]::IsNullOrWhiteSpace($text)) { exit 2 }; "
    "$sp = New-Object -ComObject SAPI.SpVoice; "
    "$fs = New-Object -ComObject SAPI.SpFileStream; "
    "$preferred = @('Hazel', 'David', 'Susan', 'Zira'); "
    "$voices = @($sp.GetVoices() | Where-Object { $_.GetDescription() -match 'English' }); "
    "foreach ($hint in $preferred) { "
    "$match = $voices | Where-Object { $_.GetDescription() -match $hint } | Select-Object -First 1; "
    "if ($match) { $sp.Voice = $match; break } }; "
    "$sp.Volume = 100; "
    "$fs.Open($env:NVIP_WAV_OUT, 3); "
    "$sp.AudioOutputStream = $fs; "
    "$sp.Speak($text) | Out-Null; "
    "$fs.Close()"
)


class SpeechUnavailable(RuntimeError):
    """Raised when no local OS speech synthesis engine is available."""


def validate_speech_text(text):
    """Validate and clean companion text submitted for local speech synthesis."""
    if not isinstance(text, str):
        raise ValueError("Speech text must be a string.")
    clean = " ".join(text.split()).strip()
    if not clean:
        raise ValueError("Provide text to synthesize.")
    if len(clean) > MAX_SPEECH_CHARS:
        raise ValueError(f"Speech text exceeds {MAX_SPEECH_CHARS} characters.")
    return clean


def normalize_speech_wav(raw_wav_bytes):
    """Boost active RMS toward -11 dBFS with smooth soft-limiting (no hard clipping)."""
    with wave.open(BytesIO(raw_wav_bytes), "rb") as reader:
        channels = reader.getnchannels()
        sampwidth = reader.getsampwidth()
        framerate = reader.getframerate()
        frames = reader.readframes(reader.getnframes())

    if sampwidth != 2 or not frames:
        return raw_wav_bytes

    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
    active = samples[np.abs(samples) > 0.005]
    if active.size == 0:
        return raw_wav_bytes

    rms = float(np.sqrt(np.mean(active ** 2)))
    if rms <= 1e-6:
        return raw_wav_bytes

    target_rms = 10.0 ** (-11.0 / 20.0)
    gain = min(6.0, max(1.0, target_rms / rms))
    drive = 1.15
    normalized = np.tanh(samples * gain * drive) * 0.94
    pcm16 = np.clip(np.round(normalized * 32767.0), -32768, 32767).astype("<i2")

    out = BytesIO()
    with wave.open(out, "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(2)
        writer.setframerate(framerate)
        writer.writeframes(pcm16.tobytes())
    return out.getvalue()


def _find_powershell():
    return which("powershell") or which("pwsh")


def _find_espeak():
    return which("espeak-ng") or which("espeak")


def is_local_speech_available():
    """Return True if an offline local OS speech synthesis engine can run."""
    if os.name == "nt":
        return _find_powershell() is not None
    return _find_espeak() is not None or find_spec("espeakng_loader") is not None


def _synthesize_windows(clean_text):
    ps_bin = _find_powershell()
    if not ps_bin:
        raise SpeechUnavailable("Local Windows speech runtime unavailable.")
    fd, wav_path = tempfile.mkstemp(suffix=".wav", prefix="nvip-speech-")
    os.close(fd)
    try:
        env = {**os.environ, "NVIP_WAV_OUT": wav_path}
        completed = subprocess.run(
            [ps_bin, "-NoProfile", "-NonInteractive", "-Command", _WINDOWS_SAPI_SCRIPT],
            input=clean_text.encode("utf-8"),
            env=env,
            capture_output=True,
            timeout=_WINDOWS_SYNTH_TIMEOUT,
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(f"SAPI exit code {completed.returncode}")
        with open(wav_path, "rb") as handle:
            raw = handle.read()
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)
    if len(raw) <= 44:
        raise RuntimeError("SAPI produced empty WAV output.")
    return normalize_speech_wav(raw)


def _synthesize_espeak(clean_text):
    espeak_bin = _find_espeak()
    if espeak_bin:
        command = [espeak_bin, "--stdin", "--stdout", "-s", "162", "-a", "200"]
    elif find_spec("espeakng_loader") is not None:
        command = [sys.executable, str(Path(__file__).with_name("speech_worker.py"))]
    else:
        raise SpeechUnavailable("Local eSpeak speech runtime unavailable.")
    completed = subprocess.run(
        command,
        input=clean_text.encode("utf-8"),
        capture_output=True,
        timeout=_WINDOWS_SYNTH_TIMEOUT,
        check=False,
    )
    if completed.returncode != 0 or len(completed.stdout) <= 44:
        raise RuntimeError("eSpeak synthesis failed.")
    return normalize_speech_wav(completed.stdout)


def synthesize_local_speech(text):
    """Synthesize clean text locally and return loudness-normalized 16-bit PCM WAV bytes."""
    clean = validate_speech_text(text)
    if os.name == "nt":
        return _synthesize_windows(clean)
    return _synthesize_espeak(clean)
