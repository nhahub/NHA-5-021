"""Privacy-preserving local speech synthesis with robot companion timbre and loudness normalization."""
from collections import OrderedDict
from io import BytesIO
from importlib.util import find_spec
import math
import os
from pathlib import Path
import re
import sys
from shutil import which
import subprocess
import tempfile
from threading import BoundedSemaphore, Lock
import wave

import numpy as np

SPEECH_ROUTE = "/api/research/speak"
SPEECH_SLOT = BoundedSemaphore(1)
MAX_SPEECH_CHARS = 1500
MIN_SPEECH_RATE = 0.65
MAX_SPEECH_RATE = 1.35
VALID_SPEECH_STYLES = ("robot", "natural")
VALID_SPEECH_LANGUAGES = ("en", "ar")
_WINDOWS_SYNTH_TIMEOUT = 15
_CACHE_MAX_ENTRIES = 24
_CACHE_MAX_ITEM_BYTES = 1_500_000
_CACHE_LOCK = Lock()
_SPEECH_CACHE = OrderedDict()

_WINDOWS_SAPI_SCRIPT = (
    "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; "
    "$text = [Console]::In.ReadToEnd(); "
    "if ([string]::IsNullOrWhiteSpace($text)) { exit 2 }; "
    "$sp = New-Object -ComObject SAPI.SpVoice; "
    "$fs = New-Object -ComObject SAPI.SpFileStream; "
    "$langMatch = if ($env:NVIP_LANG -eq 'ar') { 'Arabic' } else { 'English' }; "
    "$preferred = if ($env:NVIP_LANG -eq 'ar') { @('Hoda', 'Naayf') } else { @('Mark', 'Hazel', 'Susan', 'David', 'Zira') }; "
    "$allVoices = @(); "
    "try { "
    "$cat = New-Object -ComObject SAPI.SpObjectTokenCategory; "
    "$cat.SetId('HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Speech_OneCore\\Voices', $false); "
    "$allVoices += @($cat.EnumerateTokens()); "
    "} catch {}; "
    "$allVoices += @($sp.GetVoices()); "
    "$voices = @($allVoices | Where-Object { $_.GetDescription() -match $langMatch }); "
    "if ($voices.Count -eq 0) { exit 3 }; "
    "$chosen = $null; "
    "foreach ($hint in $preferred) { "
    "$match = $voices | Where-Object { $_.GetDescription() -match $hint } | Select-Object -First 1; "
    "if ($match) { $chosen = $match; break } }; "
    "if (-not $chosen) { $chosen = $voices | Select-Object -First 1 }; "
    "$sp.Voice = $chosen; "
    "$rateVal = 0; "
    "[void][int]::TryParse($env:NVIP_RATE, [ref]$rateVal); "
    "$sp.Rate = [Math]::Max(-10, [Math]::Min(10, $rateVal)); "
    "$sp.Volume = 100; "
    "$fs.Open($env:NVIP_WAV_OUT, 3); "
    "$sp.AudioOutputStream = $fs; "
    "$sp.Speak($text) | Out-Null; "
    "$fs.Close()"
)

_EN_PRONUNCIATION_RULES = (
    (re.compile(r"\s+([.,;:!?])"), r"\1"),
    (re.compile(r"\bNVIP\b"), "N V I P"),
    (re.compile(r"\bJWST\b"), "James Webb Space Telescope"),
    (re.compile(r"\bCO(?:2|₂)\b"), "C O 2"),
    (re.compile(r"\bH(?:2|₂)O\b"), "H 2 O"),
    (re.compile(r"\bSO(?:2|₂)\b"), "S O 2"),
    (re.compile(r"\bCH(?:4|₄)\b"), "C H 4"),
    (re.compile(r"\bO(?:2|₂)\b"), "O 2"),
    (re.compile(r"\bN(?:2|₂)\b"), "N 2"),
    (re.compile(r"\bKOI-(\d+)\b"), r"K O I \1"),
    (re.compile(r"\bTOI-(\d+)\b"), r"T O I \1"),
    (re.compile(r"\bNDVI\b"), "N D V I"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*km/s\b", re.IGNORECASE), r"\1 kilometers per second"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*m/s\b", re.IGNORECASE), r"\1 meters per second"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*ppm\b", re.IGNORECASE), r"\1 parts per million"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*kPa\b"), r"\1 kilopascals"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*°C\b"), r"\1 degrees Celsius"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:μm|µm)\b"), r"\1 micrometers"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*[–—]\s*(\d+(?:\.\d+)?)"), r"\1 to \2"),
    (re.compile(r"±"), " plus or minus "),
    (re.compile(r"\s*[·•]\s*"), ", "),
)


class SpeechUnavailable(RuntimeError):
    """Raised when no local OS speech synthesis engine is available."""


