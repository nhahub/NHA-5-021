from contextlib import contextmanager
from io import BytesIO
import json
import os
from threading import BoundedSemaphore, Thread
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import wave

import numpy as np

from AI.app import DemoServer, Handler
from AI.speech import (
    SpeechUnavailable,
    apply_robot_companion_timbre,
    clear_speech_cache,
    enhance_tts_pronunciation,
    is_local_speech_available,
    normalize_speech_wav,
    validate_speech_language,
    validate_speech_rate,
    validate_speech_style,
)


def make_sine_pcm_wav(amplitude=0.05, sr=22050, seconds=0.35):
    t = np.linspace(0, seconds, int(sr * seconds), endpoint=False)
    samples = np.sin(2.0 * np.pi * 440.0 * t) * amplitude
    pcm = np.round(samples * 32767.0).astype("<i2")
    buf = BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


@contextmanager
def application():
    with DemoServer(("127.0.0.1", 0)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


class SpeechEndpointTests(TestCase):
    def test_normalize_speech_wav_boosts_quiet_speech_without_clipping(self):
        quiet = make_sine_pcm_wav(amplitude=0.06)
        boosted = normalize_speech_wav(quiet)
        with wave.open(BytesIO(boosted), "rb") as wf:
            samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float64) / 32768.0
        active = samples[np.abs(samples) > 0.005]
        rms_db = 20.0 * np.log10(np.sqrt(np.mean(active ** 2)))
        peak_db = 20.0 * np.log10(np.max(np.abs(samples)))
        self.assertGreater(rms_db, -13.0)
        self.assertLess(peak_db, -0.3)

    def test_speech_route_guards_and_unavailable_fallback(self):
        slot = BoundedSemaphore(1)
        observed = []
        original_respond = Handler.respond

        def observe_reply(handler, code, body, *args, **kwargs):
            if code in (400, 501, 503):
                available = slot.acquire(blocking=False)
                observed.append((code, available))
                if available:
                    slot.release()
            return original_respond(handler, code, body, *args, **kwargs)

        with (
            patch("AI.app.SPEECH_SLOT", slot),
            patch.object(Handler, "respond", observe_reply),
            application() as origin,
        ):
            def post(body, headers=None):
                req_headers = {"Content-Type": "application/json", **(headers or {})}
                req = Request(origin + "/api/research/speak", data=json.dumps(body).encode(), headers=req_headers)
                try:
                    with urlopen(req, timeout=8) as res:
                        return res.status, res.headers.get("Content-Type"), res.read()
                except HTTPError as error:
                    return error.code, error.headers.get("Content-Type"), json.loads(error.read().decode())

            self.assertEqual(post({"text": "Hello"})[0], 403)
            self.assertEqual(post({"text": "   "}, {"X-NVIP-Request": "1"})[0], 400)
            self.assertEqual(post({"text": "x" * 1600}, {"X-NVIP-Request": "1"})[0], 400)
            with patch("AI.app.synthesize_local_speech", side_effect=SpeechUnavailable("No engine")):
                self.assertEqual(post({"text": "Hello"}, {"X-NVIP-Request": "1"})[0], 501)
            with patch("AI.app.synthesize_local_speech", side_effect=RuntimeError("Engine failure")):
                self.assertEqual(post({"text": "Hello"}, {"X-NVIP-Request": "1"})[0], 503)
            with slot:
                self.assertEqual(post({"text": "Hello"}, {"X-NVIP-Request": "1"})[0], 429)

        self.assertEqual(observed, [(400, True), (400, True), (501, True), (503, True)])

    def test_live_local_os_synthesis_produces_audible_normalized_wav(self):
        if os.name != "nt" or not is_local_speech_available():
            self.skipTest("Windows local SAPI runtime not present.")
        with application() as origin:
            req = Request(
                origin + "/api/research/speak",
                data=json.dumps({"text": "Exoplanets orbit stars beyond our solar system."}).encode(),
                headers={"Content-Type": "application/json", "X-NVIP-Request": "1"},
            )
            with urlopen(req, timeout=12) as res:
                self.assertEqual(res.status, 200)
                self.assertEqual(res.headers.get("Content-Type"), "audio/wav")
                self.assertEqual(res.headers.get("X-NVIP-Voice-Style"), "robot")
                wav_bytes = res.read()
        with wave.open(BytesIO(wav_bytes), "rb") as wf:
            samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float64) / 32768.0
        active = samples[np.abs(samples) > 0.005]
        rms_db = 20.0 * np.log10(np.sqrt(np.mean(active ** 2)))
        peak_db = 20.0 * np.log10(np.max(np.abs(samples)))
        self.assertGreater(rms_db, -13.5)
        self.assertLessEqual(peak_db, -0.3)

    def test_robot_timbre_differs_from_natural_and_preserves_loudness_limits(self):
        quiet = make_sine_pcm_wav(amplitude=0.06, seconds=0.4)
        natural_wav = normalize_speech_wav(quiet, style="natural")
        robot_wav = normalize_speech_wav(quiet, style="robot")
        self.assertNotEqual(natural_wav, robot_wav)
        with wave.open(BytesIO(robot_wav), "rb") as wf:
            samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float64) / 32768.0
        active = samples[np.abs(samples) > 0.005]
        rms_db = 20.0 * np.log10(np.sqrt(np.mean(active ** 2)))
        peak_db = 20.0 * np.log10(np.max(np.abs(samples)))
        self.assertGreater(rms_db, -13.5)
        self.assertLess(peak_db, -0.3)
        # Direct DSP preserves sample count and stays finite.
        t = np.linspace(0, 0.25, 5512, endpoint=False)
        raw = np.sin(2.0 * np.pi * 220.0 * t) * 0.4
        shaped = apply_robot_companion_timbre(raw, 22050)
        self.assertEqual(shaped.shape, raw.shape)
        self.assertTrue(np.all(np.isfinite(shaped)))

    def test_speech_parameter_validation_and_scientific_pronunciation(self):
        self.assertEqual(validate_speech_rate(None), 1.0)
        self.assertEqual(validate_speech_rate(1.25), 1.25)
        for bad_rate in (True, False, "1.0", 0.5, 1.5, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                validate_speech_rate(bad_rate)
        self.assertEqual(validate_speech_style(None), "robot")
        self.assertEqual(validate_speech_style("NATURAL"), "natural")
        with self.assertRaises(ValueError):
            validate_speech_style("whisper")
        self.assertEqual(validate_speech_language("ar-EG"), "ar")
        with self.assertRaises(ValueError):
            validate_speech_language("fr")
        spoken = enhance_tts_pronunciation(
            "NVIP uses JWST data to track CO2, 750 ppm dips, 11.2 km/s velocities, and 0.6–5.3 μm bands .",
            "en",
        )
        self.assertIn("N V I P", spoken)
        self.assertIn("James Webb Space Telescope", spoken)
        self.assertIn("C O 2", spoken)
        self.assertIn("750 parts per million", spoken)
        self.assertIn("11.2 kilometers per second", spoken)
        self.assertIn("0.6 to 5.3 micrometers", spoken)
        self.assertFalse(" ." in spoken)
        self.assertEqual(enhance_tts_pronunciation("الراوي يعمل", "ar"), "الراوي يعمل")

    def test_speech_route_validates_style_rate_and_caches_live_synthesis(self):
        clear_speech_cache()
        with application() as origin:
            def post(body):
                req = Request(
                    origin + "/api/research/speak",
                    data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json", "X-NVIP-Request": "1"},
                )
                try:
                    with urlopen(req, timeout=12) as res:
                        return res.status, dict(res.headers.items()), res.read()
                except HTTPError as error:
                    return error.code, dict(error.headers.items()), json.loads(error.read().decode())

            self.assertEqual(post({"text": "Hello", "style": "invalid"})[0], 400)
            self.assertEqual(post({"text": "Hello", "rate": 2.5})[0], 400)
            self.assertEqual(post({"text": "Hello", "rate": True})[0], 400)
            self.assertEqual(post({"text": "Hello", "language": "de"})[0], 400)

            if os.name == "nt" and is_local_speech_available():
                st1, hdr1, wav1 = post({"text": "Systems nominal.", "style": "natural", "rate": 1.15})
                st2, hdr2, wav2 = post({"text": "Systems nominal.", "style": "robot", "rate": 1.15})
                st3, _, wav3 = post({"text": "Systems nominal.", "style": "robot", "rate": 1.15})
                self.assertEqual((st1, st2, st3), (200, 200, 200))
                self.assertEqual(hdr1.get("X-NVIP-Voice-Style"), "natural")
                self.assertEqual(hdr2.get("X-NVIP-Voice-Style"), "robot")
                self.assertNotEqual(wav1, wav2)
                self.assertEqual(wav2, wav3)
