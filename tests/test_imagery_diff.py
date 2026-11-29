"""Unit tests for NVIP F4 Exploratory Photometric Difference Baseline."""

from pathlib import Path
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
import sys
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nvip_imagery.diff_baseline import (
    compute_difference_map,
    evaluate_pair_difference,
    extract_candidate_regions,
    METHOD_DIFF,
)


class PhotometricDifferenceTests(unittest.TestCase):
    def setUp(self):
        self.shape = (300, 400)
        self.rng = np.random.default_rng(42)
        self.base = self.rng.uniform(50, 180, self.shape)

    def test_identical_images_produce_zero_difference(self):
        diff = compute_difference_map(self.base, self.base)
        self.assertEqual(diff.shape, self.shape)
        self.assertEqual(float(np.max(diff)), 0.0)

        result = evaluate_pair_difference(self.base, self.base)
        self.assertEqual(result["metrics"]["mean_absolute_difference"], 0.0)
        self.assertEqual(result["metrics"]["pixels_exceeding_threshold"], 0)
        self.assertEqual(len(result["candidate_regions"]), 0)
        self.assertEqual(result["scientific_validity"], "exploratory_screening_only")

    def test_mismatched_shapes_raise_value_error(self):
        other = np.ones((200, 200))
        with self.assertRaises(ValueError):
            compute_difference_map(self.base, other)

    def test_synthetic_localized_change_detected(self):
        modified = self.base.copy()
        # Add a 64x64 bright patch at (x=160, y=100) with delta = 60
        modified[100:164, 160:224] += 60.0

        result = evaluate_pair_difference(self.base, modified, parameters={
            "absolute_difference_threshold": 30.0,
            "minimum_region_area_pixels": 100,
            "maximum_regions": 5,
        })

        self.assertEqual(result["method"], METHOD_DIFF)
        self.assertGreater(result["metrics"]["mean_absolute_difference"], 0)
        self.assertGreater(result["metrics"]["pixels_exceeding_threshold"], 3000)

        # Candidate region should cover the target block
        candidates = result["candidate_regions"]
        self.assertGreaterEqual(len(candidates), 1)
        top = candidates[0]
        bx, by, bw, bh = top["rectangle_xywh"]

        # Bounding box should overlap with [160, 100, 64, 64]
        self.assertLessEqual(bx, 160)
        self.assertLessEqual(by, 100)
        self.assertGreaterEqual(bx + bw, 224)
        self.assertGreaterEqual(by + bh, 164)
        self.assertAlmostEqual(top["peak_absolute_difference"], 60.0, places=1)

    def test_sub_threshold_noise_filtered_out(self):
        modified = self.base.copy()
        # Add tiny single-pixel delta = 50 (below min_area threshold of 256 pixels)
        modified[50, 50] += 50.0

        candidates = extract_candidate_regions(
            compute_difference_map(self.base, modified),
            threshold=30.0,
            min_area=100,
        )
        self.assertEqual(len(candidates), 0)


if __name__ == "__main__":
    unittest.main()
