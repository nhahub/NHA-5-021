"""Development-only smoke tests. No downloaded light curves are required."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
try:
    import numpy as np
    import pandas
    import sklearn
    import pyarrow
    HAS_ML = True
except ImportError:
    HAS_ML = False
try:
    import torch
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False


@unittest.skipUnless(HAS_ML, "Requires the scientific environment")
class TestTransitFolds(unittest.TestCase):
    def test_physical_groups_in_both_levels(self):
        from transit_benchmark import fold_arrays
        groups = np.repeat(np.arange(120), 2)
        missions = np.where(groups < 60, "Kepler", "TESS")
        labels = groups % 2 == 0
        folds = fold_arrays(groups, missions, labels)
        for assignment in folds.values():
            for row in np.atleast_2d(assignment):
                np.testing.assert_array_equal(row[::2], row[1::2])

    def test_interrupted_write_keeps_complete_predictions(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from transit_storage import save_predictions
        with TemporaryDirectory() as folder:
            target = Path(folder) / "run.npz"
            save_predictions(target, scores=np.array([1]))
            with patch("transit_storage.np.savez", side_effect=OSError("interrupted")):
                with self.assertRaises(OSError):
                    save_predictions(target, scores=np.array([2]))
            with np.load(target, allow_pickle=False) as result:
                self.assertEqual(result["scores"].tolist(), [1])
            self.assertEqual(list(Path(folder).iterdir()), [target])

    def test_paired_identity(self):
        from transit_benchmark import paired_gain
        y = np.arange(40) % 2 == 0
        predictions = np.tile(y, (3, 1))
        self.assertEqual(paired_gain(y, predictions, predictions, np.arange(len(y))), [0., 0.])

    def test_training_pca(self):
        from evaluate_transit_development import estimator
        data = np.random.default_rng(42).normal(size=(40, 6))
        model = estimator("pca_logistic", {"C": .1, "variance": .9}, 42)
        model.fit(data[:30], np.arange(30)%2)
        np.testing.assert_allclose(model.named_steps["standardscaler"].mean_, data[:30].mean(axis=0))


@unittest.skipUnless(HAS_TORCH, "Requires the torch environment")
class TestTransitNetworks(unittest.TestCase):
    def test_network_dimensions(self):
        from transit_networks import Network, KINDS
        torch.set_num_threads(1)
        for kind in KINDS:
            output = Network(kind, 4)(torch.zeros(2,2,2001), torch.zeros(2,2,201),
                                      torch.zeros(2,4), torch.zeros(2,1,64,96))
            self.assertEqual(output.shape, (2,))
            self.assertTrue(torch.isfinite(output).all())

    def test_preprocessing_only_uses_fold(self):
        from transit_networks import scale_train, render
        data = np.arange(16.).reshape(8,2)
        data[0,1] = np.nan
        before = scale_train(data, np.arange(5))
        data[5:] += 100.
        np.testing.assert_array_equal(scale_train(data, np.arange(5))[:5], before[:5])
        chart = np.ones((1,2,201))
        chart[0,1,70] = 0
        for alternate in (False, True):
            base = render(chart, alternate)
            chart[0,0,70] += 1
            np.testing.assert_array_equal(render(chart, alternate), base)


if __name__ == "__main__":
    unittest.main()
