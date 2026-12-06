import base64
from http.server import HTTPServer
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import sys
from threading import Thread
import unittest
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from nvip_imagery.change_prediction import ChangePredictor, DEFAULT_RELEASE, draw_overlay
from nvip_imagery.yolo_pairs import digest
from serve_change_model import Handler, ROUTE, read_parts


def png(im):
    stream = BytesIO()
    im.save(stream, format="PNG")
    return stream.getvalue()


def multipart(parts):
    boundary = "nvip-test-boundary"
    chunks = []
    for name, data in parts:
        chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="input.png"\r\n'
                      'Content-Type: image/png\r\n\r\n'.encode() + data + b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), "multipart/form-data; boundary="+boundary


class ContractTests(unittest.TestCase):
    def test_water_catalog_ships_the_three_validation_finalists(self):
        releases = ROOT / "AI/models/rgb-change-v2"
        catalog = json.loads((releases / "catalog.json").read_text())
        report = json.loads((ROOT / "docs/research/hassan-gebril/results/water-change-benchmark.json").read_text())
        selected = report["ranking"][:3]
        ids = [model["id"] for model in catalog["models"]]
        self.assertEqual(ids, [f"change-{name}-v2" for name in selected])
        self.assertEqual(catalog["default"], ids[0])
        self.assertEqual(len(set(ids)), 3)
        for model_id, name in zip(ids, selected):
            release = releases / model_id
            manifest = json.loads((release / "manifest.json").read_text())
            onnx = json.loads((release / "onnx-manifest.json").read_text())
            self.assertEqual(onnx["sha256"], digest(release / "model.onnx"))
            self.assertEqual(onnx["source_sha256"], manifest["sha256"])
            self.assertEqual(manifest["water_threshold"], report["thresholds"][name])
            self.assertEqual(manifest["benchmark"]["water_precision"], report["test"][name]["water_precision"])
            self.assertEqual(manifest["benchmark"]["change_miou"], report["test"][name]["macro_iou"])

    def test_artifact_matches_manifest(self):
        meta = json.loads((DEFAULT_RELEASE/"manifest.json").read_text())
        self.assertEqual(meta["sha256"], digest(DEFAULT_RELEASE/"model.pt"))
        self.assertEqual(meta["output_size"], 256)
        report_path = ROOT / "docs/research/hassan-gebril/results/paired-model-benchmark.json"
        report = json.loads(report_path.read_text())
        self.assertEqual(meta["sha256"], report["artifact_sha256"])
        self.assertEqual(meta["candidate"], report["winner"])
        selected = report["candidates"][report["winner"]]
        self.assertEqual(meta["input_size"], selected["size"])
        self.assertEqual(meta["benchmark"]["change_miou"], selected["test"]["macro_iou"])

    def test_overlay_transparency_and_overlapping_colors(self):
        bits = np.full((4, 4), 6, dtype=np.uint8)
        bits[0, 0] = 0
        valid = np.ones_like(bits, dtype=bool)
        valid[1, 0] = False
        pixels = np.array(draw_overlay(bits, valid))
        self.assertEqual(pixels[0,0,3], 0)
        self.assertEqual(pixels[1,0].tolist(), [105,105,105,255])
        self.assertEqual(set(map(tuple, pixels[3, :, :3])), {(239,156,66), (40,184,255)})

    def test_multipart_requires_two_distinct_rgb_dates(self):
        rgb = png(Image.new("RGB", (6, 4)))
        for parts in ([("before", rgb)], [("before", rgb), ("before", rgb)],
                      [("before", rgb), ("after", b"invalid image")]):
            with self.assertRaises(ValueError):
                read_parts(*multipart(parts))


@unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch is optional for the repository's data-only CI")
class PredictorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch
        torch.set_num_threads(2)
        cls.runtime = ChangePredictor()
        cls.a = Image.fromarray(np.random.default_rng(4).integers(1, 255, (64,96,3), dtype=np.uint8))
        cls.b = Image.fromarray(np.random.default_rng(9).integers(1, 160, (64,96,3), dtype=np.uint8))

    def test_temporal_contract_and_qa(self):
        def bits(result):
            return np.array(Image.open(BytesIO(base64.b64decode(result["mask_png"].split(",",1)[1]))))
        mask = np.zeros((64,96), dtype=np.uint8)
        mask[:,48:] = 255
        qa = Image.fromarray(mask)
        same = self.runtime.predict(self.a, self.a, qa)
        self.assertTrue(same["quality_mask_applied"])
        self.assertGreater(same["valid_pixels"], 0)
        self.assertLess(same["valid_pixels"], 256*256/2)
        self.assertEqual(set(np.unique(bits(same))), {0,255})
        fwd = bits(self.runtime.predict(self.a, self.b))
        rev = bits(self.runtime.predict(self.b, self.a))
        valid = fwd != 255
        np.testing.assert_array_equal(valid, rev != 255)
        for gain, loss in ((1,2), (2,1), (4,8), (8,4)):
            np.testing.assert_array_equal(fwd[valid] & gain != 0, rev[valid] & loss != 0)
        with self.assertRaisesRegex(ValueError, "No jointly valid"):
            self.runtime.predict(self.a, self.b, Image.new("L", self.a.size))
        with self.assertRaisesRegex(ValueError, "0 or 255"):
            self.runtime.predict(self.a, self.b, Image.new("L", self.a.size, 100))

    def test_http_prediction(self):
        with HTTPServer(("127.0.0.1",0), Handler) as server:
            server.predictor = self.runtime
            thread = Thread(target=server.handle_request, daemon=True)
            thread.start()
            body, ctype = multipart([("before",png(self.a)), ("after",png(self.b))])
            req = Request(f"http://127.0.0.1:{server.server_port}{ROUTE}", data=body, headers={"Content-Type":ctype})
            with urlopen(req, timeout=30) as http:
                result = json.load(http)
            thread.join(timeout=3)
        overlay = Image.open(BytesIO(base64.b64decode(result["overlay_png"].split(",",1)[1])))
        self.assertEqual((overlay.mode, overlay.size), ("RGBA", self.a.size))
        self.assertEqual(len(result["changes"]), 4)
        self.assertEqual(len(result["description"]), 2)
