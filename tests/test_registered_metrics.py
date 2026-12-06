import importlib.util
from pathlib import Path
import unittest
import sys
import numpy as np


@unittest.skipUnless(
    importlib.util.find_spec("cv2"), "requires registered imagery experiments"
)
class DirectionalMetricsTests(unittest.TestCase):
    def test_same_direction_disk_and_inconclusive_recall(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        from evaluate_registered_change import record, metrics

        before = np.zeros((12, 12), np.uint8)
        after = before.copy()
        after[5, 5] = 1
        pred = before.copy()
        pred[5, 7] = 1
        valid = np.ones_like(pred, bool)
        scored = metrics(record(pred, before, after, valid, valid))
        self.assertEqual((scored["precision"], scored["recall"]), (0, 0))
        self.assertEqual(
            (scored["tolerant_precision"], scored["tolerant_recall"]), (1, 1)
        )
        pred[5, 7] = 2
        self.assertEqual(
            metrics(record(pred, before, after, valid, valid))["tolerant_precision"], 0
        )
        withheld = metrics(record(pred, before, after, valid, ~valid))
        self.assertEqual(withheld["coverage"], 0)
        self.assertEqual(withheld["recall"], 0)
        self.assertIsNone(withheld["precision"])
