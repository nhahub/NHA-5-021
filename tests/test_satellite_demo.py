"""Same-origin demo integration tests for the satellite change route."""

import importlib.util
from http.client import HTTPResponse
from io import BytesIO
import json
from pathlib import Path
from select import select
from socket import create_connection
from threading import Thread
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from PIL import Image
from AI.app import DemoServer, FRONTEND, STATIC, load_satellite_model
from src.nvip_imagery.change_upload import IMAGE_FORMATS, MAX_BYTES, ROUTE, prepare_comparison, read_parts
from src.nvip_imagery.yolo_pairs import digest


def multipart(fields):
    boundary = "nvip-satellite-test"
    segments = []
    for name, filename, content in fields:
        content_type = "image/png" if filename.endswith(".png") else "image/jpeg"
        segments.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
            f'Content-Type: {content_type}\r\n\r\n'.encode("ascii") + content + b"\r\n"
        )
    return b"".join(segments) + f"--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


def encode(image, format="PNG", **options):
    target = BytesIO()
    image.save(target, format=format, **options)
    return target.getvalue()


def png(image):
    return encode(image)


class SatelliteUploadTests(unittest.TestCase):
    def test_rgba_and_palette_normalize_without_retaining_transparent_pixels(self):
        rgba = Image.new("RGBA", (4, 3), (23, 45, 67, 255))
        rgba.putpixel((0, 0), (250, 40, 20, 0))
        rgba.putpixel((1, 0), (250, 40, 20, 128))
        palette = Image.new("RGB", rgba.size, (14, 80, 130)).convert("P", palette=Image.Palette.ADAPTIVE)
        images = read_parts(*multipart([("before", "before.png", png(rgba)), ("after", "after.png", png(palette))]))
        self.assertEqual(images["before"].mode, "RGB")
        self.assertEqual(images["after"].mode, "RGB")
        self.assertEqual(images["before"].getpixel((2, 0)), (23, 45, 67))
        self.assertEqual(images["before"].getpixel((0, 0)), (0, 0, 0))
        self.assertEqual(images["before"].getpixel((1, 0)), (0, 0, 0))
        self.assertEqual(images["after"].getpixel((0, 0)), (14, 80, 130))

    def test_grayscale_formats_are_converted_with_a_warning_flag(self):
        details = {}
        data = multipart([("before", "before.bmp", encode(Image.new("RGB", (4, 3)), "BMP")),
                          ("after", "after.png", png(Image.new("L", (4, 3), 75)))])
        images = read_parts(*data, details)
        self.assertEqual(images["after"].getpixel((0, 0)), (75, 75, 75))
        self.assertTrue(details["after"]["grayscale"])
        self.assertEqual(details["before"]["format"], "BMP")

    def test_resize_preserves_padding_and_uses_the_later_grid(self):
        before = Image.new("RGB", (4, 3), (70, 140, 210))
        before.paste(0, (0, 0, 2, 3))
        after = Image.new("RGB", (6, 4), (80, 100, 200))
        mask = Image.new("L", before.size, 255)
        aligned, geometry = prepare_comparison({"before": before, "after": after, "valid_mask": mask})
        self.assertEqual(aligned["before"].size, after.size)
        self.assertEqual(aligned["before"].getpixel((2, 1)), (0, 0, 0))
        self.assertEqual(aligned["valid_mask"].size, after.size)
        self.assertIs(aligned["after"], after)
        self.assertEqual(geometry["before_dimensions"], [4, 3])
        self.assertTrue(geometry["aspect_ratio_adjusted"])

    def test_multipage_gif_uses_one_frame_and_reports_it(self):
        frame = Image.new("RGB", (6, 4), (10, 180, 60))
        later = Image.new("RGB", frame.size, (50, 60, 170))
        animation = encode(frame, "GIF", save_all=True, append_images=[later])
        details = {}
        images = read_parts(*multipart([("before", "before.gif", animation), ("after", "after.png", png(later))]), details)
        self.assertTrue(details["before"]["still_selected"])
        self.assertEqual(images["before"].getpixel((0, 0)), (10, 180, 60))

    @unittest.skipUnless("HEIF" in IMAGE_FORMATS, "HEIC decoder is optional in data-only CI")
    def test_heic_can_be_decoded_without_filename_or_mime_hints(self):
        source = Image.new("RGB", (64, 48), (10, 180, 60))
        details = {}
        images = read_parts(*multipart([("before", "before.dat", encode(source, "HEIF")),
                                       ("after", "after.png", png(source))]), details)
        self.assertEqual(details["before"]["format"], "HEIF")
        self.assertEqual(images["before"].size, source.size)


class SatelliteDemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = (STATIC / "examples/satellite-2018.jpg").read_bytes()
        cls.after = (STATIC / "examples/satellite-2019.jpg").read_bytes()
        cls.predictor = load_satellite_model() if importlib.util.find_spec("onnxruntime") else None
        cls.server = DemoServer(("127.0.0.1", 0), cls.predictor)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.host = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def request(self, path, body=None, ctype=None, status=200, headers=None):
        all_headers = dict(headers or {})
        if ctype:
            all_headers["Content-Type"] = ctype
        request = Request(self.host + path, data=body, headers=all_headers)
        try:
            with urlopen(request, timeout=10) as response:
                self.assertEqual(response.status, status)
                return response.read()
        except HTTPError as error:
            with error:
                self.assertEqual(error.code, status)
                return error.read()

    @unittest.skipUnless(importlib.util.find_spec("onnxruntime"), "requires satellite runtime")
    def test_optional_urban_model_and_inconclusive_water(self):
        body, kind = multipart([("before","a.jpg",self.before), ("after","b.jpg",self.after)])
        result = json.loads(self.request(ROUTE+"?urban_vegetation=1", body, kind))
        urban = result["urban_vegetation"]
        self.assertEqual(result["water_assessment"], "inconclusive")
        self.assertEqual(urban["model_id"], "urban-vegetation-v3")
        self.assertLessEqual(urban["gain_pixels"] + urban["loss_pixels"], urban["valid_pixels"])
        self.assertTrue(urban["overlay_png"].startswith("data:image/png;base64,"))
        self.request(ROUTE+"?urban_vegetation=bad", body, kind, status=400)

    @unittest.skipUnless(importlib.util.find_spec("cv2") and importlib.util.find_spec("onnxruntime"), "requires registered imagery runtime")
    def test_registered_option_uses_same_multipart_and_withholds_shift(self):
        import numpy as np
        rng = np.random.default_rng(20261205)
        rgb = rng.integers(0, 255, (256, 256, 3), dtype=np.uint8)
        earlier = png(Image.fromarray(rgb))
        later = png(Image.fromarray(np.roll(rgb, 2, axis=1)))
        health = json.loads(self.request("/api/health"))
        self.assertIn("change-registered-v3", [m["id"] for m in health["satellite_models"]])
        self.assertEqual(health["satellite_default_model"], "change-sentinel-v2")
        uri = ROUTE + "?model=change-registered-v3&previews=1"
        for file, reason in [(later,"grid_translation"),(earlier,None)]:
            body, ctype = multipart([("before","first.png",earlier),("after","last.png",file)])
            res = json.loads(self.request(uri,body,ctype))
            self.assertEqual(res["model_id"],"change-registered-v3")
            self.assertEqual(res["water_assessment"],"inconclusive")
            self.assertEqual(res["inconclusive_reason"],reason)
            self.assertEqual(res["valid_pixels"],0 if reason else 65536)
            self.assertEqual(res["alignment"]["grid_size"],256)
            self.assertLess(res["alignment"]["residual_px"],.3)
            self.assertAlmostEqual(res["alignment"]["shift_px"][0],2 if reason else 0,delta=.2)
            self.assertEqual(res["changes"]["vegetation_gain"]["pixels"],0)

    @unittest.skipUnless(importlib.util.find_spec("cv2") and importlib.util.find_spec("onnxruntime"), "requires imagery runtime")
    def test_translation_option_reports_modes_and_respects_quality_mask(self):
        import numpy as np
        a = np.random.default_rng(20261205).integers(30, 230, (256, 256, 3), dtype=np.uint8)
        quality = np.full(a.shape[:2], 255, np.uint8)
        quality[:, :16] = 0
        for b, expected, mask in [
            (a, "predicted_unregistered", None),
            (np.roll(a, 2, axis=1), "registered_predicted", quality),
            (np.uint8(a * 0.8), "abstained", None),
        ]:
            files = [("before", "first.png", png(Image.fromarray(a))), ("after", "last.png", png(Image.fromarray(b)))]
            if mask is not None:
                files.append(("valid_mask", "mask.png", png(Image.fromarray(mask))))
            body, kind = multipart(files)
            result = json.loads(self.request(ROUTE + "?model=change-registered-v3-1", body, kind))
            self.assertEqual(result["mode_used"], expected)
            self.assertEqual(result["alignment"]["mode_used"], expected)
            self.assertEqual(result["inconclusive_reason"] is not None, expected == "abstained")
            self.assertEqual(result["water_assessment"], "inconclusive")
            if expected == "registered_predicted":
                self.assertEqual(result["alignment"]["shift_px"], [2.0, 0.0])
                self.assertGreater(result["valid_pixels"], 0)
                self.assertLessEqual(result["valid_pixels"], int((mask == 255).sum()))
                self.assertEqual(result["changes"]["vegetation_gain"]["pixels"] + result["changes"]["vegetation_loss"]["pixels"], 0)

    def test_same_origin_navigation_and_sample(self):
        if (FRONTEND / "index.html").is_file():
            for path in ("/", "/satellite-change", "/earth/change-detection"):
                self.assertEqual(self.request(path), (FRONTEND / "index.html").read_bytes())
        self.assertEqual(self.request("/examples/satellite-2018.jpg"), self.before)
        self.assertEqual(self.request("/examples/satellite-2019.jpg"), self.after)
        health = json.loads(self.request("/api/health"))
        self.assertEqual(health["models"], ["tabular", "visual"])
        self.assertEqual(health["satellite_change"], self.predictor is not None)
        if self.predictor:
            self.assertEqual(health["satellite_models"], self.predictor.options)
            self.assertEqual(health["satellite_default_model"], self.predictor.default)

    def test_onnx_artifact_matches_source(self):
        release = Path(__file__).resolve().parents[1] / "models/paired-land-cover-v1"
        meta = json.loads((release / "onnx-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["source_sha256"], digest(release / "model.pt"))
        self.assertEqual(meta["sha256"], digest(release / "model.onnx"))

    def test_live_request_contract(self):
        body, ctype = multipart([("before", "before.jpg", self.before), ("after", "after.jpg", self.after)])
        if self.predictor is None:
            self.assertIn("unavailable", json.loads(self.request(ROUTE, body, ctype, 503))["error"])
            return
        result = json.loads(self.request(ROUTE, body, ctype))
        self.assertEqual(result["model_id"], self.predictor.default)
        self.assertEqual(result["source_dimensions"], [1024, 1024])
        self.assertEqual(len(result["changes"]), 4)
        self.assertEqual(len(result["description"]), 2)
        self.assertTrue(result["overlay_png"].startswith("data:image/png;base64,"))
        self.assertNotEqual(result["model_sha256"], result["runtime_artifact_sha256"])
        self.request(ROUTE, b"{}", "application/json", 415)
        self.request(ROUTE, b"", ctype, 413, {"Content-Length": str(MAX_BYTES + 1)})
        self.request(ROUTE, *multipart([("before", "before.jpg", self.before)]), status=400)

    def test_unknown_model_waits_for_the_complete_body(self):
        if self.predictor is None:
            self.skipTest("ONNX Runtime is optional in data-only CI")
        public = FRONTEND.parent / "public" / "imagery"
        body, content_type = multipart([
            ("before", "before.jpg", (public / "dynamic-earthnet-2018.jpg").read_bytes()),
            ("after", "after.jpg", (public / "dynamic-earthnet-2019.jpg").read_bytes()),
        ])
        headers = (f"POST {ROUTE}?model=unknown HTTP/1.1\r\nHost: localhost\r\n"
                   f"Content-Type: {content_type}\r\nContent-Length: {len(body)}\r\n\r\n").encode("ascii")
        with patch.object(self.predictor, "select") as select_model:
            with create_connection(self.server.server_address, timeout=5) as client:
                client.sendall(headers + body[:1024])
                self.assertFalse(select([client], [], [], 0.2)[0], "Responded before the body arrived")
                client.sendall(body[1024:])
                response = HTTPResponse(client)
                response.begin()
                self.assertEqual(response.status, 400)
                self.assertEqual(response.headers.get_content_type(), "application/json")
                self.assertEqual(json.loads(response.read()), {"error": "Unknown satellite model."})
            select_model.assert_not_called()

    def test_rejected_upload_timeout_and_framing_limits(self):
        predictor = Mock(manifest={"model_id": "test-satellite"})
        with DemoServer(("127.0.0.1", 0), predictor) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for framing, status in [
                    ("Content-Length: 20 \t\r\n", 408),
                    (f"Content-Length: {MAX_BYTES + 1}\r\n", 413),
                    ("Content-Length: 20\r\nContent-Length: 10\r\n", 400),
                    ("Transfer-Encoding: chunked\r\n", 400),
                ]:
                    with self.subTest(framing=framing), patch("AI.app.REJECTED_UPLOAD_TIMEOUT", 0.2):
                        with create_connection(server.server_address, timeout=3) as client:
                            client.sendall((f"POST {ROUTE}?model=unknown HTTP/1.1\r\nHost: localhost\r\n"
                                            f"{framing}\r\n").encode("ascii"))
                            response = HTTPResponse(client)
                            response.begin()
                            self.assertEqual(response.status, status)
                            self.assertIn("error", json.loads(response.read()))
            finally:
                server.shutdown()
                thread.join(timeout=3)
        predictor.predict.assert_not_called()

    def test_selects_distinct_benchmarked_releases(self):
        if self.predictor is None:
            self.skipTest("ONNX Runtime is optional in data-only CI")
        body, ctype = multipart([("before", "before.jpg", self.before), ("after", "after.jpg", self.after)])
        models = self.predictor.options
        self.assertEqual(len(models), 5)
        weights, masks = set(), set()
        for option in models:
            model_id = option["id"]
            result = json.loads(self.request(f"{ROUTE}?previews=1&model={model_id}", body, ctype))
            self.assertEqual(result["model_id"], model_id)
            self.assertEqual(result["benchmark"]["test_pairs"], 120)
            self.assertIn("vegetation" if model_id.startswith("change-registered-") else "water_precision", result["benchmark"])
            self.assertIn("after", result["previews"])
            # The v3.1 policy deliberately reuses the v3 weights.
            if model_id != "change-registered-v3-1":
                weights.add(result["runtime_artifact_sha256"])
                masks.add(result["mask_png"])
        self.assertEqual(len(weights), 4)
        self.assertEqual(len(masks), 4)
        for query in ("model=", "model=unknown", "model=../model", "model=a&model=b"):
            self.request(f"{ROUTE}?{query}", body, ctype, status=400)

    def test_mixed_formats_and_mismatched_dimensions_return_resized_previews(self):
        if self.predictor is None:
            self.skipTest("ONNX Runtime is optional in data-only CI")
        before = encode(Image.new("RGB", (605, 680), (30, 140, 180)), "TIFF")
        after = encode(Image.new("RGB", (598, 665), (25, 180, 30)), "WEBP")
        body, ctype = multipart([("before", "before.tiff", before), ("after", "after.webp", after)])
        result = json.loads(self.request(ROUTE + "?previews=1", body, ctype))
        self.assertEqual(result["source_dimensions"], [598, 665])
        self.assertEqual(result["input_geometry"]["before_dimensions"], [605, 680])
        self.assertTrue(result["input_geometry"]["earlier_resized"])
        self.assertEqual(result["input_formats"]["before"]["format"], "TIFF")
        self.assertEqual(result["input_formats"]["after"]["format"], "WEBP")
        self.assertTrue(all(uri.startswith("data:image/jpeg;base64,") for uri in result["previews"].values()))
