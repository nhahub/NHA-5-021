"""Regression checks for grouping and measured-bin morphology in transit evaluation."""

from pathlib import Path
import sys
import unittest

try:
    import astropy
    import numpy as np
    import pandas
    import sklearn
except ImportError:
    np = None


@unittest.skipUnless(np is not None, "Optional astronomical and ML data dependencies")
class TransitDevelopmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripts = str(Path(__file__).resolve().parents[1] / "scripts")
        sys.path.insert(0, cls.scripts)

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(cls.scripts)

    def test_holdout_request_fails_before_opening_metadata(self):
        from compare_gold_transits import prepare

        with self.assertRaisesRegex(ValueError, "Only development partitions"):
            prepare(Path("missing"), Path("missing"), Path("missing"), splits=("train", "test"))

    def test_folds_keep_multiple_signals_from_a_physical_star_together(self):
        from evaluate_transit_development import grouped_folds

        rows = [
            (mission, label, f"{mission}:{int(label)}:{star}")
            for mission in ("Kepler", "TESS")
            for label in (False, True)
            for star in range(12)
            for _ in range(2)
        ]
        missions = np.array([row[0] for row in rows])
        labels = np.array([row[1] for row in rows])
        groups = np.array([row[2] for row in rows])
        folds = grouped_folds(missions, labels, groups, 4, 41)
        every_signal = np.concatenate([check for _, check in folds])
        np.testing.assert_array_equal(np.sort(every_signal), np.arange(len(rows)))
        for fit, check in folds:
            self.assertFalse(set(groups[fit]) & set(groups[check]))
        with self.assertRaisesRegex(ValueError, "Each mission requires"):
            grouped_folds(missions[~labels], labels[~labels], groups[~labels], 4, 41)

    def test_morphology_uses_only_observed_bins(self):
        from evaluate_transit_development import local_morphology

        coordinate = (np.arange(201) + 0.5) * 2 / 201 - 1
        eclipse = -np.clip((1 / 6 - np.abs(coordinate)) * 35, 0, 2)
        observed = np.ones(201, dtype=bool)
        observed[::4] = False
        changed = np.where(observed, eclipse, 10000)
        measurements = local_morphology(eclipse, observed, 0.05)
        self.assertGreater(measurements[0], 0)
        np.testing.assert_allclose(measurements, local_morphology(changed, observed, 0.05))
        just_core = np.abs(coordinate) < 0.08
        self.assertTrue(np.isnan(local_morphology(eclipse, just_core, 0.05)).all())
