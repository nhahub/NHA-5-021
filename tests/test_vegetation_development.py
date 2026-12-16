"""Check acquisition metadata and development-only RGB training contracts."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "AI/evaluations/2026-12-15"
sys.path.insert(0, str(ROOT / "scripts"))


class AcquisitionTests(unittest.TestCase):
    def test_catalog_covers_all_six_regions(self):
        areas = json.loads((REPORT / "vegetation-expansion.json").read_bytes())
        scenes = json.loads((REPORT / "vegetation-scenes.json").read_bytes())
        self.assertEqual(len(areas["areas"]), 6)
        self.assertEqual(len(scenes), 12)
        for area in areas["areas"]:
            start, end = area["window"]
            for year in areas["years"]:
                record = scenes[f"{area['id']}/{year}"]
                self.assertGreater(record["n"], 0)
                selected = record["selected"]
                self.assertTrue(f"{year}-{start}" <= selected["date"][:10] <= f"{year}-{end}")
                self.assertTrue({"visual", "scl", "nir", "swir16"}.issubset(selected["assets"]))

    def test_development_models(self):
        try:
            import torch
            import cv2
        except ImportError:
            self.skipTest("Needs the imagery ML environment")
        from evaluate_vegetation_unets import UNet, inspect_groups, metrics, objective, paired_intervals
        city = {"one": [1,1,1,0,0,1], "two": [0,0,1,1,1,1]}
        self.assertEqual(paired_intervals({"production":[city], "same":[city, city]}), {"same":[0.,0.]})
        with self.assertRaisesRegex(ValueError, "Different validation"):
            paired_intervals({"production":[city], "other":[{"three":[1,1,1,0,0,1]}]})
        with self.assertRaises(ValueError):
            inspect_groups({"train": ["A_W_2019_1.tif"], "validation": ["A_E_2019_2.tif"]})
        self.assertIsNone(metrics([]))
        self.assertEqual(metrics([[0,0,3,0,0,1,0,4,0,12]])["directional_f1"], 0.)
        torch.set_num_threads(1)
        x = torch.zeros(2, 3, 32, 32)
        mask = torch.zeros(2, 32, 32, dtype=torch.bool)
        for paired, dims in ((True, (2,3)), (False, (4,1))):
            logits = UNet(paired)(x, x)
            self.assertEqual(logits.shape, (*dims,32,32))
            loss = objective(logits, mask, mask, paired)
            self.assertTrue(torch.isfinite(loss))
            loss.backward()
