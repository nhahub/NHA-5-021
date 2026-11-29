"""Same-origin demo integration tests for the satellite change route."""

import importlib.util
from io import BytesIO
import json
from pathlib import Path
from threading import Thread
import unittest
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

    def test_same_origin_navigation_and_sample(self):
        for path in ("/", "/satellite-change"):
            page = self.request(path)
            with self.subTest(path=path):
                if path == "/" and (FRONTEND / "index.html").is_file():
                    self.assertEqual(page, (FRONTEND / "index.html").read_bytes())
                    continue
                header = page.split(b"</header>", 1)[0]
                self.assertIn(b'href="/satellite-change"', header)
                self.assertIn(b'href="/"', header)
        self.assertIn(b"Compare images", self.request("/satellite-change"))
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

    def test_selects_distinct_benchmarked_releases(self):
        if self.predictor is None:
            self.skipTest("ONNX Runtime is optional in data-only CI")
        body, ctype = multipart([("before", "before.jpg", self.before), ("after", "after.jpg", self.after)])
        models = self.predictor.options
        self.assertEqual(len(models), 3)
        weights, masks = set(), set()
        for option in models:
            model_id = option["id"]
            result = json.loads(self.request(f"{ROUTE}?previews=1&model={model_id}", body, ctype))
            self.assertEqual(result["model_id"], model_id)
            self.assertEqual(result["benchmark"]["test_pairs"], 120)
            self.assertIn("water_precision", result["benchmark"])
            self.assertIn("after", result["previews"])
            weights.add(result["runtime_artifact_sha256"])
            masks.add(result["mask_png"])
        self.assertEqual(len(weights), 3)
        self.assertEqual(len(masks), 3)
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
