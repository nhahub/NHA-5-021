"""Keep confidence withholding, directional scoring and group separation explicit."""

from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from city_round_data import counts, flags, folds, metrics


class CityRoundTests(unittest.TestCase):
    def test_direction_spill_and_abstention(self):
        truth = np.array([1, 2, 0, 2], dtype=np.uint8)
        pred = np.array([2, 2, 1, 2], dtype=np.uint8)
        support = np.array([True, True, True, False])
        c = counts(pred, truth, support)
        self.assertEqual(c, [1, 3, 3, 2, 1, 1])
        self.assertAlmostEqual(metrics([c])["localization"], 200 / 3)
        self.assertEqual(metrics([c])["stable"], 100)

    def test_stable_only_panel_cannot_measure_recall(self):
        self.assertIsNone(metrics([[0, 0, 0, 0, 0, 100]])["localization"])
        self.assertIsNone(metrics([[0, 0, 0, 0, 0, 100]])["f1"])

    def test_dates_and_multiple_tiles_stay_with_city(self):
        rows = [("", f"France_A_N_2019_{i}.tif", "dev") for i in range(3)]
        rows.extend(
            [("", "France_B_N_2019_1.tif", "dev"), ("", "France_C_N_2019_1.tif", "dev")]
        )
        result = folds(rows)
        self.assertEqual(len(result), 3)
        self.assertEqual(result, folds(list(reversed(rows))))
        np.testing.assert_array_equal(
            flags(np.array([False, True, True]), np.array([True, False, True])),
            [1, 2, 0],
        )
