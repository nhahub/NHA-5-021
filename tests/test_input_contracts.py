"""Synthetic contract regressions; these fixtures are not science evidence."""
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.input_contracts import (encoded_input, paired_rgb_input, checked_labels,
    landsat_c2_input, LANDSAT_BANDS, require_same_grid, require_benchmark_acknowledgement)
from nvip_imagery.data_paths import resolve_data_path
from nvip_imagery.calibration import decode_landsat_qa_pixel
from nvip_imagery.landsat_scd import checked_pair_mask


class InputContracts(unittest.TestCase):
    def test_stored_mask_cannot_hide_invalid_labels_or_include_padding(self):
        a = np.full((2, 2, 3), 100, np.uint8); a[0, 0] = 0
        labels = np.zeros((2, 2), np.uint8)
        mask = np.full((2, 2), 255, np.uint8)
        with self.assertRaises(ValueError): checked_pair_mask(a, a, labels, mask)
        mask[0, 0] = 0
        self.assertEqual(checked_pair_mask(a, a, labels, mask).sum(), 3)
        labels[1, 1] = 10
        with self.assertRaises(ValueError): checked_pair_mask(a, a, labels, mask)

    def test_rgb_and_infrared_cannot_be_interchanged_or_rescaled_twice(self):
        for profile, bands in [("landsat-scd-rgb", 3), ("dynamic-earthnet-rgbnir", 4)]:
            a = np.full((2, 3, bands), 255, np.uint8)
            out = encoded_input(a, profile)
            self.assertEqual(out.dtype, np.float32)
            self.assertTrue(out.flags.c_contiguous)
            self.assertTrue(np.all(out == 1))
            for wrong in (a.astype(np.uint16), a.astype(float) / 255,
                          np.zeros((2, 3, bands + 1), np.uint8), a[:0]):
                with self.assertRaises(ValueError): encoded_input(wrong, profile)

    def test_pair_requires_exact_grid_and_boolean_mask(self):
        a = np.full((2, 3, 3), 255, np.uint8)
        valid = np.ones((2, 3), bool); valid[0, 0] = False
        result = paired_rgb_input(a, np.zeros_like(a), valid)
        self.assertTrue(np.all(result[:, 0, 0] == 0))
        self.assertTrue(np.all(result[6:, 1, 1] == -1))
        with self.assertRaises(ValueError): paired_rgb_input(a, a[:1], valid)
        with self.assertRaises(ValueError): paired_rgb_input(a, a, valid.astype(np.uint8))
        with self.assertRaises(ValueError): paired_rgb_input(a, a, valid[:1])

    def test_label_ignore_is_preserved_and_invalid_classes_rejected(self):
        good = np.array([[0, 6, 255]], np.uint8)
        self.assertIs(checked_labels(good, good.shape, 7), good)
        for wrong in (np.array([[7]], np.uint8), np.array([[1.5]])):
            with self.assertRaises(ValueError): checked_labels(wrong, wrong.shape, 7)

    def test_landsat_quality_excludes_every_reason_and_keeps_water(self):
        a = np.full((9, 1, 12), 20000, np.uint16)
        a[6] = 64; a[7] = 0; a[8] = 2
        a[6, 0, 0] |= 128  # water is not itself invalid
        for col, bit in enumerate((0, 1, 2, 3, 4, 5), 1): a[6, 0, col] |= 1 << bit
        a[7, 0, 7] = 2; a[8, 0, 8] = 0; a[8, 0, 9] = 34
        a[8, 0, 10] = 194; a[0, 0, 11] = 0
        sr, valid, report = landsat_c2_input(a, LANDSAT_BANDS)
        self.assertEqual(valid.tolist(), [[True] + [False] * 11])
        self.assertAlmostEqual(float(sr[0, 0, 0]), 0.35, places=6)
        self.assertTrue(np.isnan(sr[:, ~valid]).all())
        self.assertEqual(report["excluded_pixels"], 11)

    def test_confidence_flags_are_screened_and_physical_outliers_not_clipped(self):
        a = np.full((9, 1, 5), 1000, np.uint16); a[6:] = 0; a[8] = 2
        for col, bit in enumerate((8, 10, 12, 14), 1): a[6, 0, col] = 2 << bit
        sr, valid, report = landsat_c2_input(a, LANDSAT_BANDS)
        self.assertEqual(valid.sum(), 1); self.assertLess(sr[0, 0, 0], 0)
        self.assertEqual(report["valid_pixels_outside_0_1_reflectance"], 1)
        qa = np.array([1 << bit for bit in (0, 1, 2, 3, 4, 5)], np.uint16)
        self.assertFalse(decode_landsat_qa_pixel(qa)["clear_mask"].any())

    def test_native_dn_and_band_order_are_required(self):
        a = np.zeros((9, 2, 2), np.uint16)
        for wrong, bands in [(a.astype(np.uint8), LANDSAT_BANDS), (a, LANDSAT_BANDS[::-1])]:
            with self.assertRaises(ValueError): landsat_c2_input(wrong, bands)
        a[8] = 256
        with self.assertRaises(ValueError): landsat_c2_input(a, LANDSAT_BANDS)

    def test_georeferenced_pair_must_match_exactly(self):
        a = {"crs": "EPSG:32636", "transform": [30, 0, 1, 0, -30, 2], "height": 512, "width": 512}
        require_same_grid(a, a.copy())
        for key, value in [("crs", None), ("width", 256), ("transform", [30, 0, 2, 0, -30, 2])]:
            with self.assertRaises(ValueError): require_same_grid(a, {**a, key: value})

    def test_unknown_quality_requires_explicit_benchmark_acknowledgement(self):
        with self.assertRaises(ValueError): require_benchmark_acknowledgement(False)
        require_benchmark_acknowledgement(True)

    def test_legacy_paths_resolve_without_rewriting_historical_catalogues(self):
        self.assertEqual(resolve_data_path(ROOT, "data/Imagery_Data/raw/a.png"),
                         ROOT / "data/Imagery_Data/bronze/raw/a.png")
        for bad in ("../escape", "C:/outside", "/outside", "data/../escape"):
            with self.assertRaises(ValueError): resolve_data_path(ROOT, bad)


if __name__ == "__main__": unittest.main()