def clear_speech_cache():
    """Clear the bounded in-memory synthesized WAV cache."""
    with _CACHE_LOCK:
        _SPEECH_CACHE.clear()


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


def validate_speech_rate(rate):
    """Validate optional playback/synthesis rate in [0.65, 1.35]."""
    if rate is None:
        return 1.0
    if isinstance(rate, bool) or not isinstance(rate, (int, float)):
        raise ValueError("Speech rate must be a finite number.")
    value = float(rate)
    if not math.isfinite(value) or not (MIN_SPEECH_RATE <= value <= MAX_SPEECH_RATE):
        raise ValueError(f"Speech rate must be between {MIN_SPEECH_RATE} and {MAX_SPEECH_RATE}.")
    return round(value, 2)


def validate_speech_style(style):
    """Validate optional companion voice style ('robot' or 'natural')."""
    if style is None:
        return "robot"
    if not isinstance(style, str):
        raise ValueError("Speech style must be a string.")
    clean = style.strip().lower()
    if clean not in VALID_SPEECH_STYLES:
        raise ValueError(f"Speech style must be one of: {', '.join(VALID_SPEECH_STYLES)}.")
    return clean


def validate_speech_language(language):
    """Validate optional speech language ('en' or 'ar')."""
    if language is None:
        return "en"
    if not isinstance(language, str):
        raise ValueError("Speech language must be a string.")
    clean = language.strip().lower().split("-")[0].split("_")[0]
    if clean not in VALID_SPEECH_LANGUAGES:
        raise ValueError(f"Speech language must be one of: {', '.join(VALID_SPEECH_LANGUAGES)}.")
    return clean


def enhance_tts_pronunciation(text, language="en"):
    """Normalize scientific symbols, chemical formulas, and spacing for clearer local TTS."""
    clean = " ".join(str(text).split()).strip()
    if not clean:
        return ""
    if language != "en":
        return re.sub(r"\s+([.,;:!?؟،])", r"\1", clean)
    result = clean
    for pattern, replacement in _EN_PRONUNCIATION_RULES:
        result = pattern.sub(replacement, result)
    return " ".join(result.split()).strip()


def _apply_vocal_eq(samples, sample_rate, *, hp_hz=90.0, lp_hz=8200.0, presence_db=1.8):
    """Apply zero-phase FFT vocal clarity shaping (high-pass, presence bell, anti-hiss low-pass)."""
    n = samples.size
    if n < 64 or sample_rate <= 0:
        return samples
    spectrum = np.fft.rfft(samples)
    freqs = np.fft.rfftfreq(n, d=1.0 / float(sample_rate))
    safe_f = np.maximum(freqs, 1.0)

    hp = 1.0 / np.sqrt(1.0 + (hp_hz / safe_f) ** 4)
    hp[0] = 0.0
    lp = 1.0 / np.sqrt(1.0 + (freqs / lp_hz) ** 4)

    log_dist = np.log2(safe_f / 2500.0) / 0.65
    presence = 10.0 ** ((presence_db / 20.0) * np.exp(-0.5 * log_dist * log_dist))
    presence[0] = 1.0

    shaped = np.fft.irfft(spectrum * (hp * lp * presence), n=n)
    return shaped


def apply_robot_companion_timbre(samples, sample_rate):
    """Shape clean PCM audio into an intelligible spacecraft robot companion voice."""
    if samples.size < 64 or sample_rate <= 0:
        return samples
    shaped = _apply_vocal_eq(samples, sample_rate, hp_hz=125.0, lp_hz=7600.0, presence_db=3.2)

    # Multi-tap micro-resonator waveguide gives a sleek holographic companion timbre
    # while keeping consonants crisp and effortless to understand.
    resonator = np.zeros_like(shaped)
    for delay_sec, weight in ((0.0052, 0.20), (0.0087, -0.14), (0.0139, 0.08)):
        delay_samples = int(round(sample_rate * delay_sec))
        if 0 < delay_samples < shaped.size:
            resonator[delay_samples:] += shaped[:-delay_samples] * weight

    blended = shaped * 0.86 + resonator * 0.36
    # Subtle 5.5% harmonic shimmer evokes a synthetic mission-companion voice without harsh buzz.
    t = np.arange(blended.size, dtype=np.float64) / float(sample_rate)
    shimmer = 0.945 + 0.055 * np.cos(2.0 * np.pi * 88.0 * t)
    return blended * shimmer


