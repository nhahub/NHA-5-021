"""Regression checks for direction, missing data and leakage grouping semantics."""
import sys
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nvip_imagery.landsat_scd import (parse_original, provisional_split, summarize,
                                      valid_pixels, validate_arrays, pixel_features, describe_changes)


class LandsatContractTests(unittest.TestCase):
    def test_augmented_files_never_become_independent_originals(self):
        self.assertIsNone(parse_original("From1990To2000_01rotate90.png"))
        self.assertIsNone(parse_original("From1990To2000_01CropResize0.png"))
        self.assertEqual(parse_original("From1990To2000_01.png")["year_before"], 1990)
        with self.assertRaises(ValueError):
            parse_original("From2000To1990_01.png")

    def test_directions_and_denominator_do_not_claim_total_cover(self):
        summary = summarize([70, 5, 0, 10, 0, 3, 0, 0, 2, 10])
        self.assertEqual(summary["water"]["gain_pixels"], 3)
        self.assertEqual(summary["water"]["loss_pixels"], 12)
        self.assertEqual(summary["water"]["net_percentage_points_of_valid_area"], -9)
        self.assertEqual(summary["farmland"]["net_pixels"], 7)
        self.assertIsNone(summarize([0] * 10)["water"]["net_percentage_points_of_valid_area"])

    def test_padding_exclusion_requires_all_color_channels(self):
        a = np.array([[[255, 255, 255], [0, 0, 0], [0, 30, 60], [255, 20, 30]]], dtype=np.uint8)
        b = np.full_like(a, 100)
        self.assertEqual(valid_pixels(a, b).tolist(), [[False, False, True, True]])

    def test_bad_masks_and_misalignment_are_rejected(self):
        a = np.ones((4, 4, 3), dtype=np.uint8)
        labels = np.zeros((4, 4), dtype=np.uint8)
        labels[0, 0] = 255
        with self.assertRaises(ValueError):
            validate_arrays(a, a, labels)
        with self.assertRaises(ValueError):
            validate_arrays(a, a[:2], labels)

    def test_all_dates_of_same_tile_keep_the_same_split(self):
        names = ["From1990To2000_31.png", "From2000To2020_31.png"]
        self.assertEqual({provisional_split(parse_original(n)["spatial_group"]) for n in names}, {"test"})
        with self.assertRaises(ValueError):
            provisional_split("unknown")

    def test_features_preserve_temporal_direction(self):
        a = np.full((2, 2, 3), 50, dtype=np.uint8)
        b = np.full_like(a, 100)
        forward = pixel_features(a, b)
        reverse = pixel_features(b, a)
        np.testing.assert_allclose(forward[..., 6:9], -reverse[..., 6:9])

    def test_descriptions_identify_origin_and_direction(self):
        result = describe_changes([70, 5, 0, 10, 0, 3, 0, 0, 2, 10], origin="model prediction")
        self.assertIn("Model prediction: water area decreased", result[0])
        self.assertIn("farmland area increased", result[1])
        self.assertIn("no valid pixels", describe_changes([0] * 10, origin="reference labels")[0])
        with self.assertRaises(ValueError):
            describe_changes([1] * 10, origin="scientific fact")


if __name__ == "__main__":
    unittest.main()
