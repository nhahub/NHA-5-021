"""SYNTHETIC TEST FIXTURES for annual-change evaluation; no science claims."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
AVAILABLE = importlib.util.find_spec("torch") is not None
if AVAILABLE:
    import torch
    import train_dynamic_earthnet_baseline as baseline


@unittest.skipUnless(AVAILABLE, "Optional PyTorch training dependency not installed")
class DynamicEvaluationContracts(unittest.TestCase):
    def test_perfect_pair_predictions_preserve_simultaneous_gain_and_loss(self):
        class EncodedClassModel(torch.nn.Module):
            def forward(self, x):
                labels = (x[:, 0] * 255).round().long()
                return torch.nn.functional.one_hot(labels, 7).permute(0, 3, 1, 2).float()
        a = np.full((1024, 1024, 4), 90, np.uint8); a[..., 0] = 5
        b = a.copy(); b[..., 0] = 2
        labels = np.zeros((24, 1024, 1024), np.uint8)
        labels[0] = 5; labels[12] = 2
        row = {"before_rgb_path": "synthetic-before", "before_infrared_path": "synthetic-ir-a",
               "after_rgb_path": "synthetic-after", "after_infrared_path": "synthetic-ir-b",
               "label_array_path": "synthetic-labels", "before_label_index": 0, "after_label_index": 12}
        with patch.object(baseline, "load_image", side_effect=lambda rgb, ir: a if rgb == "synthetic-before" else b), \
                patch.object(baseline, "load_labels", return_value=labels):
            result = baseline.evaluate(EncodedClassModel(), [row], "cpu")
        pixels = 4 * 256 * 256
        self.assertEqual(result["evaluated_pair_pixels"], pixels)
        for name in ("vegetation_gain", "water_loss", "any_land_cover_change"):
            self.assertEqual(result["changes"][name]["tp"], pixels)
            self.assertEqual(result["changes"][name]["iou"], 1)
        self.assertEqual(result["changes"]["water_gain"]["tp"], 0)
        self.assertIsNone(result["changes"]["water_gain"]["iou"])

    def test_undefined_rates_are_not_fabricated_as_perfect(self):
        self.assertIsNone(baseline.ratios(0, 0, 0)["iou"])
        self.assertEqual(baseline.ratios(0, 3, 0)["iou"], 0)
        self.assertIsNone(baseline.ratios(0, 0, 3)["precision"])


if __name__ == "__main__":
    unittest.main()