def normalize_speech_wav(raw_wav_bytes, *, style=None):
    """Apply optional companion timbre and boost active RMS toward -11 dBFS with smooth soft-limiting."""
    with wave.open(BytesIO(raw_wav_bytes), "rb") as reader:
        channels = reader.getnchannels()
        sampwidth = reader.getsampwidth()
        framerate = reader.getframerate()
        frames = reader.readframes(reader.getnframes())

    if sampwidth != 2 or not frames:
        return raw_wav_bytes

    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
    if style in ("robot", "natural"):
        if channels > 1:
            reshaped = samples.reshape(-1, channels)
            processed = np.empty_like(reshaped)
            for ch in range(channels):
                col = reshaped[:, ch]
                processed[:, ch] = (
                    apply_robot_companion_timbre(col, framerate)
                    if style == "robot"
                    else _apply_vocal_eq(col, framerate, hp_hz=85.0, lp_hz=8400.0, presence_db=1.6)
                )
            samples = processed.reshape(-1)
        else:
            samples = (
                apply_robot_companion_timbre(samples, framerate)
                if style == "robot"
                else _apply_vocal_eq(samples, framerate, hp_hz=85.0, lp_hz=8400.0, presence_db=1.6)
            )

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


def _synthesize_windows(clean_text, *, rate=1.0, style="robot", language="en"):
    ps_bin = _find_powershell()
    if not ps_bin:
        raise SpeechUnavailable("Local Windows speech runtime unavailable.")
    sapi_rate = max(-6, min(6, int(round((rate - 1.0) * 8.0))))
    fd, wav_path = tempfile.mkstemp(suffix=".wav", prefix="nvip-speech-")
    os.close(fd)
    try:
        env = {
            **os.environ,
            "NVIP_WAV_OUT": wav_path,
            "NVIP_RATE": str(sapi_rate),
            "NVIP_LANG": language,
        }
        completed = subprocess.run(
            [ps_bin, "-NoProfile", "-NonInteractive", "-Command", _WINDOWS_SAPI_SCRIPT],
            input=clean_text.encode("utf-8"),
            env=env,
            capture_output=True,
            timeout=_WINDOWS_SYNTH_TIMEOUT,
            check=False,
        )
        if completed.returncode == 3:
            raise SpeechUnavailable(f"No local Windows voice installed for language '{language}'.")
        if completed.returncode != 0:
            raise RuntimeError(f"SAPI exit code {completed.returncode}")
        with open(wav_path, "rb") as handle:
            raw = handle.read()
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)
    if len(raw) <= 44:
        raise RuntimeError("SAPI produced empty WAV output.")
    return normalize_speech_wav(raw, style=style)


def _synthesize_espeak(clean_text, *, rate=1.0, style="robot", language="en"):
    wpm = max(105, min(230, int(round(162.0 * rate))))
    espeak_bin = _find_espeak()
    env = os.environ
    if espeak_bin:
        command = [espeak_bin, "--stdin", "--stdout", "-v", language, "-s", str(wpm), "-a", "200"]
    elif find_spec("espeakng_loader") is not None:
        command = [sys.executable, str(Path(__file__).with_name("speech_worker.py"))]
        env = {**os.environ, "NVIP_SPEECH_WPM": str(wpm), "NVIP_SPEECH_LANG": language}
    else:
        raise SpeechUnavailable("Local eSpeak speech runtime unavailable.")
    completed = subprocess.run(
        command,
        input=clean_text.encode("utf-8"),
        env=env,
        capture_output=True,
        timeout=_WINDOWS_SYNTH_TIMEOUT,
        check=False,
    )
    if completed.returncode != 0 or len(completed.stdout) <= 44:
        raise RuntimeError("eSpeak synthesis failed.")
    return normalize_speech_wav(completed.stdout, style=style)


def synthesize_local_speech(text, *, rate=None, style=None, language=None):
    """Synthesize clean text locally and return loudness-normalized 16-bit PCM WAV bytes."""
    clean = validate_speech_text(text)
    resolved_rate = validate_speech_rate(rate)
    resolved_style = validate_speech_style(style)
    resolved_lang = validate_speech_language(language)
    spoken = enhance_tts_pronunciation(clean, resolved_lang) or clean

    cache_key = (spoken, resolved_rate, resolved_style, resolved_lang)
    with _CACHE_LOCK:
        cached = _SPEECH_CACHE.get(cache_key)
        if cached is not None:
            _SPEECH_CACHE.move_to_end(cache_key)
            return cached

    if os.name == "nt":
        wav_bytes = _synthesize_windows(spoken, rate=resolved_rate, style=resolved_style, language=resolved_lang)
    else:
        wav_bytes = _synthesize_espeak(spoken, rate=resolved_rate, style=resolved_style, language=resolved_lang)

    if len(wav_bytes) <= _CACHE_MAX_ITEM_BYTES:
        with _CACHE_LOCK:
            _SPEECH_CACHE[cache_key] = wav_bytes
            _SPEECH_CACHE.move_to_end(cache_key)
            while len(_SPEECH_CACHE) > _CACHE_MAX_ENTRIES:
                _SPEECH_CACHE.popitem(last=False)
    return wav_bytes
