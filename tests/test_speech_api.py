from contextlib import contextmanager
from io import BytesIO
import json
import os
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import wave

import numpy as np

from AI.app import DemoServer
from AI.speech import SpeechUnavailable, is_local_speech_available, normalize_speech_wav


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
        with application() as origin:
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
                wav_bytes = res.read()
        with wave.open(BytesIO(wav_bytes), "rb") as wf:
            samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float64) / 32768.0
        active = samples[np.abs(samples) > 0.005]
        rms_db = 20.0 * np.log10(np.sqrt(np.mean(active ** 2)))
        peak_db = 20.0 * np.log10(np.max(np.abs(samples)))
        self.assertGreater(rms_db, -13.5)
        self.assertLessEqual(peak_db, -0.3)
